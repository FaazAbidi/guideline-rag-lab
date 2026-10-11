import hashlib

import numpy as np

from grl.retrieval.analysis import GermanAnalyzer


class FakeEmbedder:
    def __init__(self, dimensions: int = 64):
        self._dimensions = dimensions
        self._analyzer = GermanAnalyzer()
        self.passage_calls = 0

    def _embed(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self._dimensions), dtype=np.float32)
        for row, text in enumerate(texts):
            for token in self._analyzer.analyze(text):
                bucket = int(hashlib.md5(token.encode()).hexdigest(), 16) % self._dimensions
                vectors[row, bucket] += 1
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.where(norms == 0, 1, norms)

    def embed_queries(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts)

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        self.passage_calls += 1
        return self._embed(texts)
