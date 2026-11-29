import bisect
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from rapidfuzz import fuzz

from grl.corpus.models import DocumentText
from grl.corpus.store import CorpusStore, GuidelineStore
from grl.datasets.store import DatasetStore
from grl.errors import NotFoundError
from grl.storage import read_model, write_model
from grl.workspace import Workspace

_TABLE_RULE = re.compile(r"-{3,}")
_PAGE_WINDOW = 2


class Match(BaseModel):
    start: int
    end: int
    page: int
    score: float
    method: Literal["exact", "fuzzy"]


class EvidenceSpan(Match):
    item_id: str
    evidence_index: int
    guideline_key: str
    expected_page: int | None


class UnmatchedEvidence(BaseModel):
    item_id: str
    evidence_index: int
    guideline_key: str | None
    reason: str


class EvidenceMap(BaseModel):
    dataset: str
    corpus: str
    corpus_fingerprint: str
    min_score: float
    spans: list[EvidenceSpan]
    unmatched: list[UnmatchedEvidence]

    @property
    def match_rate(self) -> float:
        total = len(self.spans) + len(self.unmatched)
        return len(self.spans) / total if total else 0.0


def normalize(text: str) -> tuple[str, list[int]]:
    cleaned = _TABLE_RULE.sub(lambda m: " " * len(m.group()), text)
    chars: list[str] = []
    offsets: list[int] = []
    for index, char in enumerate(cleaned):
        if char == "­":
            continue
        if char.isspace() or char == "|":
            if chars and chars[-1] != " ":
                chars.append(" ")
                offsets.append(index)
            continue
        chars.append(char.lower())
        offsets.append(index)
    if chars and chars[-1] == " ":
        chars.pop()
        offsets.pop()
    return "".join(chars), offsets


class Locator:
    def __init__(self, text: DocumentText):
        self._text = text
        self._normalized, self._offsets = normalize(text.content)

    def _window(self, page: int | None) -> tuple[int, int]:
        if page is None:
            return 0, len(self._normalized)
        near = [
            i
            for i, element in enumerate(self._text.elements)
            if abs(element.page - page) <= _PAGE_WINDOW
        ]
        if not near:
            return 0, 0
        start = self._text.starts[near[0]]
        end = self._text.starts[near[-1]] + len(self._text.elements[near[-1]].text)
        return bisect.bisect_left(self._offsets, start), bisect.bisect_left(self._offsets, end)

    def _match(self, start: int, end: int, score: float, method: str) -> Match:
        original_start = self._offsets[start]
        original_end = self._offsets[end - 1] + 1
        return Match(
            start=original_start,
            end=original_end,
            page=self._text.page_at(original_start),
            score=round(score, 1),
            method=method,
        )

    def _search(self, needle: str, lower: int, upper: int, min_score: float) -> Match | None:
        haystack = self._normalized[lower:upper]
        if not haystack:
            return None
        position = haystack.find(needle)
        if position >= 0:
            return self._match(lower + position, lower + position + len(needle), 100, "exact")
        alignment = fuzz.partial_ratio_alignment(needle, haystack, score_cutoff=min_score)
        if alignment is None or alignment.dest_end <= alignment.dest_start:
            return None
        return self._match(
            lower + alignment.dest_start, lower + alignment.dest_end, alignment.score, "fuzzy"
        )

    def find(self, excerpt: str, expected_page: int | None, min_score: float) -> Match | None:
        needle, _ = normalize(excerpt)
        if not any(char.isalnum() for char in needle):
            return None
        windows = [self._window(expected_page), self._window(None)]
        for lower, upper in windows if expected_page is not None else windows[1:]:
            match = self._search(needle, lower, upper, min_score)
            if match is not None:
                return match
        return None


class EvidenceMapper:
    def __init__(self, workspace: Workspace):
        self._datasets = DatasetStore(workspace)
        self._corpora = CorpusStore(workspace)
        self._guidelines = GuidelineStore(workspace)

    def _path(self, dataset: str, corpus: str) -> Path:
        return self._datasets.directory(dataset) / f"evidence-{corpus}.json"

    def map(self, dataset: str, corpus: str, min_score: float = 90) -> EvidenceMap:
        members = set(self._corpora.get(corpus).members)
        locators: dict[str, Locator] = {}
        spans: list[EvidenceSpan] = []
        unmatched: list[UnmatchedEvidence] = []
        for item in self._datasets.items(dataset):
            key = item.guideline_key
            for index, evidence in enumerate(item.gold_evidence):
                match = None
                if key is None:
                    reason = "item has no guideline"
                elif key not in members:
                    reason = "guideline not in corpus"
                else:
                    if key not in locators:
                        locators[key] = Locator(self._guidelines.document(key).text)
                    match = locators[key].find(evidence.excerpt, evidence.page, min_score)
                    reason = "no match above threshold"
                if match is None:
                    unmatched.append(
                        UnmatchedEvidence(
                            item_id=item.id, evidence_index=index, guideline_key=key, reason=reason
                        )
                    )
                else:
                    spans.append(
                        EvidenceSpan(
                            **match.model_dump(),
                            item_id=item.id,
                            evidence_index=index,
                            guideline_key=key,
                            expected_page=evidence.page,
                        )
                    )
        result = EvidenceMap(
            dataset=dataset,
            corpus=corpus,
            corpus_fingerprint=self._corpora.fingerprint(corpus),
            min_score=min_score,
            spans=spans,
            unmatched=unmatched,
        )
        write_model(self._path(dataset, corpus), result)
        return result

    def load(self, dataset: str, corpus: str) -> EvidenceMap:
        path = self._path(dataset, corpus)
        if not path.is_file():
            raise NotFoundError(
                f"Evidence for '{dataset}' is not mapped to corpus '{corpus}'; run 'grl dataset map-evidence'"
            )
        return read_model(path, EvidenceMap)
