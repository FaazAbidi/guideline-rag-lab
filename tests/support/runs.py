from pathlib import Path

from grl.datasets.store import DatasetStore
from grl.experiments.config import load_experiment
from grl.experiments.runner import Runner
from grl.workspace import Workspace
from tests.support.experiments import ITEMS, experiment_workspace, experiment_yaml
from tests.support.models import client_factory

OPEN = "  open_rag: {context: search, index: bm25, top_k: 2, format: open, prompt: open_de_v1}\n"


def completed_run(root: Path) -> tuple[Workspace, str]:
    workspace, index_id = experiment_workspace(root)
    items = [i.model_copy(update={"reference_answer": "6 Monate"}) for i in ITEMS]
    datasets = DatasetStore(workspace)
    datasets.save("qa", items, source_format="jsonl", trainable=False, sources={}, replace=True)
    datasets.split("qa", dev_fraction=0.5, seed=1)
    path = root / "e.yaml"
    path.write_text(experiment_yaml(index_id) + OPEN)

    def reply(model: str, messages: list[dict]) -> str:
        return "Sechs Monate." if "Antwortoptionen" not in messages[-1]["content"] else "Antwort: B"

    summary = Runner(workspace, client_factory(reply)).run(load_experiment(path))
    return workspace, summary.run_id
