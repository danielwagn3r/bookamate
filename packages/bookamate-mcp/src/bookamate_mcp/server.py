"""The MCP server, served over stdio.

Every write operation (create, update, delete) gets its own tool, so the MCP
client can ask for approval. Logs go to stderr only: stdout carries the protocol.

A ``BookamatError`` is a tool execution error (ADR 0004): the tool result has
``isError`` and one text block, ``<code>: <message>``, then one line per field error.

Each session, one stdio connection, has one bookamat client, so its tool calls send
one request at a time even when they run in parallel ("Parallele Requests"), and
caches configuration reads with every page, for 15 minutes or until
``refresh_configuration`` (ADR 0011).
"""

import json
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal, TypedDict

from bookamate import AsyncClient, AsyncPage, BookamatError
from bookamate.models import Account, Booking, BookingFilters, BookingOrdering, Setting
from mcp.server.mcpserver import Context, MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field

from bookamate_mcp._cache import Cached, ConfigurationCache
from bookamate_mcp._resolve import resolve_account


class Session:
    """What one MCP session shares: its bookamat client and its configuration cache."""

    def __init__(self) -> None:
        self.cache = ConfigurationCache()
        self._client: AsyncClient | None = None

    def client(self) -> AsyncClient:
        """The session's client from the ``BOOKAMATE_*`` environment, made on first use.

        Made lazily, so a server without credentials still starts and its tools
        report what is missing.
        """
        if self._client is None:
            self._client = AsyncClient()
        return self._client

    async def aclose(self) -> None:
        """Close the client, if one was made."""
        if self._client is not None:
            await self._client.aclose()


@asynccontextmanager
async def session_scope(_: MCPServer[Session]) -> AsyncGenerator[Session]:
    """Give each server run its own client and an empty cache.

    The SDK enters the lifespan once per run; over stdio, which ``main`` serves,
    that is one connection, so one MCP session.
    """
    session = Session()
    try:
        yield session
    finally:
        await session.aclose()


mcp = MCPServer("bookamate", lifespan=session_scope)

SessionContext = Context[Session, Any]


def cache(ctx: SessionContext) -> ConfigurationCache:
    """Return this session's configuration cache."""
    return ctx.request_context.lifespan_context.cache


READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)


class CacheContext(TypedDict):
    """How old a cached answer is (ADR 0012)."""

    cached_at: str
    """When bookamat answered it, ISO 8601 with time zone."""
    stale: bool
    """Whether it is older than 15 minutes, served because bookamat answered with a
    reached limit (429) or a server error (5xx)."""


class AccountsData(TypedDict):
    """The user's Accounts, all of them."""

    count: int
    accounts: list[Account]


class AccountsResult(TypedDict):
    """Year/country-agnostic, so ``context`` holds only the cache's (ADR 0006, ADR 0012)."""

    context: CacheContext
    data: AccountsData


class AccountContext(TypedDict):
    """The Account (package) a per-package tool worked on (ADR 0006)."""

    subdomain: str | None
    country: str
    year: int


class PackageContext(AccountContext, CacheContext):
    """The Account a per-package tool worked on (ADR 0006), and the cache's context."""


class SettingsData(TypedDict):
    """The package's Settings, all of them."""

    count: int
    settings: list[Setting]


class SettingsResult(TypedDict):
    """The result of ``list_user_settings``: the package used, then its Settings.

    Per-package, so ``context`` names the package (ADR 0006).
    """

    context: PackageContext
    data: SettingsData


class PagingContext(TypedDict):
    """Where a page lies in its list (ADR 0012)."""

    count: int
    """How many items match, across all pages."""
    page: int
    next_page: int | None
    """The next page's number, or ``None`` on the last page."""
    previous_page: int | None
    """The previous page's number, or ``None`` on the first page."""


class PageContext(AccountContext, PagingContext):
    """The Account, and where the page lies in the list (ADR 0012)."""


class BookingsData(TypedDict):
    """One page of bookings."""

    bookings: list[Booking]


class BookingsResult(TypedDict):
    """The result of ``list_bookings``: the package and page, then the bookings."""

    context: PageContext
    data: BookingsData


class BookingData(TypedDict):
    """One booking."""

    booking: Booking


class BookingResult(TypedDict):
    """The result of ``get_booking``: the package, then the booking."""

    context: AccountContext
    data: BookingData


class RefreshData(TypedDict):
    """What ``refresh_configuration`` forgot."""

    cleared: list[str]
    """The API paths whose cached answers were dropped."""


class RefreshResult(TypedDict):
    """Year/country-agnostic, so ``data`` only and no ``context`` (ADR 0006)."""

    data: RefreshData


def cache_context(cached: Cached[Any]) -> CacheContext:
    """The ``context`` fields of a cached answer."""
    return {"cached_at": cached.cached_at.isoformat(), "stale": cached.stale}


def page_context(page: AsyncPage[Any]) -> PagingContext:
    """The ``context`` fields of one page of a list; neighbours by page number."""
    return {
        "count": page.count,
        "page": page.number,
        "next_page": page.number + 1 if page.next is not None else None,
        "previous_page": page.number - 1 if page.previous is not None else None,
    }


async def resolved_package(
    ctx: SessionContext, client: AsyncClient, year: int | None, country: str | None
) -> tuple[Account, AccountContext]:
    """The Account the arguments name or default to, and its ``context`` fields."""
    accounts = await cache(ctx).list(client.accounts)
    account = resolve_account(accounts.value, country=country, year=year)
    context: AccountContext = {
        "subdomain": client.subdomain,
        "country": account.country_code,
        "year": account.year,
    }
    return account, context


async def run(
    ctx: SessionContext, build: Callable[[AsyncClient], Awaitable[dict[str, Any]]]
) -> CallToolResult:
    """Build a tool's result with the session's client.

    ``build`` returns the structured result as JSON-compatible data; the SDK checks it
    against the tool's output schema. A ``BookamatError`` becomes a tool execution
    error instead. Tools return the result themselves because a raised ``ToolError``
    would get the SDK's "Error executing tool" prefix.
    """
    try:
        structured = await build(ctx.request_context.lifespan_context.client())
    except BookamatError as error:
        return tool_error(error)
    text = json.dumps(structured, ensure_ascii=False, indent=2)
    return CallToolResult(
        content=[TextContent(type="text", text=text)], structured_content=structured
    )


def tool_error(error: BookamatError) -> CallToolResult:
    """Return ``error`` as a tool execution error the model can read."""
    lines = [f"{error.code}: {error.message}"]
    lines += [f"{field}: {text}" for field, texts in error.errors.items() for text in texts]
    return CallToolResult(content=[TextContent(type="text", text="\n".join(lines))], is_error=True)


@mcp.tool(title="List bookamat accounts", annotations=READ_ONLY)
async def list_user_accounts(ctx: SessionContext) -> Annotated[CallToolResult, AccountsResult]:
    """List the user's active bookamat packages (Accounts), one per country and year.

    Each account has the country's name as bookamat returns it (``country``) and the
    two-letter ``country_code`` that other tools take as ``country``. ``accounts``
    holds all of them, ``count`` how many. Cached for up to 15 minutes;
    ``refresh_configuration`` fetches them again sooner. ``context.cached_at`` says
    when bookamat answered; ``context.stale`` is true when bookamat couldn't be asked
    again (a reached limit or a server error) and the older answer is served.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        accounts = await cache(ctx).list(client.accounts)
        results = [account.model_dump(mode="json") for account in accounts.value]
        return {
            "context": cache_context(accounts),
            "data": {"count": len(results), "accounts": results},
        }

    return await run(ctx, build)


@mcp.tool(title="List bookamat settings", annotations=READ_ONLY)
async def list_user_settings(
    ctx: SessionContext, year: int | None = None, country: str | None = None
) -> Annotated[CallToolResult, SettingsResult]:
    """List the user's default configuration (Settings) for one bookamat package.

    Settings hold the package's tax setup and the initial percentages bookings
    start from. Without ``year``, uses the newest year the user has a package for,
    across all countries, even when ``country`` is given; without ``country``, the
    one package in that year. If that year has packages in several countries, pass
    ``country`` (a ``country_code`` from ``list_user_accounts``). ``context`` says
    which package was used, and when bookamat answered (``cached_at``, ``stale`` as
    in ``list_user_accounts``). Cached for up to 15 minutes per package;
    ``refresh_configuration`` fetches them again sooner.

    Codes in the result: ``group`` "1" input tax deductible, "2" not input tax
    deductible (e.g. small businesses); ``purchasetax_range`` (VAT return, UVA) and
    ``ic_report_range`` (recapitulative statement, ZM) "1" monthly, "2" quarterly;
    ``accounting_method`` "cash" VAT due on payment (IST), "accrual" VAT due on
    invoicing (SOLL).
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        account, context = await resolved_package(ctx, client, year, country)
        package = client.account(account.country_code, account.year)
        settings = await cache(ctx).list(package.settings)
        results = [setting.model_dump(mode="json") for setting in settings.value]
        return {
            "context": {**context, **cache_context(settings)},
            "data": {"count": len(results), "settings": results},
        }

    return await run(ctx, build)


BookingKind = Literal["booked", "open", "deleted", "imported"]


@mcp.tool(title="List bookamat bookings", annotations=READ_ONLY)
async def list_bookings(
    ctx: SessionContext,
    kind: BookingKind = "booked",
    filters: BookingFilters | None = None,
    ordering: list[BookingOrdering] | None = None,
    limit: Annotated[int, Field(ge=1, le=100)] = 25,
    page: Annotated[int, Field(ge=1)] = 1,
    year: int | None = None,
    country: str | None = None,
) -> Annotated[CallToolResult, BookingsResult]:
    """List one page of the user's bookings (Buchungen) in one bookamat package.

    ``kind`` picks the list: "booked" (default), "open", "deleted" or "imported".
    ``filters`` narrow it (all optional, combined with AND); ``ordering`` sorts by one
    or more fields, ascending. Without ``ordering``, bookamat sorts by ``date`` with
    no defined order among equal dates: pass e.g. ``["date", "id"]`` when paging.
    ``limit`` bookings per page (1 to 100), ``page`` counted from 1; ``context`` gives
    ``count`` (all matching bookings), ``next_page`` and ``previous_page`` (``null``
    at either end). Year and country default as in ``list_user_settings``.
    Always read fresh from bookamat, never cached.

    Codes in the result: ``status`` "1" booked (gebucht), "2" open (offen, no
    ``date`` yet), "3" deleted (gelöscht), "4" imported (importiert, not yet edited);
    per amount ``group`` "1" income (Einnahme), "2" expense (Ausgabe). Amounts are
    decimal strings in euros, gross unless named otherwise, negative for credit
    notes; ``""`` marks a text field that isn't set.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        account, context = await resolved_package(ctx, client, year, country)
        bookings = client.account(account.country_code, account.year).bookings
        lists = {
            "booked": bookings.list,
            "open": bookings.list_open,
            "deleted": bookings.list_deleted,
            "imported": bookings.list_imported,
        }
        found = await lists[kind](ordering=ordering, limit=limit, page=page, **(filters or {}))
        return {
            "context": {**context, **page_context(found)},
            "data": {"bookings": [booking.model_dump(mode="json") for booking in found.results]},
        }

    return await run(ctx, build)


@mcp.tool(title="Get a bookamat booking", annotations=READ_ONLY)
async def get_booking(
    ctx: SessionContext, id: int, year: int | None = None, country: str | None = None
) -> Annotated[CallToolResult, BookingResult]:
    """Get one booking by ``id``, of any status, from one bookamat package.

    Year and country default as in ``list_user_settings``; the id must belong to that
    package. Always read fresh from bookamat, never cached.

    Codes in the result: ``status`` "1" booked (gebucht), "2" open (offen, no
    ``date`` yet), "3" deleted (gelöscht), "4" imported (importiert, not yet edited);
    per amount ``group`` "1" income (Einnahme), "2" expense (Ausgabe). Amounts are
    decimal strings in euros, gross unless named otherwise, negative for credit
    notes; ``""`` marks a text field that isn't set.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        account, context = await resolved_package(ctx, client, year, country)
        booking = await client.account(account.country_code, account.year).bookings.get(id)
        return {"context": context, "data": {"booking": booking.model_dump(mode="json")}}

    return await run(ctx, build)


@mcp.tool(
    title="Refresh bookamat configuration",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
)
async def refresh_configuration(ctx: SessionContext) -> RefreshResult:
    """Forget the user's configuration cached for this session.

    ``list_user_accounts`` and ``list_user_settings`` answer from a cache for up to 15
    minutes, and the defaults for year and country come from it too.
    Call this after the user changed their packages or settings in bookamat; the next
    calls fetch them again. Calls nothing in bookamat itself. ``cleared`` names the
    API paths whose answers were forgotten.
    """
    return {"data": {"cleared": await cache(ctx).clear()}}


def main() -> None:
    """Entry point of ``bookamate-mcp``."""
    mcp.run("stdio")
