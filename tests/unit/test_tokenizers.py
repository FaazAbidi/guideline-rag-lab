import pytest

from grl.errors import InvalidInputError
from grl.tokenizers import TiktokenTokenizer, WordTokenizer, get_tokenizer


def test_word_tokenizer_returns_word_spans():
    text = "Akutes  Koronarsyndrom, 2-4 %"
    spans = WordTokenizer().spans(text)
    assert [text[s:e] for s, e in spans] == ["Akutes", "Koronarsyndrom,", "2-4", "%"]


def test_tiktoken_spans_cover_text_without_gaps():
    text = "Brustschmerz über Ärzte"
    spans = TiktokenTokenizer("cl100k_base").spans(text)
    assert spans[0][0] == 0
    assert spans[-1][1] == len(text)
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:], strict=False))


def test_get_tokenizer_by_name():
    assert get_tokenizer("words").name == "words"
    assert get_tokenizer("cl100k_base").name == "cl100k_base"
    with pytest.raises(InvalidInputError):
        get_tokenizer("unknown")
