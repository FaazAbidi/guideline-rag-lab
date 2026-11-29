import os
import sqlite3
from typing import Literal, Protocol

from grl.hashing import stable_hash

ScorerKind = Literal["rerank", "nli"]
SCORE_CACHE_ENV = "GRL_SCORE_CACHE"


class Scorer(Protocol):
    def score(self, query: str, passages: list[str]) -> list[float]: ...


class CrossEncoderScorer:
    def __init__(self, model: str):
        from sentence_transformers import CrossEncoder

        repo, _, revision = model.partition("@")
        self._model = CrossEncoder(repo, revision=revision or None)

    def score(self, query: str, passages: list[str]) -> list[float]:
        return [float(s) for s in self._model.predict([(query, p) for p in passages])]


class NliScorer:
    def __init__(self, model: str):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(model)
        self._model = AutoModelForSequenceClassification.from_pretrained(model)
        labels = {label.lower(): index for label, index in self._model.config.label2id.items()}
        self._entailment = labels["entailment"]

    def score(self, query: str, passages: list[str]) -> list[float]:
        import torch

        inputs = self._tokenizer(
            passages,
            [query] * len(passages),
            truncation="only_first",
            padding=True,
            return_tensors="pt",
        )
        with torch.no_grad():
            probabilities = self._model(**inputs).logits.softmax(dim=-1)
        return probabilities[:, self._entailment].tolist()


class CachedScorer:
    """Stores scores on disk. They do not depend on the answering model, so runs can share them."""

    def __init__(self, kind: ScorerKind, model: str, path: str):
        self._kind = kind
        self._model = model
        self._scorer: Scorer | None = None
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS scores (key TEXT PRIMARY KEY, score REAL)")

    def score(self, query: str, passages: list[str]) -> list[float]:
        keys = [stable_hash([self._kind, self._model, query, p]) for p in passages]
        found = dict(
            self._db.execute(
                f"SELECT key, score FROM scores WHERE key IN ({','.join('?' * len(keys))})", keys
            )
        )
        missing = [i for i, key in enumerate(keys) if key not in found]
        if missing:
            self._scorer = self._scorer or _build_scorer(self._kind, self._model)
            scores = self._scorer.score(query, [passages[i] for i in missing])
            fresh = {keys[i]: s for i, s in zip(missing, scores, strict=True)}
            self._db.executemany("INSERT OR REPLACE INTO scores VALUES (?, ?)", fresh.items())
            self._db.commit()
            found.update(fresh)
        return [found[key] for key in keys]


def _build_scorer(kind: ScorerKind, model: str) -> Scorer:
    return CrossEncoderScorer(model) if kind == "rerank" else NliScorer(model)


def load_scorer(kind: ScorerKind, model: str) -> Scorer:
    path = os.environ.get(SCORE_CACHE_ENV)
    return CachedScorer(kind, model, path) if path else _build_scorer(kind, model)
