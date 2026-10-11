from pathlib import Path

import pytest

from grl.errors import ConflictError, InvalidInputError, NotFoundError
from grl.review.models import Rating
from grl.review.store import ReviewStore, cohen_kappa
from tests.support.runs import completed_run


@pytest.fixture
def setup(tmp_path: Path):
    workspace, run_id = completed_run(tmp_path)
    return ReviewStore(workspace), run_id


def rating(correctness: str = "correct", **overrides) -> Rating:
    fields = {
        "correctness": correctness,
        "harm": "none",
        "complete": True,
        "unsupported_claims": False,
    }
    return Rating(**{**fields, **overrides})


def test_create_samples_trials_reproducibly(setup):
    store, run_id = setup
    first = store.create(run_id, "pilot", sample=6, seed=3, overlap=0.5)
    assert first.task_count == 6
    tasks = store.tasks(first.id)
    assert sum(t.required_ratings == 2 for t in tasks) == 3
    second = store.create(run_id, "pilot-again", sample=6, seed=3, overlap=0.5)
    assert [t.trial_key for t in store.tasks(second.id)] == [t.trial_key for t in tasks]
    assert [r.id for r in store.all()] == [first.id, second.id]


def test_create_can_filter_conditions_and_rejects_bad_input(setup):
    store, run_id = setup
    review = store.create(run_id, "open-only", sample=50, seed=1, conditions=["open_rag"])
    assert review.task_count == 8
    with pytest.raises(InvalidInputError):
        store.create(run_id, "x", sample=0, seed=1)
    with pytest.raises(InvalidInputError):
        store.create(run_id, "x", sample=2, seed=1, overlap=1.5)
    with pytest.raises(ConflictError):
        store.create(run_id, "open-only", sample=2, seed=1)


def test_task_view_is_blinded_and_shows_reference_and_evidence(setup):
    store, run_id = setup
    review = store.create(run_id, "blind", sample=50, seed=1, conditions=["open_rag"])
    view = store.view(store.tasks(review.id)[0].id)
    data = view.model_dump()
    assert "model" not in data and "condition" not in data
    assert view.answer == "Sechs Monate."
    assert view.reference_answer == "6 Monate"
    assert view.evidence[0].excerpt == "adjuvante Chemotherapie soll sechs Monate dauern"
    assert view.options is None
    assert (view.position, view.total) == (1, 8)


def test_mcq_task_view_shows_options_and_chosen_letter(setup):
    store, run_id = setup
    review = store.create(run_id, "mcq", sample=50, seed=1, conditions=["closed_book"])
    view = store.view(store.tasks(review.id)[0].id)
    assert view.options["B"] == "6 Monate"
    assert view.chosen == "B"


def test_reviewers_get_unrated_tasks_and_double_tasks_go_to_two_people(setup):
    store, run_id = setup
    review = store.create(run_id, "assign", sample=2, seed=1, overlap=0.5)
    tasks = {t.id: t for t in store.tasks(review.id)}
    seen_by_anna = []
    while (task := store.next_task(review.id, "anna")) is not None:
        seen_by_anna.append(task.id)
        store.rate(task.id, "anna", rating())
    assert sorted(seen_by_anna) == sorted(tasks)
    ben = store.next_task(review.id, "ben")
    assert ben is not None and tasks[ben.id].required_ratings == 2
    store.rate(ben.id, "ben", rating())
    assert store.next_task(review.id, "ben") is None
    assert store.next_task(review.id, "carla") is None


def test_rating_again_replaces_the_previous_rating(setup):
    store, run_id = setup
    review = store.create(run_id, "redo", sample=1, seed=1)
    task = store.tasks(review.id)[0]
    store.rate(task.id, "anna", rating("incorrect"))
    store.rate(task.id, "anna", rating("correct"))
    [row] = store.export(review.id)
    assert row.correctness == "correct"


def test_progress_and_unblinded_export(setup):
    store, run_id = setup
    review = store.create(run_id, "export", sample=3, seed=1, overlap=0.34)
    for task in store.tasks(review.id):
        store.rate(task.id, "anna", rating())
    progress = store.progress(review.id)
    assert progress.model_dump() == {
        "tasks": 3,
        "required": 4,
        "ratings": 3,
        "completed_tasks": 2,
        "by_reviewer": {"anna": 3},
    }
    rows = store.export(review.id)
    assert {r.reviewer for r in rows} == {"anna"}
    assert all(r.model and r.condition and r.item_id for r in rows)


def test_unknown_review_set_and_task(setup):
    store, _ = setup
    with pytest.raises(NotFoundError):
        store.get("missing")
    with pytest.raises(NotFoundError):
        store.view("missing")


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (["x", "y", "x", "y"], ["x", "y", "x", "y"], 1.0),
        (["x", "x", "y", "y"], ["x", "y", "x", "y"], 0.0),
        (["x", "x", "x", "y"], ["x", "x", "y", "y"], 0.5),
    ],
)
def test_cohen_kappa(a: list[str], b: list[str], expected: float):
    assert cohen_kappa(a, b) == pytest.approx(expected)


def test_agreement_uses_double_rated_tasks(setup):
    store, run_id = setup
    review = store.create(run_id, "agree", sample=4, seed=1, overlap=1.0)
    verdicts = ["correct", "incorrect", "correct", "incorrect"]
    for task, verdict in zip(store.tasks(review.id), verdicts, strict=True):
        store.rate(task.id, "anna", rating(verdict))
        store.rate(task.id, "ben", rating(verdict))
    agreement = store.agreement(review.id)
    assert agreement.pairs == 4
    assert agreement.percent == 1.0
    assert agreement.kappa == pytest.approx(1.0)
