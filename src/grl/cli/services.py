from pathlib import Path

from grl.corpus.extraction import DoclingExtractor, Extractor
from grl.workspace import Workspace


def make_extractor() -> Extractor:
    return DoclingExtractor()


def open_workspace(path: Path | None) -> Workspace:
    return Workspace.open(path) if path is not None else Workspace.discover(Path.cwd())
