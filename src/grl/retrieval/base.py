from pydantic import BaseModel, ConfigDict


class Hit(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: str
    rank: int
    score: float
