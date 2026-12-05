"""What MCP clients hand the model about each tool: its description and its parameters.

Claude Code, Copilot, Vibe and other clients pass the description as it is and each
parameter's description with the input schema; see the module docstring of
``server.py``.
"""

import pytest
from mcp import Client

from bookamate_mcp.server import mcp

# The tools whose descriptions follow the module docstring of ``server.py``.
DESCRIBED_TOOLS = [
    "lookup_configuration",
    "list_user_accounts",
    "list_user_settings",
    "list_bookings",
    "get_booking",
]


@pytest.mark.anyio
@pytest.mark.parametrize("name", DESCRIBED_TOOLS)
async def test_a_tool_describes_each_parameter_in_markdown(name: str) -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    tool = tools[name]
    properties = tool.input_schema["properties"]
    assert [
        parameter for parameter, schema in properties.items() if not schema.get("description")
    ] == []
    texts = [tool.description or "", *(schema["description"] for schema in properties.values())]
    assert [text for text in texts if "``" in text] == []
