import re

from grl.chunking import Chunk
from grl.hashing import stable_hash
from grl.indexes import SearchResult
from grl.mitigations.base import Mitigation, PassageScorer, TrialContext
from grl.mitigations.configs import (
    AbstentionConfig,
    CitationConfig,
    CompressionConfig,
    NliFilterConfig,
    RerankConfig,
)
from grl.models.client import ChatClient
from grl.pipeline.answers import ParsedAnswer, answer_confidence
from grl.pipeline.prompts import PromptLibrary
from grl.retrieval.base import Hit

_CITATION = re.compile(r"\[(\d+)\]")


def _scored(
    context: TrialContext, scorer: PassageScorer, query: str
) -> list[tuple[SearchResult, float]]:
    scores = scorer.score(query, [p.chunk.text for p in context.passages])
    return list(zip(context.passages, scores, strict=True))


def _reranked(passages: list[SearchResult], scores: dict[str, float]) -> list[SearchResult]:
    return [
        SearchResult(
            hit=Hit(chunk_id=p.chunk.id, rank=rank, score=scores[p.chunk.id]), chunk=p.chunk
        )
        for rank, p in enumerate(passages, start=1)
    ]


class Rerank(Mitigation):
    name = "rerank"

    def __init__(self, config: RerankConfig, scorer: PassageScorer):
        self.config = config
        self._scorer = scorer

    def after_retrieval(self, context: TrialContext) -> TrialContext:
        if not context.passages:
            return context
        scored = sorted(_scored(context, self._scorer, context.question), key=lambda e: -e[1])
        scores = {p.chunk.id: s for p, s in scored}
        kept = [p for p, _ in scored[: self.config.keep]]
        return context.with_passages(self.name, _reranked(kept, scores), {"scores": scores})


class NliFilter(Mitigation):
    name = "nli_filter"

    def __init__(self, config: NliFilterConfig, scorer: PassageScorer):
        self.config = config
        self._scorer = scorer

    def after_retrieval(self, context: TrialContext) -> TrialContext:
        if not context.passages:
            return context
        query = self.config.hypothesis.format(question=context.question)
        scored = _scored(context, self._scorer, query)
        scores = {p.chunk.id: s for p, s in scored}
        best = {p.chunk.id for p, _ in sorted(scored, key=lambda e: -e[1])[: self.config.min_keep]}
        kept = [p for p, s in scored if s >= self.config.threshold or p.chunk.id in best]
        return context.with_passages(self.name, _reranked(kept, scores), {"scores": scores})


FLAWED_OPTION = "Die Frage ist fehlerhaft"


class Abstention(Mitigation):
    name = "abstention"

    def __init__(self, config: AbstentionConfig):
        self.config = config

    def prompt_instructions(self, context: TrialContext) -> list[str]:
        if self.config.mode != "instruction" or context.abstain_label is None:
            return []
        option = context.options[context.abstain_label]
        instructions = [
            "Wenn die Frage mit den vorliegenden Informationen nicht sicher beantwortet werden kann, "
            f'wähle "{context.abstain_label}) {option}".'
        ]
        flawed = next(
            (label for label, text in context.options.items() if text.startswith(FLAWED_OPTION)),
            None,
        )
        if self.config.flawed_premise and flawed is not None:
            instructions.append(
                "Wenn die Frage auf einer falschen Annahme beruht oder den Leitlinienauszügen "
                f'widerspricht, wähle "{flawed}) {context.options[flawed]}".'
            )
        return instructions

    def after_generation(self, context: TrialContext) -> TrialContext:
        if self.config.mode != "threshold" or context.parsed is None or context.completion is None:
            return context
        label = context.parsed.label
        confidence = answer_confidence(context.completion.logprobs, label)
        details = {"original_label": label, "confidence": confidence}
        if (
            confidence is not None
            and confidence < self.config.threshold
            and label != context.abstain_label
            and context.abstain_label is not None
        ):
            return context.with_answer(
                self.name, ParsedAnswer(label=context.abstain_label, rule="threshold"), details
            )
        return context.with_answer(self.name, context.parsed, details)


class Citation(Mitigation):
    name = "citation"

    def __init__(self, config: CitationConfig):
        self.config = config

    def prompt_instructions(self, context: TrialContext) -> list[str]:
        return [
            "Nenne die Nummern der Auszüge, auf die sich deine Antwort stützt, in eckigen Klammern, z. B. [2]."
        ]

    def after_generation(self, context: TrialContext) -> TrialContext:
        if context.completion is None:
            return context
        numbers = sorted({int(n) for n in _CITATION.findall(context.completion.text)})
        cited = [
            context.passages[n - 1].chunk.id for n in numbers if 1 <= n <= len(context.passages)
        ]
        invalid = [n for n in numbers if not 1 <= n <= len(context.passages)]
        return context.with_answer(self.name, context.parsed, {"cited": cited, "invalid": invalid})


class Compression(Mitigation):
    name = "compression"

    def __init__(
        self, config: CompressionConfig, client: ChatClient, prompts: PromptLibrary | None = None
    ):
        self.config = config
        self._client = client
        self._template = (prompts or PromptLibrary()).get(config.prompt)

    def after_retrieval(self, context: TrialContext) -> TrialContext:
        if not context.passages:
            return context
        chunks = [p.chunk for p in context.passages]
        completion = self._client.complete(self._template.render(context.question, {}, chunks))
        summary = completion.text.strip()
        compressed = Chunk(
            id=f"compressed-{stable_hash(summary, length=12)}",
            guideline_key=", ".join(sorted({c.guideline_key for c in chunks})),
            ordinal=0,
            text=summary,
            start=0,
            end=0,
            page_start=min(c.page_start for c in chunks),
            page_end=max(c.page_end for c in chunks),
            section=None,
        )
        passage = SearchResult(hit=Hit(chunk_id=compressed.id, rank=1, score=1.0), chunk=compressed)
        details = {
            "summary": summary,
            "prompt_tokens": completion.prompt_tokens,
            "completion_tokens": completion.completion_tokens,
            "latency_s": completion.latency_s,
        }
        return context.with_passages(self.name, [passage], details)
