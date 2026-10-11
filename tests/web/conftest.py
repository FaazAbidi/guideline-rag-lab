from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from grl.web.app import create_app

from tests.support.models import client_factory
from tests.support.runs import completed_run


def reply(model: str, messages: list[dict]) -> str:
    return "Antwort: B" if "Antwortoptionen" in messages[-1]["content"] else "Sechs Monate."


@pytest.fixture
def lab(tmp_path: Path) -> tuple[TestClient, str]:
    workspace, run_id = completed_run(tmp_path)
    return TestClient(create_app(workspace, client_factory=client_factory(reply))), run_id
