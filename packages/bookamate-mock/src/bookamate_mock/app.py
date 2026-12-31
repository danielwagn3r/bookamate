"""The mock's FastAPI app.

Responses follow the upstream bookamat docs (``docs/bookamat-api/upstream/latest/``) and
our notes on the live API (``docs/bookamat-api/<resource>.md``), nothing else (ADR 0002).
Every behaviour says where it comes from, in one of four forms:

- ``basics.txt, "Pagination"``: the upstream page and its section.
- ``docs/bookamat-api/basics.md, "Unknown ids"``: our notes and the start of the heading,
  for what the live API shows where upstream differs or says nothing.
- ``ASSUMPTION (basics.txt, "Pagination"): …``: neither says; the place that leaves it
  open, then what the mock assumes.
- ``MOCK ONLY: …``: not bookamat's behaviour, but the mock's own.

MOCK ONLY: anything not mocked answers ``501 Not Implemented``, so a test fails loudly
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
from bookamate_mock._reports import e1a, u1, uva, zm
from bookamate_mock._select import (
    InvalidParameter,
    NotMocked,
    Selection,
    assignments,
    select,
)

# basics.txt, "Prefixes": ``/api/<api-version>/``, then ``<country>/<year>/``.
API_PREFIX = "/api/v1"

# basics.txt, "Authentifizierung": "Authorization: ApiKey username:apikey".
# MOCK ONLY: any non-empty username and key are accepted; the data is synthetic. The
# documented ``SourceApiKey`` scheme isn't mocked and answers as a missing header.
_API_KEY_AUTH = re.compile(r"ApiKey [^\s:]+:\S+")


# user.txt, "Accounts": the upstream example's shape and order, with synthetic ids and
# years.
# ASSUMPTION (user.txt, "Accounts"): newest year first, as in the example; no order is given.
_ACCOUNTS: list[dict[str, Any]] = [
    {"id": 100, "country": "Österreich", "year": 2026, "url": "/at/2026/"},
    {"id": 101, "country": "Österreich", "year": 2025, "url": "/at/2025/"},
    {"id": 102, "country": "Österreich", "year": 2024, "url": "/at/2024/"},
]


# basics.txt, "Parallele Requests": one request per user at a time; a parallel one gets
# 429, a Retry-After header and this body.
# ASSUMPTION (basics.txt, "Parallele Requests"): Retry-After is 1 second; no value is given.
_PARALLEL = (
    "Parallel requests are not allowed. Please wait for the response of your previous request."
)
_PARALLEL_RETRY_AFTER = "1"


# ASSUMPTION (docs/bookamat-api/basics.md, "Packages without access"): 2019 is the first
# year offered. 2017 isn't and 2019 is; 2018 wasn't requested.
_FIRST_YEAR = 2019


# basics.txt, "Pagination": 10 results per page without ``limit``, which is at most 100.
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


def _in_package[T](store: dict[str, T], country: str, year: int) -> T:
    """What ``store`` holds for the Account for ``country`` and ``year``.

    Raises:
        NoPackage: If the user has no Account for them.
    """
    found = store.get(f"/{country}/{year}/")
    if found is None:
        raise NoPackage(year)
    return found


class MockState:
    """In-memory state of the mocked resources, reset before each test.

    MOCK ONLY: the request log and the queued errors and delays are test controls.
    """

    def __init__(self) -> None:
        self.requests: list[LoggedRequest] = []
        self.accounts: list[dict[str, Any]] = []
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
        sender gave up on a delayed answer, so they don't count as parallel to the
        next test's requests.
        """
        deadline = time.monotonic() + wait
        while self.in_flight and time.monotonic() < deadline:
            time.sleep(0.01)
        self.accounts = [dict(account) for account in _ACCOUNTS]
        # Every status in one list per package, since bookings.txt, "Buchung Detail",
        # reads a booking of any status; the lists select by status.
        # MOCK ONLY: only /at/2026/ has bookings and inventories.
        self.bookings = {account["url"]: [] for account in _ACCOUNTS}
        self.bookings["/at/2026/"] = initial_bookings()
        self.inventories = {account["url"]: [] for account in _ACCOUNTS}
        self.inventories["/at/2026/"] = initial_inventories()
        # Settings, exemptions, predefined lists and preferences.
        # MOCK ONLY: the same in every package.
        self.configuration = {
            account["url"]: initial_configuration(account["id"]) for account in _ACCOUNTS
        }
        self.errors.clear()
        self.delays.clear()
        self.requests = []

    def fail_next(
        self, status_code: int, body: dict[str, Any] | str, headers: dict[str, str] | None = None
    ) -> None:
        """MOCK ONLY: answer the next authenticated API request with this error instead.

        For errors the mock can't produce on its own (a reached limit, a server
        error). Each call queues one error, answered in order, one per request.
        Pass status codes and bodies the upstream docs give, so tests don't rest on
        invented answers. A ``str`` body is sent as an HTML page, for an answer that
        isn't JSON.
        """
        response = HTMLResponse if isinstance(body, str) else JSONResponse
        self.errors.append(response(body, status_code=status_code, headers=headers))

    def delay_next(self, seconds: float) -> None:
        """MOCK ONLY: hold the answer to the next authenticated API request for ``seconds``.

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
        return _in_package(store, country, year)

    def configuration_list(self, country: str, year: int, path: str) -> list[dict[str, Any]]:
        """The configuration list at ``path`` within the package, e.g. ``"preferences/tags/"``.

        Raises:
            NoPackage: If the user has no Account for ``country`` and ``year``.
        """
        return _in_package(self.configuration, country, year)[path]

    def no_package(self, year: int) -> Response:
        """The answer for a ``/<country>/<year>/`` URL the user has no Account for.

        docs/bookamat-api/basics.md, "Packages without access": a year bookamat
        offers answers ``403`` "No active package.", any other year ``404`` "Not found.".

        ASSUMPTION (docs/bookamat-api/basics.md, "Packages without access"): the offered
        years run from ``_FIRST_YEAR`` to the one after the newest Account's, for any
        country, and every resource answers as ``user/settings/`` does. Seen for one user in
        December, so when the next year is first offered is open.
        """
        newest = max((account["year"] for account in self.accounts), default=_FIRST_YEAR)
        if _FIRST_YEAR <= year <= newest + 1:
            return JSONResponse({"detail": "No active package."}, status_code=403)
        return JSONResponse({"detail": "Not found."}, status_code=404)


def _page(request: Request, results: list[dict[str, Any]]) -> Response:
    """One page of a list.

    basics.txt, "Pagination": ``count``, ``next``, ``previous`` and the results;
    ``page`` numbers pages from 1. docs/bookamat-api/bookings.md, "Pagination":
    ``next`` and ``previous`` are absolute URLs, and a link to page 1 leaves ``page``
    out, as Django REST Framework (DRF) does.

    ASSUMPTION (basics.txt, "Pagination"): as DRF answers, a ``limit`` above 100 is cut
    to 100 and an invalid one gives the default size; other query parameters
    (``limit``, filters) are kept in the links; a page past the end, or one that isn't
    a number from 1, answers ``404`` "Invalid page.".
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
    """The request's absolute URL for page ``number``, without ``page`` for page 1.

    docs/bookamat-api/bookings.md, "Pagination".
    """
    if number == 1:
        return str(request.url.remove_query_params("page"))
    return str(request.url.include_query_params(page=number))


def _int_or_none(value: str | None) -> int | None:
    try:
        return None if value is None else int(value)
    except ValueError:
        return None


def create_app() -> FastAPI:
    """Build a fresh mock app with its own state.

    MOCK ONLY: FastAPI's own pages, ``/docs`` and ``/openapi.json``.

    MOCK ONLY: a path without its trailing slash redirects with FastAPI's ``307`` and an
    absolute ``Location``, where bookamat answers ``301`` and a path
    (docs/bookamat-api/basics.md, "URLs without the trailing slash").
    """
    app = FastAPI(title="bookamate-mock", docs_url="/docs", redoc_url=None)
    state = MockState()
    app.state.mock = state

    # Registered first, so it runs inside require_api_key: only authenticated
    # requests count, with a valid user.
    @app.middleware("http")
    async def one_request_per_user(  # pyright: ignore[reportUnusedFunction]
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Log the request, refuse a parallel one, serve queued delays and errors.

        basics.txt, "Parallele Requests".
        """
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
            # basics.txt, "Fehlermeldungen": 403 for missing or wrong credentials.
            # docs/bookamat-api/basics.md, "Rejected credentials": this body, for a
            # missing and a non-ApiKey header alike. A wrong key can't occur here.
            return JSONResponse(
                {"detail": "Authentication credentials were not provided."}, status_code=403
            )
        return await call_next(request)

    # basics.txt, "Fehlermeldungen": 400 with a body keyed by field name, or by
    # "non_field_errors", instead of FastAPI's 422.
    # ASSUMPTION (basics.txt, "URLs"): an id or year in the URL that isn't a number answers
    # so too, with FastAPI's message; the docs give no answer for it.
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
        # docs/bookamat-api/basics.md, "Packages without access".
        return state.no_package(exc.year)

    @app.exception_handler(InvalidParameter)
    async def invalid_parameter(  # pyright: ignore[reportUnusedFunction]
        request: Request, exc: InvalidParameter
    ) -> JSONResponse:
        # basics.txt, "Fehlermeldungen": 400, keyed by field.
        return JSONResponse({exc.field: [exc.message]}, status_code=400)

    @app.exception_handler(NotMocked)
    async def parameter_not_mocked(  # pyright: ignore[reportUnusedFunction]
        request: Request, exc: NotMocked
    ) -> JSONResponse:
        # MOCK ONLY: 501 for a query parameter, or a value of one, the mock doesn't apply.
        return JSONResponse({"detail": f"not mocked: {exc}"}, status_code=501)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(  # pyright: ignore[reportUnusedFunction]
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        # MOCK ONLY: 501 for an unknown URL, where bookamat answers 404, and for a method
        # the mock doesn't serve, where it answers 405 (basics.txt, "Fehlermeldungen") or
        # supports it.
        if exc.status_code in (404, 405) and request.url.path.startswith(API_PREFIX):
            return _not_mocked(request)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    # user.txt, "Accounts": /user/accounts/, without the <country>/<year>/ prefix.
    # MOCK ONLY: the documented filter ``year`` isn't applied.
    @app.get(f"{API_PREFIX}/user/accounts/")
    async def list_accounts(request: Request) -> Response:  # pyright: ignore[reportUnusedFunction]
        return _selected_page(request, state.accounts, Selection())

    # user.txt, "Accounts": /user/accounts/{id}/.
    @app.get(f"{API_PREFIX}/user/accounts/{{id}}/")
    async def get_account(id: int) -> Response:  # pyright: ignore[reportUnusedFunction]
        return _detail(state.accounts, id, "Account")

    # A list and a detail URL per path: user.txt, "Grundeinstellungen" and "Freibeträge";
    # configuration.txt; and one page per preference (_configuration.py names them).
    for path, model in CONFIGURATION_MODELS.items():
        _add_configuration_list(app, state, path, model)

    # bookings.txt, "Liste der Buchungen", "Liste der offenen Buchungen", "Liste der
    # gelöschten Buchungen" and "Liste der importierten Buchungen": all with the same
    # filters and ordering.
    for kind, status in (("", "1"), ("open/", "2"), ("deleted/", "3"), ("imported/", "4")):
        _add_booking_list(app, state, kind, status)

    # tags_bookings.txt, "Liste der Tags zu Buchungen" and "Buchungstag Detail", and
    # tags_inventories.txt, "Liste der Tags zu Anlagen" and "Anlagentag Detail".
    # Registered before /bookings/{id}/ and /inventories/{id}/, so "tags" isn't taken
    # for an id.
    _add_tags(app, state, "bookings", "booking", BOOKING_TAGS, "BookingTag")
    _add_tags(app, state, "inventories", "inventory", INVENTORY_TAGS, "InventoryTag")

    # attachments_bookings.txt, "Liste der Anhänge für Buchungen", "Buchungsanhang Detail"
    # and "Buchungsanhang Download", and attachments_inventories.txt, "Liste der Anhänge
    # für Anlagen", "Anlagenanhang Detail" and "Anlagenanhang Download". Registered before
    # /bookings/{id}/ and /inventories/{id}/.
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

    # inventories.txt, "Anlage Detail".
    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/inventories/{{id}}/")
    async def get_inventory(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        return _detail(state.package("inventories", country, year), id, "Inventory")

    # reports.txt, one section per report: a single object, not paginated.
    for name in _REPORTS:
        _add_report(app, state, name)

    return app


# The parts of reports.txt's paths, /reports/uva/ and so on.
_REPORTS = ("uva", "u1", "zm", "e1a")


def _add_report(app: FastAPI, state: MockState, name: str) -> None:
    """Serve ``/reports/<name>/``.

    basics.txt, "Fehlermeldungen": a refused period or filter answers ``400``, keyed by field.

    MOCK ONLY: ``501`` for a parameter the report doesn't document.
    """

    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/reports/{name}/")
    async def get_report(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        # Also refuses a package the user has no access to, before looking at the query.
        costcentres = state.configuration_list(country, year, "preferences/costcentres/")
        tags = state.configuration_list(country, year, "preferences/tags/")
        params = request.query_params
        if name == "e1a":
            ids = [item["id"] for item in costcentres], [item["id"] for item in tags]
            return JSONResponse(e1a(year, params, *ids))
        return JSONResponse({"uva": uva, "u1": u1, "zm": zm}[name](year, params))


def _add_configuration_list(app: FastAPI, state: MockState, path: str, model: str) -> None:
    """Serve the list and detail URL of ``model``'s configuration list at ``path``.

    basics.txt, "Liste/Detail": the detail URL is the list's plus the id.
    docs/bookamat-api/configuration.md, "Default ordering": the data is written in each
    list's default order.

    MOCK ONLY: the filters and ``ordering`` those pages document aren't applied.
    """

    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/{path}")
    async def list_configuration(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        configuration = state.configuration_list(country, year, path)
        return _selected_page(request, configuration, Selection())

    @app.get(f"{API_PREFIX}/{{country}}/{{year}}/{path}{{id}}/")
    async def get_configuration(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        return _detail(state.configuration_list(country, year, path), id, model)


def _add_tags(
    app: FastAPI,
    state: MockState,
    section: Literal["bookings", "inventories"],
    owner: str,
    selection: Selection,
    model: str,
) -> None:
    """Serve ``/<section>/tags/``, made from what the section's items list.

    Each tag assignment names its item's id as ``owner``; ``model`` is the name an
    unknown id's ``404`` gives.
    """
    path = f"{API_PREFIX}/{{country}}/{{year}}/{section}/tags/"

    def of_package(country: str, year: int) -> list[dict[str, Any]]:
        return assignments(state.package(section, country, year), "tags", owner)

    @app.get(path)
    async def list_tags(  # pyright: ignore[reportUnusedFunction]
        request: Request, country: str, year: int
    ) -> Response:
        return _selected_page(request, of_package(country, year), selection)

    @app.get(f"{path}{{id}}/")
    async def get_tag(  # pyright: ignore[reportUnusedFunction]
        country: str, year: int, id: int
    ) -> Response:
        return _detail(of_package(country, year), id, model)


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
    """The page of the items the request's filters select, in its ordering.

    basics.txt, "Filter, Sortierung".

    docs/bookamat-api/bookings.md, "Invalid filter values": ``400`` for a date that isn't one.

    MOCK ONLY: ``501`` for a filter or ordering the mock doesn't apply, and for an id that
    isn't a number.
    """
    return _page(request, select(items, request.query_params, selection))


def _detail(items: list[dict[str, Any]], id: int, model: str) -> Response:
    """One item by id, or for an unknown id a 404 naming the ``model``.

    docs/bookamat-api/basics.md, "Unknown ids", verified for ``Tag``.

    ASSUMPTION (docs/bookamat-api/basics.md, "Unknown ids"): the other model names, named
    after the resource.
    """
    for item in items:
        if item["id"] == id:
            return JSONResponse(item)
    return JSONResponse({"detail": f"No {model} matches the given query."}, status_code=404)


def _not_mocked(request: Request) -> JSONResponse:
    """MOCK ONLY: the answer for what the mock doesn't serve."""
    return JSONResponse(
        {"detail": f"not mocked: {request.method} {request.url.path}"}, status_code=501
    )
