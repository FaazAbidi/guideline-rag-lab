import pytest

from grl.experiments.report import compare_conditions, mcnemar_exact
from grl.experiments.store import TrialRow


def row(model: str, condition: str, item: str, outcome: str, status: str = "ok") -> TrialRow:
    return TrialRow(
        key=f"{model}-{condition}-{item}",
        model=model,
        condition=condition,
        item_id=item,
        status=status,
        outcome=outcome,
        latency_s=1.0,
        metadata={},
    )


@pytest.mark.parametrize(
    ("b", "c", "expected"),
    [(0, 0, 1.0), (5, 5, 1.0), (10, 0, 0.001953125), (1, 6, 0.125)],
)
def test_mcnemar_exact_two_sided(b: int, c: int, expected: float):
    assert mcnemar_exact(b, c) == pytest.approx(expected)


def test_compare_pairs_items_within_each_model():
    rows = [
        row("m", "closed", "q1", "wrong"),
        row("m", "rag", "q1", "correct"),
        row("m", "closed", "q2", "correct"),
        row("m", "rag", "q2", "correct"),
        row("m", "closed", "q3", "correct"),
        row("m", "rag", "q3", "wrong"),
        row("m", "closed", "q4", "wrong"),
        row("m", "rag", "q4", "abstained"),
        row("m", "closed", "q5", "correct"),
        row("m", "rag", "q5", "wrong", status="error"),
        row("m", "rag", "q6", "correct"),
    ]
    [result] = compare_conditions(rows, "closed", "rag", ["model"])
    assert result.group == {"model": "m"}
    assert result.pairs == 4
    assert (result.only_a, result.only_b) == (1, 1)
    assert result.accuracy_a == pytest.approx(0.5)
    assert result.accuracy_b == pytest.approx(0.5)
    assert result.difference == pytest.approx(0.0)
    assert result.p_value == pytest.approx(1.0)
