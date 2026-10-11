from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

import typer
from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeRemainingColumn

from grl.cli import services
from grl.cli.command import handle_errors
from grl.cli.options import JsonOption, WorkspaceOption, split_list
from grl.cli.output import Output, table
from grl.datasets.store import DatasetStore
from grl.errors import ExitCode
from grl.experiments.config import Condition, load_experiment
from grl.experiments.planner import Filters, Planner, build_trial
from grl.experiments.report import summarize
from grl.experiments.runner import Runner, execute_trial
from grl.experiments.store import RunStore
from grl.indexes import IndexStore
from grl.models.client import ChatClient
from grl.models.registry import ModelRegistry
from grl.pipeline.prompts import PromptLibrary

run_app = typer.Typer(help="Plan, start and inspect experiment runs.", no_args_is_help=True)
trace_app = typer.Typer(help="Inspect individual trials.", no_args_is_help=True)

ExperimentArgument = Annotated[Path, typer.Argument(help="Experiment YAML file.")]
RunArgument = Annotated[str, typer.Argument(help="Run id or a unique prefix of it.")]
ModelsFilter = Annotated[str | None, typer.Option("--models", help="Comma-separated model names.")]
ConditionsFilter = Annotated[
    str | None, typer.Option("--conditions", help="Comma-separated condition names.")
]
ItemsFilter = Annotated[str | None, typer.Option("--items", help="Comma-separated item ids.")]
LimitFilter = Annotated[
    int | None, typer.Option("--limit", min=1, help="Run at most this many trials.")
]


def _filters(
    models: str | None, conditions: str | None, items: str | None, limit: int | None
) -> Filters:
    return Filters(
        models=split_list(models),
        conditions=split_list(conditions),
        items=split_list(items),
        limit=limit,
    )


def register(app: typer.Typer) -> None:
    app.command(
        "ask",
        help="Run one dataset item through a model and print the full trace without storing it.",
        epilog="Example: grl ask --model qwen3.5-4b --dataset cpgqa-de --item 17 --index 0f0c --top-k 5",
    )(ask)
    app.command(
        "report",
        help="Summarise a run's outcomes with accuracy and 95% Wilson intervals.",
        epilog="Example: grl report 20261020 --by model,condition --format csv",
    )(report)
    app.add_typer(run_app, name="run")
    app.add_typer(trace_app, name="trace")


@handle_errors
def ask(
    model: Annotated[str, typer.Option(help="Model name.")],
    dataset: Annotated[str, typer.Option(help="Dataset name.")],
    item: Annotated[str, typer.Option(help="Item id.")],
    index: Annotated[
        str | None, typer.Option(help="Index id for retrieval; omit for closed book.")
    ] = None,
    top_k: Annotated[int, typer.Option(min=1, help="Chunks to retrieve.")] = 5,
    format: Annotated[str, typer.Option(help="Answer format, e.g. mcq4 or mcq6.")] = "mcq4",
    prompt: Annotated[str, typer.Option(help="Prompt template.")] = "mcq_de_direct_v1",
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    ws = services.open_workspace(workspace)
    spec = ModelRegistry(ws).get(model)
    condition = Condition(
        retriever="bm25" if index else "none", top_k=top_k, format=format, prompt=prompt
    )
    opened = IndexStore(ws).open(index) if index else None
    prompts = PromptLibrary()
    trial = build_trial(
        dataset,
        spec,
        "ask",
        condition,
        opened.record.id if opened else None,
        prompts.get(prompt).hash,
        DatasetStore(ws).item(dataset, item),
    )
    record = execute_trial(trial, ChatClient(spec), opened, prompts)

    def render(console: Console) -> None:
        for message in record.messages:
            console.print(f"[bold]{message.role}[/]")
            console.print(message.content, markup=False, highlight=False)
        console.print("[bold]model[/]")
        console.print(record.completion.text if record.completion else record.error, markup=False)
        console.print(f"[bold]outcome[/] {record.outcome} (parsed {record.parsed})")

    Output(json_output).emit(record.model_dump(), render)


@run_app.command(
    "plan",
    help="Expand an experiment into trials and report counts without running anything.",
    epilog="Example: grl run plan experiments/baseline.yaml",
)
@handle_errors
def plan(
    experiment: ExperimentArgument,
    models: ModelsFilter = None,
    conditions: ConditionsFilter = None,
    items: ItemsFilter = None,
    limit: LimitFilter = None,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    ws = services.open_workspace(workspace)
    planned = Planner(ws).plan(
        load_experiment(experiment), _filters(models, conditions, items, limit)
    )
    cached = RunStore(ws).completed_keys([t.key for t in planned.trials])
    data = {
        "trials": len(planned.trials),
        "cached": len(cached),
        "to_run": len(planned.trials) - len(cached),
        "by_model": dict(Counter(t.model.name for t in planned.trials)),
        "by_condition": dict(Counter(t.condition_name for t in planned.trials)),
        "index_id": planned.index_id,
    }

    def render(console: Console) -> None:
        console.print(f"{data['trials']} trials, {data['cached']} cached, {data['to_run']} to run")
        console.print(table("Model", "Trials", rows=[[k, v] for k, v in data["by_model"].items()]))

    Output(json_output).emit(data, render)


@run_app.command(
    "start",
    help="Run an experiment. Completed trials from earlier runs are reused unless --force.",
    epilog="Example: grl run start experiments/baseline.yaml --models qwen3.5-4b --limit 20",
)
@handle_errors
def start(
    experiment: ExperimentArgument,
    models: ModelsFilter = None,
    conditions: ConditionsFilter = None,
    items: ItemsFilter = None,
    limit: LimitFilter = None,
    force: Annotated[bool, typer.Option(help="Re-run trials even if completed before.")] = False,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    ws = services.open_workspace(workspace)
    config = load_experiment(experiment)
    filters = _filters(models, conditions, items, limit)
    total = len(Planner(ws).plan(config, filters).trials)
    progress = Progress(
        TextColumn("{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeRemainingColumn(),
        console=Console(stderr=True),
        disable=json_output,
    )
    with progress:
        task = progress.add_task(config.name, total=total)
        summary = Runner(ws).run(
            config, filters, force=force, progress=lambda record: progress.advance(task)
        )

    def render(console: Console) -> None:
        console.print(
            f"Run {summary.run_id} {summary.status}: {summary.executed} executed, "
            f"{summary.cached} cached, {summary.failed} failed"
        )
        console.print(
            table("Outcome", "Trials", rows=[[k, v] for k, v in summary.outcomes.items()])
        )

    Output(json_output).emit(summary.model_dump(), render)
    if summary.failed:
        raise typer.Exit(int(ExitCode.PARTIAL))


@run_app.command("list", help="List runs.", epilog="Example: grl run list --json")
@handle_errors
def list_(workspace: WorkspaceOption = None, json_output: JsonOption = False) -> None:
    runs = RunStore(services.open_workspace(workspace)).all()
    data = [
        {"id": r.id, "name": r.name, "status": r.status, "started_at": r.started_at} for r in runs
    ]

    def render(console: Console) -> None:
        console.print(
            table("Run", "Status", "Started", rows=[[r.id, r.status, r.started_at] for r in runs])
        )

    Output(json_output).emit({"runs": data}, render)


@run_app.command(
    "status", help="Show a run's status and progress.", epilog="Example: grl run status 20261020"
)
@handle_errors
def status(
    run: RunArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    store = RunStore(services.open_workspace(workspace))
    record = store.get(run)
    counts = store.progress(record.id)
    data = {
        "run": {"id": record.id, "name": record.name, "status": record.status},
        "progress": counts,
    }
    Output(json_output).emit(
        data,
        lambda console: console.print(
            f"{record.id} {record.status}: {counts['ok']} ok, {counts['failed']} failed, "
            f"{counts['pending']} pending of {counts['planned']}"
        ),
    )


@run_app.command(
    "trials",
    help="List a run's trials with their outcomes.",
    epilog="Example: grl run trials 20261020 --model qwen3.5-4b --outcome invalid",
)
@handle_errors
def trials(
    run: RunArgument,
    model: Annotated[str | None, typer.Option(help="Only this model.")] = None,
    condition: Annotated[str | None, typer.Option(help="Only this condition.")] = None,
    outcome: Annotated[str | None, typer.Option(help="Only this outcome.")] = None,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    rows = [
        row
        for row in RunStore(services.open_workspace(workspace)).rows(run)
        if (model is None or row.model == model)
        and (condition is None or row.condition == condition)
        and (outcome is None or row.outcome == outcome)
    ]

    def render(console: Console) -> None:
        console.print(
            table(
                "Trial",
                "Model",
                "Condition",
                "Item",
                "Outcome",
                rows=[
                    [r.key, r.model, r.condition, r.item_id, r.outcome or r.status] for r in rows
                ],
            )
        )

    Output(json_output).emit({"trials": rows}, render)


@trace_app.command(
    "show", help="Show every stage of one trial.", epilog="Example: grl trace show 3fa9c1…"
)
@handle_errors
def show_trace(
    key: Annotated[str, typer.Argument(help="Trial key.")],
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    record = RunStore(services.open_workspace(workspace)).trial(key)

    def render(console: Console) -> None:
        console.print(f"[bold]{record.model}[/] · {record.condition} · item {record.item_id}")
        rows = [
            [r.rank, f"{r.score:.2f}", r.guideline_key, f"{r.page_start}–{r.page_end}"]
            for r in record.retrieved
        ]
        if rows:
            console.print(table("#", "Score", "Guideline", "Pages", rows=rows))
        for message in record.messages:
            console.print(f"[bold]{message.role}[/]")
            console.print(message.content, markup=False, highlight=False)
        console.print("[bold]model[/]")
        console.print(record.completion.text if record.completion else record.error, markup=False)
        console.print(f"[bold]outcome[/] {record.outcome}")

    Output(json_output).emit({"trial": record}, render)


@handle_errors
def report(
    run: RunArgument,
    by: Annotated[
        str,
        typer.Option(help="Comma-separated grouping: model, condition or item metadata fields."),
    ] = "model,condition",
    format: Annotated[Literal["table", "csv"], typer.Option(help="Text output format.")] = "table",
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    fields = split_list(by) or ["model"]
    groups = summarize(RunStore(services.open_workspace(workspace)).rows(run), fields)
    numbers = [
        "n",
        "correct",
        "wrong",
        "abstained",
        "invalid",
        "errors",
        "accuracy",
        "ci_low",
        "ci_high",
        "mean_latency_s",
    ]

    def render(console: Console) -> None:
        rows = [[*g.group.values(), *(getattr(g, n) for n in numbers)] for g in groups]
        if format == "csv":
            lines = [",".join([*fields, *numbers])]
            lines += [",".join("" if v is None else str(v) for v in row) for row in rows]
            typer.echo("\n".join(lines))
            return
        pretty = [
            [
                *g.group.values(),
                g.n,
                f"{g.accuracy:.1%}",
                f"{g.ci_low:.1%}–{g.ci_high:.1%}",
                g.wrong,
                g.abstained,
                g.invalid,
                g.errors,
            ]
            for g in groups
        ]
        console.print(
            table(
                *fields,
                "n",
                "Accuracy",
                "95% CI",
                "Wrong",
                "Abstained",
                "Invalid",
                "Errors",
                rows=pretty,
            )
        )

    Output(json_output).emit({"by": fields, "groups": groups}, render)
