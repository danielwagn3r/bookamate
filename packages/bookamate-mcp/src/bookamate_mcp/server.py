"""The MCP server, served over stdio.

Every write operation (create, update, delete) gets its own tool, so the MCP
client can ask for approval. Logs go to stderr only: stdout carries the protocol.

A ``BookamatError`` is a tool execution error (ADR 0004): the tool result has
``isError`` and one text block, ``<code>: <message>``, then one line per field error.
"""

import json
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, TypedDict

from bookamate import Account, AsyncClient, BookamatError
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations

mcp = MCPServer("bookamate")

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)


class AccountsData(TypedDict):
    count: int
    accounts: list[Account]


class AccountsResult(TypedDict):
    """Year/country-agnostic, so ``data`` only and no ``context`` (ADR 0006)."""

    data: AccountsData


async def run(build: Callable[[AsyncClient], Awaitable[dict[str, Any]]]) -> CallToolResult:
    """Build a tool's result with a client from the ``BOOKAMATE_*`` environment.

    ``build`` returns the structured result as JSON-compatible data; the SDK checks it
    against the tool's output schema. A ``BookamatError`` becomes a tool execution
    error instead. Tools return the result themselves because a raised ``ToolError``
    would get the SDK's "Error executing tool" prefix.
    """
    try:
        async with AsyncClient.from_env() as client:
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
async def list_user_accounts() -> Annotated[CallToolResult, AccountsResult]:
    """List the user's active bookamat packages (Accounts), one per country and year.

    Each account has the country's name as bookamat returns it (``country``) and the
    two-letter ``country_code`` that other tools take as ``country``. ``count`` is the
    total bookamat reports; ``accounts`` holds the first page of them.
    """

    async def build(client: AsyncClient) -> dict[str, Any]:
        accounts = await client.list_accounts()
        results = [account.model_dump(mode="json") for account in accounts.results]
        return {"data": {"count": accounts.count, "accounts": results}}

    return await run(build)


def main() -> None:
    """Entry point of ``bookamate-mcp``."""
    mcp.run("stdio")
