from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from grl.errors import InvalidInputError
from grl.mitigations.configs import MitigationConfig


class HistoryConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    turns: int = Field(ge=1)
    source: Literal["same_guideline", "any"] = "same_guideline"
    query: Literal["question", "history"] = "question"


class Condition(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    context: Literal["none", "search", "oracle"] = "none"
    index: str | None = None
    top_k: int = Field(default=5, ge=1)
    pad: bool = False
    format: str = "mcq4"
    prompt: str = "mcq_de_direct_v1"
    mitigations: list[MitigationConfig] = Field(default_factory=list)
    history: HistoryConfig | None = None


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    dataset: str
    split: Literal["dev", "test", "all"] = "test"
    indexes: dict[str, str] = Field(default_factory=dict)
    models: list[str] = Field(min_length=1)
    conditions: dict[str, Condition] = Field(min_length=1)
    allow_cloud: bool = False

    @model_validator(mode="after")
    def _check_indexes(self) -> ExperimentConfig:
        for name, condition in self.conditions.items():
            if condition.pad and condition.context != "oracle":
                raise ValueError(f"condition {name} sets pad, which only applies to oracle context")
            if condition.context != "none" and condition.index not in self.indexes:
                raise ValueError(
                    f"condition {name} uses context '{condition.context}', so its index must be "
                    f"one of the experiment's indexes: {sorted(self.indexes) or 'none declared'}"
                )
        return self


def load_experiment(path: Path) -> ExperimentConfig:
    try:
        return ExperimentConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except OSError as error:
        raise InvalidInputError(f"Cannot read {path}: {error}") from error
    except (yaml.YAMLError, ValidationError) as error:
        raise InvalidInputError(f"Invalid experiment {path}: {error}") from error
