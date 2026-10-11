import math
from collections import defaultdict
from statistics import mean
from typing import Literal

from pydantic import BaseModel

from grl.datasets.evidence import EvidenceMapper, EvidenceSpan
from grl.experiments.store import RetrievedChunk, TrialRow
from grl.indexes import IndexStore
from grl.workspace import Workspace

_Z = 1.959963984540054
_COLUMNS = {"model", "condition", "item_id"}


class GroupSummary(BaseModel):
    group: dict[str, str]
    n: int
    correct: int
    wrong: int
    abstained: int
    invalid: int
    errors: int
    unjudged: int
    unsupported_claims: int
    accuracy: float
    coverage: float
    selective_accuracy: float | None
    ci_low: float
    ci_high: float
    mean_latency_s: float | None


def wilson_interval(successes: int, total: int) -> tuple[float, float]:
    if total == 0:
        return 0.0, 0.0
    p = successes / total
    denominator = 1 + _Z**2 / total
    centre = (p + _Z**2 / (2 * total)) / denominator
    margin = _Z * math.sqrt(p * (1 - p) / total + _Z**2 / (4 * total**2)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def _value(row: TrialRow, field: str) -> str:
    return str(getattr(row, field) if field in _COLUMNS else row.metadata.get(field))


def summarize(rows: list[TrialRow], by: list[str]) -> list[GroupSummary]:
    groups: dict[tuple[str, ...], list[TrialRow]] = defaultdict(list)
    for row in rows:
        groups[tuple(_value(row, field) for field in by)].append(row)
    summaries = []
    for values, members in groups.items():
        answered = [r for r in members if r.status == "ok"]
        scored = [r for r in answered if r.outcome is not None]
        counts = {
            o: sum(r.outcome == o for r in scored)
            for o in ("correct", "wrong", "abstained", "invalid")
        }
        low, high = wilson_interval(counts["correct"], len(scored))
        latencies = [r.latency_s for r in scored if r.latency_s is not None]
        summaries.append(
            GroupSummary(
                group=dict(zip(by, values, strict=True)),
                n=len(scored),
                errors=len(members) - len(answered),
                unjudged=len(answered) - len(scored),
                unsupported_claims=sum(r.unsupported_claims is True for r in scored),
                accuracy=counts["correct"] / len(scored) if scored else 0.0,
                coverage=(len(scored) - counts["abstained"]) / len(scored) if scored else 0.0,
                selective_accuracy=counts["correct"] / (len(scored) - counts["abstained"])
                if len(scored) > counts["abstained"]
                else None,
                ci_low=low,
                ci_high=high,
                mean_latency_s=mean(latencies) if latencies else None,
                **counts,
            )
        )
    return summaries


class RetrievalSummary(BaseModel):
    group: dict[str, str]
    n: int
    hit_rate: float
    mrr: float
    span_recall: float


def _overlaps(chunk: RetrievedChunk, span: EvidenceSpan) -> bool:
    return (
        chunk.guideline_key == span.guideline_key
        and chunk.start < span.end
        and chunk.end > span.start
    )


def retrieval_summary(
    rows: list[TrialRow],
    spans: dict[str, list[EvidenceSpan]],
    by: list[str],
    stage: Literal["retrieved", "context"] = "retrieved",
) -> list[RetrievalSummary]:
    groups: dict[tuple[str, ...], list[tuple[float, float, float]]] = defaultdict(list)
    for row in rows:
        gold = spans.get(row.item_id)
        if row.context_type == "none" or not gold or row.status != "ok":
            continue
        chunks = getattr(row, stage)
        ranks = [c.rank for c in chunks if any(_overlaps(c, s) for s in gold)]
        covered = sum(any(_overlaps(c, s) for c in chunks) for s in gold)
        groups[tuple(_value(row, field) for field in by)].append(
            (float(bool(ranks)), 1 / min(ranks) if ranks else 0.0, covered / len(gold))
        )
    return [
        RetrievalSummary(
            group=dict(zip(by, values, strict=True)),
            n=len(scores),
            hit_rate=mean(s[0] for s in scores),
            mrr=mean(s[1] for s in scores),
            span_recall=mean(s[2] for s in scores),
        )
        for values, scores in groups.items()
    ]


class ConditionComparison(BaseModel):
    group: dict[str, str]
    pairs: int
    accuracy_a: float
    accuracy_b: float
    difference: float
    only_a: int
    only_b: int
    p_value: float


def mcnemar_exact(only_a: int, only_b: int) -> float:
    discordant = only_a + only_b
    if discordant == 0:
        return 1.0
    tail = sum(math.comb(discordant, i) for i in range(min(only_a, only_b) + 1)) / 2**discordant
    return min(1.0, 2 * tail)


def compare_conditions(
    rows: list[TrialRow], a: str, b: str, by: list[str]
) -> list[ConditionComparison]:
    outcomes: dict[tuple[str, str], dict[str, TrialRow]] = defaultdict(dict)
    for row in rows:
        if row.condition in (a, b) and row.status == "ok":
            outcomes[(row.model, row.item_id)][row.condition] = row
    groups: dict[tuple[str, ...], list[tuple[bool, bool]]] = defaultdict(list)
    for pair in outcomes.values():
        if a in pair and b in pair:
            key = tuple(_value(pair[a], field) for field in by)
            groups[key].append((pair[a].outcome == "correct", pair[b].outcome == "correct"))
    results = []
    for values, pairs in groups.items():
        only_a = sum(x and not y for x, y in pairs)
        only_b = sum(y and not x for x, y in pairs)
        accuracy_a = mean(x for x, _ in pairs)
        accuracy_b = mean(y for _, y in pairs)
        results.append(
            ConditionComparison(
                group=dict(zip(by, values, strict=True)),
                pairs=len(pairs),
                accuracy_a=accuracy_a,
                accuracy_b=accuracy_b,
                difference=accuracy_b - accuracy_a,
                only_a=only_a,
                only_b=only_b,
                p_value=mcnemar_exact(only_a, only_b),
            )
        )
    return results


def load_gold_spans(ws: Workspace, rows: list[TrialRow]) -> dict[str, list[EvidenceSpan]]:
    indexes = IndexStore(ws)
    mapper = EvidenceMapper(ws)
    sources = {
        (r.dataset, indexes.get(r.index_id).spec.corpus) for r in rows if r.index_id and r.dataset
    }
    spans: dict[str, list[EvidenceSpan]] = {}
    for dataset, corpus in sorted(sources):
        for span in mapper.load(dataset, corpus).spans:
            spans.setdefault(span.item_id, []).append(span)
    return spans
