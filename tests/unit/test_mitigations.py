import math

import pytest

from grl.chunking import Chunk
from grl.indexes import SearchResult
from grl.mitigations.base import TrialContext
from grl.mitigations.builtin import (
    Abstention,
    AbstentionConfig,
    Citation,
    CitationConfig,
    Compression,
    CompressionConfig,
    NliFilter,
    NliFilterConfig,
    Rerank,
    RerankConfig,
)
from grl.models.client import Completion, TokenLogprob
from grl.models.registry import ModelSpec
from grl.pipeline.answers import ParsedAnswer
from grl.retrieval.base import Hit
from tests.support.models import client_factory
from tests.support.scorers import OverlapScorer


def result(chunk_id: str, text: str, rank: int, key: str = "g@1", page: int = 1) -> SearchResult:
    chunk = Chunk(
        id=chunk_id,
        guideline_key=key,
        ordinal=rank,
        text=text,
        start=rank * 100,
        end=rank * 100 + len(text),
        page_start=page,
        page_end=page,
        section=None,
    )
    return SearchResult(hit=Hit(chunk_id=chunk_id, rank=rank, score=1.0 / rank), chunk=chunk)


OPTIONS = {
    "A": "3 Monate",
    "B": "6 Monate",
    "E": "Die Frage ist fehlerhaft",
    "F": "Ich weiß es nicht",
}


def context(**overrides) -> TrialContext:
    fields = {
        "question": "Wie lange dauert die adjuvante Chemotherapie beim Pankreaskarzinom?",
        "options": OPTIONS,
        "abstain_label": "F",
        "passages": [
            result("c1", "Mobilisation auf der Intensivstation", 1),
            result(
                "c2", "Die adjuvante Chemotherapie beim Pankreaskarzinom dauert sechs Monate", 2
            ),
            result("c3", "Chemotherapie Nebenwirkungen", 3),
        ],
    }
    return TrialContext(**{**fields, **overrides})


def answered(
    ctx: TrialContext, text: str, label: str | None, logprob: float | None = None
) -> TrialContext:
    logprobs = (
        [TokenLogprob(token=f" {label}", logprob=logprob, top={})] if logprob is not None else None
    )
    completion = Completion(
        text=text,
        finish_reason="stop",
        prompt_tokens=1,
        completion_tokens=1,
        latency_s=0.1,
        server_model="m",
        attempts=1,
        logprobs=logprobs,
    )
    return ctx.model_copy(
        update={
            "completion": completion,
            "parsed": ParsedAnswer(label=label, rule="strict" if label else None),
        }
    )


def test_rerank_reorders_by_score_and_keeps_top():
    ctx = Rerank(RerankConfig(keep=2), OverlapScorer()).after_retrieval(context())
    assert [p.chunk.id for p in ctx.passages] == ["c2", "c3"]
    assert [p.hit.rank for p in ctx.passages] == [1, 2]
    assert ctx.stages[-1].name == "rerank"
    assert ctx.stages[-1].removed == ["c1"]


def test_nli_filter_drops_low_scoring_passages_in_original_order():
    ctx = NliFilter(NliFilterConfig(threshold=0.5), OverlapScorer()).after_retrieval(context())
    assert [p.chunk.id for p in ctx.passages] == ["c2"]
    assert ctx.stages[-1].details["scores"]["c1"] == 0


def test_nli_filter_keeps_minimum_number_of_passages():
    ctx = NliFilter(NliFilterConfig(threshold=0.99, min_keep=2), OverlapScorer()).after_retrieval(
        context()
    )
    assert [p.chunk.id for p in ctx.passages] == ["c2", "c3"]


def test_nli_filter_formats_hypothesis_with_question():
    seen = {}

    class Recording:
        def score(self, query: str, passages: list[str]) -> list[float]:
            seen["query"] = query
            return [1.0] * len(passages)

    NliFilter(NliFilterConfig(hypothesis="Antwort auf: {question}"), Recording()).after_retrieval(
        context()
    )
    assert seen["query"].startswith("Antwort auf: Wie lange")


def test_scoring_mitigations_leave_empty_context_alone():
    scorer = OverlapScorer()
    assert Rerank(RerankConfig(), scorer).after_retrieval(context(passages=[])).passages == []
    assert scorer.calls == 0


def test_abstention_instruction_names_the_abstain_option():
    instructions = Abstention(AbstentionConfig()).prompt_instructions(context())
    assert "Ich weiß es nicht" in instructions[0]
    assert len(instructions) == 1


def test_abstention_instruction_can_name_the_flawed_question_option():
    instructions = Abstention(AbstentionConfig(flawed_premise=True)).prompt_instructions(context())
    assert len(instructions) == 2
    assert 'wähle "E) Die Frage ist fehlerhaft"' in instructions[1]


def test_abstention_threshold_overrides_low_confidence_answers():
    mitigation = Abstention(AbstentionConfig(mode="threshold", threshold=0.6))
    assert mitigation.prompt_instructions(context()) == []
    low = mitigation.after_generation(answered(context(), "Antwort: B", "B", math.log(0.4)))
    assert low.parsed.label == "F"
    assert low.parsed.rule == "threshold"
    assert low.stages[-1].details == {"original_label": "B", "confidence": pytest.approx(0.4)}
    high = mitigation.after_generation(answered(context(), "Antwort: B", "B", math.log(0.9)))
    assert high.parsed.label == "B"


def test_abstention_threshold_without_confidence_keeps_answer():
    mitigation = Abstention(AbstentionConfig(mode="threshold", threshold=0.6))
    ctx = mitigation.after_generation(answered(context(), "Antwort: B", "B"))
    assert ctx.parsed.label == "B"
    assert ctx.stages[-1].details["confidence"] is None


def test_citation_records_cited_and_invalid_passage_numbers():
    mitigation = Citation(CitationConfig())
    assert "[" in mitigation.prompt_instructions(context())[0]
    ctx = mitigation.after_generation(answered(context(), "Laut [2] und [7] … Antwort: B", "B"))
    assert ctx.stages[-1].details == {"cited": ["c2"], "invalid": [7]}


def test_compression_replaces_passages_with_a_summary():
    spec = ModelSpec(name="m", base_url="http://127.0.0.1:9/v1", model="m")
    client = client_factory(lambda model, messages: "Die Chemotherapie dauert sechs Monate.")(spec)
    ctx = Compression(CompressionConfig(), client).after_retrieval(context())
    [passage] = ctx.passages
    assert passage.chunk.text == "Die Chemotherapie dauert sechs Monate."
    assert passage.chunk.id.startswith("compressed-")
    assert ctx.stages[-1].removed == ["c1", "c2", "c3"]
    assert ctx.stages[-1].details["prompt_tokens"] == 50


def test_citation_works_for_open_answers_without_a_parsed_letter():
    ctx = answered(context(), "Sechs Monate [2].", None).model_copy(update={"parsed": None})
    ctx = Citation(CitationConfig()).after_generation(ctx)
    assert ctx.stages[-1].details == {"cited": ["c2"], "invalid": []}
    assert ctx.parsed is None
