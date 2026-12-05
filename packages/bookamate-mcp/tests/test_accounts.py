"""The ``list_user_accounts`` tool, called in-process through the SDK's client."""

from datetime import datetime

import pytest
from bookamate_mock import MockServer
from mcp import Client

from bookamate_mcp.server import mcp

PARALLEL = (
    "Parallel requests are not allowed. Please wait for the response of your previous request."
)


@pytest.mark.anyio
async def test_list_user_accounts_returns_the_accounts_with_their_cache_context(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_user_accounts")

    assert not result.is_error
    assert result.structured_content is not None
    context = result.structured_content.pop("context")
    assert context["stale"] is False
    assert datetime.fromisoformat(context["cached_at"]).tzinfo is not None
    assert result.structured_content == {
        "data": {
            "count": 3,
            "accounts": [
                {
                    "id": 100,
                    "country": "Österreich",
                    "country_code": "at",
                    "year": 2026,
                    "url": "/at/2026/",
                },
                {
                    "id": 101,
                    "country": "Österreich",
                    "country_code": "at",
                    "year": 2025,
                    "url": "/at/2025/",
                },
                {
                    "id": 102,
                    "country": "Österreich",
                    "country_code": "at",
                    "year": 2024,
                    "url": "/at/2024/",
                },
            ],
        }
    }


@pytest.mark.anyio
async def test_a_bookamat_error_becomes_a_tool_error_with_code_and_message(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    # basics.html, "Parallele Requests"; a wait beyond the retry budget (ADR 0010)
    # isn't retried, and the agent learns how long to wait.
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "3600"})

    async with Client(mcp) as client:
        result = await client.call_tool("list_user_accounts")

    assert result.is_error
    assert [(block.type, getattr(block, "text", None)) for block in result.content] == [
        ("text", f"api:429: {PARALLEL} (retry after 3600 s)")
    ]


@pytest.mark.anyio
async def test_a_tool_error_lists_bookamats_field_errors_one_per_line(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    # basics.html, "Fehlermeldungen"
    bookamate_mock.state.fail_next(400, {"costaccount": ["This field may not be null."]})

    async with Client(mcp) as client:
        result = await client.call_tool("list_user_accounts")

    assert result.is_error
    assert [getattr(block, "text", None) for block in result.content] == [
        "api:400: bookamat answered 400 Bad Request\ncostaccount: This field may not be null."
    ]


@pytest.mark.anyio
async def test_list_user_accounts_advertises_country_code_in_its_output_schema() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    schema = tools["list_user_accounts"].output_schema
    assert schema is not None
    account = schema["$defs"]["Account"]
    assert "country_code" in account["properties"]


@pytest.mark.anyio
async def test_list_user_accounts_is_marked_read_only() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    annotations = tools["list_user_accounts"].annotations
    assert annotations is not None
    assert annotations.read_only_hint is True
