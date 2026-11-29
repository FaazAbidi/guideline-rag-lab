import pytest

from grl.chunking import TokenChunker, TokenChunkerConfig
from grl.corpus.models import Element, ElementKind, ExtractedDocument, ExtractorInfo, FigureText
from grl.errors import InvalidInputError


def make_document(*elements: Element) -> ExtractedDocument:
    return ExtractedDocument(
        extractor=ExtractorInfo(name="test", version="1", options={}),
        page_count=max(e.page for e in elements),
        elements=list(elements),
    )


def words(count: int, start: int = 0) -> str:
    return " ".join(f"w{i}" for i in range(start, start + count))


def chunker(size: int, overlap: int) -> TokenChunker:
    return TokenChunker(TokenChunkerConfig(size=size, overlap=overlap, tokenizer="words"))


def test_windows_overlap_and_cover_the_whole_text():
    doc = make_document(Element(kind=ElementKind.TEXT, text=words(10), page=1))
    chunks = chunker(4, 1).chunk("g@1", doc)
    assert [c.text for c in chunks] == ["w0 w1 w2 w3", "w3 w4 w5 w6", "w6 w7 w8 w9"]


def test_short_document_yields_one_chunk():
    doc = make_document(Element(kind=ElementKind.TEXT, text=words(3), page=1))
    assert [c.text for c in chunker(4, 1).chunk("g@1", doc)] == ["w0 w1 w2"]


def test_chunk_offsets_point_into_document_text():
    doc = make_document(
        Element(kind=ElementKind.TEXT, text=words(3), page=1),
        Element(kind=ElementKind.TEXT, text=words(3, 3), page=2),
    )
    content = doc.text.content
    for chunk in chunker(4, 1).chunk("g@1", doc):
        assert content[chunk.start : chunk.end] == chunk.text


def test_chunks_record_page_span_and_section():
    doc = make_document(
        Element(kind=ElementKind.HEADING, text="Therapie", page=1),
        Element(kind=ElementKind.TEXT, text=words(3), page=1, section="Therapie"),
        Element(kind=ElementKind.TEXT, text=words(3, 3), page=2, section="Therapie"),
    )
    first = chunker(5, 0).chunk("g@1", doc)[0]
    assert (first.page_start, first.page_end) == (1, 2)
    assert first.section is None
    second = chunker(5, 0).chunk("g@1", doc)[1]
    assert second.section == "Therapie"


def test_chunk_ids_are_stable_and_depend_on_config():
    doc = make_document(Element(kind=ElementKind.TEXT, text=words(10), page=1))
    first = [c.id for c in chunker(4, 1).chunk("g@1", doc)]
    assert first == [c.id for c in chunker(4, 1).chunk("g@1", doc)]
    assert first != [c.id for c in chunker(4, 2).chunk("g@1", doc)]
    assert len(set(first)) == len(first)


def test_chunks_are_numbered_and_keyed_to_guideline():
    doc = make_document(Element(kind=ElementKind.TEXT, text=words(10), page=1))
    chunks = chunker(4, 1).chunk("g@1", doc)
    assert [c.ordinal for c in chunks] == [0, 1, 2]
    assert {c.guideline_key for c in chunks} == {"g@1"}


def test_empty_document_yields_no_chunks():
    doc = ExtractedDocument(
        extractor=ExtractorInfo(name="test", version="1", options={}), page_count=1, elements=[]
    )
    assert chunker(4, 1).chunk("g@1", doc) == []


@pytest.mark.parametrize(("size", "overlap"), [(4, 4), (4, 5), (0, 0), (4, -1)])
def test_invalid_window_is_rejected(size: int, overlap: int):
    with pytest.raises(InvalidInputError):
        chunker(size, overlap)


def test_unknown_tokenizer_is_rejected():
    with pytest.raises(InvalidInputError):
        TokenChunker(TokenChunkerConfig(size=4, overlap=1, tokenizer="nope"))


def test_headers_prefix_title_and_numbered_heading_path():
    doc = make_document(
        Element(kind=ElementKind.HEADING, text="4 Lagerung", page=1),
        Element(kind=ElementKind.HEADING, text="4.5 Bauchlagerung", page=1),
        Element(kind=ElementKind.HEADING, text="Empfehlung 2.11", page=1),
        Element(kind=ElementKind.TEXT, text=words(3), page=1),
        Element(kind=ElementKind.HEADING, text="https://example.org", page=2),
        Element(kind=ElementKind.HEADING, text="5.1 Kinder", page=2),
        Element(kind=ElementKind.TEXT, text=words(3, 3), page=2),
    )
    config = TokenChunkerConfig(size=3, overlap=0, tokenizer="words", headers=True)
    chunks = TokenChunker(config).chunk("g@1", doc, "Leitlinie")
    texts = [c.text for c in chunks]
    assert texts[0].startswith("Leitlinie › 4 Lagerung\n\n")
    assert "Leitlinie › 4 Lagerung › 4.5 Bauchlagerung › Empfehlung 2.11\n\nw0 w1 w2" in texts
    assert texts[-1] == "Leitlinie › 5.1 Kinder\n\nw3 w4 w5"
    assert all(c.start < c.end for c in chunks)


def test_headers_off_keeps_config_dump_and_chunk_ids_unchanged():
    assert "headers" not in TokenChunkerConfig().model_dump()
    assert TokenChunkerConfig(headers=True).model_dump()["headers"] is True
    doc = make_document(Element(kind=ElementKind.TEXT, text=words(10), page=1))
    plain = chunker(4, 1).chunk("g@1", doc)
    headed = TokenChunker(TokenChunkerConfig(size=4, overlap=1, tokenizer="words", headers=True))
    assert [c.id for c in plain] != [c.id for c in headed.chunk("g@1", doc)]


def test_figures_off_keeps_config_dump_unchanged():
    assert "figures" not in TokenChunkerConfig().model_dump()
    assert TokenChunkerConfig(figures="v1").model_dump()["figures"] == "v1"


def test_with_figures_inserts_figure_elements_at_their_index():
    document = make_document(
        Element(kind=ElementKind.HEADING, text="1 Diagnostik", page=1, section="1 Diagnostik"),
        Element(kind=ElementKind.TEXT, text="Text", page=1, section="1 Diagnostik"),
        Element(kind=ElementKind.TEXT, text="Mehr", page=2, section="1 Diagnostik"),
    )
    figures = [
        FigureText(index=2, page=1, text="Abbildung A"),
        FigureText(index=0, page=1, text="Logo"),
    ]
    elements = document.with_figures(figures).elements
    assert [e.text for e in elements] == ["Logo", "1 Diagnostik", "Text", "Abbildung A", "Mehr"]
    assert elements[3].kind == ElementKind.FIGURE
    assert elements[3].section == "1 Diagnostik"
    assert elements[0].section is None
    assert len(document.elements) == 3
