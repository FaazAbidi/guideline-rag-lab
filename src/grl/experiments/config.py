from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from grl.errors import InvalidInputError


class Condition(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    retriever: Literal["none", "bm25"] = "none"
    top_k: int = Field(default=5, ge=1)
    format: str = "mcq4"
    prompt: str = "mcq_de_direct_v1"


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    dataset: str
    split: Literal["dev", "test", "all"] = "test"
    index: str | None = None
    models: list[str] = Field(min_length=1)
    conditions: dict[str, Condition] = Field(min_length=1)
    allow_cloud: bool = False

    @model_validator(mode="after")
    def _check_index(self) -> ExperimentConfig:
        needs_index = [name for name, c in self.conditions.items() if c.retriever != "none"]
        if needs_index and self.index is None:
            raise ValueError(f"conditions {', '.join(needs_index)} retrieve, so set 'index'")
        return self


def load_experiment(path: Path) -> ExperimentConfig:
    try:
        return ExperimentConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except OSError as error:
        raise InvalidInputError(f"Cannot read {path}: {error}") from error
    except (yaml.YAMLError, ValidationError) as error:
        raise InvalidInputError(f"Invalid experiment {path}: {error}") from error
