import json
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from grl.cli import services
from grl.cli.main import app
from tests.support.cpgqa import GUIDELINE_MAP, write_cpgqa_de
from tests.support.embeddings import FakeEmbedder
from tests.support.fakes import FakeExtractor, write_source
from tests.support.stub_server import stub_server

Invoke = Callable[..., Result]


@pytest.fixture(autouse=True)
def fake_extractor(monkeypatch: pytest.MonkeyPatch) -> FakeExtractor:
    extractor = FakeExtractor()
    monkeypatch.setattr(services, "make_extractor", lambda: extractor)
    return extractor


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch: pytest.MonkeyPatch) -> FakeEmbedder:
    embedder = FakeEmbedder()
    monkeypatch.setattr(services, "make_embedder", lambda config: embedder)
    return embedder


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
            "Ein Brustwandsyndrom (43-47 %) ist die häufigste Ursache.",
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


@pytest.fixture
def stub_url():
    replies = {
        "good": "Antwort: B",
        "vague": "Vielleicht A) oder C)",
        "judge": '{"verdict": "correct", "unsupported_claims": false, "rationale": "ok"}',
    }
    with stub_server(lambda model, messages: replies[model], served=list(replies)) as url:
        yield url


@pytest.fixture
def lab(invoke: Invoke, workspace_dir: Path, manifest: Path, stub_url: str, tmp_path: Path) -> dict:
    invoke("init", str(workspace_dir))
    invoke("corpus", "import", "--manifest", str(manifest))
    index_id = payload(
        invoke(
            "index",
            "build",
            "--corpus",
            "test",
            "--size",
            "8",
            "--overlap",
            "2",
            "--tokenizer",
            "words",
            "--json",
        )
    )["index"]["id"]
    models = tmp_path / "models.yaml"
    models.write_text(
        f"good:\n  base_url: {stub_url}\n  model: good\n  tier: edge\n"
        f"vague:\n  base_url: {stub_url}\n  model: vague\n  tier: edge\n"
        f"judge:\n  base_url: {stub_url}\n  model: judge\n  tier: judge\n"
    )
    invoke("models", "add", str(models))
    guideline_map = tmp_path / "map.yaml"
    guideline_map.write_text(
        "".join(f'"{title}": "{key}"\n' for title, key in GUIDELINE_MAP.items())
    )
    source = write_cpgqa_de(tmp_path / "cpgqa")
    invoke(
        "dataset",
        "import",
        str(source),
        "--name",
        "cpgqa",
        "--format",
        "cpgqa-de",
        "--guideline-map",
        str(guideline_map),
    )
    experiment = tmp_path / "pilot.yaml"
    experiment.write_text(
        f"name: pilot\ndataset: cpgqa\nsplit: all\nindexes: {{bm25: {index_id}}}\nmodels: [tier=edge]\n"
        "conditions:\n  closed_book: {context: none, format: mcq4}\n"
        "  bm25: {context: search, index: bm25, top_k: 2, format: mcq6}\n"
    )
    return {"index": index_id, "experiment": experiment, "map": guideline_map, "cpgqa": source}
