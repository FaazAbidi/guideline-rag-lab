from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from grl.indexes import SearchResult
from grl.models.client import Completion
from grl.pipeline.answers import ParsedAnswer


class StageRecord(BaseModel):
    name: str
    stage: Literal["after_retrieval", "after_generation"]
    kept: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class TrialContext(BaseModel):
    question: str
    options: dict[str, str]
    abstain_label: str | None
    passages: list[SearchResult]
    completion: Completion | None = None
    parsed: ParsedAnswer | None = None
    stages: list[StageRecord] = Field(default_factory=list)

    def with_passages(
        self, name: str, passages: list[SearchResult], details: dict[str, Any]
    ) -> "TrialContext":
        kept = [p.chunk.id for p in passages]
        removed = [p.chunk.id for p in self.passages if p.chunk.id not in set(kept)]
        stage = StageRecord(
            name=name, stage="after_retrieval", kept=kept, removed=removed, details=details
        )
        return self.model_copy(update={"passages": passages, "stages": [*self.stages, stage]})

    def with_answer(
        self, name: str, parsed: ParsedAnswer, details: dict[str, Any]
    ) -> "TrialContext":
        stage = StageRecord(name=name, stage="after_generation", details=details)
        return self.model_copy(update={"parsed": parsed, "stages": [*self.stages, stage]})


class PassageScorer(Protocol):
    def score(self, query: str, passages: list[str]) -> list[float]: ...


class Mitigation:
    name = "mitigation"
    needs_logprobs = False

    def after_retrieval(self, context: TrialContext) -> TrialContext:
        return context

    def prompt_instructions(self, context: TrialContext) -> list[str]:
        return []

    def after_generation(self, context: TrialContext) -> TrialContext:
        return context
