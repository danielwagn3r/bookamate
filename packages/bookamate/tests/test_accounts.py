"""Accounts (``/user/accounts/``) in both client variants, against ``bookamate-mock``.

Error bodies are the upstream docs' examples (basics.html, "Fehlermeldungen" and
"Parallele Requests") unless a test says otherwise; bookamat documents no body for 401.
"""

import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, BookamatError, Client

from ._variants import call

PARALLEL = (
    "Parallel requests are not allowed. Please wait for the response of your previous request."
)


@pytest.mark.anyio
async def test_accounts_list_returns_every_active_package(client: AsyncClient | Client) -> None:
    accounts = await call(client.accounts.list())

    assert accounts.count == 3
    assert [(a.year, a.country, a.url) for a in accounts.results] == [
        (2026, "Österreich", "/at/2026/"),
        (2025, "Österreich", "/at/2025/"),
        (2024, "Österreich", "/at/2024/"),
    ]


@pytest.mark.anyio
async def test_account_country_code_comes_from_its_url(client: AsyncClient | Client) -> None:
    accounts = await call(client.accounts.list())

    assert accounts.results[0].country_code == "at"


@pytest.mark.anyio
async def test_too_many_requests_raises_api_429_with_bookamats_detail(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # A wait beyond the retry budget (ADR 0010) is raised at once.
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "3600"})

    with pytest.raises(BookamatError) as raised:
        await call(client.accounts.list())

    assert (raised.value.code, raised.value.message, raised.value.errors) == (
        "api:429",
        f"{PARALLEL} (retry after 3600 s)",
        {},
    )


@pytest.mark.anyio
async def test_unauthorized_without_a_body_raises_api_401(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    bookamate_mock.state.fail_next(401, {})

    with pytest.raises(BookamatError) as raised:
        await call(client.accounts.list())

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
        await call(client.accounts.list())

    assert (raised.value.code, raised.value.errors) == ("api:400", body)


@pytest.mark.anyio
async def test_accounts_get_returns_one_account_by_id(client: AsyncClient | Client) -> None:
    accounts = await call(client.accounts.list())
    wanted = accounts.results[1]

    account = await call(client.accounts.get(wanted.id))

    assert account == wanted


@pytest.mark.anyio
async def test_accounts_get_of_an_unknown_id_raises_api_404(client: AsyncClient | Client) -> None:
    with pytest.raises(BookamatError) as raised:
        await call(client.accounts.get(999_999))

    assert raised.value.code == "api:404"


@pytest.mark.anyio
async def test_an_error_body_that_isnt_json_gives_the_generic_message(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # bookamat's 404 page until 2026-12-21, shortened (docs/bookamat-api/basics.md,
    # "Packages without access").
    bookamate_mock.state.fail_next(404, "<!DOCTYPE html><title>Seite nicht gefunden</title>")

    with pytest.raises(BookamatError) as raised:
        await call(client.accounts.list())

    assert (raised.value.code, raised.value.message) == (
        "api:404",
        "bookamat answered 404 Not Found",
    )
