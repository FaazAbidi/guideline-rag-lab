import pytest

from grl.datasets.models import Item, McqFormat


def test_answer_must_be_an_option():
    with pytest.raises(ValueError):
        McqFormat(options={"A": "x", "B": "y"}, answer="C")


def test_abstain_label_must_be_an_option():
    with pytest.raises(ValueError):
        McqFormat(options={"A": "x"}, answer="A", abstain_label="F")


def test_items_without_choices_are_open_only():
    item = Item(id="q", question="?", reference_answer="sechs Monate")
    assert item.formats == {}


def test_item_format_lookup():
    item = Item(id="q", question="?", formats={"mcq4": McqFormat(options={"A": "x"}, answer="A")})
    assert item.format("mcq4").answer == "A"
    with pytest.raises(KeyError):
        item.format("mcq6")
