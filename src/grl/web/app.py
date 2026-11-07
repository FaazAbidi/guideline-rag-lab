from fastapi import FastAPI

from grl import __version__
from grl.experiments.ask import Asker
from grl.experiments.runner import ClientFactory
from grl.indexes import IndexStore
from grl.models.client import ChatClient
from grl.translation.translator import Translator
from grl.web import analysis, catalog, reviews, runs, workspace_routes
from grl.web.context import WebContext
from grl.web.errors import register_error_handlers
from grl.workspace import Workspace


def create_app(
    workspace: Workspace,
    client_factory: ClientFactory = ChatClient,
    indexes: IndexStore | None = None,
) -> FastAPI:
    app = FastAPI(title="Guideline RAG Lab", version=__version__)
    app.state.context = WebContext(
        workspace=workspace,
        asker=Asker(workspace, client_factory, indexes),
        translator=Translator(workspace, client_factory),
    )
    register_error_handlers(app)
    for module in (catalog, workspace_routes, runs, analysis, reviews):
        app.include_router(module.router)
    return app
