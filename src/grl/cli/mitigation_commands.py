import typer
from rich.console import Console

from grl.cli.command import handle_errors
from grl.cli.options import JsonOption
from grl.cli.output import Output, table
from grl.mitigations.configs import describe_mitigations

app = typer.Typer(help="List available mitigations and their settings.", no_args_is_help=True)


@app.command(
    "list",
    help="List mitigations usable in experiment conditions.",
    epilog="Example: grl mitigations list --json",
)
@handle_errors
def list_(json_output: JsonOption = False) -> None:
    mitigations = describe_mitigations()

    def render(console: Console) -> None:
        rows = [
            [m["name"], ", ".join(f"{k}={v['default']}" for k, v in m["settings"].items())]
            for m in mitigations
        ]
        console.print(table("Mitigation", "Settings (defaults)", rows=rows))

    Output(json_output).emit({"mitigations": mitigations}, render)
