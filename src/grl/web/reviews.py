from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from grl.review.models import (
    Agreement,
    Rating,
    RatingRecord,
    ReviewProgress,
    ReviewSet,
    ReviewTask,
    TaskView,
)
from grl.review.store import ReviewStore
from grl.web.context import WebContext, get_context

router = APIRouter(prefix="/api")
Context = Annotated[WebContext, Depends(get_context)]


class NewReviewSet(BaseModel):
    run_id: str
    name: str
    sample: int = Field(default=50, ge=1)
    seed: int = 7
    overlap: float = Field(default=0.2, ge=0, le=1)
    conditions: list[str] | None = None
    models: list[str] | None = None


@router.get("/review-sets")
def review_sets(context: Context) -> list[ReviewSet]:
    return ReviewStore(context.workspace).all()


@router.post("/review-sets", status_code=201)
def create_review_set(body: NewReviewSet, context: Context) -> ReviewSet:
    return ReviewStore(context.workspace).create(**body.model_dump())


@router.get("/review-sets/{review_id}")
def review_set(review_id: str, context: Context) -> ReviewSet:
    return ReviewStore(context.workspace).get(review_id)


@router.get("/review-sets/{review_id}/next")
def next_task(review_id: str, reviewer: str, context: Context) -> ReviewTask | None:
    return ReviewStore(context.workspace).next_task(review_id, reviewer)


@router.get("/review-sets/{review_id}/progress")
def progress(review_id: str, context: Context) -> ReviewProgress:
    return ReviewStore(context.workspace).progress(review_id)


@router.get("/review-sets/{review_id}/agreement")
def agreement(review_id: str, context: Context) -> Agreement:
    return ReviewStore(context.workspace).agreement(review_id)


@router.get("/review-tasks/{task_id}")
def task_view(task_id: str, context: Context) -> TaskView:
    return ReviewStore(context.workspace).view(task_id)


@router.put("/review-tasks/{task_id}/ratings/{reviewer}")
def rate(task_id: str, reviewer: str, rating: Rating, context: Context) -> RatingRecord:
    return ReviewStore(context.workspace).rate(task_id, reviewer, rating)
