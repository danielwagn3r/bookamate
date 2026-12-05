"""Attachments of bookings and of inventories in both client variants, against the mock.

The mock's attachments are those its bookings and inventories list (bookings.txt,
inventories.txt); a download answers the upstream example's content
(attachments_bookings.txt, "Buchungsanhang Download").
"""

import base64

import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, BookamatError, Client

from ._variants import call


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


@pytest.mark.anyio
async def test_booking_attachments_list_filtered_by_booking(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    page = await call(
        client.account("at", 2026).booking_attachments.list(booking=6782, ordering=["name"])
    )

    # The deleted booking 6791 has the other one, beleg.jpg.
    assert [(a.id, a.booking, a.name, a.size) for a in page.results] == [
        (8904, 6782, "Rechnung.pdf", 10700)
    ]
    assert requests(bookamate_mock) == [
        ("at/2026/bookings/attachments/", {"booking": "6782", "ordering": "name"})
    ]


@pytest.mark.anyio
async def test_booking_attachments_get_and_download_with_the_base64_file(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    attachments = client.account("at", 2026).booking_attachments

    attachment = await call(attachments.get(8904))
    download = await call(attachments.download(8904))

    assert (attachment.booking, attachment.name) == (6782, "Rechnung.pdf")
    assert (download.id, download.booking, download.name, download.size) == (
        8904,
        6782,
        "Rechnung.pdf",
        10700,
    )
    assert download.mimetype == "application/pdf"
    assert base64.b64decode(download.file) == b"bookamat test"
    assert [path for path, _ in requests(bookamate_mock)] == [
        "at/2026/bookings/attachments/8904/",
        "at/2026/bookings/attachments/8904/download/",
    ]


@pytest.mark.anyio
async def test_inventory_attachments_list_get_and_download(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    attachments = client.account("at", 2026).inventory_attachments

    page = await call(attachments.list(inventory=7896))
    attachment = await call(attachments.get(8914))
    download = await call(attachments.download(8914))

    assert [(a.id, a.inventory, a.name) for a in page.results] == [(8914, 7896, "Rechnung.pdf")]
    assert attachment == page.results[0]
    assert (download.inventory, download.mimetype) == (7896, "application/pdf")
    assert [path for path, _ in requests(bookamate_mock)] == [
        "at/2026/inventories/attachments/",
        "at/2026/inventories/attachments/8914/",
        "at/2026/inventories/attachments/8914/download/",
    ]


@pytest.mark.anyio
async def test_download_of_an_unknown_attachment_raises_api_404(
    client: AsyncClient | Client,
) -> None:
    with pytest.raises(BookamatError) as raised:
        await call(client.account("at", 2026).booking_attachments.download(999_999))

    assert raised.value.code == "api:404"
