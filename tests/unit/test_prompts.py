import pytest

from grl.chunking import Chunk
from grl.errors import NotFoundError
from grl.models.client import Message
from grl.pipeline.prompts import PromptLibrary


def chunk(text: str) -> Chunk:
    return Chunk(
        id="c1",
        guideline_key="awmf-053-023@2.2",
        ordinal=0,
        text=text,
        start=0,
        end=len(text),
        page_start=21,
        page_end=22,
        section="Epidemiologie",
    )


OPTIONS = {"A": "Akutes Koronarsyndrom", "B": "Brustwandsyndrom"}


def test_library_lists_builtin_templates():
    names = PromptLibrary().names()
    assert {"mcq_de_direct_v1", "mcq_de_cot_v1"} <= set(names)


def test_render_without_context_has_question_and_options_only():
    messages = PromptLibrary().get("mcq_de_direct_v1").render("Häufigste Ursache?", OPTIONS, [])
    assert [m.role for m in messages] == ["system", "user"]
    user = messages[1].content
    assert "Häufigste Ursache?" in user
    assert "A) Akutes Koronarsyndrom" in user and "B) Brustwandsyndrom" in user
    assert "Leitlinienauszüge" not in user


def test_render_with_context_numbers_passages_with_source():
    messages = (
        PromptLibrary().get("mcq_de_direct_v1").render("Frage?", OPTIONS, [chunk("Text eins")])
    )
    user = messages[1].content
    assert "[1]" in user
    assert "awmf-053-023@2.2" in user
    assert "S. 21–22" in user
    assert "Text eins" in user


def test_history_is_inserted_before_the_question():
    history = [Message(role="user", content="alt"), Message(role="assistant", content="Antwort: A")]
    messages = PromptLibrary().get("mcq_de_direct_v1").render("Frage?", OPTIONS, [], history)
    assert [m.role for m in messages] == ["system", "user", "assistant", "user"]


def test_template_hash_identifies_content():
    library = PromptLibrary()
    assert library.get("mcq_de_direct_v1").hash != library.get("mcq_de_cot_v1").hash
    assert len(library.get("mcq_de_direct_v1").hash) == 16


def test_unknown_template():
    with pytest.raises(NotFoundError):
        PromptLibrary().get("nope")
