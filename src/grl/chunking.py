from typing import Literal

from pydantic import BaseModel, ConfigDict

from grl.corpus.models import ExtractedDocument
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


class TokenChunker:
    def __init__(self, config: TokenChunkerConfig):
        if config.size < 1 or not 0 <= config.overlap < config.size:
            raise InvalidInputError(
                f"Chunk size must be positive and overlap in [0, size); got "
                f"size={config.size}, overlap={config.overlap}"
            )
        self.config = config
        self._tokenizer = get_tokenizer(config.tokenizer)

    def chunk(self, guideline_key: str, document: ExtractedDocument) -> list[Chunk]:
        text = document.text
        spans = self._tokenizer.spans(text.content)
        step = self.config.size - self.config.overlap
        chunks: list[Chunk] = []
        for first in range(0, len(spans), step):
            window = spans[first : first + self.config.size]
            start, end = window[0][0], window[-1][1]
            chunks.append(
                Chunk(
                    id=stable_hash([guideline_key, self.config.model_dump(), start, end]),
                    guideline_key=guideline_key,
                    ordinal=len(chunks),
                    text=text.content[start:end],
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
