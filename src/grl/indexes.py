import re
import shutil
import tempfile
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel

from grl.chunking import Chunk, TokenChunker, TokenChunkerConfig
from grl.corpus.store import CorpusStore, GuidelineStore
from grl.errors import InvalidInputError, NotFoundError
from grl.hashing import stable_hash
from grl.retrieval.base import Hit
from grl.retrieval.bm25 import Bm25Config, Bm25Retriever
from grl.storage import read_jsonl, read_model, write_jsonl, write_model
from grl.workspace import Workspace

_RECORD = "index.json"
_CHUNKS = "chunks.jsonl"
_RETRIEVER = "retriever"
_ID_PREFIX = re.compile(r"[0-9a-zA-Z]+")


class IndexSpec(BaseModel):
    corpus: str
    chunker: TokenChunkerConfig = TokenChunkerConfig()
    retriever: Bm25Config = Bm25Config()


class IndexRecord(BaseModel):
    id: str
    spec: IndexSpec
    corpus_fingerprint: str
    guideline_keys: list[str]
    chunk_count: int
    created_at: datetime


class IndexPlan(BaseModel):
    index_id: str
    exists: bool
    corpus_fingerprint: str


class BuildStatus(StrEnum):
    BUILT = "built"
    EXISTS = "exists"


class BuildResult(BaseModel):
    status: BuildStatus
    index: IndexRecord


class SearchResult(BaseModel):
    hit: Hit
    chunk: Chunk


class IndexStore:
    def __init__(self, workspace: Workspace):
        self._root = workspace.indexes_dir
        self._guidelines = GuidelineStore(workspace)
        self._corpora = CorpusStore(workspace)

    def plan(self, spec: IndexSpec) -> IndexPlan:
        TokenChunker(spec.chunker)
        fingerprint = self._corpora.fingerprint(spec.corpus)
        index_id = stable_hash({"spec": spec.model_dump(), "corpus": fingerprint})
        exists = (self._root / index_id / _RECORD).is_file()
        return IndexPlan(index_id=index_id, exists=exists, corpus_fingerprint=fingerprint)

    def build(self, spec: IndexSpec) -> BuildResult:
        plan = self.plan(spec)
        index_id, fingerprint = plan.index_id, plan.corpus_fingerprint
        if plan.exists:
            return BuildResult(status=BuildStatus.EXISTS, index=self.get(index_id))
        target = self._root / index_id
        keys = self._corpora.get(spec.corpus).members
        chunker = TokenChunker(spec.chunker)
        chunks = [
            chunk for key in keys for chunk in chunker.chunk(key, self._guidelines.document(key))
        ]
        record = IndexRecord(
            id=index_id,
            spec=spec,
            corpus_fingerprint=fingerprint,
            guideline_keys=keys,
            chunk_count=len(chunks),
            created_at=datetime.now(UTC),
        )
        self._root.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(dir=self._root, prefix=f".{index_id}."))
        try:
            write_jsonl(staging / _CHUNKS, chunks)
            Bm25Retriever.build(chunks, spec.retriever).save(staging / _RETRIEVER)
            write_model(staging / _RECORD, record)
            shutil.rmtree(target, ignore_errors=True)
            staging.rename(target)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        return BuildResult(status=BuildStatus.BUILT, index=record)

    def resolve(self, id_or_prefix: str) -> str:
        if not _ID_PREFIX.fullmatch(id_or_prefix):
            raise InvalidInputError(f"Invalid index id '{id_or_prefix}'")
        matches = [p.parent.name for p in self._root.glob(f"{id_or_prefix}*/{_RECORD}")]
        if not matches:
            raise NotFoundError(f"Unknown index '{id_or_prefix}'")
        if len(matches) > 1:
            raise InvalidInputError(
                f"Index prefix '{id_or_prefix}' is ambiguous: {', '.join(sorted(matches))}"
            )
        return matches[0]

    def get(self, id_or_prefix: str) -> IndexRecord:
        return read_model(self._root / self.resolve(id_or_prefix) / _RECORD, IndexRecord)

    def all(self) -> list[IndexRecord]:
        records = [read_model(path, IndexRecord) for path in self._root.glob(f"*/{_RECORD}")]
        return sorted(records, key=lambda record: record.created_at)

    def chunks(self, id_or_prefix: str) -> list[Chunk]:
        return list(read_jsonl(self._root / self.resolve(id_or_prefix) / _CHUNKS, Chunk))

    def open(self, id_or_prefix: str) -> "OpenIndex":
        record = self.get(id_or_prefix)
        chunks = {chunk.id: chunk for chunk in self.chunks(record.id)}
        retriever = Bm25Retriever.load(
            self._root / record.id / _RETRIEVER, list(chunks), record.spec.retriever
        )
        return OpenIndex(record, chunks, retriever)

    def search(self, id_or_prefix: str, query: str, top_k: int) -> list[SearchResult]:
        return self.open(id_or_prefix).search(query, top_k)


class OpenIndex:
    def __init__(self, record: IndexRecord, chunks: dict[str, Chunk], retriever: Bm25Retriever):
        self.record = record
        self._chunks = chunks
        self._retriever = retriever

    def chunk(self, chunk_id: str) -> Chunk:
        if chunk_id not in self._chunks:
            raise NotFoundError(f"Chunk '{chunk_id}' is not in index {self.record.id}")
        return self._chunks[chunk_id]

    def search(self, query: str, top_k: int) -> list[SearchResult]:
        return [
            SearchResult(hit=hit, chunk=self._chunks[hit.chunk_id])
            for hit in self._retriever.search(query, top_k)
        ]
