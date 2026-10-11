from pathlib import Path

from tests.cli.conftest import Invoke, payload
from tests.support.fakes import FakeExtractor


def test_import_single_file(invoke: Invoke, workspace_dir: Path, sources):
    invoke("init", str(workspace_dir))
    data = payload(
        invoke(
            "corpus",
            "import",
            str(sources["brust"]),
            "--corpus",
            "test",
            "--guideline-id",
            "awmf-053-023",
            "--version",
            "2.2",
            "--title",
            "Brustschmerz",
            "--json",
        )
    )
    assert data["corpus"]["members"] == ["awmf-053-023@2.2"]
    assert data["imports"][0]["status"] == "imported"
    assert data["imports"][0]["guideline"]["page_count"] == 2


def test_import_manifest_imports_all_guidelines(
    invoke: Invoke, workspace_dir: Path, manifest: Path
):
    invoke("init", str(workspace_dir))
    data = payload(invoke("corpus", "import", "--manifest", str(manifest), "--json"))
    assert [i["status"] for i in data["imports"]] == ["imported", "imported"]
    assert data["corpus"]["name"] == "test"


def test_reimport_is_unchanged(
    invoke: Invoke, workspace_dir: Path, manifest: Path, fake_extractor: FakeExtractor
):
    invoke("init", str(workspace_dir))
    invoke("corpus", "import", "--manifest", str(manifest))
    data = payload(invoke("corpus", "import", "--manifest", str(manifest), "--json"))
    assert [i["status"] for i in data["imports"]] == ["unchanged", "unchanged"]
    assert len(fake_extractor.calls) == 2


def test_import_dry_run_extracts_nothing(
    invoke: Invoke, workspace_dir: Path, manifest: Path, fake_extractor: FakeExtractor
):
    invoke("init", str(workspace_dir))
    data = payload(invoke("corpus", "import", "--manifest", str(manifest), "--dry-run", "--json"))
    assert [p["action"] for p in data["plan"]] == ["import", "import"]
    assert fake_extractor.calls == []
    assert payload(invoke("corpus", "list", "--json"))["corpora"] == []


def test_import_requires_file_or_manifest(invoke: Invoke, workspace_dir: Path):
    invoke("init", str(workspace_dir))
    data = payload(invoke("corpus", "import", "--corpus", "x", "--json", expect=2))
    assert data["error"]["code"] == "invalid_input"


def test_import_single_file_requires_metadata(invoke: Invoke, workspace_dir: Path, sources):
    invoke("init", str(workspace_dir))
    data = payload(
        invoke("corpus", "import", str(sources["brust"]), "--corpus", "x", "--json", expect=2)
    )
    assert "--guideline-id" in data["error"]["message"]


def test_list_show_and_inspect(invoke: Invoke, workspace_dir: Path, manifest: Path):
    invoke("init", str(workspace_dir))
    invoke("corpus", "import", "--manifest", str(manifest))
    corpora = payload(invoke("corpus", "list", "--json"))["corpora"]
    assert corpora == [{"name": "test", "guidelines": 2}]
    shown = payload(invoke("corpus", "show", "test", "--json"))
    assert [g["key"] for g in shown["guidelines"]] == ["awmf-032-010ol@3.1", "awmf-053-023@2.2"]
    inspected = payload(invoke("corpus", "inspect", "test", "--json"))
    stats = {row["key"]: row["stats"] for row in inspected["guidelines"]}
    assert stats["awmf-053-023@2.2"]["pages"] == 2


def test_human_output_mentions_guidelines(invoke: Invoke, workspace_dir: Path, manifest: Path):
    invoke("init", str(workspace_dir))
    invoke("corpus", "import", "--manifest", str(manifest))
    assert "awmf-053-023@2.2" in invoke("corpus", "show", "test").stdout


def test_show_unknown_corpus(invoke: Invoke, workspace_dir: Path):
    invoke("init", str(workspace_dir))
    assert (
        payload(invoke("corpus", "show", "nope", "--json", expect=1))["error"]["code"]
        == "not_found"
    )
