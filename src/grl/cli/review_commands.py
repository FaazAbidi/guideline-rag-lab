import csv
import io
from typing import Annotated, Literal

import typer
from rich.console import Console

from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import JsonOption, WorkspaceOption, split_list
from grl.cli.output import Output, table
from grl.review.models import RatingExport
from grl.review.store import ReviewStore

app = typer.Typer(
    help="Create physician review sets and collect their ratings.", no_args_is_help=True
)

ReviewArgument = Annotated[str, typer.Argument(help="Review set id.")]


@app.command(
    "create",
    help="Sample trials from a run into a blinded review set.",
    epilog="Example: grl review create 20261020 --name 'Pilot' --sample 50 --overlap 0.2",
)
@handle_errors
def create(
    run: Annotated[str, typer.Argument(help="Run id or a unique prefix of it.")],
    name: Annotated[str, typer.Option(help="Review set name; its slug becomes the id.")],
    sample: Annotated[int, typer.Option(help="Number of trials to review.")] = 50,
    seed: Annotated[int, typer.Option(help="Seed for sampling.")] = 7,
    overlap: Annotated[
        float, typer.Option(help="Share of tasks rated by two reviewers, for agreement.")
    ] = 0.2,
    conditions: Annotated[str | None, typer.Option(help="Comma-separated conditions.")] = None,
    models: Annotated[str | None, typer.Option(help="Comma-separated models.")] = None,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    review = ReviewStore(services.open_workspace(workspace)).create(
        run, name, sample, seed, overlap, split_list(conditions), split_list(models)
    )
    Output(json_output).emit(
        {"review_set": review},
        lambda console: console.print(
            f"Created review set {review.id} with {review.task_count} tasks"
        ),
    )


@app.command("list", help="List review sets.", epilog="Example: grl review list")
@handle_errors
def list_(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    reviews = ReviewStore(services.open_workspace(workspace)).all()

    def render(console: Console) -> None:
        rows = [[r.id, r.run_id, r.task_count, r.overlap] for r in reviews]
        console.print(table("Review set", "Run", "Tasks", "Overlap", rows=rows))

    Output(json_output).emit({"review_sets": reviews}, render)


@app.command(
    "status",
    help="Show a review set's progress and inter-rater agreement.",
    epilog="Example: grl review status pilot",
)
@handle_errors
def status(
    review: ReviewArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    store = ReviewStore(services.open_workspace(workspace))
    progress = store.progress(review)
    agreement = store.agreement(review)

    def render(console: Console) -> None:
        console.print(
            f"{progress.completed_tasks}/{progress.tasks} tasks complete, "
            f"{progress.ratings}/{progress.required} ratings"
        )
        rows = [[name, count] for name, count in sorted(progress.by_reviewer.items())]
        console.print(table("Reviewer", "Ratings", rows=rows))
        if agreement.pairs:
            console.print(
                f"Agreement on correctness: {agreement.percent:.0%} over {agreement.pairs} pairs, "
                f"Cohen's kappa {agreement.kappa:.2f}"
            )

    Output(json_output).emit({"progress": progress, "agreement": agreement}, render)


@app.command(
    "export",
    help="Export ratings with model and condition for analysis.",
    epilog="Example: grl review export pilot --format csv > ratings.csv",
)
@handle_errors
def export(
    review: ReviewArgument,
    format: Annotated[Literal["table", "csv"], typer.Option(help="Text output format.")] = "table",
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    rows = ReviewStore(services.open_workspace(workspace)).export(review)
    fields = [
        "task_id",
        "trial_key",
        "reviewer",
        "model",
        "condition",
        "item_id",
        *RatingExport.model_fields,
    ]
    fields = list(dict.fromkeys(fields))

    def render(console: Console) -> None:
        if format == "csv":
            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=fields)
            writer.writeheader()
            writer.writerows(row.model_dump(mode="json") for row in rows)
            typer.echo(buffer.getvalue().rstrip("\n"))
            return
        console.print(
            table(
                "Task",
                "Reviewer",
                "Model",
                "Condition",
                "Correctness",
                "Harm",
                rows=[
                    [r.task_id, r.reviewer, r.model, r.condition, r.correctness, r.harm]
                    for r in rows
                ],
            )
        )

    Output(json_output).emit({"ratings": rows}, render)
