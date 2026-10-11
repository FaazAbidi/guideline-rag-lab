from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from grl.datasets.models import Item
from grl.datasets.store import DatasetStore
from grl.errors import InvalidInputError
from grl.experiments.config import Condition
from grl.experiments.planner import OPEN_FORMAT, build_trial
from grl.experiments.runner import ClientFactory, execute_trial
from grl.experiments.store import TrialRecord
from grl.indexes import IndexStore
from grl.mitigations.configs import MitigationConfig
from grl.mitigations.factory import MitigationFactory, ScorerFactory
from grl.mitigations.scorers import load_scorer
from grl.models.client import ChatClient
from grl.models.registry import ModelRegistry
from grl.pipeline.prompts import PromptLibrary
from grl.workspace import Workspace

_ADHOC = "adhoc"


class AskRequest(BaseModel):
    model: str
    dataset: str | None = None
    item: str | None = None
    question: str | None = None
    index: str | None = None
    top_k: int = Field(default=5, ge=1)
    format: str | None = None
    prompt: str | None = None
    mitigations: list[MitigationConfig] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_source(self) -> AskRequest:
        from_dataset = self.dataset is not None and self.item is not None
        if from_dataset == (self.question is not None) or (self.dataset is None) != (
            self.item is None
        ):
            raise ValueError("Give either dataset and item, or a free question")
        return self


class Asker:
    def __init__(
        self,
        workspace: Workspace,
        client_factory: ClientFactory = ChatClient,
        indexes: IndexStore | None = None,
        scorer_factory: ScorerFactory = load_scorer,
    ):
        self._workspace = workspace
        self._client_factory = client_factory
        self._indexes = indexes or IndexStore(workspace)
        self._scorer_factory = scorer_factory
        self._prompts = PromptLibrary()

    def ask(self, request: AskRequest) -> TrialRecord:
        spec = ModelRegistry(self._workspace).get(request.model)
        if request.question is not None:
            item = Item(id=_ADHOC, question=request.question)
            format = OPEN_FORMAT
        else:
            item = DatasetStore(self._workspace).item(request.dataset, request.item)
            format = request.format or "mcq4"
        prompt = request.prompt or ("open_de_v1" if format == OPEN_FORMAT else "mcq_de_direct_v1")
        template = self._prompts.get(prompt)
        if (format == OPEN_FORMAT) != (template.kind == "open"):
            raise InvalidInputError(f"Prompt '{prompt}' does not fit format '{format}'")
        condition = Condition(
            context="search" if request.index else "none",
            index="ask" if request.index else None,
            top_k=request.top_k,
            format=format,
            prompt=prompt,
            mitigations=request.mitigations,
        )
        opened = self._indexes.open(request.index) if request.index else None
        client = self._client_factory(spec)
        mitigations = MitigationFactory(
            self._scorer_factory,
            lambda name: (
                client
                if name is None
                else self._client_factory(ModelRegistry(self._workspace).get(name))
            ),
        ).build(condition)
        trial = build_trial(
            request.dataset or _ADHOC,
            spec,
            "ask",
            condition,
            opened.record.id if opened else None,
            template.hash,
            item,
        )
        return execute_trial(trial, client, opened, self._prompts, mitigations)
