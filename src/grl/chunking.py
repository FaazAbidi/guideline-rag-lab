import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, SerializerFunctionWrapHandler, model_serializer

from grl.corpus.models import Element, ElementKind, ExtractedDocument
from grl.errors import InvalidInputError
from grl.hashing import stable_hash
from grl.tokenizers import get_tokenizer


class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    guideline_key: str
    ordinal: int
    text: str
    start: int
    end: int
    page_start: int
    page_end: int
    section: str | None


class TokenChunkerConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: Literal["tokens"] = "tokens"
    size: int = 500
    overlap: int = 50
    tokenizer: str = "cl100k_base"
    headers: bool = False
    figures: str | None = None

    @model_serializer(mode="wrap")
    def _omit_defaults(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data = handler(self)
        if not self.headers:
            data.pop("headers")
        if self.figures is None:
            data.pop("figures")
        return data


_NUMBERED = re.compile(r"(\d+(?:\.\d+)*)\.?\s+\S")
_URL = re.compile(r"https?://|www\.")


def heading_paths(elements: list[Element]) -> list[str]:
    paths: list[str] = []
    numbered: list[tuple[tuple[str, ...], str]] = []
    leaf: str | None = None
    for element in elements:
        heading = " ".join(element.text.split())
        if element.kind == ElementKind.HEADING and not _URL.search(heading):
            match = _NUMBERED.match(heading)
            if match:
                number = tuple(match.group(1).split("."))
                numbered = [(n, h) for n, h in numbered if number[: len(n)] == n and n != number]
                numbered.append((number, heading))
                leaf = None
            else:
                leaf = heading
        paths.append(" › ".join([h for _, h in numbered] + ([leaf] if leaf else [])))
    return paths


class TokenChunker:
    def __init__(self, config: TokenChunkerConfig):
        if config.size < 1 or not 0 <= config.overlap < config.size:
            raise InvalidInputError(
                f"Chunk size must be positive and overlap in [0, size); got "
                f"size={config.size}, overlap={config.overlap}"
            )
        self.config = config
        self._tokenizer = get_tokenizer(config.tokenizer)

    def chunk(
        self, guideline_key: str, document: ExtractedDocument, title: str | None = None
    ) -> list[Chunk]:
        text = document.text
        paths = heading_paths(text.elements) if self.config.headers else []
        spans = self._tokenizer.spans(text.content)
        step = self.config.size - self.config.overlap
        chunks: list[Chunk] = []
        for first in range(0, len(spans), step):
            window = spans[first : first + self.config.size]
            start, end = window[0][0], window[-1][1]
            body = text.content[start:end]
            if self.config.headers:
                header = " › ".join(p for p in (title, paths[text.index_at(start)]) if p)
                body = f"{header}\n\n{body}" if header else body
            chunks.append(
                Chunk(
                    id=stable_hash([guideline_key, self.config.model_dump(), start, end]),
                    guideline_key=guideline_key,
                    ordinal=len(chunks),
                    text=body,
                    start=start,
                    end=end,
                    page_start=text.page_at(start),
                    page_end=text.page_at(end - 1),
                    section=text.section_at(start),
                )
            )
            if first + self.config.size >= len(spans):
                break
        return chunks
