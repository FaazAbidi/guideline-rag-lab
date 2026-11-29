from __future__ import annotations

import bisect
from enum import StrEnum
from functools import cached_property
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

ELEMENT_SEPARATOR = "\n\n"


class ElementKind(StrEnum):
    HEADING = "heading"
    TEXT = "text"
    LIST_ITEM = "list_item"
    TABLE = "table"
    CAPTION = "caption"
    FOOTNOTE = "footnote"
    FIGURE = "figure"


class Element(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: ElementKind
    text: str
    page: int
    section: str | None = None


class ExtractorInfo(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    version: str
    options: dict[str, Any]


class GuidelineMeta(BaseModel):
    guideline_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]*$")
    version: str = Field(min_length=1, pattern=r"^[A-Za-z0-9._-]+$")
    title: str | None = None
    register_no: str | None = None
    specialty: str | None = None
    published: str | None = None
    source_url: str | None = None
    homepage_url: str | None = None

    @property
    def key(self) -> str:
        return f"{self.guideline_id}@{self.version}"


class DocumentText:
    def __init__(self, elements: list[Element]):
        self.elements = elements
        self.starts: list[int] = []
        parts: list[str] = []
        offset = 0
        for element in elements:
            self.starts.append(offset)
            parts.append(element.text)
            offset += len(element.text) + len(ELEMENT_SEPARATOR)
        self.content = ELEMENT_SEPARATOR.join(parts)

    def index_at(self, offset: int) -> int:
        return max(bisect.bisect_right(self.starts, offset) - 1, 0)

    def element_at(self, offset: int) -> Element:
        return self.elements[self.index_at(offset)]

    def page_at(self, offset: int) -> int:
        return self.element_at(offset).page

    def section_at(self, offset: int) -> str | None:
        return self.element_at(offset).section


class FigureText(BaseModel):
    model_config = ConfigDict(frozen=True)

    index: int
    page: int
    text: str


class ExtractionStats(BaseModel):
    pages: int
    empty_pages: list[int]
    elements: int
    headings: int
    tables: int
    characters: int


class ExtractedDocument(BaseModel):
    extractor: ExtractorInfo
    page_count: int
    elements: list[Element]

    @cached_property
    def text(self) -> DocumentText:
        return DocumentText(self.elements)

    @property
    def empty_pages(self) -> list[int]:
        used = {element.page for element in self.elements}
        return [page for page in range(1, self.page_count + 1) if page not in used]

    def with_figures(self, figures: list[FigureText]) -> ExtractedDocument:
        elements = list(self.elements)
        for figure in sorted(figures, key=lambda f: f.index, reverse=True):
            before = elements[figure.index - 1] if figure.index > 0 else None
            section = before.section if before else None
            elements.insert(
                figure.index,
                Element(
                    kind=ElementKind.FIGURE, text=figure.text, page=figure.page, section=section
                ),
            )
        return self.model_copy(update={"elements": elements})

    def page_text(self, page: int) -> str:
        return ELEMENT_SEPARATOR.join(e.text for e in self.elements if e.page == page)

    def stats(self) -> ExtractionStats:
        kinds = [element.kind for element in self.elements]
        return ExtractionStats(
            pages=self.page_count,
            empty_pages=self.empty_pages,
            elements=len(self.elements),
            headings=kinds.count(ElementKind.HEADING),
            tables=kinds.count(ElementKind.TABLE),
            characters=len(self.text.content),
        )


class Guideline(BaseModel):
    meta: GuidelineMeta
    sha256: str
    source_name: str
    extractor: ExtractorInfo
    page_count: int
    element_count: int

    @property
    def key(self) -> str:
        return self.meta.key
