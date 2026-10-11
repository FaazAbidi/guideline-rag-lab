from collections.abc import Callable

from grl.experiments.config import Condition
from grl.mitigations.base import Mitigation, PassageScorer
from grl.mitigations.builtin import Abstention, Citation, Compression, NliFilter, Rerank
from grl.mitigations.configs import (
    AbstentionConfig,
    CitationConfig,
    CompressionConfig,
    NliFilterConfig,
    RerankConfig,
)
from grl.mitigations.scorers import ScorerKind
from grl.models.client import ChatClient

ScorerFactory = Callable[[ScorerKind, str], PassageScorer]
ClientLookup = Callable[[str | None], ChatClient]


class MitigationFactory:
    def __init__(self, scorer_factory: ScorerFactory, client_lookup: ClientLookup):
        self._scorer_factory = scorer_factory
        self._client_lookup = client_lookup
        self._scorers: dict[tuple[str, str], PassageScorer] = {}

    def _scorer(self, kind: ScorerKind, model: str) -> PassageScorer:
        if (kind, model) not in self._scorers:
            self._scorers[(kind, model)] = self._scorer_factory(kind, model)
        return self._scorers[(kind, model)]

    def build(self, condition: Condition) -> list[Mitigation]:
        built: list[Mitigation] = []
        for config in condition.mitigations:
            if isinstance(config, RerankConfig):
                built.append(Rerank(config, self._scorer("rerank", config.model)))
            elif isinstance(config, NliFilterConfig):
                built.append(NliFilter(config, self._scorer("nli", config.model)))
            elif isinstance(config, AbstentionConfig):
                built.append(Abstention(config))
            elif isinstance(config, CitationConfig):
                built.append(Citation(config))
            elif isinstance(config, CompressionConfig):
                built.append(Compression(config, self._client_lookup(config.model)))
        return built
