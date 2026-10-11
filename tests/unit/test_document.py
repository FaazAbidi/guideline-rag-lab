import pytest

from grl.corpus.models import Element, ElementKind, ExtractedDocument, ExtractorInfo, GuidelineMeta


def make_document(*elements: Element) -> ExtractedDocument:
    return ExtractedDocument(
        extractor=ExtractorInfo(name="test", version="1", options={}),
        page_count=max((e.page for e in elements), default=0),
        elements=list(elements),
    )


def test_text_joins_elements_with_blank_lines():
    doc = make_document(
        Element(kind=ElementKind.TEXT, text="eins", page=1),
        Element(kind=ElementKind.TEXT, text="zwei", page=2),
    )
    assert doc.text.content == "eins\n\nzwei"


def test_page_and_section_lookup_by_offset():
    doc = make_document(
        Element(kind=ElementKind.HEADING, text="Diagnostik", page=1),
        Element(kind=ElementKind.TEXT, text="Absatz eins", page=1, section="Diagnostik"),
        Element(kind=ElementKind.TEXT, text="Absatz zwei", page=3, section="Diagnostik"),
    )
    text = doc.text
    second = text.content.index("Absatz zwei")
    assert text.page_at(0) == 1
    assert text.page_at(second) == 3
    assert text.page_at(second - 1) == 1
    assert text.section_at(second) == "Diagnostik"


def test_empty_pages_are_counted():
    doc = ExtractedDocument(
        extractor=ExtractorInfo(name="test", version="1", options={}),
        page_count=3,
        elements=[Element(kind=ElementKind.TEXT, text="x", page=2)],
    )
    assert doc.empty_pages == [1, 3]


def test_guideline_key_combines_id_and_version():
    meta = GuidelineMeta(guideline_id="awmf-053-023", version="2.2")
    assert meta.key == "awmf-053-023@2.2"


@pytest.mark.parametrize("bad", ["AWMF 053", "a/b", "", "-x"])
def test_guideline_id_must_be_a_slug(bad: str):
    with pytest.raises(ValueError):
        GuidelineMeta(guideline_id=bad, version="1")


def test_page_text_joins_elements_on_that_page():
    doc = make_document(
        Element(kind=ElementKind.TEXT, text="a", page=1),
        Element(kind=ElementKind.TEXT, text="b", page=2),
        Element(kind=ElementKind.TEXT, text="c", page=2),
    )
    assert doc.page_text(2) == "b\n\nc"
    assert doc.page_text(5) == ""


def test_stats_summarise_extraction():
    doc = ExtractedDocument(
        extractor=ExtractorInfo(name="test", version="1", options={}),
        page_count=3,
        elements=[
            Element(kind=ElementKind.HEADING, text="H", page=1),
            Element(kind=ElementKind.TABLE, text="| a |", page=1),
            Element(kind=ElementKind.TEXT, text="xyz", page=3),
        ],
    )
    stats = doc.stats()
    assert stats.pages == 3
    assert stats.empty_pages == [2]
    assert stats.elements == 3
    assert stats.tables == 1
    assert stats.headings == 1
    assert stats.characters == len(doc.text.content)
