import json
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from grl.cli import services
from grl.cli.main import app
from tests.support.fakes import FakeExtractor, write_source

Invoke = Callable[..., Result]


@pytest.fixture(autouse=True)
def fake_extractor(monkeypatch: pytest.MonkeyPatch) -> FakeExtractor:
    extractor = FakeExtractor()
    monkeypatch.setattr(services, "make_extractor", lambda: extractor)
    return extractor


@pytest.fixture
def workspace_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "ws"
    monkeypatch.setenv("GRL_WORKSPACE", str(path))
    return path


@pytest.fixture
def invoke() -> Invoke:
    runner = CliRunner()

    def run(*args: str, expect: int = 0) -> Result:
        result = runner.invoke(app, list(args))
        assert result.exit_code == expect, result.output
        return result

    return run


def payload(result: Result) -> object:
    return json.loads(result.stdout)


@pytest.fixture
def sources(tmp_path: Path) -> dict[str, Path]:
    return {
        "brust": write_source(
            tmp_path / "brust.pdf",
            "Brustschmerz\nBei akutem Brustschmerz soll ein EKG geschrieben werden.",
            "Ein Brustwandsyndrom ist die häufigste Ursache.",
        ),
        "pankreas": write_source(
            tmp_path / "pankreas.pdf",
            "Pankreaskarzinom\nDie adjuvante Chemotherapie soll sechs Monate dauern.",
        ),
    }


@pytest.fixture
def manifest(tmp_path: Path, sources: dict[str, Path]) -> Path:
    path = tmp_path / "corpus.yaml"
    path.write_text(
        """
corpus: test
guidelines:
  - {file: brust.pdf, guideline_id: awmf-053-023, version: "2.2", title: Brustschmerz}
  - {file: pankreas.pdf, guideline_id: awmf-032-010ol, version: "3.1", title: Pankreaskarzinom}
"""
    )
    return path
