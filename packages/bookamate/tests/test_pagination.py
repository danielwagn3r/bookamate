"""Lists page by page and in full, in both client variants, against ``bookamate-mock``.

Shown on Accounts (``/user/accounts/``), with synthetic Accounts added until the list
spans pages; the mock pages as bookamat does (docs/bookamat-api/bookings.md,
"Pagination").
"""

import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, BookamatError, Client

from ._variants import call, collect


@pytest.fixture
def accounts_25(bookamate_mock: MockServer) -> MockServer:
    """25 Accounts: the mock's 3 (ids 100 to 102), then ids 200 to 221."""
    bookamate_mock.state.accounts.extend(
        {"id": 200 + n, "country": "Österreich", "year": 2000 + n, "url": f"/at/{2000 + n}/"}
        for n in range(22)
    )
    return bookamate_mock


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


ALL_IDS = [100, 101, 102, *range(200, 222)]


@pytest.mark.anyio
async def test_list_returns_the_first_page_with_the_total(
    client: AsyncClient | Client, accounts_25: MockServer
) -> None:
    page = await call(client.accounts.list())

    assert (page.count, page.number, len(page.results)) == (25, 1, 10)
    assert page.previous is None
    assert page.next is not None


@pytest.mark.anyio
async def test_iterating_a_page_yields_every_item_of_every_page(
    client: AsyncClient | Client, accounts_25: MockServer
) -> None:
    page = await call(client.accounts.list())

    accounts = await collect(page)

    assert [account.id for account in accounts] == ALL_IDS
    assert len(accounts_25.state.requests) == 3


@pytest.mark.anyio
async def test_stopping_within_the_first_page_sends_no_further_request(
    client: AsyncClient | Client, accounts_25: MockServer
) -> None:
    page = await call(client.accounts.list())

    await collect(page, stop_after=10)

    assert requests(accounts_25) == [("user/accounts/", {})]


@pytest.mark.anyio
async def test_limit_and_page_reach_the_request_and_the_following_pages(
    client: AsyncClient | Client, accounts_25: MockServer
) -> None:
    page = await call(client.accounts.list(limit=10, page=2))

    accounts = await collect(page)

    assert page.number == 2
    assert [account.id for account in accounts] == ALL_IDS[10:]
    assert requests(accounts_25) == [
        ("user/accounts/", {"limit": "10", "page": "2"}),
        ("user/accounts/", {"limit": "10", "page": "3"}),
    ]


@pytest.mark.anyio
async def test_next_and_previous_page_follow_the_links(
    client: AsyncClient | Client, accounts_25: MockServer
) -> None:
    first = await call(client.accounts.list(limit=10))

    second = await call(first.next_page())
    assert second is not None
    back = await call(second.previous_page())

    assert second.number == 2
    assert [account.id for account in second.results] == ALL_IDS[10:20]
    assert back is not None
    assert (back.number, back.results) == (1, first.results)


@pytest.mark.anyio
async def test_next_page_of_the_last_page_and_previous_of_the_first_are_none(
    client: AsyncClient | Client,
) -> None:
    page = await call(client.accounts.list())

    assert await call(page.next_page()) is None
    assert await call(page.previous_page()) is None


@pytest.mark.parametrize("limit", [0, 101])
def test_a_limit_outside_1_to_100_is_refused_before_sending(
    accounts_25: MockServer, bookamate_mock_env: dict[str, str], limit: int
) -> None:
    with Client() as client, pytest.raises(ValueError, match="limit"):
        client.accounts.list(limit=limit)

    assert accounts_25.state.requests == []


def test_a_page_below_1_is_refused_before_sending(
    accounts_25: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    with Client() as client, pytest.raises(ValueError, match="page"):
        client.accounts.list(page=0)

    assert accounts_25.state.requests == []


@pytest.mark.anyio
async def test_a_link_outside_the_api_root_is_not_followed(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # basics.txt, "Pagination": the documented shape, with a link to another host.
    bookamate_mock.state.fail_next(
        200,
        {
            "count": 11,
            "next": "https://example.com/api/v1/user/accounts/?page=2",
            "previous": None,
            "results": [],
        },
    )
    page = await call(client.accounts.list())

    with pytest.raises(BookamatError) as raised:
        await call(page.next_page())

    assert raised.value.code == "client:foreign_link"
    assert len(bookamate_mock.state.requests) == 1


@pytest.mark.anyio
async def test_a_link_whose_page_isnt_a_number_is_refused(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # basics.txt, "Pagination": the documented shape, with a link the client can't number.
    bookamate_mock.state.fail_next(
        200,
        {
            "count": 11,
            "next": f"{bookamate_mock.base_url}user/accounts/?page=last",
            "previous": None,
            "results": [],
        },
    )
    page = await call(client.accounts.list())

    with pytest.raises(BookamatError) as raised:
        await call(page.next_page())

    assert raised.value.code == "client:invalid_link"
    assert len(bookamate_mock.state.requests) == 1
