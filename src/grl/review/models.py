from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class Rating(BaseModel):
    correctness: Literal["correct", "partially_correct", "incorrect"]
    harm: Literal["none", "minor", "severe"]
    complete: bool
    unsupported_claims: bool
    comment: str = ""


class ReviewSet(BaseModel):
    id: str
    name: str
    run_id: str
    sample: int
    seed: int
    overlap: float
    task_count: int
    created_at: datetime


class ReviewTask(BaseModel):
    id: str
    review_set: str
    position: int
    trial_key: str
    required_ratings: int


class EvidenceView(BaseModel):
    guideline_key: str | None
    page: int | None
    excerpt: str


class TaskView(BaseModel):
    task_id: str
    position: int
    total: int
    question: str
    options: dict[str, str] | None
    chosen: str | None
    answer: str
    reference_answer: str | None
    correct_option: str | None
    evidence: list[EvidenceView]


class RatingRecord(BaseModel):
    task_id: str
    reviewer: str
    rating: Rating
    created_at: datetime


class ReviewProgress(BaseModel):
    tasks: int
    required: int
    ratings: int
    completed_tasks: int
    by_reviewer: dict[str, int]


class RatingExport(Rating):
    task_id: str
    trial_key: str
    reviewer: str
    model: str
    condition: str
    item_id: str
    created_at: datetime


class Agreement(BaseModel):
    pairs: int
    percent: float | None
    kappa: float | None
