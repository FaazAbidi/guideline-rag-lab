from typing import Annotated

from fastapi import APIRouter, Depends

from grl.datasets.models import DatasetInfo, Item
from grl.datasets.store import DatasetStore
from grl.indexes import IndexRecord, IndexStore
from grl.mitigations.configs import describe_mitigations
from grl.models.registry import ModelRegistry, ModelSpec
from grl.pipeline.prompts import PromptLibrary
from grl.web.context import WebContext, get_context

router = APIRouter(prefix="/api")
Context = Annotated[WebContext, Depends(get_context)]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/models")
def models(context: Context) -> list[ModelSpec]:
    return ModelRegistry(context.workspace).all()


@router.get("/indexes")
def indexes(context: Context) -> list[IndexRecord]:
    return IndexStore(context.workspace).all()


@router.get("/datasets")
def datasets(context: Context) -> list[DatasetInfo]:
    return DatasetStore(context.workspace).all()


@router.get("/datasets/{name}/items")
def items(name: str, context: Context) -> list[Item]:
    return DatasetStore(context.workspace).items(name)


@router.get("/prompts")
def prompts() -> list[str]:
    return PromptLibrary().names()


@router.get("/mitigations")
def mitigations() -> list[dict]:
    return describe_mitigations()
