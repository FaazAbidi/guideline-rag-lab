import numpy as np

from grl.retrieval.dense import DenseConfig


class SentenceTransformerEmbedder:
    def __init__(self, config: DenseConfig, batch_size: int = 16):
        from sentence_transformers import SentenceTransformer

        self._config = config
        self._batch_size = batch_size
        self._model = SentenceTransformer(config.model, revision=config.revision)

    def _encode(self, texts: list[str], prefix: str) -> np.ndarray:
        return self._model.encode(
            [prefix + text for text in texts],
            batch_size=self._batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

    def embed_queries(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts, self._config.query_prefix)

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts, self._config.passage_prefix)
