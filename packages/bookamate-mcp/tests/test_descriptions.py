"""What MCP clients hand the model about each tool: its description and its parameters.

Claude Code, Copilot, Vibe and other clients pass the description as it is and each
parameter's description with the input schema; see the module docstring of
``server.py``.
"""

from typing import cast

import pytest
from mcp import Client
from mcp.types import Tool

from bookamate_mcp.server import mcp


def problems(tool: Tool) -> list[str]:
    """What keeps ``tool`` from the convention: undescribed parameters, doubled backticks."""
    properties: dict[str, dict[str, str]] = tool.input_schema["properties"]
    found = [
        f"{name} has no description"
        for name, schema in properties.items()
        if not schema.get("description")
    ]
    texts = {"description": tool.description or ""} | {
        name: schema.get("description", "") for name, schema in properties.items()
    }
    found += [f"{name} has doubled backticks" for name, text in texts.items() if "``" in text]
    return found


def descriptions(schema: object) -> list[str]:
    """Every ``description`` anywhere in a JSON schema."""
    if isinstance(schema, dict):
        found: list[str] = []
        for key, value in cast(dict[str, object], schema).items():
            found += [value] if key == "description" and isinstance(value, str) else []
            found += descriptions(value)
        return found
    if isinstance(schema, list):
        return [text for item in cast(list[object], schema) for text in descriptions(item)]
    return []


@pytest.mark.anyio
async def test_every_tool_describes_each_parameter_in_markdown() -> None:
    async with Client(mcp) as client:
        tools = (await client.list_tools()).tools

    assert {tool.name: problems(tool) for tool in tools if problems(tool)} == {}


@pytest.mark.anyio
async def test_no_schema_description_has_doubled_backticks() -> None:
    async with Client(mcp) as client:
        tools = (await client.list_tools()).tools

    found = {
        tool.name: [
            text
            for schema in (tool.input_schema, tool.output_schema)
            for text in descriptions(schema)
            if "``" in text
        ]
        for tool in tools
    }
    assert {name: texts for name, texts in found.items() if texts} == {}
