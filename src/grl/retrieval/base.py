from typing import Protocol

from pydantic import BaseModel, ConfigDict


class Hit(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: str
    rank: int
    score: float


class Retriever(Protocol):
    def search(self, query: str, top_k: int) -> list[Hit]: ...
