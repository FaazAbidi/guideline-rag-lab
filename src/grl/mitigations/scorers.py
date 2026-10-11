from typing import Literal

ScorerKind = Literal["rerank", "nli"]


class CrossEncoderScorer:
    def __init__(self, model: str):
        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(model)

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


def load_scorer(kind: ScorerKind, model: str) -> CrossEncoderScorer | NliScorer:
    return CrossEncoderScorer(model) if kind == "rerank" else NliScorer(model)
