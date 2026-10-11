import re

import Stemmer
from bm25s.stopwords import STOPWORDS_GERMAN

_TOKEN = re.compile(r"\w+")
_STOPWORDS = frozenset(STOPWORDS_GERMAN)


class GermanAnalyzer:
    def __init__(self, stemming: bool = True, stopwords: bool = True):
        self._stemmer = Stemmer.Stemmer("german") if stemming else None
        self._stopwords = _STOPWORDS if stopwords else frozenset()

    def analyze(self, text: str) -> list[str]:
        tokens = [t for t in _TOKEN.findall(text.lower()) if t not in self._stopwords]
        return self._stemmer.stemWords(tokens) if self._stemmer else tokens
