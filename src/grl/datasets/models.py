from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class McqFormat(BaseModel):
    model_config = ConfigDict(frozen=True)

    options: dict[str, str]
    answer: str
    abstain_label: str | None = None

    @model_validator(mode="after")
    def _check_labels(self) -> McqFormat:
        if self.answer not in self.options:
            raise ValueError(f"answer '{self.answer}' is not one of {sorted(self.options)}")
        if self.abstain_label is not None and self.abstain_label not in self.options:
            raise ValueError(f"abstain label '{self.abstain_label}' is not an option")
        return self


class Evidence(BaseModel):
    model_config = ConfigDict(frozen=True)

    excerpt: str
    page: int | None = None


class Item(BaseModel):
    id: str = Field(min_length=1)
    guideline_key: str | None = None
    question: str
    formats: dict[str, McqFormat] = Field(default_factory=dict)
    answerable: bool = True
    reference_answer: str | None = None
    gold_evidence: list[Evidence] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def format(self, name: str) -> McqFormat:
        if name not in self.formats:
            raise KeyError(f"Item {self.id} has no '{name}' format; has {sorted(self.formats)}")
        return self.formats[name]


class DatasetInfo(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]*$")
    source_format: str
    trainable: bool
    item_count: int
    sources: dict[str, str]
    created_at: datetime


class Splits(BaseModel):
    dev_fraction: float
    seed: int
    stratify_by: str | None
    assignments: dict[str, str]

    @property
    def counts(self) -> dict[str, int]:
        values = list(self.assignments.values())
        return {"dev": values.count("dev"), "test": values.count("test")}
