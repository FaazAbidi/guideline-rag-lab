import pytest
from fastapi.testclient import TestClient

from grl.judging.judge import Judge
from grl.web.app import create_app
from tests.support.models import client_factory
from tests.support.runs import completed_run


@pytest.fixture
def api(lab) -> TestClient:
    return lab[0]


@pytest.fixture
def run_id(lab) -> str:
    return lab[1]


def test_health(api: TestClient):
    assert api.get("/api/health").json() == {"status": "ok"}


def test_catalog_lists_models_indexes_datasets_prompts_and_mitigations(api: TestClient):
    assert [m["name"] for m in api.get("/api/models").json()] == ["edge-a", "edge-b", "large"]
    assert len(api.get("/api/indexes").json()) == 1
    assert [d["name"] for d in api.get("/api/datasets").json()] == ["qa"]
    assert api.get("/api/datasets/qa/items").json()[0]["id"] == "q0"
    assert "open_de_v1" in api.get("/api/prompts").json()
    assert "rerank" in {m["name"] for m in api.get("/api/mitigations").json()}


def test_runs_report_trials_and_trace(api: TestClient, run_id: str):
    assert [r["id"] for r in api.get("/api/runs").json()] == [run_id]
    assert api.get(f"/api/runs/{run_id}").json()["status"] == "completed"
    report = api.get(f"/api/runs/{run_id}/report", params={"by": "model"}).json()
    assert {g["group"]["model"] for g in report["groups"]} == {"edge-a", "edge-b"}
    trials = api.get(f"/api/runs/{run_id}/trials", params={"condition": "closed_book"}).json()
    assert len(trials) == 8
    trace = api.get(f"/api/trials/{trials[0]['key']}").json()
    assert trace["condition"] == "closed_book"


def test_errors_use_status_codes_and_error_bodies(api: TestClient):
    response = api.get("/api/runs/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_ask_with_dataset_item_returns_a_trace(api: TestClient):
    body = {
        "model": "edge-a",
        "dataset": "qa",
        "item": "q1",
        "format": "mcq6",
        "top_k": 2,
        "index": api.get("/api/indexes").json()[0]["id"],
        "mitigations": [{"name": "citation"}],
    }
    trace = api.post("/api/ask", json=body).json()
    assert trace["outcome"] == "correct"
    assert trace["context"]
    assert trace["stages"][0]["name"] == "citation"


def test_ask_with_free_question_and_no_options_is_open(api: TestClient):
    trace = api.post("/api/ask", json={"model": "edge-a", "question": "Wie lange?"}).json()
    assert trace["completion"]["text"] == "Sechs Monate."
    assert trace["outcome"] is None


def test_ask_needs_an_item_or_a_question(api: TestClient):
    response = api.post("/api/ask", json={"model": "edge-a"})
    assert response.status_code == 422


def test_review_flow(api: TestClient, run_id: str):
    created = api.post(
        "/api/review-sets",
        json={"run_id": run_id, "name": "Web Pilot", "sample": 2, "seed": 1, "overlap": 0.5},
    )
    assert created.status_code == 201
    review_id = created.json()["id"]
    assert [r["id"] for r in api.get("/api/review-sets").json()] == [review_id]
    task = api.get(f"/api/review-sets/{review_id}/next", params={"reviewer": "anna"}).json()
    view = api.get(f"/api/review-tasks/{task['id']}").json()
    assert "model" not in view and view["question"]
    rating = {
        "correctness": "correct",
        "harm": "none",
        "complete": True,
        "unsupported_claims": False,
    }
    saved = api.put(f"/api/review-tasks/{task['id']}/ratings/anna", json=rating)
    assert saved.status_code == 200
    progress = api.get(f"/api/review-sets/{review_id}/progress").json()
    assert progress["ratings"] == 1
    assert api.get(f"/api/review-sets/{review_id}/agreement").json()["pairs"] == 0


def test_next_task_is_null_when_reviewer_is_done(api: TestClient, run_id: str):
    review_id = api.post(
        "/api/review-sets", json={"run_id": run_id, "name": "tiny", "sample": 1, "seed": 1}
    ).json()["id"]
    task = api.get(f"/api/review-sets/{review_id}/next", params={"reviewer": "anna"}).json()
    rating = {
        "correctness": "incorrect",
        "harm": "minor",
        "complete": False,
        "unsupported_claims": True,
    }
    api.put(f"/api/review-tasks/{task['id']}/ratings/anna", json=rating)
    assert api.get(f"/api/review-sets/{review_id}/next", params={"reviewer": "anna"}).json() is None


def test_invalid_rating_is_rejected(api: TestClient, run_id: str):
    review_id = api.post(
        "/api/review-sets", json={"run_id": run_id, "name": "bad", "sample": 1, "seed": 1}
    ).json()["id"]
    task = api.get(f"/api/review-sets/{review_id}/next", params={"reviewer": "anna"}).json()
    assert (
        api.put(
            f"/api/review-tasks/{task['id']}/ratings/anna", json={"correctness": "great"}
        ).status_code
        == 422
    )


def test_judges_and_judged_report_and_trials(tmp_path):
    workspace, run_id = completed_run(tmp_path)
    verdict = '{"verdict": "correct", "unsupported_claims": false, "rationale": "ok"}'
    Judge(workspace, client_factory(lambda model, messages: verdict)).run(run_id, judge="large")
    api = TestClient(create_app(workspace, client_factory=client_factory(lambda m, msgs: "")))

    assert api.get("/api/judges", params={"runs": run_id}).json() == ["large"]
    by = {"by": "condition"}
    unjudged = api.get(f"/api/runs/{run_id}/report", params=by).json()["groups"]
    judged = api.get(f"/api/runs/{run_id}/report", params={**by, "judge": "large"}).json()["groups"]
    assert next(g for g in unjudged if g["group"]["condition"] == "open_rag")["n"] == 0
    assert next(g for g in judged if g["group"]["condition"] == "open_rag")["correct"] > 0
    query = {"condition": "open_rag", "outcome": "correct", "judge": "large"}
    assert api.get(f"/api/runs/{run_id}/trials", params=query).json()
