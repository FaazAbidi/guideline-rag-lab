from pathlib import Path

from tests.cli.conftest import Invoke, payload


def setup(invoke: Invoke, workspace_dir: Path, manifest: Path) -> None:
    invoke("init", str(workspace_dir))
    invoke("corpus", "import", "--manifest", str(manifest))


def test_list_guidelines(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    keys = [g["key"] for g in payload(invoke("guideline", "list", "--json"))["guidelines"]]
    assert keys == ["awmf-032-010ol@3.1", "awmf-053-023@2.2"]


def test_show_guideline(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    data = payload(invoke("guideline", "show", "awmf-053-023@2.2", "--json"))
    assert data["guideline"]["meta"]["title"] == "Brustschmerz"
    assert data["stats"]["pages"] == 2


def test_page_text(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    data = payload(invoke("guideline", "page", "awmf-053-023@2.2", "2", "--json"))
    assert data == {
        "key": "awmf-053-023@2.2",
        "page": 2,
        "text": "Ein Brustwandsyndrom (43-47 %) ist die häufigste Ursache.",
    }


def test_page_out_of_range(invoke: Invoke, workspace_dir: Path, manifest: Path):
    setup(invoke, workspace_dir, manifest)
    data = payload(invoke("guideline", "page", "awmf-053-023@2.2", "9", "--json", expect=2))
    assert data["error"]["code"] == "invalid_input"
