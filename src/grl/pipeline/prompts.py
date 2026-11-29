from functools import cached_property
from importlib.resources import files
from typing import Any, Literal

import yaml
from jinja2 import Environment, StrictUndefined
from pydantic import BaseModel

from grl.chunking import Chunk
from grl.errors import NotFoundError
from grl.hashing import stable_hash
from grl.models.client import Message

_ENVIRONMENT = Environment(undefined=StrictUndefined, autoescape=False)


class PromptTemplate(BaseModel):
    name: str
    kind: Literal["mcq", "open", "judge", "translate"] = "mcq"
    system: str
    user: str

    @cached_property
    def hash(self) -> str:
        return stable_hash({"system": self.system, "user": self.user})

    def render(
        self,
        question: str,
        options: dict[str, str],
        passages: list[Chunk],
        history: list[Message] | None = None,
    ) -> list[Message]:
        context = {
            "question": question,
            "options": options,
            "passages": [
                {
                    "guideline_key": chunk.guideline_key,
                    "pages": str(chunk.page_start)
                    if chunk.page_start == chunk.page_end
                    else f"{chunk.page_start}–{chunk.page_end}",
                    "text": chunk.text,
                }
                for chunk in passages
            ],
        }
        system, user = self.render_with(context)
        return [system, *(history or []), user]

    def render_with(self, context: dict[str, Any]) -> list[Message]:
        return [
            Message(role="system", content=_ENVIRONMENT.from_string(self.system).render(context)),
            Message(role="user", content=_ENVIRONMENT.from_string(self.user).render(context)),
        ]


class PromptLibrary:
    def __init__(self):
        self._root = files("grl.prompts")

    def names(self) -> list[str]:
        return sorted(
            entry.name.removesuffix(".yaml")
            for entry in self._root.iterdir()
            if entry.name.endswith(".yaml")
        )

    def get(self, name: str) -> PromptTemplate:
        resource = self._root / f"{name}.yaml"
        if not resource.is_file():
            raise NotFoundError(f"Unknown prompt '{name}'; available: {', '.join(self.names())}")
        return PromptTemplate(name=name, **yaml.safe_load(resource.read_text(encoding="utf-8")))
