from tests.cli.conftest import Invoke, payload


def test_list_and_show_dataset(invoke: Invoke, lab: dict):
    datasets = payload(invoke("dataset", "list", "--json"))["datasets"]
    assert [(d["name"], d["item_count"], d["trainable"]) for d in datasets] == [("cpgqa", 2, False)]
    item = payload(invoke("dataset", "show", "cpgqa", "--item", "q1", "--json"))["item"]
    assert item["guideline_key"] == "awmf-053-023@2.2"


def test_import_dry_run_lists_guideline_titles(invoke: Invoke, lab: dict):
    data = payload(
        invoke(
            "dataset",
            "import",
            str(lab["cpgqa"]),
            "--name",
            "other",
            "--format",
            "cpgqa-de",
            "--dry-run",
            "--json",
        )
    )
    assert data["guideline_titles"] == {"Brustschmerz": 1, "Exokrines Pankreaskarzinom": 1}
    assert data["unmapped"] == ["Brustschmerz", "Exokrines Pankreaskarzinom"]


def test_reimport_needs_replace(invoke: Invoke, lab: dict):
    args = (
        "dataset",
        "import",
        str(lab["cpgqa"]),
        "--name",
        "cpgqa",
        "--format",
        "cpgqa-de",
        "--guideline-map",
        str(lab["map"]),
        "--json",
    )
    assert payload(invoke(*args, expect=1))["error"]["code"] == "conflict"
    assert payload(invoke(*args, "--replace"))["dataset"]["item_count"] == 2


def test_split_and_map_evidence(invoke: Invoke, lab: dict):
    split = payload(invoke("dataset", "split", "cpgqa", "--dev", "0.5", "--seed", "3", "--json"))
    assert split["counts"] == {"dev": 1, "test": 1}
    mapped = payload(invoke("dataset", "map-evidence", "cpgqa", "--corpus", "test", "--json"))
    assert mapped["matched"] == 1
    assert mapped["unmatched"] == 0
    assert mapped["spans"][0]["item_id"] == "q1"


def test_prompts_list_and_show(invoke: Invoke):
    assert "mcq_de_direct_v1" in payload(invoke("prompts", "list", "--json"))["prompts"]
    shown = payload(invoke("prompts", "show", "mcq_de_cot_v1", "--json"))
    assert "Begründe" in shown["system"]
