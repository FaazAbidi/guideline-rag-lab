from functools import cached_property
from importlib.metadata import version
from pathlib import Path
from typing import Protocol

from docling_core.types.doc import (
    DocItemLabel,
    DoclingDocument,
    ListItem,
    PictureItem,
    SectionHeaderItem,
    TableItem,
    TextItem,
    TitleItem,
)

from grl.corpus.models import Element, ElementKind, ExtractedDocument, ExtractorInfo

_TEXT_KINDS = {
    DocItemLabel.CAPTION: ElementKind.CAPTION,
    DocItemLabel.FOOTNOTE: ElementKind.FOOTNOTE,
}
_SKIPPED_TABLE_LABELS = {DocItemLabel.DOCUMENT_INDEX}


class Extractor(Protocol):
    @property
    def info(self) -> ExtractorInfo: ...

    def extract(self, path: Path) -> ExtractedDocument: ...


def _classify(item: object, document: DoclingDocument) -> tuple[ElementKind, str] | None:
    if isinstance(item, PictureItem):
        return None
    if isinstance(item, TableItem):
        if item.label in _SKIPPED_TABLE_LABELS:
            return None
        return ElementKind.TABLE, item.export_to_markdown(document)
    if isinstance(item, SectionHeaderItem | TitleItem):
        return ElementKind.HEADING, item.text
    if isinstance(item, ListItem):
        return ElementKind.LIST_ITEM, item.text
    if isinstance(item, TextItem):
        return _TEXT_KINDS.get(item.label, ElementKind.TEXT), item.text
    return None


def docling_elements(document: DoclingDocument) -> list[Element]:
    elements: list[Element] = []
    section: str | None = None
    for item, _ in document.iterate_items():
        classified = _classify(item, document)
        if classified is None or not item.prov:
            continue
        kind, text = classified
        text = text.strip()
        if not text:
            continue
        if kind == ElementKind.HEADING:
            section = text
        elements.append(Element(kind=kind, text=text, page=item.prov[0].page_no, section=section))
    return elements


class DoclingExtractor:
    def __init__(self, do_ocr: bool = False, table_mode: str = "accurate"):
        self._do_ocr = do_ocr
        self._table_mode = table_mode

    @property
    def info(self) -> ExtractorInfo:
        return ExtractorInfo(
            name="docling",
            version=version("docling"),
            options={"do_ocr": self._do_ocr, "table_mode": self._table_mode},
        )

    @cached_property
    def _converter(self):
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
        from docling.document_converter import DocumentConverter, PdfFormatOption

        options = PdfPipelineOptions(do_ocr=self._do_ocr)
        options.table_structure_options.mode = TableFormerMode(self._table_mode)
        return DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
        )

    def extract(self, path: Path) -> ExtractedDocument:
        document = self._converter.convert(path).document
        return ExtractedDocument(
            extractor=self.info,
            page_count=len(document.pages),
            elements=docling_elements(document),
        )
