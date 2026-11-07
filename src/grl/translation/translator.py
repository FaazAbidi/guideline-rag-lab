import json
import re
from collections import Counter
from collections.abc import Callable

from pydantic import BaseModel

from grl.database import connect
from grl.errors import InvalidInputError
from grl.hashing import stable_hash
from grl.models.client import ChatClient
from grl.models.registry import ModelRegistry, ModelSpec
from grl.pipeline.prompts import PromptLibrary
from grl.workspace import Workspace

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_SPACES = re.compile(r" {2,}")
_RULE = re.compile(r"-{3,}")
_WORD = re.compile(r"[a-zäöüß]+")
_GERMAN = frozenset(
    "der die das und ist nicht mit für sich auf bei soll sollen werden wird eine einer oder auch "
    "nach ich du wir ihr sie es dem den des zu von aus über unter wenn dass sind kann".split()
)
_TAGS = re.compile(r"</?source>")
_PART_LIMIT = 1200
_MAX_TOKENS = 4096


class Translation(BaseModel):
    text: str
    model: str
    numbers_ok: bool
    translated: bool
    truncated: bool
    cached: bool


def _compact_table(paragraph: str) -> str:
    return "\n".join(
        _RULE.sub("---", _SPACES.sub(" ", line)) if line.lstrip().startswith("|") else line
        for line in paragraph.split("\n")
    )


def split_for_translation(text: str, limit: int = _PART_LIMIT) -> list[str]:
    parts: list[str] = []
    for paragraph in (_compact_table(p) for p in text.split("\n\n") if p.strip()):
        if parts and len(parts[-1]) + 2 + len(paragraph) <= limit:
            parts[-1] = f"{parts[-1]}\n\n{paragraph}"
        else:
            parts.append(paragraph)
    return parts


def looks_german(text: str) -> bool:
    words = _WORD.findall(text.lower())
    hits = sum(word in _GERMAN for word in words)
    return hits >= 3 and hits / max(len(words), 1) >= 0.15


def numbers_preserved(source: str, translation: str) -> bool:
    def numbers(text: str) -> Counter[str]:
        return Counter(match.replace(",", ".") for match in _NUMBER.findall(text))

    return not numbers(source) - numbers(translation)


class Translator:
    def __init__(
        self,
        workspace: Workspace,
        client_factory: Callable[[ModelSpec], ChatClient] = ChatClient,
        prompt: str = "translate_de_en_v2",
    ):
        self._workspace = workspace
        self._client_factory = client_factory
        self._template = PromptLibrary().get(prompt)

    def _spec(self) -> ModelSpec:
        name = self._workspace.settings.translation_model
        if name is None:
            raise InvalidInputError("Set translation_model in grl.yaml to a registered model name")
        spec = ModelRegistry(self._workspace).get(name)
        if spec.locality == "cloud" and not self._workspace.settings.allow_cloud:
            raise InvalidInputError(f"{name} runs in the cloud; set allow_cloud: true in grl.yaml")
        return spec

    def _cached(self, key: str) -> dict | None:
        with connect(self._workspace) as db:
            row = db.execute("SELECT record FROM translations WHERE key = ?", (key,)).fetchone()
        return json.loads(row["record"]) if row else None

    def _store(self, key: str, record: dict) -> None:
        with connect(self._workspace) as db:
            db.execute(
                "INSERT OR REPLACE INTO translations VALUES (?, ?)", (key, json.dumps(record))
            )

    def _part(self, part: str, spec: ModelSpec, client: ChatClient) -> tuple[dict, bool]:
        key = stable_hash([spec.fingerprint, self._template.hash, part])
        cached = self._cached(key)
        if cached is not None:
            return cached, True
        completion = client.complete(
            self._template.render_with({"text": part}), max_tokens=_MAX_TOKENS
        )
        record = {
            "text": _TAGS.sub("", completion.text).strip(),
            "truncated": completion.finish_reason == "length",
        }
        self._store(key, record)
        return record, False

    def translate(self, texts: list[str]) -> list[Translation]:
        spec = self._spec()
        client = self._client_factory(spec)
        results = []
        for text in texts:
            parts = [self._part(part, spec, client) for part in split_for_translation(text)]
            translated = "\n\n".join(record["text"] for record, _ in parts)
            results.append(
                Translation(
                    text=translated,
                    model=spec.name,
                    numbers_ok=numbers_preserved(text, translated),
                    translated=not looks_german(translated),
                    truncated=any(record["truncated"] for record, _ in parts),
                    cached=all(cached for _, cached in parts),
                )
            )
        return results
