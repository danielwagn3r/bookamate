"""The session cache of the user's configuration (ADR 0005), as an MCP client sees it.

Each test changes the mock's data between two calls: a cached answer stays the
same, a fresh one shows the change.
"""

import pytest
from bookamate_mock import MockServer
from mcp import Client
from mcp.types import CallToolResult

from bookamate_mcp.server import mcp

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
        bookamate_mock.state.settings["/at/2026/"][0]["tax_percent"] = "10.00"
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
    assert result.structured_content == {"data": {"cleared": ["accounts", "settings"]}}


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
        bookamate_mock.state.settings["/at/2026/"][0]["tax_percent"] = "10.00"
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
