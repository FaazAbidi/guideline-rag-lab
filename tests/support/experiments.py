from pathlib import Path

from grl.chunking import TokenChunkerConfig
from grl.datasets.evidence import EvidenceMapper
from grl.datasets.models import Evidence, Item, McqFormat
from grl.datasets.store import DatasetStore
from grl.indexes import IndexSpec, IndexStore
from grl.models.registry import ModelRegistry
from grl.workspace import Workspace
from tests.support.workspaces import populated_workspace

MODELS_YAML = """
edge-a:
  base_url: http://127.0.0.1:9/v1
  model: edge-a
  tier: edge
  concurrency: 2
edge-b:
  base_url: http://127.0.0.1:9/v1
  model: edge-b
  tier: edge
large:
  base_url: http://127.0.0.1:9/v1
  model: large
  tier: large
"""


def mcq(answer: str = "B") -> dict[str, McqFormat]:
    options = {"A": "3 Monate", "B": "6 Monate", "C": "12 Monate", "D": "24 Monate"}
    six = {**options, "E": "Die Frage ist fehlerhaft", "F": "Ich weiß es nicht"}
    return {
        "mcq4": McqFormat(options=options, answer=answer),
        "mcq6": McqFormat(options=six, answer=answer, abstain_label="F"),
    }


ITEMS = [
    Item(
        id=f"q{i}",
        guideline_key="pankreas@1",
        question=f"Wie lange soll die adjuvante Chemotherapie dauern? ({i})",
        formats=mcq(),
        gold_evidence=[
            Evidence(excerpt="adjuvante Chemotherapie soll sechs Monate dauern", page=1)
        ],
        metadata={"question_type": "knowledge" if i % 2 else "case"},
    )
    for i in range(4)
]


def experiment_workspace(root: Path, map_evidence: bool = True) -> tuple[Workspace, str]:
    workspace = populated_workspace(root)
    models_file = root / "models.yaml"
    models_file.write_text(MODELS_YAML)
    ModelRegistry(workspace).add(models_file)
    datasets = DatasetStore(workspace)
    datasets.save("qa", ITEMS, source_format="jsonl", trainable=False, sources={})
    datasets.split("qa", dev_fraction=0.5, seed=1)
    spec = IndexSpec(
        corpus="test", chunker=TokenChunkerConfig(size=8, overlap=2, tokenizer="words")
    )
    index_id = IndexStore(workspace).build(spec).index.id
    if map_evidence:
        EvidenceMapper(workspace).map("qa", "test")
    return workspace, index_id


def experiment_yaml(index_id: str, **overrides: str) -> str:
    fields = {
        "name": "pilot",
        "dataset": "qa",
        "split": "all",
        "indexes": f"{{bm25: {index_id}}}",
        "models": "[tier=edge]",
        **overrides,
    }
    header = "".join(f"{key}: {value}\n" for key, value in fields.items())
    return header + (
        "conditions:\n"
        "  closed_book: {context: none, format: mcq4}\n"
        "  bm25_k2: {context: search, index: bm25, top_k: 2, format: mcq6}\n"
        "  oracle: {context: oracle, index: bm25, format: mcq4}\n"
    )
