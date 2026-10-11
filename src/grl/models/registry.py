from __future__ import annotations

import ipaddress
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from grl.errors import InvalidInputError, NotFoundError
from grl.hashing import stable_hash
from grl.workspace import Workspace

_LOCAL_SUFFIXES = (".local", ".internal", ".lan", ".localhost")
_RUNTIME_FIELDS = {"name", "base_url", "api_key_env", "concurrency", "timeout_s", "max_retries"}
_TAG_FIELDS = {"tier", "family", "locality"}


class Decoding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    temperature: float = 0.0
    top_p: float = 1.0
    seed: int | None = 7
    max_tokens: int = 512


def _is_private_host(host: str) -> bool:
    if host == "localhost" or host.endswith(_LOCAL_SUFFIXES) or "." not in host:
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_private or address.is_loopback


class ModelSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    base_url: str
    model: str
    locality: Literal["local", "cloud"] = "local"
    api_key_env: str | None = None
    tier: str | None = None
    family: str | None = None
    params_b: float | None = None
    hf_repo: str | None = None
    hf_revision: str | None = None
    quantization: str | None = None
    runtime: str | None = None
    context_window: int | None = None
    decoding: Decoding = Decoding()
    extra_body: dict[str, Any] = Field(default_factory=dict)
    concurrency: int = Field(default=1, ge=1)
    timeout_s: float = Field(default=600, gt=0)
    max_retries: int = Field(default=2, ge=0)

    @model_validator(mode="after")
    def _check_locality(self) -> ModelSpec:
        host = urlparse(self.base_url).hostname
        if host is None:
            raise ValueError(f"base_url '{self.base_url}' has no host")
        if self.locality == "local" and not _is_private_host(host):
            raise ValueError(
                f"{self.name}: {host} is not a local or private address; set locality: cloud"
            )
        return self

    @property
    def fingerprint(self) -> str:
        return stable_hash(self.model_dump(exclude=_RUNTIME_FIELDS))


class ModelRegistry:
    def __init__(self, workspace: Workspace):
        self._path = workspace.root / "models.yaml"

    def _load(self) -> dict[str, ModelSpec]:
        if not self._path.is_file():
            return {}
        return _parse(yaml.safe_load(self._path.read_text(encoding="utf-8")), self._path)

    def all(self) -> list[ModelSpec]:
        return sorted(self._load().values(), key=lambda spec: spec.name)

    def get(self, name: str) -> ModelSpec:
        models = self._load()
        if name not in models:
            raise NotFoundError(f"Unknown model '{name}'")
        return models[name]

    def add(self, source: Path) -> list[ModelSpec]:
        try:
            data = yaml.safe_load(source.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as error:
            raise InvalidInputError(f"Cannot read {source}: {error}") from error
        added = _parse(data, source)
        models = {**self._load(), **added}
        content = {
            name: spec.model_dump(exclude={"name"}, exclude_defaults=True)
            for name, spec in sorted(models.items())
        }
        self._path.write_text(yaml.safe_dump(content, sort_keys=False, allow_unicode=True))
        return sorted(added.values(), key=lambda spec: spec.name)

    def select(self, selectors: list[str]) -> list[ModelSpec]:
        models = self._load()
        chosen: dict[str, ModelSpec] = {}
        for selector in selectors:
            matches = _match(selector, models)
            if not matches:
                raise NotFoundError(f"No model matches '{selector}'")
            chosen.update((spec.name, spec) for spec in matches if spec.name not in chosen)
        return list(chosen.values())


def _match(selector: str, models: dict[str, ModelSpec]) -> list[ModelSpec]:
    if "=" not in selector:
        return [models[selector]] if selector in models else []
    field, value = selector.split("=", 1)
    if field not in _TAG_FIELDS:
        raise InvalidInputError(
            f"Can select models by {', '.join(sorted(_TAG_FIELDS))}; got '{field}'"
        )
    return [spec for name, spec in sorted(models.items()) if getattr(spec, field) == value]


def _parse(data: object, source: Path) -> dict[str, ModelSpec]:
    if not isinstance(data, dict):
        raise InvalidInputError(f"{source} must map model names to settings")
    try:
        return {
            str(name): ModelSpec.model_validate({**(fields or {}), "name": str(name)})
            for name, fields in data.items()
        }
    except (ValidationError, TypeError) as error:
        raise InvalidInputError(f"Invalid model settings in {source}: {error}") from error
