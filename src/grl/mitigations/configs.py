import typing
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class RerankConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Literal["rerank"] = "rerank"
    model: str = "BAAI/bge-reranker-v2-m3"
    keep: int = Field(default=5, ge=1)


class NliFilterConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Literal["nli_filter"] = "nli_filter"
    model: str = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
    hypothesis: str = "Der Text beantwortet die Frage: {question}"
    threshold: float = Field(default=0.5, ge=0, le=1)
    min_keep: int = Field(default=0, ge=0)


class AbstentionConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Literal["abstention"] = "abstention"
    mode: Literal["instruction", "threshold"] = "instruction"
    threshold: float = Field(default=0.5, ge=0, le=1)
    flawed_premise: bool = False


class CitationConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Literal["citation"] = "citation"


class CompressionConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Literal["compression"] = "compression"
    model: str | None = None
    prompt: str = "compress_de_v1"


MitigationConfig = Annotated[
    RerankConfig | NliFilterConfig | AbstentionConfig | CitationConfig | CompressionConfig,
    Field(discriminator="name"),
]


def describe_mitigations() -> list[dict]:
    configs = typing.get_args(typing.get_args(MitigationConfig)[0])
    described = []
    for config in configs:
        fields = {
            name: {"type": str(field.annotation), "default": field.default}
            for name, field in config.model_fields.items()
            if name != "name"
        }
        described.append({"name": config.model_fields["name"].default, "settings": fields})
    return described
