import pytest

from grl.mitigations import scorers
from grl.mitigations.scorers import load_scorer

PASSAGES = [
    "Die adjuvante Chemotherapie beim Pankreaskarzinom soll über sechs Monate erfolgen.",
    "Patienten auf der Intensivstation sollen frühzeitig mobilisiert werden.",
]


@pytest.mark.slow
def test_cross_encoder_scores_relevant_passage_higher():
    scorer = load_scorer("rerank", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
    relevant, unrelated = scorer.score("Wie lange dauert die adjuvante Chemotherapie?", PASSAGES)
    assert relevant > unrelated


@pytest.mark.slow
def test_nli_scorer_returns_entailment_probabilities():
    scorer = load_scorer("nli", "MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli")
    scores = scorer.score("Die Chemotherapie dauert sechs Monate.", PASSAGES)
    assert all(0 <= s <= 1 for s in scores)
    assert scores[0] > scores[1]


def test_cached_scorer_computes_each_passage_once(tmp_path, monkeypatch):
    calls: list[list[str]] = []

    class Fake:
        def score(self, query: str, passages: list[str]) -> list[float]:
            calls.append(passages)
            return [float(len(p)) for p in passages]

    monkeypatch.setattr(scorers, "_build_scorer", lambda kind, model: Fake())
    path = str(tmp_path / "scores.sqlite")
    first = scorers.CachedScorer("rerank", "m", path)
    assert first.score("q", ["a", "bb"]) == [1.0, 2.0]
    second = scorers.CachedScorer("rerank", "m", path)
    assert second.score("q", ["bb", "ccc", "a"]) == [2.0, 3.0, 1.0]
    assert calls == [["a", "bb"], ["ccc"]]
