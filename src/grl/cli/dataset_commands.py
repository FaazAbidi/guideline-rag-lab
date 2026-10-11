from pathlib import Path
from typing import Annotated, Literal

import typer
import yaml
from rich.console import Console

from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import DryRunOption, JsonOption, WorkspaceOption
from grl.cli.output import Output, table
from grl.datasets.evidence import EvidenceMapper
from grl.datasets.importers import SOURCE_FILES, cpgqa_de_titles, import_cpgqa_de, import_jsonl
from grl.datasets.store import DatasetStore
from grl.errors import GrlError, InvalidInputError
from grl.hashing import sha256_file

app = typer.Typer(
    help="Import benchmark datasets, split them, and map gold evidence.", no_args_is_help=True
)

NameArgument = Annotated[str, typer.Argument(help="Dataset name.")]


def _load_map(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise InvalidInputError(f"{path} must map guideline titles to guideline keys")
    return {str(k): str(v) for k, v in data.items()}


@app.command(
    "import",
    help="Import a dataset. cpgqa-de reads the four cpgQA-DE JSON files from a directory.",
    epilog=(
        "Examples:\n\n"
        "grl dataset import ./cpgQA-DE --name cpgqa-de --format cpgqa-de --guideline-map map.yaml\n\n"
        "grl dataset import items.jsonl --name unanswerable --format jsonl"
    ),
)
@handle_errors
def import_(
    source: Annotated[Path, typer.Argument(help="Dataset directory (cpgqa-de) or file (jsonl).")],
    name: Annotated[str, typer.Option(help="Name for the dataset.")],
    format: Annotated[Literal["cpgqa-de", "jsonl"], typer.Option(help="Source format.")],
    guideline_map: Annotated[
        Path | None, typer.Option(help="YAML mapping cpgQA-DE guideline titles to guideline keys.")
    ] = None,
    trainable: Annotated[
        bool, typer.Option(help="Allow use as training data (never for cpgQA-DE).")
    ] = False,
    replace: Annotated[bool, typer.Option(help="Overwrite an existing dataset.")] = False,
    workspace: WorkspaceOption = None,
    dry_run: DryRunOption = False,
    json_output: JsonOption = False,
) -> None:
    store = DatasetStore(services.open_workspace(workspace))
    mapping = _load_map(guideline_map)
    output = Output(json_output)
    if dry_run and format == "cpgqa-de":
        titles = cpgqa_de_titles(source)
        data = {"guideline_titles": titles, "unmapped": [t for t in titles if t not in mapping]}

        def render_titles(console: Console) -> None:
            rows = [
                [title, count, mapping.get(title, "(unmapped)")] for title, count in titles.items()
            ]
            console.print(table("Guideline title", "Questions", "Mapped to", rows=rows))

        output.emit(data, render_titles)
        return
    if format == "cpgqa-de":
        items = import_cpgqa_de(source, mapping)
        sources = {name: sha256_file(source / name) for name in SOURCE_FILES}
        trainable = False
    else:
        items = import_jsonl(source)
        sources = {source.name: sha256_file(source)}
    if dry_run:
        output.emit(
            {"items": len(items)}, lambda console: console.print(f"Would import {len(items)} items")
        )
        return
    info = store.save(
        name, items, source_format=format, trainable=trainable, sources=sources, replace=replace
    )
    output.emit(
        {"dataset": info},
        lambda console: console.print(f"Imported {info.item_count} items into dataset '{name}'"),
    )


@app.command("list", help="List datasets.", epilog="Example: grl dataset list")
@handle_errors
def list_(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    datasets = DatasetStore(services.open_workspace(workspace)).all()

    def render(console: Console) -> None:
        rows = [[d.name, d.source_format, d.item_count, d.trainable] for d in datasets]
        console.print(table("Dataset", "Format", "Items", "Trainable", rows=rows))

    Output(json_output).emit({"datasets": datasets}, render)


@app.command(
    "show",
    help="Show a dataset's summary, or one item with --item.",
    epilog="Example: grl dataset show cpgqa-de --item 17",
)
@handle_errors
def show(
    name: NameArgument,
    item: Annotated[str | None, typer.Option(help="Item id to show in full.")] = None,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    store = DatasetStore(services.open_workspace(workspace))
    output = Output(json_output)
    if item is not None:
        found = store.item(name, item)
        output.emit({"item": found}, lambda console: console.print_json(found.model_dump_json()))
        return
    info = store.get(name)
    try:
        splits = store.splits(name).counts
    except GrlError:
        splits = None
    output.emit(
        {"dataset": info, "splits": splits},
        lambda console: console.print(
            f"{info.name}: {info.item_count} items, splits {splits or 'not set'}"
        ),
    )


@app.command(
    "split",
    help="Assign items to dev and test splits, reproducibly from a seed.",
    epilog="Example: grl dataset split cpgqa-de --dev 0.2 --seed 7 --stratify question_type",
)
@handle_errors
def split(
    name: NameArgument,
    dev: Annotated[float, typer.Option(help="Fraction of items in the dev split.")] = 0.2,
    seed: Annotated[int, typer.Option(help="Seed for the assignment.")] = 7,
    stratify: Annotated[
        str | None, typer.Option(help="Item metadata field to stratify by.")
    ] = None,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    splits = DatasetStore(services.open_workspace(workspace)).split(name, dev, seed, stratify)
    Output(json_output).emit(
        {"counts": splits.counts, "seed": seed, "stratify_by": stratify},
        lambda console: console.print(f"dev {splits.counts['dev']}, test {splits.counts['test']}"),
    )


@app.command(
    "map-evidence",
    help="Locate each item's gold evidence excerpt in the corpus text.",
    epilog="Example: grl dataset map-evidence cpgqa-de --corpus cpgqa-de-10",
)
@handle_errors
def map_evidence(
    name: NameArgument,
    corpus: Annotated[str, typer.Option(help="Corpus whose guidelines contain the evidence.")],
    min_score: Annotated[float, typer.Option(help="Minimum fuzzy match score (0–100).")] = 90,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    result = EvidenceMapper(services.open_workspace(workspace)).map(name, corpus, min_score)
    data = {
        "matched": len(result.spans),
        "unmatched": len(result.unmatched),
        "match_rate": result.match_rate,
        "spans": result.spans,
        "unmatched_evidence": result.unmatched,
    }

    def render(console: Console) -> None:
        console.print(
            f"Matched {len(result.spans)} of {len(result.spans) + len(result.unmatched)} "
            f"evidence excerpts ({result.match_rate:.0%})"
        )
        rows = [[u.item_id, u.guideline_key, u.reason] for u in result.unmatched]
        if rows:
            console.print(table("Item", "Guideline", "Reason", rows=rows))

    Output(json_output).emit(data, render)
