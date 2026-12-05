"""The MCP server, served over stdio.

Every write operation (create, update, delete) gets its own tool, so the MCP
client can ask for approval. Logs go to stderr only: stdout carries the protocol.

A ``BookamatError`` is a tool execution error (ADR 0004): the tool result has
``isError`` and one text block, ``<code>: <message>``, then one line per field error.

The user's Accounts and Settings are cached per session, one stdio connection, for
15 minutes or until ``refresh_configuration`` (ADR 0005, ADR 0007).
"""

import json
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Any, TypedDict

from bookamate import AsyncClient, BookamatError
from bookamate.models import Account, Setting
from mcp.server.mcpserver import Context, MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from bookamate_mcp._cache import ConfigurationCache
from bookamate_mcp._resolve import resolve_account


@asynccontextmanager
async def session_cache(_: MCPServer[ConfigurationCache]) -> AsyncGenerator[ConfigurationCache]:
    """Give each server run an empty cache (ADR 0005).

    The SDK enters the lifespan once per run; over stdio, which ``main`` serves,
    that is one connection, so one MCP session.
    """
    yield ConfigurationCache()


mcp = MCPServer("bookamate", lifespan=session_cache)

SessionContext = Context[ConfigurationCache, Any]


def cache(ctx: SessionContext) -> ConfigurationCache:
    """Return this session's configuration cache."""
    return ctx.request_context.lifespan_context


READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)


class AccountsData(TypedDict):
    """The user's Accounts: bookamat's total and the first page."""

    count: int
    accounts: list[Account]


class AccountsResult(TypedDict):
    """Year/country-agnostic, so ``data`` only and no ``context`` (ADR 0006)."""

    data: AccountsData


class PackageContext(TypedDict):
    """The package a per-package tool worked on (ADR 0006)."""

    subdomain: str | None
    country: str
    year: int


class SettingsData(TypedDict):
    """The package's Settings: bookamat's total and the first page."""

    count: int
    settings: list[Setting]


class SettingsResult(TypedDict):
    """The result of ``list_user_settings``: the package used, then its Settings.

    Per-package, so ``context`` names the package (ADR 0006).
    """

    context: PackageContext
    data: SettingsData


class RefreshData(TypedDict):
    """What ``refresh_configuration`` forgot."""

    cleared: list[str]


class RefreshResult(TypedDict):
    """Year/country-agnostic, so ``data`` only and no ``context`` (ADR 0006)."""

    data: RefreshData


async def run(build: Callable[[AsyncClient], Awaitable[dict[str, Any]]]) -> CallToolResult:
    """Build a tool's result with a client from the ``BOOKAMATE_*`` environment.

    ``build`` returns the structured result as JSON-compatible data; the SDK checks it
    against the tool's output schema. A ``BookamatError`` becomes a tool execution
    error instead. Tools return the result themselves because a raised ``ToolError``
    would get the SDK's "Error executing tool" prefix.
    """
    try:
        async with AsyncClient() as client:
            structured = await build(client)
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
    two-letter ``country_code`` that other tools take as ``country``. ``count`` is the
    total bookamat reports; ``accounts`` holds the first page of them. Cached for up to
    15 minutes; ``refresh_configuration`` fetches them again sooner.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        accounts = await cache(ctx).accounts(client)
        results = [account.model_dump(mode="json") for account in accounts.results]
        return {"data": {"count": accounts.count, "accounts": results}}

    return await run(build)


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
    which package was used. Cached for up to 15 minutes per package;
    ``refresh_configuration`` fetches them again sooner.

    Codes in the result: ``group`` "1" input tax deductible, "2" not input tax
    deductible (e.g. small businesses); ``purchasetax_range`` (VAT return, UVA) and
    ``ic_report_range`` (recapitulative statement, ZM) "1" monthly, "2" quarterly;
    ``accounting_method`` "cash" VAT due on payment (IST), "accrual" VAT due on
    invoicing (SOLL).
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        accounts = await cache(ctx).accounts(client)
        account = resolve_account(accounts.results, country=country, year=year)
        settings = await cache(ctx).settings(client, account.country_code, account.year)
        results = [setting.model_dump(mode="json") for setting in settings.results]
        return {
            "context": {
                "subdomain": client.subdomain,
                "country": account.country_code,
                "year": account.year,
            },
            "data": {"count": settings.count, "settings": results},
        }

    return await run(build)


@mcp.tool(
    title="Refresh bookamat configuration",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
)
async def refresh_configuration(ctx: SessionContext) -> RefreshResult:
    """Forget the user's Accounts and Settings cached for this session.

    ``list_user_accounts`` and ``list_user_settings`` answer from a cache for up to 15
    minutes, and the defaults for year and country come from it too.
    Call this after the user changed their packages or settings in bookamat; the next
    calls fetch them again. Calls nothing in bookamat itself. ``cleared`` names what
    was forgotten.
    """
    await cache(ctx).clear()
    return {"data": {"cleared": ["accounts", "settings"]}}


def main() -> None:
    """Entry point of ``bookamate-mcp``."""
    mcp.run("stdio")
