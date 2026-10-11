from pathlib import Path

from tests.cli.conftest import Invoke, payload


def test_init_creates_workspace(invoke: Invoke, tmp_path: Path):
    target = tmp_path / "new"
    data = payload(invoke("init", str(target), "--json"))
    assert data["workspace"] == str(target.resolve())
    assert (target / "grl.yaml").is_file()


def test_init_twice_fails_with_conflict(invoke: Invoke, tmp_path: Path):
    invoke("init", str(tmp_path))
    data = payload(invoke("init", str(tmp_path), "--json", expect=1))
    assert data["error"]["code"] == "conflict"


def test_init_dry_run_writes_nothing(invoke: Invoke, tmp_path: Path):
    invoke("init", str(tmp_path / "x"), "--dry-run")
    assert not (tmp_path / "x").exists()


def test_commands_without_workspace_report_not_found(invoke: Invoke, tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GRL_WORKSPACE", raising=False)
    monkeypatch.chdir(tmp_path)
    data = payload(invoke("corpus", "list", "--json", expect=1))
    assert data["error"]["code"] == "not_found"


def test_doctor_reports_checks(invoke: Invoke, workspace_dir: Path):
    invoke("init", str(workspace_dir))
    result = invoke("doctor", "--json")
    names = {check["name"] for check in payload(result)["checks"]}
    assert {"python", "docling", "workspace", "disk"} <= names


def test_help_lists_command_groups(invoke: Invoke):
    output = invoke("--help").stdout
    for group in ("corpus", "guideline", "index", "init", "doctor"):
        assert group in output


def test_version_flag(invoke: Invoke):
    assert "0.1.0" in invoke("--version").stdout
