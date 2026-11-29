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
from grl.errors import ExitCode, InvalidInputError
from grl.experiments.ask import Asker, AskRequest
from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters, Planner
from grl.experiments.report import compare_conditions, load_gold_spans, retrieval_summary, summarize
from grl.experiments.runner import Runner, rescore
from grl.experiments.store import RunStore
from grl.judging.judge import Judge, JudgmentStore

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
    app.command(
        "compare",
        help="Compare two conditions on the same items with an exact McNemar test.",
        epilog="Example: grl compare 20261020 --a closed_book --b bm25_k5 --by model",
    )(compare)
    app.command(
        "judge",
        help="Score a run's open answers with an LLM judge. Judged trials are reused unless --force.",
        epilog="Example: grl judge 20261020 --judge gemma-4-31b",
    )(judge)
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
    request = AskRequest(
        model=model,
        dataset=dataset,
        item=item,
        index=index,
        top_k=top_k,
        format=format,
        prompt=prompt,
    )
    record = Asker(ws, indexes=services.index_store(ws)).ask(request)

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
        "index_ids": planned.index_ids,
        "skipped": planned.skipped,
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
        summary = Runner(ws, indexes=services.index_store(ws)).run(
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
    "delete",
    help="Remove a run record and its run-to-trial links, preserving cached trial results.",
    epilog="Example: grl run delete 20261020",
)
@handle_errors
def delete(
    run: RunArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    run_id = RunStore(services.open_workspace(workspace)).delete_run(run)
    Output(json_output).emit(
        {"deleted": run_id}, lambda console: console.print(f"Deleted run '{run_id}'")
    )


@run_app.command(
    "rescore",
    help="Re-parse a run's stored multiple-choice answers with the current answer parser.",
    epilog="Example: grl run rescore 20261020",
)
@handle_errors
def rescore_run(
    run: RunArgument, workspace: WorkspaceOption = None, json_output: JsonOption = False
) -> None:
    ws = services.open_workspace(workspace)
    store, datasets = RunStore(ws), DatasetStore(ws)
    run_id = store.resolve(run)
    changes: Counter[str] = Counter()
    for record in store.trials(run_id):
        updated = rescore(record, datasets.item(record.dataset, record.item_id))
        if updated.outcome != record.outcome:
            store.save_trial(updated)
            changes[f"{record.outcome} -> {updated.outcome}"] += 1
    data = {"run": run_id, "changed": sum(changes.values()), "changes": dict(changes)}

    def render(console: Console) -> None:
        console.print(f"{run_id}: {data['changed']} outcomes changed")
        for change, count in changes.most_common():
            console.print(f"  {change}: {count}")

    Output(json_output).emit(data, render)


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
        for stage in record.stages:
            console.print(
                f"[bold]{stage.name}[/] ({stage.stage}): kept {len(stage.kept)}, "
                f"removed {len(stage.removed)}"
            )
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
    retrieval: Annotated[
        bool,
        typer.Option(
            help="Add retrieval hit rate, MRR and gold-span recall (needs mapped evidence)."
        ),
    ] = False,
    judge_name: Annotated[
        str | None,
        typer.Option("--judge", help="Use this judge's verdicts as outcomes for open answers."),
    ] = None,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    ws = services.open_workspace(workspace)
    fields = split_list(by) or ["model"]
    rows = RunStore(ws).rows(run)
    if judge_name is not None:
        rows = JudgmentStore(ws).apply(rows, run, judge_name)
    groups = summarize(rows, fields)
    gold = load_gold_spans(ws, rows) if retrieval else {}
    retrieval_groups = retrieval_summary(rows, gold, fields) if retrieval else None
    context_groups = retrieval_summary(rows, gold, fields, stage="context") if retrieval else None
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
        "coverage",
        "selective_accuracy",
        "unjudged",
        "unsupported_claims",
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

        if retrieval_groups:
            retrieval_rows = [
                [
                    *g.group.values(),
                    g.n,
                    f"{g.hit_rate:.1%}",
                    f"{g.mrr:.3f}",
                    f"{g.span_recall:.1%}",
                ]
                for g in retrieval_groups
            ]
            console.print(
                table(*fields, "n", "Hit rate", "MRR", "Span recall", rows=retrieval_rows)
            )

    data = {"by": fields, "groups": groups}
    if retrieval_groups is not None:
        data["retrieval"] = retrieval_groups
        data["context_retrieval"] = context_groups
    Output(json_output).emit(data, render)


@handle_errors
def compare(
    run: RunArgument,
    a: Annotated[str, typer.Option("--a", help="Baseline condition.")],
    b: Annotated[str, typer.Option("--b", help="Condition compared against the baseline.")],
    by: Annotated[str, typer.Option(help="Comma-separated grouping.")] = "model",
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    rows = RunStore(services.open_workspace(workspace)).rows(run)
    unknown = sorted({a, b} - {r.condition for r in rows})
    if unknown:
        raise InvalidInputError(f"Run has no condition {', '.join(unknown)}")
    fields = split_list(by) or ["model"]
    comparisons = compare_conditions(rows, a, b, fields)

    def render(console: Console) -> None:
        console.print(f"{b} vs {a} on paired items")
        rows_out = [
            [
                *c.group.values(),
                c.pairs,
                f"{c.accuracy_a:.1%}",
                f"{c.accuracy_b:.1%}",
                f"{c.difference:+.1%}",
                c.only_a,
                c.only_b,
                f"{c.p_value:.4f}",
            ]
            for c in comparisons
        ]
        console.print(
            table(
                *fields, "Pairs", a, b, "Δ", f"Only {a}", f"Only {b}", "p (McNemar)", rows=rows_out
            )
        )

    Output(json_output).emit({"a": a, "b": b, "by": fields, "comparisons": comparisons}, render)


@handle_errors
def judge(
    run: RunArgument,
    judge_name: Annotated[str, typer.Option("--judge", help="Model name of the judge.")],
    rubric: Annotated[str, typer.Option(help="Judge rubric prompt.")] = "judge_de_v1",
    force: Annotated[bool, typer.Option(help="Judge again even if judged before.")] = False,
    allow_cloud: Annotated[
        bool, typer.Option(help="Allow a cloud judge (also needs allow_cloud in grl.yaml).")
    ] = False,
    workspace: WorkspaceOption = None,
    json_output: JsonOption = False,
) -> None:
    ws = services.open_workspace(workspace)
    progress = Progress(
        TextColumn("judging"),
        BarColumn(),
        MofNCompleteColumn(),
        console=Console(stderr=True),
        disable=json_output,
    )
    with progress:
        task = progress.add_task("judge", total=None)
        summary = Judge(ws).run(
            run,
            judge_name,
            rubric,
            force=force,
            allow_cloud=allow_cloud,
            progress=lambda record: progress.advance(task),
        )
    Output(json_output).emit(
        summary.model_dump(),
        lambda console: console.print(
            f"Judged {summary.judged}, reused {summary.cached}, invalid {summary.invalid}, "
            f"failed {summary.failed}, skipped {summary.skipped} without reference answer"
        ),
    )
    if summary.failed:
        raise typer.Exit(int(ExitCode.PARTIAL))
