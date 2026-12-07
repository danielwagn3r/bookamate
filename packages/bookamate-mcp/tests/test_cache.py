"""The session cache of the user's configuration (ADR 0011), as an MCP client sees it.

Tests either change the mock's data between two calls (a cached answer stays the
same, a fresh one shows the change) or read the mock's request log.
"""

from collections.abc import Iterator

import pytest
from bookamate_mock import MockServer
from mcp import Client
from mcp.types import CallToolResult

from bookamate_mcp import server
from bookamate_mcp._cache import ConfigurationCache
from bookamate_mcp.server import mcp

from ._clock import FakeClock

# user.html, "Accounts": the upstream example's shape, for a package the user adds.
ACCOUNT_2027 = {"id": 103, "country": "Österreich", "year": 2027, "url": "/at/2027/"}


def years(result: CallToolResult) -> list[int]:
    assert result.structured_content is not None
    return [account["year"] for account in result.structured_content["data"]["accounts"]]


@pytest.mark.anyio
async def test_list_user_accounts_answers_from_the_cache_within_a_session(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_accounts")
        bookamate_mock.state.accounts.insert(0, ACCOUNT_2027)
        result = await client.call_tool("list_user_accounts")

    assert years(result) == [2026, 2025, 2024]


@pytest.mark.anyio
async def test_list_user_settings_answers_from_the_cache_within_a_session(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_settings")
        settings = bookamate_mock.state.configuration_list("at", 2026, "user/settings/")
        settings[0]["tax_percent"] = "10.00"
        result = await client.call_tool("list_user_settings")

    assert result.structured_content is not None
    assert result.structured_content["data"]["settings"][0]["tax_percent"] == "20.00"


@pytest.mark.anyio
async def test_list_user_settings_chooses_the_default_year_from_the_cached_accounts(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_accounts")
        bookamate_mock.state.accounts.insert(0, ACCOUNT_2027)
        result = await client.call_tool("list_user_settings")

    assert result.structured_content is not None
    assert result.structured_content["context"]["year"] == 2026


@pytest.mark.anyio
async def test_refresh_configuration_answers_with_what_it_cleared(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("refresh_configuration")

    assert not result.is_error
    assert result.structured_content == {"data": {"cleared": []}}


@pytest.mark.anyio
async def test_refresh_configuration_names_the_paths_it_cleared(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_settings")
        result = await client.call_tool("refresh_configuration")

    assert result.structured_content == {
        "data": {"cleared": ["at/2026/user/settings/", "user/accounts/"]}
    }


@pytest.mark.anyio
async def test_after_refresh_configuration_list_user_accounts_fetches_fresh_data(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_accounts")
        bookamate_mock.state.accounts.insert(0, ACCOUNT_2027)
        await client.call_tool("refresh_configuration")
        result = await client.call_tool("list_user_accounts")

    assert years(result) == [2027, 2026, 2025, 2024]


@pytest.mark.anyio
async def test_after_refresh_configuration_list_user_settings_fetches_fresh_data(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_settings")
        settings = bookamate_mock.state.configuration_list("at", 2026, "user/settings/")
        settings[0]["tax_percent"] = "10.00"
        await client.call_tool("refresh_configuration")
        result = await client.call_tool("list_user_settings")

    assert result.structured_content is not None
    assert result.structured_content["data"]["settings"][0]["tax_percent"] == "10.00"


@pytest.mark.anyio
async def test_settings_of_another_package_are_fetched_not_taken_from_the_cache(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_settings", {"year": 2026})
        result = await client.call_tool("list_user_settings", {"year": 2025})

    assert result.structured_content is not None
    # The mock's Setting id is its package's: 101 is at/2025.
    assert result.structured_content["data"]["settings"][0]["id"] == 101


@pytest.mark.anyio
async def test_a_bookamat_error_is_not_cached(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    # basics.html, "Fehlermeldungen"
    bookamate_mock.state.fail_next(400, {"non_field_errors": ["Invalid request."]})

    async with Client(mcp) as client:
        failed = await client.call_tool("list_user_accounts")
        result = await client.call_tool("list_user_accounts")

    assert failed.is_error
    assert years(result) == [2026, 2025, 2024]


@pytest.mark.anyio
async def test_a_new_session_starts_with_an_empty_cache(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_accounts")
    bookamate_mock.state.accounts.insert(0, ACCOUNT_2027)

    async with Client(mcp) as client:
        result = await client.call_tool("list_user_accounts")

    assert years(result) == [2027, 2026, 2025, 2024]


@pytest.mark.anyio
async def test_refresh_configuration_is_read_only_and_leaves_bookamat_alone() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    annotations = tools["refresh_configuration"].annotations
    assert annotations is not None
    assert annotations.read_only_hint is True
    assert annotations.open_world_hint is False


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeClock]:
    """The clock of every session's cache in this test."""
    fake = FakeClock()
    monkeypatch.setattr(server, "ConfigurationCache", lambda: ConfigurationCache(clock=fake))
    yield fake


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


def add_accounts(mock: MockServer, number: int) -> None:
    """Older synthetic years after the mock's three, in the upstream example's shape."""
    mock.state.accounts.extend(
        {"id": 200 + n, "country": "Österreich", "year": 2023 - n, "url": f"/at/{2023 - n}/"}
        for n in range(number)
    )


@pytest.mark.anyio
async def test_a_second_identical_read_sends_no_request(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_settings")
        await client.call_tool("list_user_settings")

    assert requests(bookamate_mock) == [
        ("user/accounts/", {"limit": "100"}),
        ("at/2026/user/settings/", {"limit": "100"}),
    ]


@pytest.mark.anyio
async def test_a_read_after_15_minutes_sends_a_request(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str], clock: FakeClock
) -> None:
    async with Client(mcp) as client:
        await client.call_tool("list_user_accounts")
        clock.now += 15 * 60 - 1
        await client.call_tool("list_user_accounts")
        clock.now += 1
        await client.call_tool("list_user_accounts")

    assert len(bookamate_mock.state.requests) == 2


@pytest.mark.anyio
async def test_a_list_longer_than_one_page_is_cached_with_every_page(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    add_accounts(bookamate_mock, 120)

    async with Client(mcp) as client:
        result = await client.call_tool("list_user_accounts")
        await client.call_tool("list_user_accounts")

    assert result.structured_content is not None
    data = result.structured_content["data"]
    assert (data["count"], len(data["accounts"])) == (123, 123)
    assert requests(bookamate_mock) == [
        ("user/accounts/", {"limit": "100"}),
        ("user/accounts/", {"limit": "100", "page": "2"}),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize("status", [429, 503])
async def test_after_expiry_a_limit_or_server_error_answers_the_old_list_as_stale(
    bookamate_mock: MockServer,
    bookamate_mock_env: dict[str, str],
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
) -> None:
    monkeypatch.setenv("BOOKAMATE_RETRY_ATTEMPTS", "1")  # no retries (ADR 0010)
    async with Client(mcp) as client:
        fresh = await client.call_tool("list_user_accounts")
        clock.now += 15 * 60
        bookamate_mock.state.accounts.insert(0, ACCOUNT_2027)
        # basics.html, "Parallele Requests"; bookamat documents no 503 body.
        bookamate_mock.state.fail_next(status, {"detail": "Parallel requests are not allowed."})
        stale = await client.call_tool("list_user_accounts")

    assert fresh.structured_content is not None
    assert stale.structured_content is not None
    assert not stale.is_error
    assert years(stale) == [2026, 2025, 2024]
    assert stale.structured_content["context"] == {
        "cached_at": fresh.structured_content["context"]["cached_at"],
        "stale": True,
    }
