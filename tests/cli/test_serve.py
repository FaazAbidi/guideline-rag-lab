from pathlib import Path

import pytest

from grl.cli import workspace_commands
from tests.cli.conftest import Invoke


def test_serve_starts_uvicorn_on_localhost_by_default(
    invoke: Invoke, workspace_dir: Path, monkeypatch: pytest.MonkeyPatch
):
    invoke("init", str(workspace_dir))
    calls = {}
    monkeypatch.setattr(
        workspace_commands,
        "run_server",
        lambda app, host, port: calls.update(host=host, port=port, app=app),
    )
    invoke("serve")
    assert (calls["host"], calls["port"]) == ("127.0.0.1", 8000)
    assert calls["app"].title == "Guideline RAG Lab"


def test_serve_refuses_public_hosts_without_flag(
    invoke: Invoke, workspace_dir: Path, monkeypatch: pytest.MonkeyPatch
):
    invoke("init", str(workspace_dir))
    monkeypatch.setattr(workspace_commands, "run_server", lambda app, host, port: None)
    result = invoke("serve", "--host", "0.0.0.0", "--json", expect=2)
    assert "--public" in result.stdout
    invoke("serve", "--host", "0.0.0.0", "--public")
