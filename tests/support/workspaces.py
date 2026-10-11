from pathlib import Path

from grl.corpus.models import GuidelineMeta
from grl.corpus.store import CorpusStore, GuidelineImporter, GuidelineStore
from grl.workspace import Workspace
from tests.support.fakes import FakeExtractor, write_source

GUIDELINES = {
    "brustschmerz": [
        "Brustschmerz\nBei akutem Brustschmerz soll ein EKG geschrieben werden.",
        "Ein Brustwandsyndrom ist die häufigste Ursache in der Hausarztpraxis.",
    ],
    "pankreas": [
        "Pankreaskarzinom\nDie adjuvante Chemotherapie soll sechs Monate dauern.",
    ],
}


def populated_workspace(root: Path, corpus: str = "test") -> Workspace:
    workspace = Workspace.init(root / "ws")
    importer = GuidelineImporter(GuidelineStore(workspace), FakeExtractor())
    keys = []
    for name, pages in GUIDELINES.items():
        source = write_source(root / f"{name}.pdf", *pages)
        result = importer.add(source, GuidelineMeta(guideline_id=name, version="1"))
        keys.append(result.guideline.key)
    CorpusStore(workspace).add_members(corpus, keys)
    return workspace
