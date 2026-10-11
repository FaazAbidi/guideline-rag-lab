import re
from functools import cache
from typing import Protocol

import tiktoken

from grl.errors import InvalidInputError

Span = tuple[int, int]


class Tokenizer(Protocol):
    name: str

    def spans(self, text: str) -> list[Span]: ...


class WordTokenizer:
    name = "words"
    _pattern = re.compile(r"\S+")

    def spans(self, text: str) -> list[Span]:
        return [match.span() for match in self._pattern.finditer(text)]


class TiktokenTokenizer:
    def __init__(self, encoding: str):
        self.name = encoding
        self._encoding = tiktoken.get_encoding(encoding)

    def spans(self, text: str) -> list[Span]:
        tokens = self._encoding.encode(text, disallowed_special=())
        _, starts = self._encoding.decode_with_offsets(tokens)
        ends = [*starts[1:], len(text)]
        return list(zip(starts, ends, strict=True))


_TIKTOKEN_ENCODINGS = {"cl100k_base", "o200k_base"}


@cache
def get_tokenizer(name: str) -> Tokenizer:
    if name == WordTokenizer.name:
        return WordTokenizer()
    if name in _TIKTOKEN_ENCODINGS:
        return TiktokenTokenizer(name)
    known = ", ".join(sorted({WordTokenizer.name, *_TIKTOKEN_ENCODINGS}))
    raise InvalidInputError(f"Unknown tokenizer '{name}'; choose one of: {known}")
