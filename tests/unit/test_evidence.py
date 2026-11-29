from pathlib import Path

import pytest

from grl.corpus.models import Element, ElementKind, ExtractedDocument, ExtractorInfo
from grl.datasets.evidence import EvidenceMapper, Locator, normalize
from grl.datasets.models import Evidence, Item, McqFormat
from grl.datasets.store import DatasetStore
from grl.errors import NotFoundError
from tests.support.workspaces import populated_workspace


def document(*pages: str) -> ExtractedDocument:
    return ExtractedDocument(
        extractor=ExtractorInfo(name="t", version="1", options={}),
        page_count=len(pages),
        elements=[
            Element(kind=ElementKind.TEXT, text=text, page=number)
            for number, text in enumerate(pages, start=1)
        ],
    )


TABLE = "| Ursache | Prozent |\n|---------|---------|\n| Brustwandsyndrom   | 43-47 %   |"


def test_normalize_keeps_offsets_into_original():
    text, offsets = normalize("A  |  b\n\nC")
    assert text == "a b c"
    assert offsets == [0, 1, 6, 7, 9]


def test_exact_match_ignores_table_markup_case_and_whitespace():
    doc = document("Einleitung", TABLE)
    match = Locator(doc.text).find("brustwandsyndrom 43-47 %", expected_page=2, min_score=90)
    assert match is not None
    assert match.method == "exact"
    assert match.score == 100
    assert doc.text.content[match.start : match.end] == "Brustwandsyndrom   | 43-47 %"
    assert match.page == 2


def test_fuzzy_match_tolerates_small_differences():
    doc = document(
        "Die adjuvante Chemotherapie soll über einen Zeitraum von sechs Monaten erfolgen."
    )
    match = Locator(doc.text).find(
        "Die adjuvante Chemotherapie soll über einen Zeitraum von 6 Monaten erfolgen",
        expected_page=None,
        min_score=85,
    )
    assert match is not None
    assert match.method == "fuzzy"
    assert 85 <= match.score < 100


def test_placeholder_excerpt_without_text_is_not_matched():
    assert (
        Locator(document("S3-Leitlinie - Version 3.1").text).find(
            "-", expected_page=1, min_score=90
        )
        is None
    )


def test_no_match_below_threshold():
    doc = document("Ganz anderer Text über Mobilisation auf der Intensivstation.")
    assert (
        Locator(doc.text).find("Brustwandsyndrom 43-47 %", expected_page=None, min_score=90) is None
    )


def test_expected_page_window_is_searched_first_but_not_required():
    doc = document("Ziel steht hier: Lagerung in Bauchlage.", "Anderes", "Noch anderes")
    match = Locator(doc.text).find("Lagerung in Bauchlage", expected_page=3, min_score=90)
    assert match is not None and match.page == 1


def item(item_id: str, guideline_key: str | None, excerpt: str) -> Item:
    return Item(
        id=item_id,
        guideline_key=guideline_key,
        question="?",
        formats={"mcq4": McqFormat(options={"A": "a"}, answer="A")},
        gold_evidence=[Evidence(excerpt=excerpt, page=1)],
    )


def test_mapper_maps_dataset_against_corpus_and_reports_unmatched(tmp_path: Path):
    workspace = populated_workspace(tmp_path)
    datasets = DatasetStore(workspace)
    datasets.save(
        "d",
        [
            item("found", "pankreas@1", "adjuvante Chemotherapie soll sechs Monate dauern"),
            item("missing", "pankreas@1", "Strahlentherapie ist Standard"),
            item("outside", "unknown@1", "egal"),
            item("unlinked", None, "egal"),
        ],
        source_format="jsonl",
        trainable=False,
        sources={},
    )
    mapper = EvidenceMapper(workspace)
    result = mapper.map("d", "test", min_score=90)
    assert [span.item_id for span in result.spans] == ["found"]
    reasons = {u.item_id: u.reason for u in result.unmatched}
    assert reasons == {
        "missing": "no match above threshold",
        "outside": "guideline not in corpus",
        "unlinked": "item has no guideline",
    }
    assert mapper.load("d", "test").spans == result.spans
    assert result.match_rate == pytest.approx(0.25)


def test_loading_unmapped_evidence_is_not_found(tmp_path: Path):
    with pytest.raises(NotFoundError, match="map-evidence"):
        EvidenceMapper(populated_workspace(tmp_path)).load("d", "test")
