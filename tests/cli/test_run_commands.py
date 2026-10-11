from tests.cli.conftest import Invoke, payload


def test_ask_runs_one_item_without_storing(invoke: Invoke, lab: dict):
    data = payload(
        invoke(
            "ask",
            "--model",
            "good",
            "--dataset",
            "cpgqa",
            "--item",
            "q1",
            "--index",
            lab["index"],
            "--top-k",
            "2",
            "--format",
            "mcq6",
            "--json",
        )
    )
    assert data["outcome"] == "correct"
    assert data["parsed"]["label"] == "B"
    assert data["retrieved"]
    assert payload(invoke("run", "list", "--json"))["runs"] == []


def test_plan_counts_trials_without_running(invoke: Invoke, lab: dict):
    data = payload(invoke("run", "plan", str(lab["experiment"]), "--json"))
    assert data["trials"] == 2 * 2 * 2
    assert data["cached"] == 0
    assert data["by_model"] == {"good": 4, "vague": 4}


def test_start_status_report_and_trace(invoke: Invoke, lab: dict):
    started = payload(invoke("run", "start", str(lab["experiment"]), "--json"))
    assert started["executed"] == 8
    assert started["outcomes"] == {"correct": 3, "invalid": 4, "wrong": 1}
    run_id = started["run_id"]
    status = payload(invoke("run", "status", run_id, "--json"))
    assert status["run"]["status"] == "completed"
    assert status["progress"]["pending"] == 0
    report = payload(invoke("report", run_id, "--by", "model", "--json"))
    by_model = {g["group"]["model"]: g for g in report["groups"]}
    assert by_model["good"]["correct"] == 3 and by_model["good"]["n"] == 4
    assert by_model["vague"]["invalid"] == 4
    trials = payload(invoke("run", "trials", run_id, "--model", "vague", "--json"))["trials"]
    assert len(trials) == 4
    trace = payload(invoke("trace", "show", trials[0]["key"], "--json"))["trial"]
    assert trace["completion"]["text"] == "Vielleicht A) oder C)"


def test_second_start_uses_cache(invoke: Invoke, lab: dict):
    invoke("run", "start", str(lab["experiment"]))
    again = payload(invoke("run", "start", str(lab["experiment"]), "--json"))
    assert (again["executed"], again["cached"]) == (0, 8)
    assert payload(invoke("run", "plan", str(lab["experiment"]), "--json"))["cached"] == 8


def test_report_csv(invoke: Invoke, lab: dict):
    run_id = payload(invoke("run", "start", str(lab["experiment"]), "--json"))["run_id"]
    csv_text = invoke("report", run_id, "--by", "model,condition", "--format", "csv").stdout
    header = csv_text.splitlines()[0]
    assert header.startswith("model,condition,n,correct")
    assert len(csv_text.strip().splitlines()) == 5


def test_start_with_filters(invoke: Invoke, lab: dict):
    data = payload(
        invoke(
            "run",
            "start",
            str(lab["experiment"]),
            "--models",
            "good",
            "--conditions",
            "bm25",
            "--limit",
            "1",
            "--json",
        )
    )
    assert data["planned"] == 1


def test_report_retrieval_metrics(invoke: Invoke, lab: dict):
    invoke("dataset", "map-evidence", "cpgqa", "--corpus", "test")
    run_id = payload(invoke("run", "start", str(lab["experiment"]), "--json"))["run_id"]
    data = payload(invoke("report", run_id, "--by", "condition", "--retrieval", "--json"))
    retrieval = {g["group"]["condition"]: g for g in data["retrieval"]}
    assert set(retrieval) == {"bm25"}
    assert retrieval["bm25"]["n"] == 2
    assert 0 <= retrieval["bm25"]["hit_rate"] <= 1


def test_compare_conditions(invoke: Invoke, lab: dict):
    run_id = payload(invoke("run", "start", str(lab["experiment"]), "--json"))["run_id"]
    data = payload(
        invoke("compare", run_id, "--a", "closed_book", "--b", "bm25", "--by", "model", "--json")
    )
    by_model = {c["group"]["model"]: c for c in data["comparisons"]}
    assert by_model["good"]["pairs"] == 2
    assert by_model["good"]["accuracy_a"] == 1.0
    assert by_model["good"]["accuracy_b"] == 0.5
    assert 0 <= by_model["good"]["p_value"] <= 1


def test_compare_unknown_condition(invoke: Invoke, lab: dict):
    run_id = payload(invoke("run", "start", str(lab["experiment"]), "--json"))["run_id"]
    data = payload(
        invoke("compare", run_id, "--a", "closed_book", "--b", "nope", "--json", expect=2)
    )
    assert "nope" in data["error"]["message"]


def test_trace_human_output_lists_mitigation_stages(invoke: Invoke, lab: dict):
    lab["experiment"].write_text(
        lab["experiment"].read_text()
        + "  cited: {context: search, index: bm25, top_k: 2, format: mcq6, mitigations: [{name: citation}]}\n"
    )
    run_id = payload(
        invoke("run", "start", str(lab["experiment"]), "--conditions", "cited", "--json")
    )["run_id"]
    key = payload(invoke("run", "trials", run_id, "--json"))["trials"][0]["key"]
    assert "citation" in invoke("trace", "show", key).stdout


def test_judge_open_answers_and_report_with_judgments(invoke: Invoke, lab: dict, tmp_path):
    lab["experiment"].write_text(
        lab["experiment"].read_text()
        + "  open: {context: search, index: bm25, top_k: 2, format: open, prompt: open_de_v1}\n"
    )
    run_id = payload(
        invoke("run", "start", str(lab["experiment"]), "--conditions", "open", "--json")
    )["run_id"]
    judged = payload(invoke("judge", run_id, "--judge", "judge", "--json"))
    assert judged["judged"] == 4
    report = payload(invoke("report", run_id, "--by", "model", "--judge", "judge", "--json"))
    good = {g["group"]["model"]: g for g in report["groups"]}["good"]
    assert good["correct"] == 2
    assert good["unjudged"] == 0
    unjudged = payload(invoke("report", run_id, "--by", "model", "--json"))
    assert {g["group"]["model"]: g for g in unjudged["groups"]}["good"]["unjudged"] == 2
