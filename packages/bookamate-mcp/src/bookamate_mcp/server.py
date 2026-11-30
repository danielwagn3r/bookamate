"""The MCP server, served over stdio.

Every write operation (create, update, delete) gets its own tool, so the MCP
client can ask for approval. Logs go to stderr only: stdout carries the protocol.

A ``BookamatError`` becomes a tool error result (``isError``), as the MCP spec asks for
errors the model should see. Its text is the SDK's ``Error executing tool <name>: ``
followed by a JSON object with the error's ``code``, ``message`` and ``errors``
(ADR 0007, departing from ADR 0004's mapping).
"""

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TypedDict

from bookamate import Account, AsyncClient, BookamatError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

mcp = MCPServer("bookamate")

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)


class AccountsData(TypedDict):
    count: int
    accounts: list[Account]


class AccountsResult(TypedDict):
    """Year/country-agnostic, so ``data`` only and no ``context`` (ADR 0006)."""

    data: AccountsData


@asynccontextmanager
async def bookamat_client() -> AsyncGenerator[AsyncClient]:
    """Yield a client from the ``BOOKAMATE_*`` environment, mapping errors to tool errors.

    A ``BookamatError`` raised while the client is in use becomes a ``ToolError`` (ADR 0007).
    """
    try:
        async with AsyncClient.from_env() as client:
            yield client
    except BookamatError as error:
        payload = {"code": error.code, "message": error.message, "errors": error.errors}
        raise ToolError(json.dumps(payload, ensure_ascii=False)) from error


@mcp.tool(title="List bookamat accounts", annotations=READ_ONLY)
async def list_user_accounts() -> AccountsResult:
    """List the user's active bookamat packages (Accounts), one per country and year.

    Each account has the country's name as bookamat returns it (``country``) and the
    two-letter ``country_code`` that other tools take as ``country``. ``count`` is the
    total bookamat reports; ``accounts`` holds the first page of them.
    """
    async with bookamat_client() as client:
        accounts = await client.list_accounts()
    return {"data": {"count": accounts.count, "accounts": accounts.results}}


def main() -> None:
    """Entry point of ``bookamate-mcp``."""
    mcp.run("stdio")
