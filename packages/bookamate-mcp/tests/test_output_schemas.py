"""Every tool's output against its advertised output schema, formats enforced.

MCP clients such as the MCP Inspector and Claude Code reject a result that breaks
its output schema, formats included; the SDK and pydantic don't check formats. The
checks for ``date-time`` and ``date`` are registered here (RFC 3339, as JSON Schema
defines them), since ``jsonschema`` enforces them only with extra packages.
"""

import re
from datetime import date, datetime
from typing import Any, get_args

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from mcp import Client

from bookamate_mcp.server import ConfigurationKind, mcp

FORMATS = FormatChecker(formats=())


@FORMATS.checks("date-time", raises=ValueError)
def is_date_time(value: object) -> bool:
    """RFC 3339 ``date-time``: a date, ``T``, a time, and a time zone."""
    if not isinstance(value, str):
        return True
    if "T" not in value.upper():
        return False
    return datetime.fromisoformat(value).tzinfo is not None


@FORMATS.checks("date", raises=ValueError)
def is_date(value: object) -> bool:
    """RFC 3339 ``full-date``: ``YYYY-MM-DD``."""
    if not isinstance(value, str):
        return True
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)) and bool(date.fromisoformat(value))


CALLS: list[tuple[str, dict[str, Any]]] = [
    ("list_user_accounts", {}),
    ("list_user_settings", {}),
    ("list_bookings", {}),
    ("list_bookings", {"kind": "open"}),
    ("list_bookings", {"kind": "deleted"}),
    ("list_bookings", {"kind": "imported"}),
    ("get_booking", {"id": 6782}),
    ("get_booking", {"id": 6792}),
    ("list_inventories", {}),
    ("get_inventory", {"id": 7896}),
    ("get_inventory", {"id": 7897}),
    ("list_attachments", {}),
    ("list_attachments", {"kind": "inventory"}),
    ("get_attachment", {"id": 8904}),
    ("get_attachment", {"kind": "inventory", "id": 8914}),
    ("download_attachment", {"id": 8905}),
    ("download_attachment", {"kind": "inventory", "id": 8914}),
    ("get_uva_report", {}),
    ("get_uva_report", {"year": 2024, "month": 2}),
    ("get_u1_report", {}),
    ("get_zm_report", {}),
    ("get_e1a_report", {}),
    ("get_e1a_report", {"year": 2024, "tag": 5684}),
    ("refresh_configuration", {}),
    *[("lookup_configuration", {"kind": kind}) for kind in get_args(ConfigurationKind)],
]


@pytest.mark.anyio
@pytest.mark.parametrize("subdomain", ["no_subdomain", "example_subdomain"])
@pytest.mark.parametrize(("tool", "arguments"), CALLS)
async def test_the_output_validates_against_the_output_schema_with_formats(
    request: pytest.FixtureRequest,
    bookamate_mock_env: dict[str, str],
    tool: str,
    arguments: dict[str, Any],
    subdomain: str,
) -> None:
    request.getfixturevalue(subdomain)
    async with Client(mcp) as client:
        listed_tools = (await client.list_tools()).tools
        schemas = {listed.name: listed.output_schema for listed in listed_tools}
        result = await client.call_tool(tool, arguments)

    assert not result.is_error, result.content
    schema = schemas[tool]
    assert schema is not None
    validator = Draft202012Validator(schema, format_checker=FORMATS)
    found = validator.iter_errors(  # pyright: ignore[reportUnknownMemberType]  # stub overload
        result.structured_content
    )
    errors = [f"{'/'.join(map(str, error.absolute_path))}: {error.message}" for error in found]
    assert errors == []


@pytest.mark.anyio
@pytest.mark.parametrize("model", ["LinkedBooking", "LinkedInventory"])
async def test_the_output_schemas_describe_the_web_link(model: str) -> None:
    async with Client(mcp) as client:
        tools = (await client.list_tools()).tools

    found = [
        definitions[model]
        for tool in tools
        if model in (definitions := (tool.output_schema or {}).get("$defs", {}))
    ]
    assert len(found) == 2, "the list tool and the get tool"
    for schema in found:
        web_url = schema["properties"]["web_url"]
        assert {option["type"] for option in web_url["anyOf"]} == {"string", "null"}
        assert "web UI" in web_url["description"]
        assert "`null` if the server has no subdomain" in web_url["description"]
        assert "web_url" in schema["required"]


def test_the_format_checks_reject_what_mcp_clients_reject() -> None:
    assert not FORMATS.conforms("2026-01-01T11:00:00.104512", "date-time")
    assert FORMATS.conforms("2026-01-01T11:00:00.104512+01:00", "date-time")
    assert not FORMATS.conforms("2026-1-1", "date")


@pytest.mark.anyio
async def test_every_registered_tool_has_a_call_in_calls() -> None:
    # ADR 0011, "Confirmation": tool tests against the mock. A new tool needs a call
    # in CALLS, and behaviour tests like test_bookings.py.
    async with Client(mcp) as client:
        registered = {tool.name for tool in (await client.list_tools()).tools}

    called = {tool for tool, _ in CALLS}
    assert (registered - called, called - registered) == (set(), set())
