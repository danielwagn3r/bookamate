"""The mock's FastAPI app.

Responses follow the upstream bookamat docs (``docs/bookamat-api/upstream/latest/``) and
the deviations in ``docs/bookamat-api/<resource>.md``, never the client's code.
Anything not mocked answers ``501 Not Implemented``, so a test fails loudly
instead of getting an invented answer.
"""

import asyncio
import re
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from bookamate_mock._attachments import BOOKING_ATTACHMENTS, INVENTORY_ATTACHMENTS, download
from bookamate_mock._bookings import BOOKING_TAGS, BOOKINGS, initial_bookings
from bookamate_mock._configuration import CONFIGURATION_MODELS, initial_configuration
from bookamate_mock._inventories import INVENTORIES, INVENTORY_TAGS, initial_inventories
from bookamate_mock._select import NotMocked, Selection, assignments, select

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

# user.txt, "Grundeinstellungen": the upstream example, one per package, with the
# package's id as a synthetic id.
_SETTING: dict[str, Any] = {
    "group": "1",
    "purchasetax": True,
    "purchasetax_range": "1",
    "accounting_method": "cash",
    "ic_report_range": "1",
    "tax_percent": "20.00",
    "deductibility_tax_percent": "100.00",
    "deductibility_amount_percent": "100.00",
}


# basics.txt, "Parallele Requests": one request per user at a time; a parallel one gets
# 429, a Retry-After header and this body. The docs give no Retry-After value;
# 1 second is an assumption.
_PARALLEL = (
    "Parallel requests are not allowed. Please wait for the response of your previous request."
)
_PARALLEL_RETRY_AFTER = "1"


# basics.txt, "Authentifizierung": only active, paid packages "ab 2015" are accessible.
_FIRST_YEAR = 2015


# docs/bookamat-api/bookings.md, "Pagination": 10 results per page without ``limit``;
# basics.txt, "Pagination": ``limit`` at most 100.
_PAGE_SIZE = 10
_MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class LoggedRequest:
    """One authenticated API request, as the mock received it."""

    method: str
    path: str
    """Relative to the API root, e.g. ``"user/accounts/"``."""
    params: dict[str, str]
    """The query parameters."""


class NoPackage(Exception):
    """A ``/<country>/<year>/`` URL the user has no Account for; see ``no_package``."""

    def __init__(self, year: int) -> None:
        super().__init__(year)
        self.year = year


class MockState:
    """In-memory state of the mocked resources, reset before each test."""

    def __init__(self) -> None:
        self.requests: list[LoggedRequest] = []
        self.accounts: list[dict[str, Any]] = []
        self.settings: dict[str, list[dict[str, Any]]] = {}
        self.bookings: dict[str, list[dict[str, Any]]] = {}
        self.inventories: dict[str, list[dict[str, Any]]] = {}
        self.configuration: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self.errors: deque[Response] = deque()
        self.delays: deque[float] = deque()
        self.in_flight: set[str] = set()
        self.reset()

    def reset(self, wait: float = 5.0) -> None:
        """Return every mocked resource to its initial data.

        Waits up to ``wait`` seconds for requests still in flight, e.g. one whose
        client gave up on a delayed answer, so they don't count as parallel to the
        next test's requests.
        """
        deadline = time.monotonic() + wait
        while self.in_flight and time.monotonic() < deadline:
            time.sleep(0.01)
        self.accounts = [dict(account) for account in _ACCOUNTS]
        self.settings = {
            account["url"]: [{"id": account["id"], **_SETTING}] for account in _ACCOUNTS
        }
        # Every status in one list per package, as bookamat keeps them; the lists
        # select by status. Only /at/2026/ has bookings.
        self.bookings = {account["url"]: [] for account in _ACCOUNTS}
        self.bookings["/at/2026/"] = initial_bookings()
        self.inventories = {account["url"]: [] for account in _ACCOUNTS}
        self.inventories["/at/2026/"] = initial_inventories()
        # Exemptions, predefined lists and preferences: the same in every package.
        self.configuration = {
            account["url"]: initial_configuration(account["id"]) for account in _ACCOUNTS
        }
        self.errors.clear()
        self.delays.clear()
        self.requests = []

    def fail_next(
        self, status_code: int, body: dict[str, Any] | str, headers: dict[str, str] | None = None
    ) -> None:
        """Answer the next authenticated API request with this error instead.

        For errors the mock can't produce on its own (a reached limit, a server
        error). Each call queues one error, answered in order, one per request.
        Pass status codes and bodies the upstream docs give, so tests don't rest on
        invented answers. A ``str`` body is sent as an HTML page, for an answer that
        isn't JSON.
        """
        response = HTMLResponse if isinstance(body, str) else JSONResponse
        self.errors.append(response(body, status_code=status_code, headers=headers))

    def delay_next(self, seconds: float) -> None:
        """Hold the answer to the next authenticated API request for ``seconds``.

        The request counts as in flight meanwhile, so another request of the same
        user answers ``429`` (basics.txt, "Parallele Requests"). Each call queues one
        delay, applied in order, one per request.
        """
        self.delays.append(seconds)

    def package(
        self, section: Literal["bookings", "inventories"], country: str, year: int
    ) -> list[dict[str, Any]]:
        """The bookings (every status) or inventories of the Account for ``country`` and ``year``.

        Raises:
            NoPackage: If the user has no Account for them.
        """
        store = self.bookings if section == "bookings" else self.inventories
        items = store.get(f"/{country}/{year}/")
        if items is None:
            raise NoPackage(year)
        return items

    def configuration_list(self, country: str, year: int, path: str) -> list[dict[str, Any]]:
        """The configuration list at ``path`` within the package, e.g. ``"preferences/tags/"``.

        Raises:
            NoPackage: If the user has no Account for ``country`` and ``year``.
        """
        package = self.configuration.get(f"/{country}/{year}/")
        if package is None:
            raise NoPackage(year)
        return package[path]

    def no_package(self, year: int) -> Response:
        """The answer for a ``/<country>/<year>/`` URL the user has no Account for.

        docs/bookamat-api/basics.md, "Packages without access": a year bookamat
        offers answers ``403`` "No active package.", any other year ``404`` "Not found.".
        Assumption: bookamat offers the years from 2015 to the newest Account's;
        the live checks don't show where the offered years end.
        """
        newest = max((account["year"] for account in self.accounts), default=_FIRST_YEAR)
        if _FIRST_YEAR <= year <= newest:
            return JSONResponse({"detail": "No active package."}, status_code=403)
        return JSONResponse({"detail": "Not found."}, status_code=404)


def _page(request: Request, results: list[dict[str, Any]]) -> Response:
    """One page of a list (basics.txt, "Pagination"; bookings.md, "Pagination").

    As bookamat answers, by Django REST Framework's ``PageNumberPagination``: ``page``
    numbers pages from 1, ``next`` and ``previous`` are absolute URLs, and a link to
    page 1 leaves ``page`` out.

    Assumptions, not seen live: a ``limit`` above 100 is cut to 100, an invalid one
    gives the default size; other query parameters (``limit``, filters) are kept in
    the links; a page past the end, or one that isn't a number from 1, answers
    ``404`` "Invalid page." (DRF's answers).
    """
    size = _int_or_none(request.query_params.get("limit"))
    size = _PAGE_SIZE if size is None or size < 1 else min(size, _MAX_PAGE_SIZE)
    number = _int_or_none(request.query_params.get("page", "1"))
    last = max(1, -(-len(results) // size))
    if number is None or not 1 <= number <= last:
        return JSONResponse({"detail": "Invalid page."}, status_code=404)
    start = (number - 1) * size
    return JSONResponse(
        {
            "count": len(results),
            "next": _page_link(request, number + 1) if number < last else None,
            "previous": _page_link(request, number - 1) if number > 1 else None,
            "results": results[start : start + size],
        }
    )


def _page_link(request: Request, number: int) -> str:
    """The request's absolute URL for page ``number``, without ``page`` for page 1."""
    if number == 1:
        return str(request.url.remove_query_params("page"))
    return str(request.url.include_query_params(page=number))


def _int_or_none(value: str | None) -> int | None:
    try:
        return None if value is None else int(value)
    except ValueError:
        return None


def create_app() -> FastAPI:
    """Build a fresh mock app with its own state."""
    app = FastAPI(title="bookamate-mock", docs_url="/docs", redoc_url=None)
    state = MockState()
    app.state.mock = state

    # Registered first, so it runs inside require_api_key: only authenticated
    # requests count, with a valid user.
    @app.middleware("http")
    async def one_request_per_user(  # pyright: ignore[reportUnusedFunction]
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Log the request, enforce "Parallele Requests", serve queued delays and errors."""
        if not request.url.path.startswith(API_PREFIX):
            return await call_next(request)
        user = request.headers["authorization"]
        state.requests.append(
            LoggedRequest(
                request.method,
                request.url.path.removeprefix(f"{API_PREFIX}/"),
                dict(request.query_params),
            )
        )
        if user in state.in_flight:
            return JSONResponse(
                {"detail": _PARALLEL},
                status_code=429,
                headers={"Retry-After": _PARALLEL_RETRY_AFTER},
            )
        state.in_flight.add(user)
        try:
            if state.delays:
                await asyncio.sleep(state.delays.popleft())
            if state.errors:
                return state.errors.popleft()
            return await call_next(request)
        finally:
            state.in_flight.discard(user)

    @app.middleware("http")
    async def require_api_key(  # pyright: ignore[reportUnusedFunction]
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path.startswith(API_PREFIX) and not _API_KEY_AUTH.fullmatch(
            request.headers.get("authorization", "")
        ):
            # A missing and a non-ApiKey header alike (docs/bookamat-api/basics.md,
            # "Rejected credentials").
            # A wrong key can't occur here: the mock accepts any credentials.
            return JSONResponse(
                {"detail": "Authentication credentials were not provided."}, status_code=403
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

    @app.exception_handler(NoPackage)
    async def no_package(  # pyright: ignore[reportUnusedFunction]
        request: Request, exc: NoPackage
    ) -> Response:
        return state.no_package(exc.year)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(  # pyright: ignore[reportUnusedFunction]
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        # 405: a method the mock doesn't serve on a path it serves with another.
        if exc.status_code in (404, 405) and request.url.path.startswith(API_PREFIX):
            return _not_mocked(request)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    # user.html, "Accounts": the one endpoint without the <country>/<year>/ prefix.
    @app.get(f"{API_PREFIX}/user/accounts/")
    async def list_accounts(request: Request) -> Response:  # pyright: ignore[reportUnusedFunction]
        return _page(request, state.accounts)

    # user.txt, "Accounts": /user/accounts/{id}/.
    @app.get(f"{API_PREFIX}/user/accounts/{{id}}/")
    async def get_account(id: int) -> Response:  # pyright: ignore[reportUnusedFunction]
        return _detail(state.accounts, id, "Account")

    # user.txt, "Grundeinstellungen".
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/user/settings/")
    async def list_settings(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        settings = state.settings.get(f"/{country}/{year}/")
        if settings is None:
            return state.no_package(year)
        return _page(request, settings)

    # user.txt, "Grundeinstellungen": /user/settings/{id}/.
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/user/settings/{{id}}/")
    async def get_setting(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        settings = state.settings.get(f"/{country}/{year}/")
        if settings is None:
            return state.no_package(year)
        return _detail(settings, id, "Setting")

    # Exemptions (user.txt), the predefined lists (configuration.txt) and the
    # preferences (one upstream page each): a list and a detail URL per path.
    for path, model in CONFIGURATION_MODELS.items():
        _add_configuration_list(app, state, path, model)

    # bookings.txt: the four lists by status, all with the same filters and ordering.
    for kind, status in (("", "1"), ("open/", "2"), ("deleted/", "3"), ("imported/", "4")):
        _add_booking_list(app, state, kind, status)

    # tags_bookings.txt, "Liste der Tags zu Buchungen". Registered before
    # /bookings/{id}/, so "tags" isn't taken for an id.
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/bookings/tags/")
    async def list_booking_tags(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        bookings = state.package("bookings", country, year)
        return _selected_page(request, assignments(bookings, "tags", "booking"), BOOKING_TAGS)

    # tags_bookings.txt, "Buchungstag Detail".
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/bookings/tags/{{id}}/")
    async def get_booking_tag(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        bookings = state.package("bookings", country, year)
        return _detail(assignments(bookings, "tags", "booking"), id, "BookingTag")

    # attachments_bookings.txt and attachments_inventories.txt: list, detail and
    # download. Registered before /bookings/{id}/ and /inventories/{id}/.
    _add_attachments(app, state, "bookings", "booking", "BookingAttachment", BOOKING_ATTACHMENTS)
    _add_attachments(
        app, state, "inventories", "inventory", "InventoryAttachment", INVENTORY_ATTACHMENTS
    )

    # bookings.txt, "Buchung Detail": a booking of any status.
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/bookings/{{id}}/")
    async def get_booking(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        bookings = state.package("bookings", country, year)
        return _detail(bookings, id, "Booking")

    # inventories.txt, "Liste der Anlagen".
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/inventories/")
    async def list_inventories(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        inventories = state.package("inventories", country, year)
        return _selected_page(request, inventories, INVENTORIES)

    # tags_inventories.txt, "Liste der Tags zu Anlagen". Registered before
    # /inventories/{id}/, so "tags" isn't taken for an id.
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/inventories/tags/")
    async def list_inventory_tags(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        inventories = state.package("inventories", country, year)
        return _selected_page(
            request, assignments(inventories, "tags", "inventory"), INVENTORY_TAGS
        )

    # tags_inventories.txt, "Anlagentag Detail".
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/inventories/tags/{{id}}/")
    async def get_inventory_tag(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        inventories = state.package("inventories", country, year)
        return _detail(assignments(inventories, "tags", "inventory"), id, "InventoryTag")

    # inventories.txt, "Anlage Detail".
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/inventories/{{id}}/")
    async def get_inventory(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        return _detail(state.package("inventories", country, year), id, "Inventory")

    return app


def _add_configuration_list(app: FastAPI, state: MockState, path: str, model: str) -> None:
    """Serve the list and detail URL of ``model``'s configuration list at ``path``."""

    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/{path}")
    async def list_configuration(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        return _page(request, state.configuration_list(country, year, path))

    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/{path}{{id}}/")
    async def get_configuration(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        return _detail(state.configuration_list(country, year, path), id, model)


def _add_attachments(
    app: FastAPI,
    state: MockState,
    section: Literal["bookings", "inventories"],
    owner: str,
    model: str,
    selection: Selection,
) -> None:
    """Serve ``/<section>/attachments/``, made from what the section's items list.

    Each attachment names its item's id as ``owner``; ``model`` is the attachments'
    model name in the ``404`` of an unknown id.
    """
    path = f"{API_PREFIX}/{{country}}/{{year}}/{section}/attachments/"

    def of_package(country: str, year: int) -> list[dict[str, Any]]:
        return assignments(state.package(section, country, year), "attachments", owner)

    @app.get(path)
    async def list_attachments(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        return _selected_page(request, of_package(country, year), selection)

    @app.get(f"{path}{{id}}/")
    async def get_attachment(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        return _detail(of_package(country, year), id, model)

    @app.get(f"{path}{{id}}/download/")
    async def download_attachment(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        return _detail([download(item) for item in of_package(country, year)], id, model)


def _add_booking_list(app: FastAPI, state: MockState, kind: str, status: str) -> None:
    """Serve ``/bookings/<kind>`` with the package's bookings of ``status``."""

    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/bookings/{kind}")
    async def list_bookings(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        bookings = state.package("bookings", country, year)
        return _selected_page(request, [b for b in bookings if b["status"] == status], BOOKINGS)


def _selected_page(request: Request, items: list[dict[str, Any]], selection: Selection) -> Response:
    """The page of the items the request's filters select, in its ordering."""
    try:
        selected = select(items, request.query_params, selection)
    except NotMocked as error:
        return JSONResponse({"detail": f"not mocked: {error}"}, status_code=501)
    return _page(request, selected)


def _detail(items: list[dict[str, Any]], id: int, model: str) -> Response:
    """One item by id, or for an unknown id a 404 naming the ``model``.

    docs/bookamat-api/basics.md, "Unknown ids". Verified for ``Tag`` only; every other
    model name is an assumption.
    """
    for item in items:
        if item["id"] == id:
            return JSONResponse(item)
    return JSONResponse({"detail": f"No {model} matches the given query."}, status_code=404)


def _not_mocked(request: Request) -> JSONResponse:
    return JSONResponse(
        {"detail": f"not mocked: {request.method} {request.url.path}"}, status_code=501
    )
