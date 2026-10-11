from typing import Annotated

import typer
from rich.console import Console

from grl.cli.command import handle_errors
from grl.cli.options import JsonOption
from grl.cli.output import Output
from grl.pipeline.prompts import PromptLibrary

app = typer.Typer(help="List and show prompt templates.", no_args_is_help=True)


@app.command("list", help="List prompt templates.", epilog="Example: grl prompts list")
@handle_errors
def list_(json_output: JsonOption = False) -> None:
    names = PromptLibrary().names()
    Output(json_output).emit({"prompts": names}, lambda console: console.print("\n".join(names)))


@app.command(
    "show", help="Show a prompt template.", epilog="Example: grl prompts show mcq_de_direct_v1"
)
@handle_errors
def show(
    name: Annotated[str, typer.Argument(help="Template name.")], json_output: JsonOption = False
) -> None:
    template = PromptLibrary().get(name)

    def render(console: Console) -> None:
        console.print(f"[bold]{name}[/] ({template.hash})")
        for part, text in (("system", template.system), ("user", template.user)):
            console.print(f"[bold]{part}[/]")
            console.print(text, markup=False, highlight=False)

    data = {"name": name, "hash": template.hash, "system": template.system, "user": template.user}
    Output(json_output).emit(data, render)
