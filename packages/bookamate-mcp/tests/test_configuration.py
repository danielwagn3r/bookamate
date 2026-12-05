"""The ``lookup_configuration`` tool, called in-process through the SDK's client.

Against ``bookamate-mock``: configuration is cached (ADR 0011), so the mock's request
log shows which lookups reached bookamat.
"""

from typing import Any, get_args

import pytest
from bookamate_mock import MockServer
from mcp import Client
from mcp.types import CallToolResult, Tool

from bookamate_mcp.server import ConfigurationKind, mcp

# tags.txt, "Liste der Tags": the upstream example.
TAGS = [
    {
        "id": 5684,
        "name": "Dienstreise",
        "counter_booked_bookings": 17,
        "counter_open_bookings": 0,
        "counter_deleted_bookings": 0,
        "counter_bookingtemplates": 0,
        "counter_inventories": 0,
    },
    {
        "id": 5685,
        "name": "Rechnung fehlt",
        "counter_booked_bookings": 9,
        "counter_open_bookings": 1,
        "counter_deleted_bookings": 0,
        "counter_bookingtemplates": 0,
        "counter_inventories": 0,
    },
]


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


def structured(result: CallToolResult) -> dict[str, Any]:
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content


def ids(result: CallToolResult) -> list[int]:
    return [item["id"] for item in structured(result)["data"]["items"]]


@pytest.fixture
def no_subdomain(monkeypatch: pytest.MonkeyPatch) -> None:
    """No ``BOOKAMATE_SUBDOMAIN``, whatever the developer's environment sets."""
    monkeypatch.delenv("BOOKAMATE_SUBDOMAIN", raising=False)


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_a_kind_lists_every_entry_of_the_newest_package_with_its_context(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("lookup_configuration", {"kind": "tags"})

    content = structured(result)
    assert content["context"].pop("cached_at")
    assert content == {
        "context": {"subdomain": None, "country": "at", "year": 2026, "stale": False},
        "data": {"kind": "tags", "count": 2, "items": TAGS},
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("kind", "first_id"),
    [
        # The first item of each upstream example; the exemption's id is the package's.
        ("bank_accounts", 1254),
        ("cost_accounts", 2361),
        ("purchasetax_accounts", 3475),
        ("cost_centres", 4512),
        ("tags", 5684),
        ("foreign_business_bases", 9801),
        ("predefined_cost_accounts", 120),
        ("predefined_purchasetax_accounts", 211),
        ("deductibility_types", 1),
        ("exemptions", 100),
    ],
)
async def test_every_kind_answers_with_its_entries(
    bookamate_mock_env: dict[str, str], kind: str, first_id: int
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("lookup_configuration", {"kind": kind})

    assert ids(result)[0] == first_id
    assert structured(result)["data"]["count"] == len(ids(result))


@pytest.mark.anyio
async def test_predefined_cost_accounts_come_with_every_page(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool(
            "lookup_configuration", {"kind": "predefined_cost_accounts"}
        )

    # configuration.md, "More than 100 predefined cost accounts": the mock has 110.
    assert structured(result)["data"]["count"] == 110
    assert [params for path, params in requests(bookamate_mock) if "configuration/" in path] == [
        {"limit": "100"},
        {"limit": "100", "page": "2"},
    ]


@pytest.mark.anyio
async def test_repeated_lookups_answer_from_the_cache(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        for kind in get_args(ConfigurationKind):
            await client.call_tool("lookup_configuration", {"kind": kind})
        sent = len(bookamate_mock.state.requests)
        for kind in get_args(ConfigurationKind):
            await client.call_tool("lookup_configuration", {"kind": kind})
            await client.call_tool("lookup_configuration", {"kind": kind, "search": "x"})

    assert len(bookamate_mock.state.requests) == sent


@pytest.mark.anyio
async def test_refresh_configuration_forgets_the_lookups(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("lookup_configuration", {"kind": "tags"})
        bookamate_mock.state.configuration["/at/2026/"]["preferences/tags/"].pop()
        await client.call_tool("refresh_configuration")
        result = await client.call_tool("lookup_configuration", {"kind": "tags"})

    assert ids(result) == [5684]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("kind", "search", "found"),
    [
        ("cost_accounts", "VERSICH", [2362]),  # name, case ignored
        ("predefined_cost_accounts", "betriebseinnahmen", [120]),  # section
        ("foreign_business_bases", "DE2345", [9802]),  # vatin
        ("tags", "nothing like it", []),
    ],
)
async def test_search_keeps_the_entries_containing_it(
    bookamate_mock_env: dict[str, str], kind: str, search: str, found: list[int]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("lookup_configuration", {"kind": kind, "search": search})

    assert ids(result) == found
    assert structured(result)["data"]["count"] == len(found)


@pytest.mark.anyio
async def test_explicit_year_and_country_choose_that_package(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool(
            "lookup_configuration", {"kind": "exemptions", "year": 2025, "country": "AT"}
        )

    content = structured(result)
    assert (content["context"]["country"], content["context"]["year"]) == ("at", 2025)
    assert ids(result) == [101]


@pytest.mark.anyio
async def test_a_year_without_a_package_is_a_tool_error_naming_the_available_ones(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("lookup_configuration", {"kind": "tags", "year": 2019})

    assert result.is_error
    assert [getattr(block, "text", None) for block in result.content] == [
        "client:unknown_account: no package for 2019; available: at/2026, at/2025, at/2024"
    ]


async def lookup_tool() -> Tool:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    return tools["lookup_configuration"]


@pytest.mark.anyio
async def test_the_input_schema_lists_the_kinds_and_the_tool_is_read_only() -> None:
    tool = await lookup_tool()

    assert tool.input_schema["properties"]["kind"]["enum"] == [
        "bank_accounts",
        "cost_accounts",
        "purchasetax_accounts",
        "cost_centres",
        "tags",
        "foreign_business_bases",
        "predefined_cost_accounts",
        "predefined_purchasetax_accounts",
        "deductibility_types",
        "exemptions",
    ]
    assert tool.input_schema["required"] == ["kind"]
    assert tool.annotations is not None
    assert tool.annotations.read_only_hint is True


@pytest.mark.anyio
async def test_the_description_names_the_group_codes() -> None:
    # configuration.txt: "1" Einnahme, "2" Ausgabe.
    description = (await lookup_tool()).description or ""

    assert '"1" income' in description
    assert '"2" expense' in description
