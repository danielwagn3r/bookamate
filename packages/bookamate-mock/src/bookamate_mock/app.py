"""The mock's FastAPI app.

Responses follow the upstream bookamat docs (``docs/bookamat-api/upstream/latest/``) and
the deviations in ``docs/bookamat-api/<resource>.md``, never the client's code.
Anything not mocked answers ``501 Not Implemented``, so a test fails loudly
instead of getting an invented answer.
"""

import re
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

API_PREFIX = "/api/v1"

# basics.html, "Authentifizierung": "Authorization: ApiKey username:apikey".
# Any non-empty username and key are accepted; the data is synthetic.
_API_KEY_AUTH = re.compile(r"ApiKey [^\s:]+:\S+")


class MockState:
    """In-memory state of the mocked resources, reset before each test."""

    def reset(self) -> None:
        """Return every mocked resource to its initial data."""


def create_app() -> FastAPI:
    """Build a fresh mock app with its own state."""
    app = FastAPI(title="bookamate-mock", docs_url="/docs", redoc_url=None)
    app.state.mock = MockState()

    @app.middleware("http")
    async def require_api_key(  # pyright: ignore[reportUnusedFunction]
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path.startswith(API_PREFIX) and not _API_KEY_AUTH.fullmatch(
            request.headers.get("authorization", "")
        ):
            # bookamat documents 401 but not its body; this mirrors the DRF shape
            # its validation errors use. Record the real body once verified.
            return JSONResponse(
                {"detail": "Authentication credentials were not provided."}, status_code=401
            )
        return await call_next(request)

    # Replace FastAPI's 422 with bookamat's documented 400 and field-keyed body.
    @app.exception_handler(RequestValidationError)
    async def validation_error(  # pyright: ignore[reportUnusedFunction]
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors: dict[str, list[str]] = {}
        for error in exc.errors():
            location = [str(part) for part in error.get("loc", ()) if part != "body"]
            field = location[-1] if location else "non_field_errors"
            errors.setdefault(field, []).append(str(error.get("msg", "Invalid value.")))
        return JSONResponse(errors, status_code=400)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(  # pyright: ignore[reportUnusedFunction]
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        if exc.status_code == 404 and request.url.path.startswith(API_PREFIX):
            return _not_mocked(request)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    return app


def _not_mocked(request: Request) -> JSONResponse:
    return JSONResponse(
        {"detail": f"not mocked: {request.method} {request.url.path}"}, status_code=501
    )
