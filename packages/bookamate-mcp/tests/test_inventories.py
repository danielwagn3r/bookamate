"""The inventory tools, called in-process through the SDK's client, against ``bookamate-mock``.

Inventories are never cached (ADR 0011): the mock's request log shows each read.
"""

import pytest
from bookamate_mock import MockServer
from mcp import Client

from bookamate_mcp.server import mcp

from ._results import structured


def inventory_requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [
        (request.path, request.params)
        for request in mock.state.requests
        if "/inventories/" in request.path
    ]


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
    [laptop] = structured(result)["data"]["inventories"]
    assert (laptop["id"], laptop["deductibility_type"]["name"]) == (7896, "Linear")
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


@pytest.mark.anyio
@pytest.mark.usefixtures("example_subdomain")
async def test_inventories_link_to_their_page_without_another_request(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        listed = await client.call_tool("list_inventories")
        got = await client.call_tool("get_inventory", {"id": 7896})

    links = {i["id"]: i["web_url"] for i in structured(listed)["data"]["inventories"]}
    assert links == {
        7896: "https://example.bookamat.com/at/2026/anlage/7896/editieren/",
        7897: "https://example.bookamat.com/at/2026/anlage/7897/editieren/",
    }
    assert structured(got)["data"]["inventory"]["web_url"] == links[7896]
    assert len(inventory_requests(bookamate_mock)) == 2


@pytest.mark.anyio
@pytest.mark.usefixtures("example_subdomain")
async def test_inventory_links_name_the_package_used(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    accounts = bookamate_mock.state.accounts
    accounts.append(
        {**accounts[0], "id": 99, "country": "Deutschland", "year": 2025, "url": "/de/2025/"}
    )
    inventories = bookamate_mock.state.inventories
    inventories["/de/2025/"] = [{**inventories["/at/2026/"][0], "id": 7500}]

    async with Client(mcp) as client:
        listed = await client.call_tool("list_inventories", {"year": 2025, "country": "de"})
        got = await client.call_tool("get_inventory", {"id": 7500, "year": 2025, "country": "de"})

    url = "https://example.bookamat.com/de/2025/anlage/7500/editieren/"
    assert [i["web_url"] for i in structured(listed)["data"]["inventories"]] == [url]
    assert structured(got)["data"]["inventory"]["web_url"] == url


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_inventory_links_are_null_without_a_subdomain(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        listed = await client.call_tool("list_inventories")
        got = await client.call_tool("get_inventory", {"id": 7896})

    assert [i["web_url"] for i in structured(listed)["data"]["inventories"]] == [None, None]
    assert structured(got)["data"]["inventory"]["web_url"] is None
