import re
from collections import Counter
from datetime import UTC, datetime

from grl.database import connect
from grl.datasets.store import DatasetStore
from grl.errors import ConflictError, InvalidInputError, NotFoundError
from grl.experiments.planner import OPEN_FORMAT
from grl.experiments.store import RunStore
from grl.hashing import stable_hash
from grl.review.models import (
    Agreement,
    EvidenceView,
    Rating,
    RatingExport,
    RatingRecord,
    ReviewProgress,
    ReviewSet,
    ReviewTask,
    TaskView,
)
from grl.workspace import Workspace

_SLUG = re.compile(r"[^a-z0-9]+")


def cohen_kappa(first: list[str], second: list[str]) -> float:
    total = len(first)
    observed = sum(a == b for a, b in zip(first, second, strict=True)) / total
    counts_a, counts_b = Counter(first), Counter(second)
    expected = sum(counts_a[c] * counts_b[c] for c in counts_a.keys() | counts_b.keys()) / total**2
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


class ReviewStore:
    def __init__(self, workspace: Workspace):
        self._workspace = workspace
        self._runs = RunStore(workspace)
        self._datasets = DatasetStore(workspace)

    def _db(self):
        return connect(self._workspace)

    def create(
        self,
        run_id: str,
        name: str,
        sample: int,
        seed: int,
        overlap: float = 0.0,
        conditions: list[str] | None = None,
        models: list[str] | None = None,
    ) -> ReviewSet:
        if sample < 1 or not 0 <= overlap <= 1:
            raise InvalidInputError("Sample must be positive and overlap between 0 and 1")
        review_id = _SLUG.sub("-", name.lower()).strip("-")
        if not review_id:
            raise InvalidInputError(f"Invalid review set name '{name}'")
        with self._db() as db:
            if db.execute("SELECT 1 FROM review_sets WHERE id = ?", (review_id,)).fetchone():
                raise ConflictError(f"Review set '{review_id}' already exists")
        run = self._runs.get(run_id)
        eligible = [
            t
            for t in self._runs.trials(run.id)
            if t.status == "ok"
            and t.completion is not None
            and (conditions is None or t.condition in conditions)
            and (models is None or t.model in models)
        ]
        chosen = sorted(eligible, key=lambda t: stable_hash([seed, t.key]))[:sample]
        doubles = round(len(chosen) * overlap)
        review = ReviewSet(
            id=review_id,
            name=name,
            run_id=run.id,
            sample=sample,
            seed=seed,
            overlap=overlap,
            task_count=len(chosen),
            created_at=datetime.now(UTC),
        )
        with self._db() as db:
            db.execute(
                "INSERT INTO review_sets VALUES (?, ?)", (review.id, review.model_dump_json())
            )
            db.executemany(
                "INSERT INTO review_tasks VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        f"{review.id}-{position:04d}",
                        review.id,
                        position,
                        trial.key,
                        2 if position <= doubles else 1,
                    )
                    for position, trial in enumerate(chosen, start=1)
                ],
            )
        return review

    def get(self, review_id: str) -> ReviewSet:
        with self._db() as db:
            row = db.execute("SELECT record FROM review_sets WHERE id = ?", (review_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"Unknown review set '{review_id}'")
        return ReviewSet.model_validate_json(row["record"])

    def all(self) -> list[ReviewSet]:
        with self._db() as db:
            rows = db.execute("SELECT record FROM review_sets").fetchall()
        return sorted(
            (ReviewSet.model_validate_json(r["record"]) for r in rows), key=lambda r: r.created_at
        )

    def tasks(self, review_id: str) -> list[ReviewTask]:
        self.get(review_id)
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM review_tasks WHERE review_set = ? ORDER BY position", (review_id,)
            ).fetchall()
        return [ReviewTask(**dict(row)) for row in rows]

    def task(self, task_id: str) -> ReviewTask:
        with self._db() as db:
            row = db.execute("SELECT * FROM review_tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"Unknown review task '{task_id}'")
        return ReviewTask(**dict(row))

    def next_task(self, review_id: str, reviewer: str) -> ReviewTask | None:
        with self._db() as db:
            row = db.execute(
                "SELECT review_tasks.* FROM review_tasks "
                "LEFT JOIN ratings ON ratings.task_id = review_tasks.id "
                "WHERE review_set = ? GROUP BY review_tasks.id "
                "HAVING COUNT(ratings.reviewer) < required_ratings "
                "AND SUM(ratings.reviewer = ?) IS NOT 1 "
                "ORDER BY position LIMIT 1",
                (self.get(review_id).id, reviewer),
            ).fetchone()
        return ReviewTask(**dict(row)) if row else None

    def view(self, task_id: str) -> TaskView:
        task = self.task(task_id)
        trial = self._runs.trial(task.trial_key)
        item = self._datasets.item(trial.dataset, trial.item_id)
        mcq = (
            None
            if trial.condition_spec.format == OPEN_FORMAT
            else item.format(trial.condition_spec.format)
        )
        return TaskView(
            task_id=task.id,
            position=task.position,
            total=self.get(task.review_set).task_count,
            question=item.question,
            options=mcq.options if mcq else None,
            chosen=trial.parsed.label if trial.parsed else None,
            answer=trial.completion.text if trial.completion else "",
            reference_answer=item.reference_answer,
            correct_option=mcq.answer if mcq else None,
            evidence=[
                EvidenceView(guideline_key=item.guideline_key, page=e.page, excerpt=e.excerpt)
                for e in item.gold_evidence
            ],
        )

    def rate(self, task_id: str, reviewer: str, rating: Rating) -> RatingRecord:
        if not reviewer.strip():
            raise InvalidInputError("Reviewer name must not be empty")
        self.task(task_id)
        record = RatingRecord(
            task_id=task_id, reviewer=reviewer.strip(), rating=rating, created_at=datetime.now(UTC)
        )
        with self._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO ratings VALUES (?, ?, ?)",
                (record.task_id, record.reviewer, record.model_dump_json()),
            )
        return record

    def _ratings(self, review_id: str) -> list[RatingRecord]:
        with self._db() as db:
            rows = db.execute(
                "SELECT ratings.record FROM ratings JOIN review_tasks ON review_tasks.id = ratings.task_id "
                "WHERE review_set = ? ORDER BY review_tasks.position",
                (review_id,),
            ).fetchall()
        return [RatingRecord.model_validate_json(row["record"]) for row in rows]

    def progress(self, review_id: str) -> ReviewProgress:
        tasks = self.tasks(review_id)
        ratings = self._ratings(review_id)
        per_task = Counter(r.task_id for r in ratings)
        return ReviewProgress(
            tasks=len(tasks),
            required=sum(t.required_ratings for t in tasks),
            ratings=len(ratings),
            completed_tasks=sum(per_task[t.id] >= t.required_ratings for t in tasks),
            by_reviewer=dict(Counter(r.reviewer for r in ratings)),
        )

    def export(self, review_id: str) -> list[RatingExport]:
        tasks = {t.id: t for t in self.tasks(review_id)}
        trials = {t.key: t for t in self._runs.trials(self.get(review_id).run_id)}
        return [
            RatingExport(
                **record.rating.model_dump(),
                task_id=record.task_id,
                trial_key=tasks[record.task_id].trial_key,
                reviewer=record.reviewer,
                model=trials[tasks[record.task_id].trial_key].model,
                condition=trials[tasks[record.task_id].trial_key].condition,
                item_id=trials[tasks[record.task_id].trial_key].item_id,
                created_at=record.created_at,
            )
            for record in self._ratings(review_id)
        ]

    def agreement(self, review_id: str) -> Agreement:
        by_task: dict[str, list[str]] = {}
        for record in self._ratings(review_id):
            by_task.setdefault(record.task_id, []).append(record.rating.correctness)
        pairs = [values[:2] for values in by_task.values() if len(values) >= 2]
        if not pairs:
            return Agreement(pairs=0, percent=None, kappa=None)
        first, second = [p[0] for p in pairs], [p[1] for p in pairs]
        percent = sum(a == b for a, b in pairs) / len(pairs)
        return Agreement(pairs=len(pairs), percent=percent, kappa=cohen_kappa(first, second))
