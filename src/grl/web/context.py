from dataclasses import dataclass

from fastapi import Request

from grl.experiments.ask import Asker
from grl.translation.translator import Translator
from grl.workspace import Workspace


@dataclass(frozen=True)
class WebContext:
    workspace: Workspace
    asker: Asker
    translator: Translator


def get_context(request: Request) -> WebContext:
    return request.app.state.context
