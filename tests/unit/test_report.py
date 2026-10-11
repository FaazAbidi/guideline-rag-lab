import pytest

from grl.datasets.evidence import EvidenceSpan
from grl.experiments.report import retrieval_summary, summarize, wilson_interval
from grl.experiments.store import RetrievedChunk, TrialRow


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
        context_type="search",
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


def retrieved(*spans: tuple[str, int, int]) -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk_id=f"c{rank}",
            rank=rank,
            score=1.0,
            guideline_key=key,
            page_start=1,
            page_end=1,
            start=start,
            end=end,
        )
        for rank, (key, start, end) in enumerate(spans, start=1)
    ]


def span(item_id: str, key: str, start: int, end: int) -> EvidenceSpan:
    return EvidenceSpan(
        item_id=item_id,
        evidence_index=0,
        guideline_key=key,
        start=start,
        end=end,
        page=1,
        score=100,
        method="exact",
        expected_page=1,
    )


def test_retrieval_summary_reports_hit_rate_mrr_and_span_recall():
    rows = [
        row("a", "bm25", "correct").model_copy(
            update={"item_id": "q1", "retrieved": retrieved(("g", 0, 10), ("g", 100, 200))}
        ),
        row("a", "bm25", "wrong").model_copy(
            update={"item_id": "q2", "retrieved": retrieved(("g", 0, 10), ("h", 500, 600))}
        ),
        row("a", "bm25", "wrong").model_copy(
            update={"item_id": "q3", "retrieved": retrieved(("g", 0, 10))}
        ),
        row("a", "bm25", "correct").model_copy(update={"item_id": "q4", "retrieved": []}),
    ]
    spans = {
        "q1": [span("q1", "g", 150, 160)],
        "q2": [span("q2", "h", 550, 560), span("q2", "g", 900, 950)],
        "q3": [span("q3", "g", 900, 950)],
    }
    [group] = retrieval_summary(rows, spans, ["model"])
    assert group.n == 3
    assert group.hit_rate == pytest.approx(2 / 3)
    assert group.mrr == pytest.approx((1 / 2 + 1 / 2 + 0) / 3)
    assert group.span_recall == pytest.approx((1 + 0.5 + 0) / 3)


def test_retrieval_summary_can_measure_the_final_context():
    gold = {"q1": [span("q1", "g", 150, 160)]}
    raw = retrieved(("g", 0, 10), ("g", 100, 200))
    filtered = [raw[0]]
    rows = [
        row("a", "rag", "wrong").model_copy(
            update={"item_id": "q1", "retrieved": raw, "context": filtered}
        )
    ]
    [before] = retrieval_summary(rows, gold, ["model"])
    [after] = retrieval_summary(rows, gold, ["model"], stage="context")
    assert before.hit_rate == 1.0
    assert after.hit_rate == 0.0


def test_summary_reports_coverage_and_selective_accuracy():
    rows = [
        row("a", "r", "correct"),
        row("a", "r", "wrong"),
        row("a", "r", "abstained"),
        row("a", "r", "abstained"),
    ]
    [group] = summarize(rows, ["model"])
    assert group.coverage == pytest.approx(0.5)
    assert group.selective_accuracy == pytest.approx(0.5)
    [empty] = summarize([row("a", "r", "abstained")], ["model"])
    assert empty.selective_accuracy is None
