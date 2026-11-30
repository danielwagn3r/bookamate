"""Accounts (``/user/accounts/``) in both client variants, against ``bookamate-mock``.

Error bodies are the upstream docs' examples (basics.html, "Fehlermeldungen" and
"Parallele Requests"); bookamat documents no body for 401.
"""

import inspect
from collections.abc import Awaitable

import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, BookamatError, Client

PARALLEL = (
    "Parallel requests are not allowed. Please wait for the response of your previous request."
)


async def call[T](result: T | Awaitable[T]) -> T:
    """Await the async variant's result; the sync variant's is already there."""
    if inspect.isawaitable(result):
        return await result
    return result


@pytest.mark.anyio
async def test_list_accounts_returns_every_active_package(client: AsyncClient | Client) -> None:
    accounts = await call(client.list_accounts())

    assert accounts.count == 3
    assert [(a.year, a.country, a.url) for a in accounts.results] == [
        (2026, "Österreich", "/at/2026/"),
        (2025, "Österreich", "/at/2025/"),
        (2024, "Österreich", "/at/2024/"),
    ]


@pytest.mark.anyio
async def test_account_country_code_comes_from_its_url(client: AsyncClient | Client) -> None:
    accounts = await call(client.list_accounts())

    assert accounts.results[0].country_code == "at"


@pytest.mark.anyio
async def test_too_many_requests_raises_api_429_with_bookamats_detail(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "1"})

    with pytest.raises(BookamatError) as raised:
        await call(client.list_accounts())

    assert (raised.value.code, raised.value.message, raised.value.errors) == (
        "api:429",
        PARALLEL,
        {},
    )


@pytest.mark.anyio
async def test_unauthorized_without_a_body_raises_api_401(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    bookamate_mock.state.fail_next(401, {})

    with pytest.raises(BookamatError) as raised:
        await call(client.list_accounts())

    assert raised.value.code == "api:401"
    assert raised.value.message == "bookamat answered 401 Unauthorized"


@pytest.mark.anyio
async def test_bad_request_carries_the_field_errors(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    body = {
        "costaccount": ["This field may not be null."],
        "non_field_errors": [
            "deductibility_amount_percent is blocked with the selected cost account."
        ],
    }
    bookamate_mock.state.fail_next(400, body)

    with pytest.raises(BookamatError) as raised:
        await call(client.list_accounts())

    assert (raised.value.code, raised.value.errors) == ("api:400", body)
