import pytest

from grl.experiments.report import summarize, wilson_interval
from grl.experiments.store import TrialRow


def row(
    model: str, condition: str, outcome: str | None, status: str = "ok", latency: float = 1.0
) -> TrialRow:
    return TrialRow(
        key=f"{model}{condition}{outcome}{latency}",
        model=model,
        condition=condition,
        item_id="q",
        status=status,
        outcome=outcome,
        latency_s=latency,
        metadata={"question_type": "knowledge"},
    )


def test_wilson_interval_matches_reference_values():
    low, high = wilson_interval(8, 10)
    assert low == pytest.approx(0.4902, abs=1e-3)
    assert high == pytest.approx(0.9433, abs=1e-3)
    assert wilson_interval(0, 0) == (0.0, 0.0)


def test_summary_groups_and_counts_outcomes():
    rows = [
        row("a", "rag", "correct"),
        row("a", "rag", "correct"),
        row("a", "rag", "wrong"),
        row("a", "rag", "invalid"),
        row("a", "rag", "abstained"),
        row("a", "rag", None, status="error"),
        row("b", "rag", "correct", latency=3.0),
    ]
    groups = {tuple(g.group.values()): g for g in summarize(rows, ["model", "condition"])}
    a = groups[("a", "rag")]
    assert (a.n, a.correct, a.wrong, a.invalid, a.abstained, a.errors) == (5, 2, 1, 1, 1, 1)
    assert a.accuracy == pytest.approx(0.4)
    assert a.ci_low < a.accuracy < a.ci_high
    assert groups[("b", "rag")].mean_latency_s == pytest.approx(3.0)


def test_summary_can_group_by_item_metadata():
    groups = summarize([row("a", "rag", "correct")], ["question_type"])
    assert groups[0].group == {"question_type": "knowledge"}
