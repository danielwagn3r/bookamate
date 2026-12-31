"""The server as an MCP client sees it: a ``bookamate-mcp`` subprocess over stdio."""

import os
import sys
from importlib.metadata import version

import pytest
from mcp import Client, ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture
def server_command(bookamate_mock_env: dict[str, str]) -> StdioServerParameters:
    """How to start the server as a subprocess that talks to the mock."""
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "bookamate_mcp"],
        env={**os.environ, **bookamate_mock_env},
    )


@pytest.mark.anyio
async def test_server_initializes_over_stdio(server_command: StdioServerParameters) -> None:
    async with stdio_client(server_command) as (read, write), ClientSession(read, write) as session:
        result = await session.initialize()

    assert result.server_info.name == "bookamate"
    assert result.server_info.version == version("bookamate-mcp")


@pytest.mark.anyio
async def test_server_sends_its_instructions_over_stdio(
    server_command: StdioServerParameters,
) -> None:
    async with stdio_client(server_command) as (read, write), ClientSession(read, write) as session:
        result = await session.initialize()

    assert result.instructions is not None
    assert result.instructions.startswith("bookamat is online bookkeeping software")


@pytest.mark.anyio
async def test_server_announces_no_change_notifications(
    server_command: StdioServerParameters,
) -> None:
    async with Client(stdio_client(server_command)) as client:
        protocol, capabilities = client.protocol_version, client.server_capabilities

    # Older protocol versions never announced them, so the test would prove nothing.
    assert protocol >= "2026-07-28"
    assert capabilities.tools is not None
    assert not capabilities.tools.list_changed
    assert not (capabilities.prompts and capabilities.prompts.list_changed)
    assert not (capabilities.resources and capabilities.resources.list_changed)
    assert not (capabilities.resources and capabilities.resources.subscribe)


@pytest.mark.anyio
async def test_list_user_accounts_over_stdio_reads_the_mock(
    server_command: StdioServerParameters,
) -> None:
    async with stdio_client(server_command) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        result = await session.call_tool("list_user_accounts", {})

    assert not result.is_error
    assert result.structured_content is not None
    data = result.structured_content["data"]
    assert data["count"] == 3
    assert [account["year"] for account in data["accounts"]] == [2026, 2025, 2024]
