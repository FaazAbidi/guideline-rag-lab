from pathlib import Path
from typing import Annotated

import typer

JsonOption = Annotated[
    bool, typer.Option("--json", help="Print one JSON document to stdout instead of text.")
]
WorkspaceOption = Annotated[
    Path | None,
    typer.Option(
        "--workspace",
        "-w",
        envvar="GRL_WORKSPACE",
        help="Workspace directory. Defaults to the nearest parent directory containing grl.yaml.",
    ),
]
DryRunOption = Annotated[
    bool, typer.Option("--dry-run", help="Validate and show what would happen without writing.")
]


def split_list(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [part.strip() for part in value.split(",") if part.strip()]
