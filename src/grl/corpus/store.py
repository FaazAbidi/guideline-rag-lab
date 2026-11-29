import shutil
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, TypeAdapter

from grl.corpus.extraction import Extractor
from grl.corpus.models import (
    ExtractedDocument,
    ExtractionStats,
    FigureText,
    Guideline,
    GuidelineMeta,
)
from grl.errors import ConflictError, NotFoundError
from grl.hashing import sha256_file, stable_hash
from grl.storage import read_model, write_model
from grl.workspace import Workspace

_RECORD = "guideline.json"
_DOCUMENT = "document.json"
_SOURCE = "source.pdf"


class ImportStatus(StrEnum):
    IMPORTED = "imported"
    UNCHANGED = "unchanged"
    REEXTRACTED = "reextracted"
    METADATA_UPDATED = "metadata_updated"


class PlannedAction(StrEnum):
    IMPORT = "import"
    SKIP = "skip"
    REEXTRACT = "reextract"
    UPDATE_METADATA = "update_metadata"


class ImportResult(BaseModel):
    status: ImportStatus
    guideline: Guideline


@lru_cache(maxsize=64)
def _document_stats(path: Path, modified: float) -> ExtractionStats:
    return read_model(path, ExtractedDocument).stats()


class GuidelineStore:
    def __init__(self, workspace: Workspace):
        self._root = workspace.guidelines_dir

    def directory(self, key: str) -> Path:
        return self._root / key

    def find(self, key: str) -> Guideline | None:
        path = self.directory(key) / _RECORD
        return read_model(path, Guideline) if path.is_file() else None

    def get(self, key: str) -> Guideline:
        guideline = self.find(key)
        if guideline is None:
            raise NotFoundError(f"Unknown guideline '{key}'")
        return guideline

    def exists(self, key: str) -> bool:
        return (self.directory(key) / _RECORD).is_file()

    def all(self) -> list[Guideline]:
        return [read_model(path, Guideline) for path in sorted(self._root.glob(f"*/{_RECORD}"))]

    def document(self, key: str) -> ExtractedDocument:
        self.get(key)
        return read_model(self.directory(key) / _DOCUMENT, ExtractedDocument)

    def figures(self, key: str, name: str) -> list[FigureText]:
        path = self.directory(key) / f"figures-{name}.json"
        if not path.is_file():
            return []
        return TypeAdapter(list[FigureText]).validate_json(path.read_bytes())

    def stats(self, key: str) -> ExtractionStats:
        self.get(key)
        path = self.directory(key) / _DOCUMENT
        return _document_stats(path, path.stat().st_mtime)

    def save(self, guideline: Guideline, document: ExtractedDocument) -> None:
        write_model(self.directory(guideline.key) / _DOCUMENT, document)
        self.save_record(guideline)

    def save_record(self, guideline: Guideline) -> None:
        write_model(self.directory(guideline.key) / _RECORD, guideline)


class GuidelineImporter:
    def __init__(self, store: GuidelineStore, extractor: Extractor):
        self._store = store
        self._extractor = extractor

    def plan(self, source: Path, meta: GuidelineMeta) -> PlannedAction:
        return self._plan(source, meta)[0]

    def _plan(
        self, source: Path, meta: GuidelineMeta
    ) -> tuple[PlannedAction, str, Guideline | None]:
        if not source.is_file():
            raise NotFoundError(f"File not found: {source}")
        sha = sha256_file(source)
        existing = self._store.find(meta.key)
        if existing is None:
            return PlannedAction.IMPORT, sha, None
        if existing.sha256 != sha:
            raise ConflictError(
                f"{meta.key} already exists with a different file (sha256 {existing.sha256[:12]}); "
                "import it under a new version"
            )
        if existing.extractor == self._extractor.info:
            action = PlannedAction.SKIP if existing.meta == meta else PlannedAction.UPDATE_METADATA
            return action, sha, existing
        return PlannedAction.REEXTRACT, sha, existing

    def add(self, source: Path, meta: GuidelineMeta) -> ImportResult:
        action, sha, existing = self._plan(source, meta)
        if action == PlannedAction.SKIP and existing is not None:
            return ImportResult(status=ImportStatus.UNCHANGED, guideline=existing)
        if action == PlannedAction.UPDATE_METADATA and existing is not None:
            guideline = existing.model_copy(update={"meta": meta})
            self._store.save_record(guideline)
            return ImportResult(status=ImportStatus.METADATA_UPDATED, guideline=guideline)
        directory = self._store.directory(meta.key)
        directory.mkdir(parents=True, exist_ok=True)
        stored_source = directory / _SOURCE
        if action == PlannedAction.IMPORT:
            shutil.copyfile(source, stored_source)
        document = self._extractor.extract(stored_source)
        guideline = Guideline(
            meta=meta,
            sha256=sha,
            source_name=source.name,
            extractor=document.extractor,
            page_count=document.page_count,
            element_count=len(document.elements),
        )
        self._store.save(guideline, document)
        status = (
            ImportStatus.IMPORTED if action == PlannedAction.IMPORT else ImportStatus.REEXTRACTED
        )
        return ImportResult(status=status, guideline=guideline)


class Corpus(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]*$")
    members: list[str] = Field(default_factory=list)


class CorpusStore:
    def __init__(self, workspace: Workspace):
        self._root = workspace.corpora_dir
        self._guidelines = GuidelineStore(workspace)

    def _path(self, name: str) -> Path:
        return self._root / f"{name}.json"

    def add_members(self, name: str, keys: list[str]) -> Corpus:
        missing = [key for key in keys if not self._guidelines.exists(key)]
        if missing:
            raise NotFoundError(f"Unknown guidelines: {', '.join(missing)}")
        path = self._path(name)
        corpus = read_model(path, Corpus) if path.is_file() else Corpus(name=name)
        corpus.members = sorted({*corpus.members, *keys})
        write_model(path, corpus)
        return corpus

    def get(self, name: str) -> Corpus:
        path = self._path(name)
        if not path.is_file():
            raise NotFoundError(f"Unknown corpus '{name}'")
        return read_model(path, Corpus)

    def all(self) -> list[Corpus]:
        return [read_model(path, Corpus) for path in sorted(self._root.glob("*.json"))]

    def guidelines(self, name: str) -> list[Guideline]:
        return [self._guidelines.get(key) for key in self.get(name).members]

    def fingerprint(self, name: str) -> str:
        return stable_hash(
            [
                [guideline.key, guideline.sha256, guideline.extractor.model_dump()]
                for guideline in self.guidelines(name)
            ]
        )
