import functools
from collections.abc import Callable
from typing import ParamSpec, TypeVar

import typer
from pydantic import ValidationError

from grl.cli.output import Output
from grl.errors import GrlError, InvalidInputError

P = ParamSpec("P")
R = TypeVar("R")


def _describe(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in issue['loc']) or 'value'}: {issue['msg']}"
        for issue in error.errors()
    )


def handle_errors(function: Callable[P, R]) -> Callable[P, R]:
    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        output = Output(bool(kwargs.get("json_output")))
        try:
            return function(*args, **kwargs)
        except ValidationError as error:
            failure: GrlError = InvalidInputError(_describe(error))
        except GrlError as error:
            failure = error
        output.error(failure)
        raise typer.Exit(int(failure.exit_code))

    return wrapper
