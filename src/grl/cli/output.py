import json
import sys
from collections.abc import Callable
from typing import Any

from pydantic_core import to_jsonable_python
from rich.console import Console
from rich.table import Table

from grl.errors import GrlError

Renderer = Callable[[Console], None]


class Output:
    def __init__(self, json_mode: bool):
        self.json_mode = json_mode
        self.console = Console(soft_wrap=True)
        self._errors = Console(stderr=True, soft_wrap=True)

    def emit(self, data: dict[str, Any], render: Renderer) -> None:
        if self.json_mode:
            sys.stdout.write(
                json.dumps(to_jsonable_python(data), ensure_ascii=False, indent=2) + "\n"
            )
        else:
            render(self.console)

    def error(self, error: GrlError) -> None:
        if self.json_mode:
            body = {"error": {"code": error.code, "message": error.message}}
            sys.stdout.write(json.dumps(body, ensure_ascii=False, indent=2) + "\n")
        else:
            self._errors.print(f"[bold red]Error:[/] {error.message}", highlight=False)


def table(*columns: str, rows: list[list[Any]]) -> Table:
    result = Table(*columns, show_edge=False, header_style="bold")
    for row in rows:
        result.add_row(*("" if cell is None else str(cell) for cell in row))
    return result
