import math
import re
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

from grl.datasets.models import McqFormat
from grl.models.client import TokenLogprob

_THINKING = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_STRICT = re.compile(
    r"(?:antwort[\s*_:]*|answer\s*[*_]*:[\s*_]*)[(<]?\s*([A-Za-z])\b", re.IGNORECASE
)
_ALONE = re.compile(r"^\s*\(?([A-Z])\)?[.:)]?\s*$")
_MARKED = re.compile(r"(?<!\w)\(?([A-Z])\)(?!\w)")
_LETTERS = re.compile(r"[^A-Za-z]")


class Outcome(StrEnum):
    CORRECT = "correct"
    WRONG = "wrong"
    ABSTAINED = "abstained"
    INVALID = "invalid"


class ParsedAnswer(BaseModel):
    label: str | None
    rule: Literal["strict", "lenient", "threshold"] | None


def parse_answer(text: str, labels: list[str]) -> ParsedAnswer:
    visible = _THINKING.sub("", text)
    strict = _STRICT.findall(visible)
    if strict:
        label = strict[-1].upper()
        return ParsedAnswer(label=label, rule="strict") if label in labels else _INVALID
    alone = _ALONE.match(visible)
    candidates = {alone.group(1)} if alone else set(_MARKED.findall(visible))
    candidates &= set(labels)
    if len(candidates) == 1:
        return ParsedAnswer(label=candidates.pop(), rule="lenient")
    return _INVALID


_INVALID = ParsedAnswer(label=None, rule=None)


def score(label: str | None, mcq: McqFormat) -> Outcome:
    if label is None:
        return Outcome.INVALID
    if label == mcq.answer:
        return Outcome.CORRECT
    if label == mcq.abstain_label:
        return Outcome.ABSTAINED
    return Outcome.WRONG


def answer_confidence(tokens: list[TokenLogprob] | None, label: str | None) -> float | None:
    if not tokens or label is None:
        return None
    for token in reversed(tokens):
        if _LETTERS.sub("", token.token) == label:
            return math.exp(token.logprob)
    return None
