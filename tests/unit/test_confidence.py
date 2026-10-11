import math

import pytest

from grl.models.client import TokenLogprob
from grl.pipeline.answers import answer_confidence


def token(text: str, logprob: float, **top: float) -> TokenLogprob:
    return TokenLogprob(token=text, logprob=logprob, top=top)


def test_confidence_is_probability_of_the_last_answer_letter_token():
    tokens = [token("Antwort", -0.1), token(":", -0.1), token(" B", math.log(0.7))]
    assert answer_confidence(tokens, "B") == pytest.approx(0.7)


def test_confidence_ignores_earlier_mentions_of_the_letter():
    tokens = [
        token("B", math.log(0.1)),
        token(" ist", -1),
        token("Antwort", 0),
        token(": B", math.log(0.9)),
    ]
    assert answer_confidence(tokens, "B") == pytest.approx(0.9)


def test_confidence_is_none_without_logprobs_or_label():
    assert answer_confidence(None, "B") is None
    assert answer_confidence([token(" B", -0.1)], None) is None
    assert answer_confidence([token(" C", -0.1)], "B") is None
