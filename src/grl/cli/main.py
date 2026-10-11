import logging
import sys
from typing import Annotated

import typer

from grl import __version__
from grl.cli import (
    corpus_commands,
    dataset_commands,
    guideline_commands,
    index_commands,
    mitigation_commands,
    model_commands,
    prompt_commands,
    review_commands,
    run_commands,
    workspace_commands,
)

app = typer.Typer(
    name="grl",
    help=(
        "Guideline RAG Lab: import clinical guidelines, build retrieval indexes and run "
        "experiments. Every command accepts --json for machine-readable output."
    ),
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    add_completion=False,
)


def configure_logging() -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.WARNING,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    logging.getLogger("bm25s").setLevel(logging.WARNING)


def _print_version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version", callback=_print_version, is_eager=True, help="Print the version."
        ),
    ] = False,
) -> None:
    configure_logging()


workspace_commands.register(app)
app.add_typer(corpus_commands.app, name="corpus")
app.add_typer(guideline_commands.app, name="guideline")
app.add_typer(index_commands.app, name="index")
app.add_typer(model_commands.app, name="models")
app.add_typer(dataset_commands.app, name="dataset")
app.add_typer(prompt_commands.app, name="prompts")
app.add_typer(mitigation_commands.app, name="mitigations")
app.add_typer(review_commands.app, name="review")
run_commands.register(app)
