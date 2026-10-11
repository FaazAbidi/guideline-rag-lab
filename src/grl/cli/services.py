from pathlib import Path

from grl.corpus.extraction import DoclingExtractor, Extractor
from grl.indexes import IndexStore
from grl.retrieval.dense import DenseConfig, Embedder
from grl.workspace import Workspace


def make_extractor() -> Extractor:
    return DoclingExtractor()


def open_workspace(path: Path | None) -> Workspace:
    return Workspace.open(path) if path is not None else Workspace.discover(Path.cwd())


def make_embedder(config: DenseConfig) -> Embedder:
    from grl.retrieval.embedders import SentenceTransformerEmbedder

    return SentenceTransformerEmbedder(config)


def index_store(workspace: Workspace) -> IndexStore:
    return IndexStore(workspace, embedder_factory=lambda config: make_embedder(config))
