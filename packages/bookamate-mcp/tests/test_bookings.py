"""The booking tools, called in-process through the SDK's client, against ``bookamate-mock``.

Bookings are never cached (ADR 0011): the mock's request log shows each read.
"""

import asyncio

import pytest
from bookamate_mock import MockServer
from mcp import Client
from mcp.types import CallToolResult

from bookamate_mcp.server import mcp

from ._results import structured


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


def booking_requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(path, params) for path, params in requests(mock) if "/bookings/" in path]


def ids(result: CallToolResult) -> list[int]:
    return [booking["id"] for booking in structured(result)["data"]["bookings"]]


@pytest.fixture
def bookings_25(bookamate_mock: MockServer) -> MockServer:
    """25 booked bookings in /at/2026/: the mock's two, then 23 copies on later dates."""
    bookings = bookamate_mock.state.bookings["/at/2026/"]
    bookings.extend(
        {**bookings[1], "id": 7000 + n, "date": f"2026-02-{n + 1:02d}"} for n in range(23)
    )
    return bookamate_mock


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_list_bookings_lists_the_newest_packages_booked_bookings_with_context(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_bookings")

    assert structured(result)["context"] == {
        "subdomain": None,
        "country": "at",
        "year": 2026,
        "count": 2,
        "page": 1,
        "next_page": None,
        "previous_page": None,
    }
    assert ids(result) == [6782, 6783]
    assert structured(result)["data"]["bookings"][0]["create_date"] == "2026-01-01T11:00:00.104512"
    assert booking_requests(bookamate_mock) == [("at/2026/bookings/", {"limit": "25", "page": "1"})]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("page", "next_page", "previous_page", "first_id"),
    [(1, 2, None, 6782), (2, 3, 1, 7008), (3, None, 2, 7018)],
)
async def test_list_bookings_reports_its_neighbour_pages(
    bookings_25: MockServer,
    bookamate_mock_env: dict[str, str],
    page: int,
    next_page: int | None,
    previous_page: int | None,
    first_id: int,
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_bookings", {"limit": 10, "page": page})

    context = structured(result)["context"]
    assert (context["count"], context["page"]) == (25, page)
    assert (context["next_page"], context["previous_page"]) == (next_page, previous_page)
    assert ids(result)[0] == first_id
    assert booking_requests(bookings_25) == [
        ("at/2026/bookings/", {"limit": "10", "page": str(page)})
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("kind", "path"),
    [("open", "open/"), ("deleted", "deleted/"), ("imported", "imported/")],
)
async def test_list_bookings_reads_the_list_of_its_kind(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str], kind: str, path: str
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_bookings", {"kind": kind})

    assert booking_requests(bookamate_mock) == [
        (f"at/2026/bookings/{path}", {"limit": "25", "page": "1"})
    ]


@pytest.mark.anyio
async def test_filters_and_ordering_reach_the_request(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool(
            "list_bookings",
            {
                "filters": {"group": "2", "date_from": "2026-01-02", "has_attachments": False},
                "ordering": ["date", "id"],
            },
        )

    assert ids(result) == [6783]
    assert booking_requests(bookamate_mock) == [
        (
            "at/2026/bookings/",
            {
                "group": "2",
                "date_from": "2026-01-02",
                "has_attachments": "false",
                "ordering": "date,id",
                "limit": "25",
                "page": "1",
            },
        )
    ]


@pytest.mark.anyio
async def test_filters_and_ordering_are_typed_in_the_input_schema() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    schema = tools["list_bookings"].input_schema
    properties = schema["properties"]
    filters = schema["$defs"]["BookingFilters"]["properties"]
    assert filters["date_from"]["format"] == "date"
    assert filters["has_attachments"]["type"] == "boolean"
    assert filters["costaccount"]["type"] == "integer"
    assert set(filters["group"]["enum"]) == {"1", "2"}
    ordering_ref = properties["ordering"]["anyOf"][0]["items"]["$ref"]
    ordering = schema["$defs"][ordering_ref.removeprefix("#/$defs/")]
    assert set(ordering["enum"]) == {
        "id",
        "title",
        "date",
        "date_invoice",
        "date_delivery",
        "create_date",
        "update_date",
    }
    assert set(properties["kind"]["enum"]) == {"booked", "open", "deleted", "imported"}
    assert (properties["limit"]["default"], properties["limit"]["maximum"]) == (25, 100)


@pytest.mark.anyio
async def test_a_limit_above_100_is_refused(bookamate_mock_env: dict[str, str]) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_bookings", {"limit": 101})

    assert result.is_error


@pytest.mark.anyio
async def test_booking_reads_send_a_request_every_time(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_bookings")
        await client.call_tool("list_bookings")
        await client.call_tool("get_booking", {"id": 6782})
        await client.call_tool("get_booking", {"id": 6782})

    assert [path for path, _ in booking_requests(bookamate_mock)] == [
        "at/2026/bookings/",
        "at/2026/bookings/",
        "at/2026/bookings/6782/",
        "at/2026/bookings/6782/",
    ]


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_get_booking_returns_a_booking_of_any_status_with_context(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("get_booking", {"id": 6790, "year": 2026, "country": "at"})

    assert structured(result)["context"] == {"subdomain": None, "country": "at", "year": 2026}
    assert structured(result)["data"]["booking"]["status"] == "2"


@pytest.mark.anyio
@pytest.mark.usefixtures("example_subdomain")
@pytest.mark.parametrize("kind", ["booked", "open", "deleted", "imported"])
async def test_list_bookings_links_each_booking_to_its_page_without_another_request(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str], kind: str
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_bookings", {"kind": kind})

    links = {b["id"]: b["web_url"] for b in structured(result)["data"]["bookings"]}
    assert links
    assert links == {
        id: f"https://example.bookamat.com/at/2026/buchung/{id}/editieren/" for id in links
    }
    assert len(booking_requests(bookamate_mock)) == 1


@pytest.mark.anyio
@pytest.mark.usefixtures("example_subdomain")
async def test_booking_links_name_the_package_used(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    accounts = bookamate_mock.state.accounts
    accounts.append(
        {**accounts[0], "id": 99, "country": "Deutschland", "year": 2025, "url": "/de/2025/"}
    )
    bookings = bookamate_mock.state.bookings
    bookings["/de/2025/"] = [{**bookings["/at/2026/"][0], "id": 6500}]

    async with Client(mcp) as client:
        listed = await client.call_tool("list_bookings", {"year": 2025, "country": "de"})
        got = await client.call_tool("get_booking", {"id": 6500, "year": 2025, "country": "de"})

    url = "https://example.bookamat.com/de/2025/buchung/6500/editieren/"
    assert [b["web_url"] for b in structured(listed)["data"]["bookings"]] == [url]
    assert structured(got)["data"]["booking"]["web_url"] == url


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_booking_links_are_null_without_a_subdomain(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        listed = await client.call_tool("list_bookings")
        got = await client.call_tool("get_booking", {"id": 6782})

    assert [b["web_url"] for b in structured(listed)["data"]["bookings"]] == [None, None]
    assert structured(got)["data"]["booking"]["web_url"] is None


@pytest.mark.anyio
async def test_get_booking_of_an_unknown_id_is_a_tool_error(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("get_booking", {"id": 999_999})

    assert result.is_error
    assert getattr(result.content[0], "text", "").startswith("api:404")


@pytest.mark.anyio
async def test_parallel_calls_queue_in_one_client_instead_of_overlapping_at_bookamat(
    bookamate_mock: MockServer,
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # basics.txt, "Parallele Requests": bookamat answers 429 to a request sent while
    # another of the same user is in flight. Without retries, only queueing avoids it.
    monkeypatch.setenv("BOOKAMATE_RETRY_ATTEMPTS", "1")
    async with Client(mcp) as client:
        await client.call_tool("list_user_accounts")  # the Accounts are cached from here
        bookamate_mock.state.delay_next(0.3)
        bookings, settings = await asyncio.gather(
            client.call_tool("list_bookings"), client.call_tool("list_user_settings")
        )

    assert not bookings.is_error, bookings.content
    assert not settings.is_error, settings.content


@pytest.mark.anyio
@pytest.mark.parametrize("tool", ["list_bookings", "get_booking"])
async def test_the_booking_tools_name_each_codes_meaning(tool: str) -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    description = tools[tool].description or ""
    assert '"2" open' in description
    assert '"1" income' in description
