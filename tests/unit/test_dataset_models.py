import pytest

from grl.datasets.models import Item, McqFormat


def test_answer_must_be_an_option():
    with pytest.raises(ValueError):
        McqFormat(options={"A": "x", "B": "y"}, answer="C")


def test_abstain_label_must_be_an_option():
    with pytest.raises(ValueError):
        McqFormat(options={"A": "x"}, answer="A", abstain_label="F")


def test_item_requires_at_least_one_format():
    with pytest.raises(ValueError):
        Item(id="q", question="?", formats={})


def test_item_format_lookup():
    item = Item(id="q", question="?", formats={"mcq4": McqFormat(options={"A": "x"}, answer="A")})
    assert item.format("mcq4").answer == "A"
    with pytest.raises(KeyError):
        item.format("mcq6")
