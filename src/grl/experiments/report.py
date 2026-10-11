import math
from collections import defaultdict
from statistics import mean

from pydantic import BaseModel

from grl.experiments.store import TrialRow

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
    accuracy: float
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
        scored = [r for r in members if r.status == "ok"]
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
                errors=len(members) - len(scored),
                accuracy=counts["correct"] / len(scored) if scored else 0.0,
                ci_low=low,
                ci_high=high,
                mean_latency_s=mean(latencies) if latencies else None,
                **counts,
            )
        )
    return summaries
