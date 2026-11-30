"""The mock's FastAPI app.

Responses follow the upstream bookamat docs (``docs/bookamat-api/upstream/latest/``) and
the deviations in ``docs/bookamat-api/<resource>.md``, never the client's code.
Anything not mocked answers ``501 Not Implemented``, so a test fails loudly
instead of getting an invented answer.
"""

import re
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

API_PREFIX = "/api/v1"

# basics.html, "Authentifizierung": "Authorization: ApiKey username:apikey".
# Any non-empty username and key are accepted; the data is synthetic.
_API_KEY_AUTH = re.compile(r"ApiKey [^\s:]+:\S+")


# user.html, "Accounts": the upstream example's shape, newest year first, with
# synthetic ids and years.
_ACCOUNTS: list[dict[str, Any]] = [
    {"id": 100, "country": "Österreich", "year": 2026, "url": "/at/2026/"},
    {"id": 101, "country": "Österreich", "year": 2025, "url": "/at/2025/"},
    {"id": 102, "country": "Österreich", "year": 2024, "url": "/at/2024/"},
]


class MockState:
    """In-memory state of the mocked resources, reset before each test."""

    def __init__(self) -> None:
        self.accounts: list[dict[str, Any]] = []
        self.next_error: JSONResponse | None = None
        self.reset()

    def reset(self) -> None:
        """Return every mocked resource to its initial data."""
        self.accounts = [dict(account) for account in _ACCOUNTS]
        self.next_error = None

    def fail_next(
        self, status_code: int, body: dict[str, Any], headers: dict[str, str] | None = None
    ) -> None:
        """Answer the next authenticated API request with this error instead.

        For errors the mock can't produce on its own (a reached limit, a server
        error). Pass status codes and bodies the upstream docs give, so tests
        don't rest on invented answers.
        """
        self.next_error = JSONResponse(body, status_code=status_code, headers=headers)


def _page(results: list[dict[str, Any]]) -> dict[str, Any]:
    """A list response in one page (basics.html, "Pagination")."""
    return {"count": len(results), "next": None, "previous": None, "results": results}


def create_app() -> FastAPI:
    """Build a fresh mock app with its own state."""
    app = FastAPI(title="bookamate-mock", docs_url="/docs", redoc_url=None)
    state = MockState()
    app.state.mock = state

    @app.middleware("http")
    async def require_api_key(  # pyright: ignore[reportUnusedFunction]
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path.startswith(API_PREFIX) and not _API_KEY_AUTH.fullmatch(
            request.headers.get("authorization", "")
        ):
            # bookamat documents 401, but answers 403 (docs/bookamat-api/basics.md,
            # verified for a missing header; a malformed one is assumed to match).
            # A wrong key can't occur here: the mock accepts any credentials.
            return JSONResponse({"detail": "Anmeldedaten fehlen."}, status_code=403)
        if request.url.path.startswith(API_PREFIX) and state.next_error is not None:
            error, state.next_error = state.next_error, None
            return error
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

    # user.html, "Accounts": the one endpoint without the <country>/<year>/ prefix.
    @app.get(f"{API_PREFIX}/user/accounts/")
    async def list_accounts() -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return JSONResponse(_page(state.accounts))

    return app


def _not_mocked(request: Request) -> JSONResponse:
    return JSONResponse(
        {"detail": f"not mocked: {request.method} {request.url.path}"}, status_code=501
    )
