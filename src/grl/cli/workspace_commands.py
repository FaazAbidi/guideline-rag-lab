import shutil
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Annotated, Literal

import typer
from pydantic import BaseModel
from rich.console import Console

from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import DryRunOption, JsonOption, WorkspaceOption
from grl.cli.output import Output, table
from grl.errors import ConflictError, GrlError, InvalidInputError
from grl.workspace import SETTINGS_FILE, Workspace


class Check(BaseModel):
    name: str
    status: Literal["ok", "warn", "fail"]
    detail: str


def register(app: typer.Typer) -> None:
    app.command(
        "init",
        help="Create a workspace.",
        epilog="Example: grl init ~/grl-workspace",
    )(init)
    app.command(
        "serve",
        help="Start the API for the dashboard on this machine.",
        epilog="Example: grl serve --port 8000",
    )(serve)
    app.command(
        "doctor",
        help="Check dependencies, workspace and disk space.",
        epilog="Example: grl doctor --json",
    )(doctor)


@handle_errors
def init(
    path: Annotated[Path, typer.Argument(help="Directory for the new workspace.")] = Path("."),
    dry_run: DryRunOption = False,
    json_output: JsonOption = False,
) -> None:
    root = path.resolve()
    if dry_run:
        if (root / SETTINGS_FILE).exists():
            raise ConflictError(f"A workspace already exists at {root}")
    else:
        Workspace.init(root)
    data = {"workspace": str(root), "created": not dry_run}

    def render(console: Console) -> None:
        verb = "Would create" if dry_run else "Created"
        console.print(f"{verb} workspace at {root}")

    Output(json_output).emit(data, render)


def _checks(workspace: Path | None) -> list[Check]:
    python_ok = sys.version_info >= (3, 11)
    checks = [
        Check(
            name="python",
            status="ok" if python_ok else "fail",
            detail=sys.version.split()[0],
        )
    ]
    try:
        checks.append(Check(name="docling", status="ok", detail=version("docling")))
    except PackageNotFoundError:
        checks.append(Check(name="docling", status="fail", detail="not installed"))
    location = Path.cwd()
    try:
        opened = services.open_workspace(workspace)
        location = opened.root
        checks.append(Check(name="workspace", status="ok", detail=str(opened.root)))
    except GrlError as error:
        checks.append(Check(name="workspace", status="warn", detail=error.message))
    free_gb = shutil.disk_usage(location).free / 1e9
    checks.append(
        Check(
            name="disk",
            status="ok" if free_gb >= 10 else "warn",
            detail=f"{free_gb:.1f} GB free at {location}",
        )
    )
    return checks


@handle_errors
def doctor(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    checks = _checks(workspace)

    def render(console: Console) -> None:
        rows = [[check.name, check.status, check.detail] for check in checks]
        console.print(table("Check", "Status", "Detail", rows=rows))

    Output(json_output).emit({"checks": checks}, render)
    if any(check.status == "fail" for check in checks):
        raise typer.Exit(1)


def run_server(app: object, host: str, port: int) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port)


@handle_errors
def serve(
    host: Annotated[str, typer.Option(help="Address to listen on.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port to listen on.")] = 8000,
    public: Annotated[
        bool, typer.Option(help="Allow listening on a non-loopback address. There is no login.")
    ] = False,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    from grl.web.app import create_app

    if host not in {"127.0.0.1", "localhost", "::1"} and not public:
        raise InvalidInputError(
            f"Listening on {host} exposes the app without login; pass --public to do it anyway"
        )
    ws = services.open_workspace(workspace)
    run_server(create_app(ws, indexes=services.index_store(ws)), host, port)
