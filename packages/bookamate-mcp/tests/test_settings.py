"""The ``list_user_settings`` tool, called in-process through the SDK's client.

Choosing the package is tested in ``test_resolve.py``; these tests check the tool
end to end, against ``bookamate-mock``.
"""

import json

import pytest
from mcp import Client
from mcp.types import Tool

from bookamate_mcp.server import mcp

# user.txt, "Grundeinstellungen"; the mock's id is the package's.
SETTING_2026 = {
    "id": 100,
    "group": "1",
    "purchasetax": True,
    "purchasetax_range": "1",
    "accounting_method": "cash",
    "ic_report_range": "1",
    "tax_percent": "20.00",
    "deductibility_tax_percent": "100.00",
    "deductibility_amount_percent": "100.00",
}


@pytest.fixture
def no_subdomain(monkeypatch: pytest.MonkeyPatch) -> None:
    """No ``BOOKAMATE_SUBDOMAIN``, whatever the developer's environment sets."""
    monkeypatch.delenv("BOOKAMATE_SUBDOMAIN", raising=False)


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_without_arguments_lists_the_newest_packages_settings_with_its_context(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_user_settings")

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["context"].pop("cached_at")
    assert result.structured_content == {
        "context": {"subdomain": None, "country": "at", "year": 2026, "stale": False},
        "data": {"count": 1, "settings": [SETTING_2026]},
    }


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain")
async def test_explicit_year_and_country_choose_that_package(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_user_settings", {"year": 2025, "country": "AT"})

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["context"].pop("cached_at")
    assert result.structured_content["context"] == {
        "subdomain": None,
        "country": "at",
        "year": 2025,
        "stale": False,
    }
    assert result.structured_content["data"]["settings"][0]["id"] == 101


@pytest.mark.anyio
async def test_the_configured_subdomain_ends_up_in_the_context(
    bookamate_mock_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BOOKAMATE_SUBDOMAIN", "example")

    async with Client(mcp) as client:
        result = await client.call_tool("list_user_settings")

    assert result.structured_content is not None
    assert result.structured_content["context"]["subdomain"] == "example"


@pytest.mark.anyio
async def test_a_year_without_a_package_is_a_tool_error_naming_the_available_ones(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_user_settings", {"year": 2019})

    assert result.is_error
    assert [getattr(block, "text", None) for block in result.content] == [
        "client:unknown_account: no package for 2019; available: at/2026, at/2025, at/2024"
    ]


@pytest.mark.anyio
async def test_list_user_settings_advertises_context_and_data_and_is_read_only() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    tool = tools["list_user_settings"]
    assert tool.output_schema is not None
    assert set(tool.output_schema["properties"]) == {"context", "data"}
    assert tool.annotations is not None
    assert tool.annotations.read_only_hint is True


async def settings_tool() -> Tool:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    return tools["list_user_settings"]


@pytest.mark.anyio
async def test_list_user_settings_describes_the_codes() -> None:
    # user.txt, "Grundeinstellungen": the codes' meanings.
    description = (await settings_tool()).description or ""

    for meaning in ("monthly", "quarterly", "IST", "SOLL", "input tax"):
        assert meaning in description


@pytest.mark.anyio
async def test_list_user_settings_output_schema_describes_each_code() -> None:
    schema = (await settings_tool()).output_schema
    assert schema is not None
    fields = schema["$defs"]["Setting"]["properties"]
    described = {name: json.dumps(field) for name, field in fields.items()}

    assert "quarterly" in described["purchasetax_range"]
    assert "quarterly" in described["ic_report_range"]
    assert "SOLL" in described["accounting_method"]
    assert "input tax" in described["group"]
