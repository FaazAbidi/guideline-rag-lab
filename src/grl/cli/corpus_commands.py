from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import DryRunOption, JsonOption, WorkspaceOption
from grl.cli.output import Output, table
from grl.corpus.manifest import ManifestEntry, load_manifest
from grl.corpus.models import GuidelineMeta
from grl.corpus.store import CorpusStore, GuidelineImporter, GuidelineStore
from grl.errors import InvalidInputError

app = typer.Typer(help="Import guidelines and manage named corpora.", no_args_is_help=True)


def _entries(
    file: Path | None,
    manifest: Path | None,
    corpus: str | None,
    meta: dict[str, str | None],
) -> tuple[str, list[ManifestEntry]]:
    if (file is None) == (manifest is None):
        raise InvalidInputError("Pass either a PDF file or --manifest, not both or neither")
    if manifest is not None:
        loaded = load_manifest(manifest)
        return corpus or loaded.corpus, loaded.guidelines
    if corpus is None or meta["guideline_id"] is None or meta["version"] is None:
        raise InvalidInputError(
            "Importing a single PDF needs --corpus, --guideline-id and --version"
        )
    entry = ManifestEntry(file=file, meta=GuidelineMeta.model_validate(meta))
    return corpus, [entry]


@app.command(
    "import",
    help="Import guideline PDFs into a corpus, extracting text with Docling.",
    epilog=(
        "Examples:\n\n"
        "grl corpus import --manifest corpus.yaml\n\n"
        "grl corpus import g.pdf --corpus thesis --guideline-id awmf-053-023 --version 2.2"
    ),
)
@handle_errors
def import_(
    file: Annotated[Path | None, typer.Argument(help="PDF to import.")] = None,
    manifest: Annotated[
        Path | None, typer.Option(help="YAML manifest listing a corpus and its guideline PDFs.")
    ] = None,
    corpus: Annotated[str | None, typer.Option(help="Corpus to add the guidelines to.")] = None,
    guideline_id: Annotated[
        str | None, typer.Option(help="Stable slug, e.g. awmf-053-023.")
    ] = None,
    version: Annotated[str | None, typer.Option(help="Guideline version, e.g. 2.2.")] = None,
    title: Annotated[str | None, typer.Option(help="Guideline title.")] = None,
    register_no: Annotated[str | None, typer.Option(help="Register number.")] = None,
    specialty: Annotated[str | None, typer.Option(help="Clinical specialty.")] = None,
    published: Annotated[str | None, typer.Option(help="Publication date.")] = None,
    source_url: Annotated[str | None, typer.Option(help="Where the PDF came from.")] = None,
    homepage_url: Annotated[
        str | None, typer.Option(help="Public page of the guideline, e.g. its register entry.")
    ] = None,
    workspace: WorkspaceOption = None,
    dry_run: DryRunOption = False,
    json_output: JsonOption = False,
) -> None:
    meta = {
        "guideline_id": guideline_id,
        "version": version,
        "title": title,
        "register_no": register_no,
        "specialty": specialty,
        "published": published,
        "source_url": source_url,
        "homepage_url": homepage_url,
    }
    corpus_name, entries = _entries(file, manifest, corpus, meta)
    ws = services.open_workspace(workspace)
    importer = GuidelineImporter(GuidelineStore(ws), services.make_extractor())
    output = Output(json_output)
    if dry_run:
        plan = [
            {"key": e.meta.key, "file": str(e.file), "action": importer.plan(e.file, e.meta)}
            for e in entries
        ]

        def render_plan(console: Console) -> None:
            rows = [[p["key"], p["action"], p["file"]] for p in plan]
            console.print(table("Guideline", "Action", "File", rows=rows))

        output.emit({"corpus": corpus_name, "plan": plan}, render_plan)
        return
    for entry in entries:
        importer.plan(entry.file, entry.meta)
    results = []
    for entry in entries:
        if not output.json_mode:
            output.console.print(f"Importing {entry.meta.key} from {entry.file.name} …")
        results.append(importer.add(entry.file, entry.meta))
    members = CorpusStore(ws).add_members(corpus_name, [r.guideline.key for r in results])

    def render(console: Console) -> None:
        rows = [[r.guideline.key, r.status, r.guideline.page_count] for r in results]
        console.print(table("Guideline", "Status", "Pages", rows=rows))
        console.print(f"Corpus '{members.name}' has {len(members.members)} guidelines.")

    output.emit({"corpus": members, "imports": results}, render)


@app.command("list", help="List corpora.", epilog="Example: grl corpus list --json")
@handle_errors
def list_(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    corpora = CorpusStore(services.open_workspace(workspace)).all()
    data = [{"name": c.name, "guidelines": len(c.members)} for c in corpora]

    def render(console: Console) -> None:
        console.print(
            table("Corpus", "Guidelines", rows=[[d["name"], d["guidelines"]] for d in data])
        )

    Output(json_output).emit({"corpora": data}, render)


@app.command(
    "show", help="Show the guidelines in a corpus.", epilog="Example: grl corpus show thesis"
)
@handle_errors
def show(
    name: Annotated[str, typer.Argument(help="Corpus name.")],
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    corpora = CorpusStore(services.open_workspace(workspace))
    guidelines = corpora.guidelines(name)
    data = {
        "name": name,
        "fingerprint": corpora.fingerprint(name),
        "guidelines": [
            {
                "key": g.key,
                "title": g.meta.title,
                "pages": g.page_count,
                "elements": g.element_count,
                "sha256": g.sha256,
                "extractor": g.extractor,
            }
            for g in guidelines
        ],
    }

    def render(console: Console) -> None:
        rows = [[g.key, g.meta.title, g.page_count, g.element_count] for g in guidelines]
        console.print(table("Guideline", "Title", "Pages", "Elements", rows=rows))

    Output(json_output).emit(data, render)


@app.command(
    "inspect",
    help="Report extraction quality for every guideline in a corpus.",
    epilog="Example: grl corpus inspect thesis --json",
)
@handle_errors
def inspect(
    name: Annotated[str, typer.Argument(help="Corpus name.")],
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    ws = services.open_workspace(workspace)
    store = GuidelineStore(ws)
    keys = CorpusStore(ws).get(name).members
    rows_data = [{"key": key, "stats": store.document(key).stats()} for key in keys]

    def render(console: Console) -> None:
        rows = [
            [
                r["key"],
                r["stats"].pages,
                len(r["stats"].empty_pages),
                r["stats"].headings,
                r["stats"].tables,
                r["stats"].characters,
            ]
            for r in rows_data
        ]
        console.print(
            table("Guideline", "Pages", "Empty", "Headings", "Tables", "Characters", rows=rows)
        )

    Output(json_output).emit({"name": name, "guidelines": rows_data}, render)
