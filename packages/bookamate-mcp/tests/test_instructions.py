"""The server instructions: the text about the server as a whole that clients give the model."""

import re

import pytest
from mcp import Client
from mcp.types import Tool

from bookamate_mcp.server import mcp


async def instructions_and_tools() -> tuple[str, list[Tool]]:
    """The instructions, on one line, and the tools, as a client gets them."""
    async with Client(mcp) as client:
        tools = (await client.list_tools()).tools
        return " ".join((client.instructions or "").split()), tools


@pytest.mark.anyio
async def test_instructions_name_only_existing_tools() -> None:
    instructions, tools = await instructions_and_tools()

    named = set(re.findall(r"`([a-z]+(?:_[a-z0-9]+)+)`", instructions))

    assert named, "the instructions name no tool"
    fields = {"web_url"}  # of the results, not tools
    assert named - fields <= {tool.name for tool in tools}


@pytest.mark.anyio
async def test_instructions_promise_read_only_while_every_tool_is() -> None:
    instructions, tools = await instructions_and_tools()

    writing = [t.name for t in tools if not (t.annotations and t.annotations.read_only_hint)]

    promised = "can't create, change or delete anything" in instructions
    assert promised == (not writing), f"update the instructions; tools that write: {writing}"


@pytest.mark.anyio
async def test_instructions_look_ids_up_in_the_same_package() -> None:
    instructions, _ = await instructions_and_tools()

    assert "for the same `year` and `country`: ids can differ between packages" in instructions


@pytest.mark.anyio
async def test_instructions_ask_to_link_bookings_and_inventories_with_their_web_url() -> None:
    instructions, _ = await instructions_and_tools()

    assert "When you mention a booking or an inventory, link it with its `web_url`" in instructions
