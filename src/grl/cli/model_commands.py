from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import JsonOption, WorkspaceOption
from grl.cli.output import Output, table
from grl.models.client import ChatClient, Message
from grl.models.registry import ModelRegistry
from grl.translation.translator import Translator

app = typer.Typer(
    help="Register and check OpenAI-compatible model endpoints.", no_args_is_help=True
)

NameArgument = Annotated[str, typer.Argument(help="Model name from models.yaml.")]


@app.command("list", help="List registered models.", epilog="Example: grl models list --json")
@handle_errors
def list_(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    models = ModelRegistry(services.open_workspace(workspace)).all()

    def render(console: Console) -> None:
        rows = [[m.name, m.tier, m.family, m.params_b, m.locality, m.base_url] for m in models]
        console.print(
            table("Model", "Tier", "Family", "Params (B)", "Locality", "Endpoint", rows=rows)
        )

    Output(json_output).emit({"models": models}, render)


@app.command(
    "show", help="Show one model's settings.", epilog="Example: grl models show qwen3.5-4b"
)
@handle_errors
def show(
    name: NameArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    spec = ModelRegistry(services.open_workspace(workspace)).get(name)
    data = {"model": {**spec.model_dump(), "fingerprint": spec.fingerprint}}
    Output(json_output).emit(data, lambda console: console.print_json(data=data["model"]))


@app.command(
    "add",
    help="Add or replace models from a YAML file mapping names to settings.",
    epilog="Example: grl models add models.yaml",
)
@handle_errors
def add(
    file: Annotated[Path, typer.Argument(help="YAML file of model settings.")],
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    added = ModelRegistry(services.open_workspace(workspace)).add(file)
    Output(json_output).emit(
        {"added": added},
        lambda console: console.print(f"Added {', '.join(m.name for m in added)}"),
    )


@app.command(
    "check",
    help="Check that a model's endpoint is reachable, serves the model, and answers.",
    epilog="Example: grl models check qwen3.5-4b",
)
@handle_errors
def check(
    name: NameArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    spec = ModelRegistry(services.open_workspace(workspace)).get(name)
    client = ChatClient(spec)
    served = client.served_models()
    completion = client.complete([Message(role="user", content="Antworte nur mit: OK")])
    data = {
        "model": name,
        "reachable": True,
        "served": spec.model in served,
        "served_models": served,
        "reply": completion.text,
        "latency_s": completion.latency_s,
    }

    def render(console: Console) -> None:
        console.print(
            f"{name}: reachable, {'serves' if data['served'] else 'does NOT list'} {spec.model}"
        )
        console.print(f"Reply in {completion.latency_s:.2f}s: {completion.text!r}")

    Output(json_output).emit(data, render)


@app.command(
    "translate",
    help="Translate German text to English with the workspace's translation_model.",
    epilog='Example: grl models translate "Die Therapie dauert 6 Monate."',
)
@handle_errors
def translate(
    text: Annotated[str, typer.Argument(help="German text.")],
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    translations = Translator(services.open_workspace(workspace)).translate([text])
    Output(json_output).emit(
        {"translations": translations},
        lambda console: console.print(translations[0].text, markup=False, highlight=False),
    )
