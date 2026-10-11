from typing import Annotated

import typer
from rich.console import Console

from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import JsonOption, WorkspaceOption
from grl.cli.output import Output, table
from grl.corpus.store import GuidelineStore
from grl.errors import InvalidInputError

app = typer.Typer(help="Inspect imported guidelines.", no_args_is_help=True)

KeyArgument = Annotated[str, typer.Argument(help="Guideline key, e.g. awmf-053-023@2.2.")]


@app.command("list", help="List imported guidelines.", epilog="Example: grl guideline list")
@handle_errors
def list_(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    guidelines = GuidelineStore(services.open_workspace(workspace)).all()

    def render(console: Console) -> None:
        rows = [[g.key, g.meta.title, g.page_count] for g in guidelines]
        console.print(table("Guideline", "Title", "Pages", rows=rows))

    data = [{"key": g.key, "title": g.meta.title, "pages": g.page_count} for g in guidelines]
    Output(json_output).emit({"guidelines": data}, render)


@app.command(
    "show",
    help="Show a guideline's metadata and extraction statistics.",
    epilog="Example: grl guideline show awmf-053-023@2.2",
)
@handle_errors
def show(
    key: KeyArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    store = GuidelineStore(services.open_workspace(workspace))
    guideline = store.get(key)
    stats = store.document(key).stats()

    def render(console: Console) -> None:
        meta = guideline.meta
        console.print(f"[bold]{guideline.key}[/] {meta.title or ''}")
        console.print(f"Source: {guideline.source_name} (sha256 {guideline.sha256[:12]})")
        console.print(f"Extractor: {guideline.extractor.name} {guideline.extractor.version}")
        console.print(
            f"Pages: {stats.pages}, empty: {len(stats.empty_pages)}, headings: {stats.headings}, "
            f"tables: {stats.tables}, characters: {stats.characters}"
        )

    Output(json_output).emit({"guideline": guideline, "stats": stats}, render)


@app.command(
    "page",
    help="Print the extracted text of one PDF page.",
    epilog="Example: grl guideline page awmf-053-023@2.2 12",
)
@handle_errors
def page(
    key: KeyArgument,
    number: Annotated[int, typer.Argument(help="1-based PDF page number.")],
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    document = GuidelineStore(services.open_workspace(workspace)).document(key)
    if not 1 <= number <= document.page_count:
        raise InvalidInputError(f"{key} has pages 1–{document.page_count}; got {number}")
    text = document.page_text(number)
    Output(json_output).emit(
        {"key": key, "page": number, "text": text},
        lambda console: console.print(text, markup=False, highlight=False),
    )
