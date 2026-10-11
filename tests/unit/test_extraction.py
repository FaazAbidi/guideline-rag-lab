from pathlib import Path

import pytest
from docling_core.types.doc import (
    BoundingBox,
    DocItemLabel,
    DoclingDocument,
    ProvenanceItem,
    Size,
    TableCell,
    TableData,
)

from grl.corpus.extraction import DoclingExtractor, docling_elements
from grl.corpus.models import ElementKind
from tests.support.pdf import write_pdf


def prov(page: int) -> ProvenanceItem:
    return ProvenanceItem(page_no=page, bbox=BoundingBox(l=0, t=0, r=1, b=1), charspan=(0, 1))


def cell(row: int, col: int, text: str) -> TableCell:
    return TableCell(
        start_row_offset_idx=row,
        end_row_offset_idx=row + 1,
        start_col_offset_idx=col,
        end_col_offset_idx=col + 1,
        text=text,
        column_header=row == 0,
    )


def build_document() -> DoclingDocument:
    doc = DoclingDocument(name="guideline")
    for page in (1, 2, 3):
        doc.add_page(page_no=page, size=Size(width=100, height=100))
    doc.add_heading("Inhaltsverzeichnis", prov=prov(1))
    doc.add_table(
        data=TableData(num_rows=1, num_cols=1, table_cells=[cell(0, 0, "Einleitung 3")]),
        label=DocItemLabel.DOCUMENT_INDEX,
        prov=prov(1),
    )
    doc.add_heading("Einleitung", prov=prov(2))
    doc.add_text(label=DocItemLabel.TEXT, text="Brustschmerz ist häufig.", prov=prov(2))
    doc.add_list_item("Anamnese", parent=doc.add_list_group(), prov=prov(2))
    doc.add_text(label=DocItemLabel.CAPTION, text="Tabelle 1: Ursachen", prov=prov(3))
    doc.add_table(
        data=TableData(
            num_rows=2,
            num_cols=2,
            table_cells=[
                cell(0, 0, "Ursache"),
                cell(0, 1, "Prozent"),
                cell(1, 0, "Brustwandsyndrom"),
                cell(1, 1, "43-47 %"),
            ],
        ),
        prov=prov(3),
    )
    doc.add_text(label=DocItemLabel.FOOTNOTE, text="1 Quelle", prov=prov(3))
    doc.add_text(label=DocItemLabel.TEXT, text="   ", prov=prov(3))
    doc.add_text(label=DocItemLabel.TEXT, text="ohne Seite")
    doc.add_picture(prov=prov(3))
    return doc


def test_elements_keep_kind_page_and_section():
    elements = docling_elements(build_document())
    assert [(e.kind, e.page, e.section) for e in elements] == [
        (ElementKind.HEADING, 1, "Inhaltsverzeichnis"),
        (ElementKind.HEADING, 2, "Einleitung"),
        (ElementKind.TEXT, 2, "Einleitung"),
        (ElementKind.LIST_ITEM, 2, "Einleitung"),
        (ElementKind.CAPTION, 3, "Einleitung"),
        (ElementKind.TABLE, 3, "Einleitung"),
        (ElementKind.FOOTNOTE, 3, "Einleitung"),
    ]


def test_tables_are_rendered_as_markdown_rows():
    table = next(e for e in docling_elements(build_document()) if e.kind == ElementKind.TABLE)
    assert "| Brustwandsyndrom" in table.text
    assert "43-47 %" in table.text.splitlines()[-1]


def test_extractor_info_records_version_and_options():
    info = DoclingExtractor().info
    assert info.name == "docling"
    assert info.version
    assert info.options["do_ocr"] is False


@pytest.mark.slow
def test_docling_extracts_text_and_pages_from_pdf(tmp_path: Path):
    pdf = write_pdf(
        tmp_path / "g.pdf",
        [
            ["Einleitung", "Brustschmerz ist ein haeufiger Anlass."],
            ["Therapie", "Ruhe und Kontrolle."],
        ],
    )
    document = DoclingExtractor().extract(pdf)
    assert document.page_count == 2
    pages = {e.page for e in document.elements}
    assert pages == {1, 2}
    assert "Brustschmerz" in document.text.content
