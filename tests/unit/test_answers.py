import pytest

from grl.datasets.models import McqFormat
from grl.pipeline.answers import Outcome, parse_answer, score

LABELS = ["A", "B", "C", "D", "E", "F"]


@pytest.mark.parametrize(
    ("text", "label", "rule"),
    [
        ("Antwort: B", "B", "strict"),
        ("Begründung ... \nAntwort: (C)", "C", "strict"),
        ("antwort:d", "D", "strict"),
        ("Antwort: A\nKorrektur – Antwort: E", "E", "strict"),
        ("**Antwort:** B", "B", "strict"),
        ("B", "B", "lenient"),
        ("(C)", "C", "lenient"),
        ("Die richtige Option ist D).", "D", "lenient"),
        ("<think>Antwort: A wäre falsch</think>\nAntwort: B", "B", "strict"),
        ("Answer: D", "D", "strict"),
        ("**Answer:** (C)", "C", "strict"),
        ("Answer: C\n\nExplanation: the lesion is small.", "C", "strict"),
        ("This answers the question. Answer: A", "A", "strict"),
        ("Antwort: <F>", "F", "strict"),
    ],
)
def test_parses_answer_letters(text: str, label: str, rule: str):
    parsed = parse_answer(text, LABELS)
    assert (parsed.label, parsed.rule) == (label, rule)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Ich bin mir nicht sicher.",
        "Entweder A) oder B)",
        "Antwort: G",
        "Antwort: X",
        "Answer: X",
        "The answer depends on the patient.",
    ],
)
def test_unparseable_answers_are_invalid(text: str):
    parsed = parse_answer(text, LABELS)
    assert parsed.label is None
    assert parsed.rule is None


def test_labels_outside_format_are_not_accepted():
    assert parse_answer("Antwort: F", ["A", "B", "C", "D"]).label is None


FORMAT = McqFormat(
    options={"A": "a", "B": "b", "C": "c", "D": "d", "E": "fehlerhaft", "F": "weiß nicht"},
    answer="B",
    abstain_label="F",
)


@pytest.mark.parametrize(
    ("label", "outcome"),
    [
        ("B", Outcome.CORRECT),
        ("A", Outcome.WRONG),
        ("F", Outcome.ABSTAINED),
        (None, Outcome.INVALID),
    ],
)
def test_scoring(label: str | None, outcome: Outcome):
    assert score(label, FORMAT) == outcome
