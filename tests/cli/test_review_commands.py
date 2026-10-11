from grl.review.models import Rating
from grl.review.store import ReviewStore
from grl.workspace import Workspace
from tests.cli.conftest import Invoke, payload


def started(invoke: Invoke, lab: dict) -> str:
    return payload(invoke("run", "start", str(lab["experiment"]), "--json"))["run_id"]


def test_create_list_and_status(invoke: Invoke, lab: dict):
    run_id = started(invoke, lab)
    created = payload(
        invoke(
            "review",
            "create",
            run_id,
            "--name",
            "Pilot Review",
            "--sample",
            "4",
            "--seed",
            "2",
            "--overlap",
            "0.5",
            "--json",
        )
    )["review_set"]
    assert created["id"] == "pilot-review"
    assert created["task_count"] == 4
    assert [r["id"] for r in payload(invoke("review", "list", "--json"))["review_sets"]] == [
        "pilot-review"
    ]
    status = payload(invoke("review", "status", "pilot-review", "--json"))
    assert status["progress"]["required"] == 6
    assert status["agreement"]["pairs"] == 0


def test_export_csv_has_one_row_per_rating(invoke: Invoke, lab: dict, workspace_dir):
    run_id = started(invoke, lab)
    invoke("review", "create", run_id, "--name", "csv", "--sample", "2", "--seed", "1")
    store = ReviewStore(Workspace.open(workspace_dir))
    for task in store.tasks("csv"):
        store.rate(
            task.id,
            "anna",
            Rating(correctness="correct", harm="none", complete=True, unsupported_claims=False),
        )
    lines = invoke("review", "export", "csv", "--format", "csv").stdout.strip().splitlines()
    assert lines[0].startswith("task_id,trial_key,reviewer,model,condition,item_id,correctness")
    assert len(lines) == 3
