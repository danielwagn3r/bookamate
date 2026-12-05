"""The inventory tools, called in-process through the SDK's client, against ``bookamate-mock``.

Inventories are never cached (ADR 0011): the mock's request log shows each read.
"""

from typing import Any

import pytest
from bookamate_mock import MockServer
from mcp import Client
from mcp.types import CallToolResult

from bookamate_mcp.server import mcp


def inventory_requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [
        (request.path, request.params)
        for request in mock.state.requests
        if "/inventories/" in request.path
    ]


def structured(result: CallToolResult) -> dict[str, Any]:
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content


@pytest.fixture
def no_subdomain(monkeypatch: pytest.MonkeyPatch) -> None:
    """No ``BOOKAMATE_SUBDOMAIN``, whatever the developer's environment sets."""
    monkeypatch.delenv("BOOKAMATE_SUBDOMAIN", raising=False)


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_list_inventories_lists_a_page_with_context(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_inventories", {"limit": 1, "page": 2})

    assert structured(result)["context"] == {
        "subdomain": None,
        "country": "at",
        "year": 2026,
        "count": 2,
        "page": 2,
        "next_page": None,
        "previous_page": 1,
    }
    [monitor] = structured(result)["data"]["inventories"]
    assert (monitor["id"], monitor["deductibility_type"]["name"]) == (7897, "Sofortabschreibung")
    assert inventory_requests(bookamate_mock) == [
        ("at/2026/inventories/", {"limit": "1", "page": "2"})
    ]


@pytest.mark.anyio
async def test_filters_and_ordering_reach_the_request(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool(
            "list_inventories",
            {
                "filters": {"title_contains": "lap", "has_attachments": True},
                "ordering": ["date_purchase", "id"],
            },
        )

    assert [item["id"] for item in structured(result)["data"]["inventories"]] == [7896]
    assert inventory_requests(bookamate_mock) == [
        (
            "at/2026/inventories/",
            {
                "title_contains": "lap",
                "has_attachments": "true",
                "ordering": "date_purchase,id",
                "limit": "25",
                "page": "1",
            },
        )
    ]


@pytest.mark.anyio
async def test_filters_and_ordering_are_typed_in_the_input_schema() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    schema = tools["list_inventories"].input_schema
    filters = schema["$defs"]["InventoryFilters"]["properties"]
    assert filters["date_purchase_from"]["format"] == "date"
    assert filters["has_attachments"]["type"] == "boolean"
    ordering_ref = schema["properties"]["ordering"]["anyOf"][0]["items"]["$ref"]
    ordering = schema["$defs"][ordering_ref.removeprefix("#/$defs/")]
    assert set(ordering["enum"]) == {
        "id",
        "title",
        "date_purchase",
        "date_commissioning",
        "date_disposal",
    }


@pytest.mark.anyio
async def test_inventory_reads_send_a_request_every_time(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_inventories")
        await client.call_tool("list_inventories")
        result = await client.call_tool("get_inventory", {"id": 7896})
        await client.call_tool("get_inventory", {"id": 7896})

    assert structured(result)["data"]["inventory"]["amounts"][0]["residual_value"] == "2000.00"
    assert [path for path, _ in inventory_requests(bookamate_mock)] == [
        "at/2026/inventories/",
        "at/2026/inventories/",
        "at/2026/inventories/7896/",
        "at/2026/inventories/7896/",
    ]


@pytest.mark.anyio
async def test_get_inventory_of_an_unknown_id_is_a_tool_error(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("get_inventory", {"id": 999_999})

    assert result.is_error
    assert getattr(result.content[0], "text", "").startswith("api:404")
