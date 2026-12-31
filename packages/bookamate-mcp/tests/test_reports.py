"""The report tools, called in-process through the SDK's client, against ``bookamate-mock``.

Reports are never cached (ADR 0011): the mock's request log shows each read.
"""

from typing import Any, cast

import pytest
from bookamate_mock import MockServer
from mcp import Client

from bookamate_mcp.server import mcp

from ._results import structured


def report_requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [
        (request.path, request.params)
        for request in mock.state.requests
        if "/reports/" in request.path
    ]


@pytest.mark.anyio
@pytest.mark.usefixtures("no_subdomain", "bookamate_mock_env")
@pytest.mark.parametrize(
    ("tool", "arguments", "path", "figure"),
    [
        ("get_uva_report", {"quarter": 1}, "uva/", ("index_095_tax", "700.00")),
        ("get_u1_report", {}, "u1/", ("chambercontribution_paid", "120.00")),
        ("get_zm_report", {"month": 3}, "zm/", ("date_from", "2026-03-01")),
        ("get_e1a_report", {"costcentre": 4512}, "e1a/", ("costcentre", 4512)),
    ],
)
async def test_a_report_comes_with_its_package(
    bookamate_mock: MockServer,
    tool: str,
    arguments: dict[str, Any],
    path: str,
    figure: tuple[str, object],
) -> None:
    async with Client(mcp) as client:
        result = structured(await client.call_tool(tool, arguments))

    assert result["context"] == {"subdomain": None, "country": "at", "year": 2026}
    name, value = figure
    assert result["data"]["report"][name] == value
    query = {key: str(given) for key, given in arguments.items()}
    assert report_requests(bookamate_mock) == [(f"at/2026/reports/{path}", query)]


@pytest.mark.anyio
@pytest.mark.usefixtures("bookamate_mock_env")
async def test_another_year_leaves_its_missing_figures_null() -> None:
    async with Client(mcp) as client:
        result = structured(await client.call_tool("get_uva_report", {"year": 2024}))

    assert result["context"]["year"] == 2024
    assert result["data"]["report"]["index_124"] is None


@pytest.mark.anyio
@pytest.mark.usefixtures("bookamate_mock_env")
async def test_reports_send_a_request_every_time(bookamate_mock: MockServer) -> None:
    async with Client(mcp) as client:
        await client.call_tool("get_u1_report")
        await client.call_tool("get_u1_report")

    assert report_requests(bookamate_mock) == [("at/2026/reports/u1/", {})] * 2


@pytest.mark.anyio
@pytest.mark.usefixtures("bookamate_mock_env")
@pytest.mark.parametrize(
    ("tool", "arguments", "message"),
    [
        ("get_uva_report", {"month": 1, "quarter": 1}, "use either month or quarter, not both"),
        ("get_zm_report", {"month": 1, "quarter": 1}, "use either month or quarter, not both"),
        ("get_e1a_report", {"costcentre": 1, "tag": 1}, "use either costcentre or tag, not both"),
    ],
)
async def test_a_refused_combination_is_a_readable_tool_error(
    bookamate_mock: MockServer, tool: str, arguments: dict[str, int], message: str
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool(tool, arguments)

    assert result.is_error
    assert getattr(result.content[0], "text", "") == f"client:invalid_argument: {message}"
    assert report_requests(bookamate_mock) == []


@pytest.mark.anyio
@pytest.mark.usefixtures("bookamate_mock_env")
async def test_a_cost_centre_bookamat_does_not_accept_is_a_tool_error() -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("get_e1a_report", {"costcentre": 1})

    assert result.is_error
    text = getattr(result.content[0], "text", "")
    assert text.startswith("api:400")
    assert 'costcentre: Invalid pk "1" - object does not exist.' in text


def undescribed(schema: Any) -> list[str]:
    """The fields without a description, those of nested objects (a ZM's entries) included."""
    if isinstance(schema, list):
        return [name for part in cast("list[Any]", schema) for name in undescribed(part)]
    if not isinstance(schema, dict):
        return []
    node = cast("dict[str, Any]", schema)
    fields: dict[str, Any] = node.get("properties", {})
    missing = [name for name, spec in fields.items() if not spec.get("description")]
    return missing + [name for part in node.values() for name in undescribed(part)]


@pytest.mark.anyio
async def test_every_figure_is_described_in_the_output_schema() -> None:
    async with Client(mcp) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    for name, model in [
        ("get_uva_report", "UvaReport"),
        ("get_u1_report", "U1Report"),
        ("get_zm_report", "ZmReport"),
        ("get_e1a_report", "E1aReport"),
    ]:
        schema = tools[name].output_schema
        assert schema is not None
        assert undescribed(schema["$defs"][model]) == []
