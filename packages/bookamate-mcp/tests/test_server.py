"""The server as an MCP client sees it: a ``bookamate-mcp`` subprocess over stdio."""

import os
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.mark.anyio
async def test_server_initializes_over_stdio(bookamate_mock_env: dict[str, str]) -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "bookamate_mcp"],
        env={**os.environ, **bookamate_mock_env},
    )

    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        result = await session.initialize()

    assert result.server_info.name == "bookamate"
