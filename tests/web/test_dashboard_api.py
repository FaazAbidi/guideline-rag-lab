import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def api(lab) -> TestClient:
    return lab[0]


@pytest.fixture
def run_id(lab) -> str:
    return lab[1]


def test_overview_counts_workspace_contents(api: TestClient, run_id: str):
    overview = api.get("/api/overview").json()
    assert overview["guidelines"] == {"count": 2, "pages": 3}
    assert overview["corpora"] == [{"name": "test", "guidelines": 2}]
    assert overview["indexes"] == {"bm25": 1}
    assert overview["models"]["count"] == 3
    assert overview["models"]["by_tier"] == {"edge": 2, "large": 1}
    assert overview["datasets"][0]["name"] == "qa"
    assert overview["runs"]["count"] == 1
    assert overview["runs"]["trials"] == 32
    assert overview["latest_run"]["id"] == run_id
    readiness = {step["key"]: step["done"] for step in overview["readiness"]}
    assert readiness["guidelines"] and readiness["index"] and readiness["dataset"]
    assert readiness["evidence"] and readiness["run"]
    assert readiness["split"] is True


def test_guidelines_list_detail_and_page(api: TestClient):
    guidelines = api.get("/api/guidelines").json()
    assert [g["key"] for g in guidelines] == ["brustschmerz@1", "pankreas@1"]
    first = guidelines[0]
    assert first["stats"]["pages"] == 2
    assert "tables" in first["stats"]
    detail = api.get("/api/guidelines/brustschmerz@1").json()
    assert detail["guideline"]["meta"]["guideline_id"] == "brustschmerz"
    page = api.get("/api/guidelines/brustschmerz@1/pages/2").json()
    assert "Brustwandsyndrom" in page["text"]
    assert api.get("/api/guidelines/brustschmerz@1/pages/9").status_code == 422


def test_corpora_and_index_detail(api: TestClient):
    assert api.get("/api/corpora").json()[0]["members"] == ["brustschmerz@1", "pankreas@1"]
    index_id = api.get("/api/indexes").json()[0]["id"]
    detail = api.get(f"/api/indexes/{index_id}").json()
    assert set(detail["chunks_per_guideline"]) == {"brustschmerz@1", "pankreas@1"}


def test_dataset_summary_has_splits_distributions_and_evidence(api: TestClient):
    summary = api.get("/api/datasets/qa/summary").json()
    assert summary["dataset"]["item_count"] == 4
    assert summary["splits"] == {"dev": 2, "test": 2}
    assert summary["distributions"]["question_type"] == {"case": 2, "knowledge": 2}
    assert summary["distributions"]["guideline_key"] == {"pankreas@1": 4}
    assert summary["evidence"] == [
        {"corpus": "test", "matched": 4, "unmatched": 0, "match_rate": 1.0}
    ]


def test_run_summary(api: TestClient, run_id: str):
    summary = api.get(f"/api/runs/{run_id}/summary").json()
    assert summary["progress"]["planned"] == 32
    assert summary["models"] == ["edge-a", "edge-b"]
    assert summary["conditions"] == ["closed_book", "bm25_k2", "oracle", "open_rag"]
    assert summary["outcomes"] == {"correct": 24}


def test_analysis_combines_runs_and_adds_model_metadata(api: TestClient, run_id: str):
    report = api.get(
        "/api/analysis/report", params={"runs": run_id, "by": "model,condition"}
    ).json()
    assert {(g["group"]["model"], g["group"]["condition"]) for g in report["groups"]} >= {
        ("edge-a", "bm25_k2"),
        ("edge-b", "oracle"),
    }
    assert report["models"]["edge-a"] == {"tier": "edge", "family": None, "params_b": None}


def test_analysis_compare_and_unknown_run(api: TestClient, run_id: str):
    compared = api.get(
        "/api/analysis/compare",
        params={"runs": run_id, "a": "closed_book", "b": "bm25_k2", "by": "model"},
    ).json()
    assert {c["group"]["model"] for c in compared["comparisons"]} == {"edge-a", "edge-b"}
    assert api.get("/api/analysis/report", params={"runs": "nope"}).status_code == 404
