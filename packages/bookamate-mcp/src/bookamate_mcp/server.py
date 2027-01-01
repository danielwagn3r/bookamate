"""The MCP server, served over stdio.

Every write operation (create, update, delete) gets its own tool, so the MCP
client can ask for approval. Logs go to stderr only: stdout carries the protocol.

A ``BookamatError`` is a tool execution error (ADR 0004): the tool result has
``isError`` and one text block, ``<code>: <message>``, then one line per field error.

Each session, one stdio connection, has one bookamat client, so its tool calls send
one request at a time even when they run in parallel ("Parallele Requests"), and
caches configuration reads with every page, for 15 minutes or until
``refresh_configuration`` (ADR 0011).

A tool's docstring is its description, as MCP clients (Claude Code, Copilot, Vibe, …)
hand it to the model: Markdown (single backticks), complete on its own without
naming another tool's description, and each parameter described in its own
``Field(description=...)``, which clients send with the input schema.
"""

import json
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from importlib.metadata import version
from typing import Annotated, Any, Literal, Protocol, TypedDict
from urllib.parse import quote

from bookamate import AsyncAccountClient, AsyncClient, AsyncPage, BookamatError
from bookamate.models import (
    Account,
    Booking,
    BookingAttachment,
    BookingAttachmentDownload,
    BookingFilters,
    BookingOrdering,
    E1aReport,
    Inventory,
    InventoryAttachment,
    InventoryAttachmentDownload,
    InventoryFilters,
    InventoryOrdering,
    Setting,
    U1Report,
    UvaReport,
    ZmReport,
)
from mcp.server.mcpserver import Context, MCPServer
from mcp.types import (
    BlobResourceContents,
    CallToolResult,
    ContentBlock,
    EmbeddedResource,
    TextContent,
    ToolAnnotations,
)
from pydantic import Field

from bookamate_mcp._cache import Cached, ConfigurationCache, ListSource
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


# Sent to clients when they connect; some give it to the model. It only adds to the tool
# descriptions, which stay complete without it: not every client passes it on (#152).
INSTRUCTIONS = """\
bookamat is online bookkeeping software for the self-employed. These tools read the
user's own data there: bookings, inventories, attachments, tax reports and
configuration. They can't create, change or delete anything.

- Data is kept in packages, one per country and year. Without `year` and `country`, the
  tools use the newest year; if it has packages in several countries, `country` is
  required. Results from a package name it in `context`. For another year, pass `year`;
  `list_user_accounts` shows what exists.
- Filters take ids, not names. Find the id of a tag, cost centre, bank account or cost
  account with `lookup_configuration` first, for the same `year` and `country`: ids can
  differ between packages.
- When you mention a booking or an inventory, link it with its `web_url`, unless that is
  `null`: it opens the item in bookamat's web UI. Don't make up such addresses yourself.
- For tax figures, use the report tools instead of adding up bookings: bookamat
  calculates them by the form's rules.
- Packages, settings and other configuration are cached for up to 15 minutes. If the user
  has just changed them in bookamat, call `refresh_configuration` first.
"""

mcp = MCPServer(
    "bookamate",
    version=version("bookamate-mcp"),
    instructions=INSTRUCTIONS,
    lifespan=session_scope,
    subscriptions=False,  # it never sends change notifications, so it announces none
)

SessionContext = Context[Session, Any]


def cache(ctx: SessionContext) -> ConfigurationCache:
    """Return this session's configuration cache."""
    return ctx.request_context.lifespan_context.cache


READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)


# The docstrings of the result types and their fields are the descriptions in the
# tools' output schemas, which MCP clients hand to the model: written for it, in
# Markdown; references for maintainers go into comments like this one.


# ADR 0012
class CacheContext(TypedDict):
    """How old a cached answer is."""

    cached_at: str
    """When bookamat answered it, ISO 8601 with time zone."""
    stale: bool
    """Whether it is older than 15 minutes, served because bookamat answered with a
    reached limit (429) or a server error (5xx)."""


class AccountsData(TypedDict):
    """The user's Accounts, all of them."""

    count: int
    accounts: list[Account]


# Year/country-agnostic, so `context` holds only the cache's (ADR 0006, ADR 0012).
class AccountsResult(TypedDict):
    """The user's packages, and when bookamat answered."""

    context: CacheContext
    data: AccountsData


# ADR 0006
class AccountContext(TypedDict):
    """The package (Account) the tool worked on."""

    subdomain: str | None
    """The user's name in bookamat's web address, `<subdomain>.bookamat.com`, if set."""
    country: str
    """The package's two-letter country code."""
    year: int
    """The package's year."""


class PackageContext(AccountContext, CacheContext):
    """The package (Account) the tool worked on, and when bookamat answered."""


class SettingsData(TypedDict):
    """The package's Settings, all of them."""

    count: int
    settings: list[Setting]


# Per-package, so `context` names the package (ADR 0006).
class SettingsResult(TypedDict):
    """The package used, then its Settings."""

    context: PackageContext
    data: SettingsData


# ADR 0012
class PagingContext(TypedDict):
    """Where a page lies in its list."""

    count: int
    """How many items match, across all pages."""
    page: int
    """This page's number, counted from 1."""
    next_page: int | None
    """The next page's number, or `null` on the last page."""
    previous_page: int | None
    """The previous page's number, or `null` on the first page."""


class PageContext(AccountContext, PagingContext):
    """The package (Account) the tool worked on, and where the page lies in the list."""


# Ours, not bookamat's: the client's models stay plain data without links (ADR 0013).
WebUrl = Annotated[
    str | None,
    Field(
        description="The address of its page in bookamat's web UI, to link it for the user;"
        " `null` if the server has no subdomain configured."
    ),
]
"""The ``web_url`` field of an item that has a page in the web UI."""


class LinkedBooking(Booking):
    """A taxable income or expense (Buchung), of any status, with a link to its page."""

    web_url: WebUrl


class BookingsData(TypedDict):
    """One page of bookings."""

    bookings: list[LinkedBooking]


class BookingsResult(TypedDict):
    """The package and page, then the bookings."""

    context: PageContext
    data: BookingsData


class BookingData(TypedDict):
    """One booking."""

    booking: LinkedBooking


class BookingResult(TypedDict):
    """The package, then the booking."""

    context: AccountContext
    data: BookingData


class LinkedInventory(Inventory):
    """An asset written off over several years (Anlage), with a link to its page."""

    web_url: WebUrl


class InventoriesData(TypedDict):
    """One page of inventories."""

    inventories: list[LinkedInventory]


class InventoriesResult(TypedDict):
    """The package and page, then the inventories."""

    context: PageContext
    data: InventoriesData


class InventoryData(TypedDict):
    """One inventory."""

    inventory: LinkedInventory


class InventoryResult(TypedDict):
    """The package, then the inventory."""

    context: AccountContext
    data: InventoryData


AttachmentKind = Literal["booking", "inventory"]


class AttachmentsData(TypedDict):
    """One page of attachments, without their files."""

    kind: AttachmentKind
    attachments: list[BookingAttachment | InventoryAttachment]
    """Each names its booking's id (`booking`) or its inventory's (`inventory`)."""


class AttachmentsResult(TypedDict):
    """The package and page, then the attachments."""

    context: PageContext
    data: AttachmentsData


class AttachmentData(TypedDict):
    """One attachment, without its file."""

    kind: AttachmentKind
    attachment: BookingAttachment | InventoryAttachment


class AttachmentResult(TypedDict):
    """The package, then the attachment."""

    context: AccountContext
    data: AttachmentData


class DownloadData(TypedDict):
    """One attachment; its file is the embedded resource beside this JSON."""

    kind: AttachmentKind
    attachment: BookingAttachment | InventoryAttachment
    mimetype: str
    """The file's MIME type, e.g. "application/pdf" or "image/jpeg"."""
    uri: str
    """The embedded resource's `uri`, which holds the file."""


class DownloadResult(TypedDict):
    """The package, then the attachment; the file is embedded beside it."""

    context: AccountContext
    data: DownloadData


class UvaData(TypedDict):
    """One UVA."""

    report: UvaReport


class UvaResult(TypedDict):
    """The package, then its UVA."""

    context: AccountContext
    data: UvaData


class U1Data(TypedDict):
    """One U1."""

    report: U1Report


class U1Result(TypedDict):
    """The package, then its U1."""

    context: AccountContext
    data: U1Data


class ZmData(TypedDict):
    """One ZM."""

    report: ZmReport


class ZmResult(TypedDict):
    """The package, then its ZM."""

    context: AccountContext
    data: ZmData


class E1aData(TypedDict):
    """One E1a."""

    report: E1aReport


class E1aResult(TypedDict):
    """The package, then its E1a."""

    context: AccountContext
    data: E1aData


class RefreshData(TypedDict):
    """What was forgotten."""

    cleared: list[str]
    """The API paths whose cached answers were dropped."""


# Year/country-agnostic, so `data` only and no `context` (ADR 0006).
class RefreshResult(TypedDict):
    """What the cache forgot."""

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


Year = Annotated[
    int | None,
    Field(
        description="The package's year, e.g. 2026. Default: the newest year the user has"
        " a package for, across all countries, even when `country` is given."
    ),
]
"""The ``year`` parameter of a per-package tool (GLOSSARY.md: Default Year)."""

Country = Annotated[
    str | None,
    Field(
        description='The package\'s two-letter country code, e.g. "at" (`country_code` in'
        " list_user_accounts). Default: the one package in the year; required when that"
        " year has packages in several countries."
    ),
]
"""The ``country`` parameter of a per-package tool (GLOSSARY.md: Default Country)."""


async def resolved_package(
    ctx: SessionContext, client: AsyncClient, year: int | None, country: str | None
) -> tuple[AsyncAccountClient, AccountContext]:
    """The resources of the Account the arguments name or default to, and its ``context``."""
    accounts = await cache(ctx).list(client.accounts)
    account = resolve_account(accounts.value, country=country, year=year)
    context: AccountContext = {
        "subdomain": client.subdomain,
        "country": account.country_code,
        "year": account.year,
    }
    return client.account(account.country_code, account.year), context


def linked(
    item: Booking | Inventory, context: AccountContext, item_web_url: Callable[[int], str]
) -> dict[str, Any]:
    """``item`` as JSON-compatible data, with its ``web_url``: ``None`` without a Subdomain."""
    web_url = item_web_url(item.id) if context["subdomain"] is not None else None
    return {**item.model_dump(mode="json"), "web_url": web_url}


@dataclass(frozen=True)
class WithContent:
    """A structured result and content blocks to send after its JSON text."""

    structured: dict[str, Any]
    content: list[ContentBlock]


async def run(
    ctx: SessionContext,
    build: Callable[[AsyncClient], Awaitable[dict[str, Any] | WithContent]],
) -> CallToolResult:
    """Build a tool's result with the session's client.

    ``build`` returns the structured result as JSON-compatible data, or a
    ``WithContent`` that adds content blocks, e.g. a downloaded file; the SDK checks
    the structured result against the tool's output schema. A ``BookamatError``
    becomes a tool execution error instead. Tools return the result themselves because
    a raised ``ToolError`` would get the SDK's "Error executing tool" prefix.
    """
    try:
        built = await build(ctx.request_context.lifespan_context.client())
    except BookamatError as error:
        return tool_error(error)
    structured, more = (
        (built.structured, built.content) if isinstance(built, WithContent) else (built, [])
    )
    text = json.dumps(structured, ensure_ascii=False, indent=2)
    return CallToolResult(
        content=[TextContent(type="text", text=text), *more], structured_content=structured
    )


def tool_error(error: BookamatError) -> CallToolResult:
    """Return ``error`` as a tool execution error the model can read."""
    lines = [str(error)]
    lines += [f"{field}: {text}" for field, texts in error.errors.items() for text in texts]
    return CallToolResult(content=[TextContent(type="text", text="\n".join(lines))], is_error=True)


# The `filters` parameter of both list tools.
FILTERS_DESCRIPTION = (
    "Narrow the list; every filter is optional, all combine with AND. Filters that take an id "
    "need the user's own entry from this package: find it with `lookup_configuration`, using "
    "the same `year` and `country`, as ids can differ between packages."
)


@mcp.tool(title="List bookamat accounts", annotations=READ_ONLY)
async def list_user_accounts(ctx: SessionContext) -> Annotated[CallToolResult, AccountsResult]:
    """List the user's active bookamat packages (Accounts), one per country and year.

    Each account has the country's name as bookamat returns it (`country`) and the
    two-letter `country_code` that other tools take as `country`. `accounts` holds all
    of them, `count` how many. `context.cached_at` says when bookamat answered;
    `context.stale` is true when bookamat couldn't be asked again (a reached limit or
    a server error) and an older answer is served. Cached for up to 15 minutes;
    `refresh_configuration` fetches them again sooner.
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
    ctx: SessionContext, year: Year = None, country: Country = None
) -> Annotated[CallToolResult, SettingsResult]:
    """List the user's default configuration (Settings) for one bookamat package.

    Settings hold the package's tax setup and the initial percentages bookings start
    from. `context` names the package used and when bookamat answered (`cached_at`);
    `stale` is true when bookamat couldn't be asked again (a reached limit or a
    server error) and an older answer is served. Cached for up to 15 minutes per
    package; `refresh_configuration` fetches them again sooner.

    Codes in the result: `group` "1" input tax deductible, "2" not input tax
    deductible (e.g. small businesses); `purchasetax_range` (VAT return, UVA) and
    `ic_report_range` (recapitulative statement, ZM) "1" monthly, "2" quarterly;
    `accounting_method` "cash" VAT due on payment (IST), "accrual" VAT due on
    invoicing (SOLL).
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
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
    kind: Annotated[
        BookingKind,
        Field(
            description='The list: "booked" (default), "open" (no `date` yet), "deleted"'
            ' or "imported" (can\'t be changed, only booked by adding a new booking).'
        ),
    ] = "booked",
    filters: Annotated[
        BookingFilters | None,
        Field(description=FILTERS_DESCRIPTION),
    ] = None,
    ordering: Annotated[
        list[BookingOrdering] | None,
        Field(
            description="Fields to sort by, ascending, the first first. Without it, bookamat"
            " sorts by `date`, then `title`, then `document_number`. Only booked bookings"
            ' have a number, so others can tie: pass e.g. ["date", "id"] when paging.'
        ),
    ] = None,
    limit: Annotated[int, Field(ge=1, le=100, description="Bookings per page, 1 to 100.")] = 25,
    page: Annotated[int, Field(ge=1, description="The page to return, counted from 1.")] = 1,
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, BookingsResult]:
    """List one page of the user's bookings (Buchungen) in one bookamat package.

    `context` names the package used and gives `count` (all matching bookings), `page`,
    `next_page` and `previous_page` (`null` at either end). Always read fresh from
    bookamat, never cached.

    Codes in the result: `status` "1" booked (gebucht), "2" open (offen, no `date`
    yet), "3" deleted (gelöscht), "4" imported (importiert; can't be changed, only
    booked by adding a new booking); per amount `group` "1" income (Einnahme), "2"
    expense (Ausgabe). Amounts are decimal strings in euros, gross unless named
    otherwise, negative for credit notes; `""` marks a text field that isn't set.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        bookings = package.bookings
        lists = {
            "booked": bookings.list,
            "open": bookings.list_open,
            "deleted": bookings.list_deleted,
            "imported": bookings.list_imported,
        }
        found = await lists[kind](ordering=ordering, limit=limit, page=page, **(filters or {}))
        return {
            "context": {**context, **page_context(found)},
            "data": {
                "bookings": [
                    linked(booking, context, bookings.item_web_url) for booking in found.results
                ]
            },
        }

    return await run(ctx, build)


@mcp.tool(title="Get a bookamat booking", annotations=READ_ONLY)
async def get_booking(
    ctx: SessionContext,
    id: Annotated[int, Field(description="The booking's id; it must belong to the package used.")],
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, BookingResult]:
    """Get one booking by `id`, of any status, from one bookamat package.

    `context` names the package used. Always read fresh from bookamat, never cached.

    Codes in the result: `status` "1" booked (gebucht), "2" open (offen, no `date`
    yet), "3" deleted (gelöscht), "4" imported (importiert; can't be changed, only
    booked by adding a new booking); per amount `group` "1" income (Einnahme), "2"
    expense (Ausgabe). Amounts are decimal strings in euros, gross unless named
    otherwise, negative for credit notes; `""` marks a text field that isn't set.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        booking = await package.bookings.get(id)
        return {
            "context": context,
            "data": {"booking": linked(booking, context, package.bookings.item_web_url)},
        }

    return await run(ctx, build)


@mcp.tool(title="List bookamat inventories", annotations=READ_ONLY)
async def list_inventories(
    ctx: SessionContext,
    filters: Annotated[
        InventoryFilters | None,
        Field(description=FILTERS_DESCRIPTION),
    ] = None,
    ordering: Annotated[
        list[InventoryOrdering] | None,
        Field(
            description="Fields to sort by, ascending, the first first. Without it, bookamat"
            " sorts by `date_purchase`, newest first. Inventories can share that date: pass"
            ' e.g. ["date_purchase", "id"] (oldest first) for a fixed order when paging.'
        ),
    ] = None,
    limit: Annotated[int, Field(ge=1, le=100, description="Inventories per page, 1 to 100.")] = 25,
    page: Annotated[int, Field(ge=1, description="The page to return, counted from 1.")] = 1,
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, InventoriesResult]:
    """List one page of the user's inventories (Anlagen) in one bookamat package.

    Inventories are assets written off over several years. `context` names the package
    used and gives `count` (all matching inventories), `page`, `next_page` and
    `previous_page` (`null` at either end). Always read fresh from bookamat, never
    cached.

    In the result: `deductibility_type` is the depreciation type ("Linear",
    "Degressiv", "Sofortabschreibung" or "Keine Abnutzung"); `amounts` hold the
    depreciation per year, as bookamat computes it. Amounts are net decimal strings in
    euros; `date_disposal` is `null` while the inventory is in use; `""` marks a text
    field that isn't set.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        inventories = package.inventories
        found = await inventories.list(ordering=ordering, limit=limit, page=page, **(filters or {}))
        return {
            "context": {**context, **page_context(found)},
            "data": {
                "inventories": [
                    linked(item, context, inventories.item_web_url) for item in found.results
                ]
            },
        }

    return await run(ctx, build)


@mcp.tool(title="Get a bookamat inventory", annotations=READ_ONLY)
async def get_inventory(
    ctx: SessionContext,
    id: Annotated[
        int, Field(description="The inventory's id; it must belong to the package used.")
    ],
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, InventoryResult]:
    """Get one inventory (Anlage) by `id` from one bookamat package.

    Inventories are assets written off over several years. `context` names the package
    used. Always read fresh from bookamat, never cached.

    In the result: `deductibility_type` is the depreciation type ("Linear",
    "Degressiv", "Sofortabschreibung" or "Keine Abnutzung"); `amounts` hold the
    depreciation per year, as bookamat computes it. Amounts are net decimal strings in
    euros; `date_disposal` is `null` while the inventory is in use; `""` marks a text
    field that isn't set.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        inventory = await package.inventories.get(id)
        return {
            "context": context,
            "data": {"inventory": linked(inventory, context, package.inventories.item_web_url)},
        }

    return await run(ctx, build)


Kind = Annotated[
    AttachmentKind,
    Field(description='Whose attachments: "booking" (default) or "inventory".'),
]
"""The ``kind`` parameter of the attachment tools."""

AttachmentId = Annotated[
    int,
    Field(
        description="The attachment's id, as the booking or inventory lists it under"
        " `attachments`; it must be of the `kind` given."
    ),
]
"""The ``id`` parameter of ``get_attachment`` and ``download_attachment``."""


class AttachmentSource(Protocol):
    """What ``get_attachment`` and ``download_attachment`` use of either kind's resource."""

    async def get(self, id: int) -> BookingAttachment | InventoryAttachment:
        """The attachment with ``id``, without its file."""
        ...

    async def download(self, id: int) -> BookingAttachmentDownload | InventoryAttachmentDownload:
        """The attachment with ``id`` and its file."""
        ...


def attachments_of(package: AsyncAccountClient, kind: AttachmentKind) -> AttachmentSource:
    """The package's attachments of ``kind``."""
    return {"booking": package.booking_attachments, "inventory": package.inventory_attachments}[
        kind
    ]


@mcp.tool(title="List bookamat attachments", annotations=READ_ONLY)
async def list_attachments(
    ctx: SessionContext,
    kind: Kind = "booking",
    owner: Annotated[
        int | None,
        Field(
            description="The booking's id (`kind` \"booking\") or the inventory's (`kind`"
            ' "inventory"): only its attachments. Leave it out to list all of the kind.'
        ),
    ] = None,
    ordering: Annotated[
        list[Literal["id", "owner", "name", "size"]] | None,
        Field(
            description="Fields to sort by, ascending, the first first; `owner` is the booking's"
            " or inventory's id. Without it, bookamat sorts by `id`."
        ),
    ] = None,
    limit: Annotated[int, Field(ge=1, le=100, description="Attachments per page, 1 to 100.")] = 25,
    page: Annotated[int, Field(ge=1, description="The page to return, counted from 1.")] = 1,
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, AttachmentsResult]:
    """List one page of the files attached to bookings or inventories in one bookamat package.

    Without their content: `name` is the file name, `size` its size in bytes;
    `download_attachment` returns the file. `context` names the package used and gives
    `count` (all matching attachments), `page`, `next_page` and `previous_page` (`null`
    at either end). Always read fresh from bookamat, never cached.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        found: AsyncPage[BookingAttachment] | AsyncPage[InventoryAttachment]
        if kind == "booking":
            found = await package.booking_attachments.list(
                booking=owner,
                ordering=[f if f != "owner" else "booking" for f in ordering or []],
                limit=limit,
                page=page,
            )
        else:
            found = await package.inventory_attachments.list(
                inventory=owner,
                ordering=[f if f != "owner" else "inventory" for f in ordering or []],
                limit=limit,
                page=page,
            )
        return {
            "context": {**context, **page_context(found)},
            "data": {
                "kind": kind,
                "attachments": [item.model_dump(mode="json") for item in found.results],
            },
        }

    return await run(ctx, build)


@mcp.tool(title="Get a bookamat attachment", annotations=READ_ONLY)
async def get_attachment(
    ctx: SessionContext,
    id: AttachmentId,
    kind: Kind = "booking",
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, AttachmentResult]:
    """Get one file attached to a booking or an inventory, by `id`, without its content.

    `name` is the file name, `size` its size in bytes; `download_attachment` returns
    the file. `context` names the package used. Always read fresh from bookamat,
    never cached.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        attachment = await attachments_of(package, kind).get(id)
        return {
            "context": context,
            "data": {"kind": kind, "attachment": attachment.model_dump(mode="json")},
        }

    return await run(ctx, build)


@mcp.tool(title="Download a bookamat attachment", annotations=READ_ONLY)
async def download_attachment(
    ctx: SessionContext,
    id: AttachmentId,
    kind: Kind = "booking",
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, DownloadResult]:
    """Download one file attached to a booking or an inventory, by `id`.

    The file comes as an embedded resource after the JSON: its `blob` is the content,
    Base64-encoded, its `mimeType` the type (e.g. "application/pdf", "image/jpeg"), its
    `uri` the one `data.uri` names. The JSON holds the attachment (`name`, `size` in
    bytes) and `mimetype`. Check `size` first with `get_attachment` or
    `list_attachments` before downloading a large file. `context` names the package
    used. Always read fresh from bookamat, never cached.
    """

    async def build(client: AsyncClient) -> WithContent:
        package, context = await resolved_package(ctx, client, year, country)
        download = await attachments_of(package, kind).download(id)
        section = "bookings" if kind == "booking" else "inventories"
        uri = (
            f"bookamat://{context['country']}/{context['year']}/{section}/attachments/"
            f"{download.id}/{quote(download.name)}"
        )
        attachment = download.model_dump(mode="json", exclude={"mimetype", "file"})
        blob = BlobResourceContents(uri=uri, mime_type=download.mimetype, blob=download.file)
        return WithContent(
            {
                "context": context,
                "data": {
                    "kind": kind,
                    "attachment": attachment,
                    "mimetype": download.mimetype,
                    "uri": uri,
                },
            },
            [EmbeddedResource(type="resource", resource=blob)],
        )

    return await run(ctx, build)


Month = Annotated[
    int | None,
    Field(ge=1, le=12, description="Only this month, 1 to 12. Not together with `quarter`."),
]
"""The ``month`` parameter of ``get_uva_report`` and ``get_zm_report``."""

Quarter = Annotated[
    int | None,
    Field(ge=1, le=4, description="Only this quarter, 1 to 4. Not together with `month`."),
]
"""The ``quarter`` parameter of ``get_uva_report`` and ``get_zm_report``."""


async def run_report(
    ctx: SessionContext,
    year: int | None,
    country: str | None,
    read: Callable[[AsyncAccountClient], Awaitable[UvaReport | U1Report | ZmReport | E1aReport]],
) -> CallToolResult:
    """Build a report tool's result: the package, then the report ``read`` returns.

    A combination the client refuses (``ValueError``) becomes a tool execution error.
    Caught here only, not in ``run()``: elsewhere a ``ValueError`` can be a bug, or a
    settings error whose text shouldn't reach the model.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        try:
            report = await read(package)
        except ValueError as error:
            raise BookamatError("client:invalid_argument", str(error)) from error
        return {"context": context, "data": {"report": report.model_dump(mode="json")}}

    return await run(ctx, build)


@mcp.tool(title="Get the bookamat UVA report", annotations=READ_ONLY)
async def get_uva_report(
    ctx: SessionContext,
    month: Month = None,
    quarter: Quarter = None,
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, UvaResult]:
    """Get the advance VAT return (Umsatzsteuervoranmeldung, UVA) of one bookamat package.

    Pass `month` or `quarter` for one period; without either, the report covers the whole
    year. How often the user files it is `purchasetax_range` in their Settings
    (`list_user_settings`): "1" monthly, "2" quarterly.

    bookamat calculates the figures from the user's bookings. `index_022` is the form's
    figure (Kennzahl) 022, `index_022_tax` its tax; `index_095_tax` is the VAT payable, or if
    negative the credit. Amounts are decimal strings in euros; a figure the package's year
    doesn't have is `null`. `context` names the package used. Always read fresh from bookamat,
    never cached.
    """
    return await run_report(
        ctx, year, country, lambda package: package.reports.uva(month=month, quarter=quarter)
    )


@mcp.tool(title="Get the bookamat U1 report", annotations=READ_ONLY)
async def get_u1_report(
    ctx: SessionContext, year: Year = None, country: Country = None
) -> Annotated[CallToolResult, U1Result]:
    """Get the annual VAT return (Umsatzsteuererklärung, U1) of one bookamat package.

    Always for the whole year; for a month or quarter, use `get_uva_report`.

    bookamat calculates the figures from the user's bookings. `index_022` is the form's
    figure (Kennzahl) 022, `index_022_tax` its tax; `index_095_tax` is the VAT payable, or if
    negative the credit. `chambercontribution` says whether the user has to pay the chamber
    contribution (Kammerumlage). Amounts are decimal strings in euros; a figure the package's
    year doesn't have is `null`. `context` names the package used. Always read fresh from
    bookamat, never cached.
    """
    return await run_report(ctx, year, country, lambda package: package.reports.u1())


@mcp.tool(title="Get the bookamat ZM report", annotations=READ_ONLY)
async def get_zm_report(
    ctx: SessionContext,
    month: Month = None,
    quarter: Quarter = None,
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, ZmResult]:
    """Get the recapitulative statement (Zusammenfassende Meldung, ZM) of one bookamat package.

    It lists the sales to businesses in other EU countries, one entry per VAT number and kind
    (goods or services). Pass `month` or `quarter` for one period; without either, the report
    covers the whole year. How often the user files it is `ic_report_range` in their Settings
    (`list_user_settings`): "1" monthly, "2" quarterly.

    `amount` is a string of whole euros. `purchasetax_account` is the id of one of the user's
    purchase tax accounts; `lookup_configuration` with `kind` "purchasetax_accounts" gives its
    name. `context` names the package used. Always read fresh from bookamat, never cached.
    """
    return await run_report(
        ctx, year, country, lambda package: package.reports.zm(month=month, quarter=quarter)
    )


@mcp.tool(title="Get the bookamat E1a report", annotations=READ_ONLY)
async def get_e1a_report(
    ctx: SessionContext,
    costcentre: Annotated[
        int | None,
        Field(description="Only the bookings of this cost centre's id. Not together with `tag`."),
    ] = None,
    tag: Annotated[
        int | None,
        Field(description="Only the bookings with this tag's id. Not together with `costcentre`."),
    ] = None,
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, E1aResult]:
    """Get the income tax return's annex (Einkommensteuererklärung, E1a) of one bookamat package.

    Income, expenses and profit of the self-employed, always for the whole year; for
    everything, or for one cost centre or tag. `lookup_configuration` gives their ids (`kind`
    "cost_centres" or "tags"); use the same `year` and `country`, as ids can differ between
    packages. bookamat accepts only cost centres and tags the user activated for filtering in
    reports, and doesn't show which ones are: for any other it answers "object does not
    exist", even if the cost centre or tag exists.

    bookamat calculates the figures from the user's bookings. `index_9040` is the form's
    figure (Kennzahl) 9040; `total` is the taxable profit, or if negative the loss. Amounts
    are decimal strings in euros; a figure the package's year doesn't have is `null`.
    `context` names the package used. Always read fresh from bookamat, never cached.
    """
    return await run_report(
        ctx, year, country, lambda package: package.reports.e1a(costcentre=costcentre, tag=tag)
    )


@mcp.tool(
    title="Refresh bookamat configuration",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
)
async def refresh_configuration(ctx: SessionContext) -> RefreshResult:
    """Forget the user's configuration cached for this session.

    Packages (Accounts), Settings and the configuration lookups (bank accounts, cost
    accounts, tags, …) are answered from a cache for up to 15 minutes, and the
    defaults for year and country come from it too. Call this after the user changed
    them in bookamat; the next calls fetch them again. Calls nothing in bookamat
    itself. `cleared` names the API paths whose answers were forgotten.
    """
    return {"data": {"cleared": await cache(ctx).clear()}}


# Each kind is the name of its resource on the Account client.
ConfigurationKind = Literal[
    "bank_accounts",
    "cost_accounts",
    "purchasetax_accounts",
    "cost_centres",
    "tags",
    "foreign_business_bases",
    "predefined_cost_accounts",
    "predefined_purchasetax_accounts",
    "deductibility_types",
    "exemptions",
]

SEARCHED_FIELDS = ("name", "section", "vatin")
"""The fields ``search`` looks in, where an item has them."""


class LookupData(TypedDict):
    """The entries of one configuration kind."""

    kind: ConfigurationKind
    count: int
    """How many entries ``items`` holds: all of the kind, or those ``search`` matched."""
    items: list[dict[str, Any]]


class LookupResult(TypedDict):
    """The package used and when bookamat answered, then the entries."""

    context: PackageContext
    data: LookupData


def matches(item: dict[str, Any], search: str) -> bool:
    """Whether ``search`` occurs in one of the item's ``SEARCHED_FIELDS``, case ignored."""
    needle = search.casefold()
    return any(needle in str(item.get(field, "")).casefold() for field in SEARCHED_FIELDS)


@mcp.tool(title="Look up bookamat configuration", annotations=READ_ONLY)
async def lookup_configuration(
    ctx: SessionContext,
    kind: Annotated[
        ConfigurationKind,
        Field(description="What to list; the tool description says what each kind holds."),
    ],
    search: Annotated[
        str | None,
        Field(
            description="Keep only entries whose `name`, `section` or `vatin` contains this"
            " text, case ignored. Leave it out to get every entry of the kind."
        ),
    ] = None,
    year: Year = None,
    country: Country = None,
) -> Annotated[CallToolResult, LookupResult]:
    """Look up the user's configuration in one bookamat package, e.g. to find an id by name.

    `kind` picks what to list:

    - The user's own entries, whose ids bookings use: `bank_accounts`
      (Zahlungsmittelkonten), `cost_accounts` (Steuerkonten), `purchasetax_accounts`
      (Umsatzsteuerkonten), `cost_centres` (Kostenstellen), `tags`,
      `foreign_business_bases` (Betriebsstätten, named by `vatin`).
    - What bookamat offers, activated or not: `predefined_cost_accounts` (over 100),
      `predefined_purchasetax_accounts`, `deductibility_types` (depreciation types for
      inventories).
    - `exemptions`: the package's tax exemptions (Freibeträge), one entry with an
      amount per income tax return index (`exemption_9221` …).

    Ids can differ between packages: use the same `year` and `country` as the call that
    needs them.

    `context` names the package used and when bookamat answered (`cached_at`); `stale`
    is true when bookamat couldn't be asked again (a reached limit or a server error)
    and an older answer is served. Cached for up to 15 minutes per kind and package;
    `refresh_configuration` fetches again sooner.

    Codes in the result: `group` of cost and purchase tax accounts "1" income
    (Einnahme), "2" expense (Ausgabe). Amounts and percentages are decimal strings;
    `null` percentages on a cost account mean any value is allowed. A cost account's
    `costaccount` (a purchase tax account's `purchasetaxaccount`) is the id of the
    predefined one it activates; `counter_*` count the bookings and templates using
    an entry.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        package, context = await resolved_package(ctx, client, year, country)
        resource: ListSource[Any] = getattr(package, kind)
        cached = await cache(ctx).list(resource)
        items = [item.model_dump(mode="json") for item in cached.value]
        if search:
            items = [item for item in items if matches(item, search)]
        return {
            "context": {**context, **cache_context(cached)},
            "data": {"kind": kind, "count": len(items), "items": items},
        }

    return await run(ctx, build)


def main() -> None:
    """Entry point of ``bookamate-mcp``."""
    mcp.run("stdio")
