from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from grl.errors import ConflictError, GrlError, InvalidInputError, ModelError, NotFoundError

_STATUS = {NotFoundError: 404, InvalidInputError: 422, ConflictError: 409, ModelError: 502}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(GrlError)
    async def handle(request: Request, error: GrlError) -> JSONResponse:
        status = next((code for kind, code in _STATUS.items() if isinstance(error, kind)), 500)
        return JSONResponse(
            status_code=status, content={"error": {"code": error.code, "message": error.message}}
        )
