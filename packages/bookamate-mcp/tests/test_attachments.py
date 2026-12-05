"""The attachment tools, called in-process through the SDK's client, against ``bookamate-mock``.

Attachments are never cached (ADR 0011): the mock's request log shows each read.
"""

import base64
from typing import Any

import pytest
from bookamate_mock import MockServer
from mcp import Client
from mcp.types import BlobResourceContents, CallToolResult, EmbeddedResource, TextContent

from bookamate_mcp.server import mcp


def attachment_requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [
        (request.path, request.params)
        for request in mock.state.requests
        if "/attachments/" in request.path
    ]


def structured(result: CallToolResult) -> dict[str, Any]:
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content


@pytest.mark.anyio
async def test_list_attachments_lists_the_bookings_attachments_by_default(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_attachments")

    data = structured(result)["data"]
    assert data["kind"] == "booking"
    assert [(a["id"], a["booking"]) for a in data["attachments"]] == [(8904, 6782), (8905, 6791)]
    assert structured(result)["context"]["count"] == 2
    assert attachment_requests(bookamate_mock) == [
        ("at/2026/bookings/attachments/", {"limit": "25", "page": "1"})
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("kind", "owner", "path", "param"),
    [
        ("booking", 6791, "at/2026/bookings/attachments/", "booking"),
        ("inventory", 7896, "at/2026/inventories/attachments/", "inventory"),
    ],
)
async def test_list_attachments_of_one_owner_with_ordering(
    bookamate_mock: MockServer,
    bookamate_mock_env: dict[str, str],
    kind: str,
    owner: int,
    path: str,
    param: str,
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool(
            "list_attachments", {"kind": kind, "owner": owner, "ordering": ["owner", "name"]}
        )

    [attachment] = structured(result)["data"]["attachments"]
    assert attachment[param] == owner
    assert attachment_requests(bookamate_mock) == [
        (path, {param: str(owner), "ordering": f"{param},name", "limit": "25", "page": "1"})
    ]


@pytest.mark.anyio
async def test_get_attachment_reads_one_of_the_kind(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("get_attachment", {"kind": "inventory", "id": 8914})

    data = structured(result)["data"]
    assert (data["kind"], data["attachment"]["inventory"]) == ("inventory", 7896)
    assert "file" not in data["attachment"]
    assert attachment_requests(bookamate_mock) == [("at/2026/inventories/attachments/8914/", {})]


@pytest.mark.anyio
async def test_download_attachment_embeds_the_file_beside_its_metadata_every_time(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("download_attachment", {"id": 8905})
        await client.call_tool("download_attachment", {"id": 8905})

    data = structured(result)["data"]
    assert (data["attachment"]["booking"], data["attachment"]["name"]) == (6791, "beleg.jpg")
    assert data["mimetype"] == "image/jpeg"
    # The file only once, as an embedded resource: not in the JSON, where it would
    # appear twice (structured content and its text).
    assert "file" not in data["attachment"]
    [text, embedded] = result.content
    assert isinstance(text, TextContent)
    assert "Ym9va2FtYXQgdGVzdA" not in text.text
    assert isinstance(embedded, EmbeddedResource)
    assert isinstance(embedded.resource, BlobResourceContents)
    assert embedded.resource.mime_type == "image/jpeg"
    assert embedded.resource.uri == data["uri"]
    assert base64.b64decode(embedded.resource.blob) == b"bookamat test"
    assert [path for path, _ in attachment_requests(bookamate_mock)] == [
        "at/2026/bookings/attachments/8905/download/",
        "at/2026/bookings/attachments/8905/download/",
    ]


@pytest.mark.anyio
async def test_download_of_an_unknown_attachment_is_a_tool_error(
    bookamate_mock_env: dict[str, str],
) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("download_attachment", {"kind": "inventory", "id": 8904})

    assert result.is_error
    assert getattr(result.content[0], "text", "").startswith("api:404")
