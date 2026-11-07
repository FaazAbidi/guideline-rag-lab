from pathlib import Path

import pytest

from grl.corpus.models import GuidelineMeta
from grl.corpus.store import (
    CorpusStore,
    GuidelineImporter,
    GuidelineStore,
    ImportStatus,
    PlannedAction,
)
from grl.errors import ConflictError, NotFoundError
from grl.workspace import Workspace
from tests.support.fakes import FakeExtractor, write_source


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    return Workspace.init(tmp_path / "ws")


@pytest.fixture
def source(tmp_path: Path) -> Path:
    return write_source(tmp_path / "g.pdf", "Einleitung\nText eins", "Therapie\nText zwei")


def importer(workspace: Workspace, extractor: FakeExtractor | None = None) -> GuidelineImporter:
    return GuidelineImporter(GuidelineStore(workspace), extractor or FakeExtractor())


def meta(guideline_id: str = "awmf-001", version: str = "1.0") -> GuidelineMeta:
    return GuidelineMeta(guideline_id=guideline_id, version=version, title="Test")


def test_add_stores_source_document_and_record(workspace: Workspace, source: Path):
    result = importer(workspace).add(source, meta())
    assert result.status == ImportStatus.IMPORTED
    store = GuidelineStore(workspace)
    guideline = store.get("awmf-001@1.0")
    assert guideline.page_count == 2
    assert guideline.element_count == 4
    assert guideline.source_name == "g.pdf"
    assert store.document(guideline.key).elements[2].text == "Therapie"


def test_reimporting_same_file_is_unchanged_and_skips_extraction(
    workspace: Workspace, source: Path
):
    extractor = FakeExtractor()
    imports = importer(workspace, extractor)
    imports.add(source, meta())
    result = imports.add(source, meta())
    assert result.status == ImportStatus.UNCHANGED
    assert len(extractor.calls) == 1


def test_reimporting_with_new_extractor_version_reextracts(workspace: Workspace, source: Path):
    importer(workspace, FakeExtractor("1")).add(source, meta())
    result = importer(workspace, FakeExtractor("2")).add(source, meta())
    assert result.status == ImportStatus.REEXTRACTED
    assert result.guideline.extractor.version == "2"


def test_different_file_under_same_key_conflicts(
    workspace: Workspace, source: Path, tmp_path: Path
):
    imports = importer(workspace)
    imports.add(source, meta())
    other = write_source(tmp_path / "other.pdf", "anders")
    with pytest.raises(ConflictError):
        imports.add(other, meta())


def test_list_and_missing_guideline(workspace: Workspace, source: Path):
    imports = importer(workspace)
    imports.add(source, meta("b"))
    imports.add(source, meta("a"))
    store = GuidelineStore(workspace)
    assert [g.key for g in store.all()] == ["a@1.0", "b@1.0"]
    with pytest.raises(NotFoundError):
        store.get("missing@1")


def test_missing_source_file_is_not_found(workspace: Workspace, tmp_path: Path):
    with pytest.raises(NotFoundError):
        importer(workspace).add(tmp_path / "nope.pdf", meta())


def test_corpus_collects_members_without_duplicates(workspace: Workspace, source: Path):
    guidelines = importer(workspace)
    guidelines.add(source, meta("a"))
    guidelines.add(source, meta("b"))
    corpora = CorpusStore(workspace)
    corpora.add_members("thesis", ["b@1.0", "a@1.0"])
    corpora.add_members("thesis", ["a@1.0"])
    assert corpora.get("thesis").members == ["a@1.0", "b@1.0"]
    assert [c.name for c in corpora.all()] == ["thesis"]


def test_corpus_rejects_unknown_members(workspace: Workspace):
    with pytest.raises(NotFoundError):
        CorpusStore(workspace).add_members("thesis", ["missing@1"])


def test_corpus_fingerprint_changes_with_members_and_extraction(workspace: Workspace, source: Path):
    importer(workspace, FakeExtractor("1")).add(source, meta("a"))
    corpora = CorpusStore(workspace)
    corpora.add_members("c", ["a@1.0"])
    first = corpora.fingerprint("c")
    importer(workspace, FakeExtractor("2")).add(source, meta("a"))
    second = corpora.fingerprint("c")
    importer(workspace, FakeExtractor("2")).add(source, meta("b"))
    corpora.add_members("c", ["b@1.0"])
    assert len({first, second, corpora.fingerprint("c")}) == 3


def test_missing_corpus_is_not_found(workspace: Workspace):
    with pytest.raises(NotFoundError):
        CorpusStore(workspace).get("nope")


def test_plan_reports_action_without_extracting(workspace: Workspace, source: Path, tmp_path: Path):
    extractor = FakeExtractor()
    imports = importer(workspace, extractor)
    assert imports.plan(source, meta()) == PlannedAction.IMPORT
    imports.add(source, meta())
    assert imports.plan(source, meta()) == PlannedAction.SKIP
    assert importer(workspace, FakeExtractor("2")).plan(source, meta()) == PlannedAction.REEXTRACT
    assert len(extractor.calls) == 1
    with pytest.raises(ConflictError):
        imports.plan(write_source(tmp_path / "x.pdf", "anders"), meta())


def test_stats_summarise_the_stored_document(workspace: Workspace, source: Path):
    importer(workspace).add(source, meta())
    stats = GuidelineStore(workspace).stats("awmf-001@1.0")
    assert (stats.pages, stats.elements) == (2, 4)


def test_reimport_with_changed_metadata_updates_it_without_extracting(
    workspace: Workspace, source: Path
):
    extractor = FakeExtractor()
    imports = importer(workspace, extractor)
    imports.add(source, meta())
    updated = meta().model_copy(
        update={"homepage_url": "https://register.awmf.org/de/leitlinien/detail/001"}
    )
    assert imports.plan(source, updated) == PlannedAction.UPDATE_METADATA
    result = imports.add(source, updated)
    assert result.status == ImportStatus.METADATA_UPDATED
    assert GuidelineStore(workspace).get("awmf-001@1.0").meta.homepage_url.endswith("/detail/001")
    assert len(extractor.calls) == 1
