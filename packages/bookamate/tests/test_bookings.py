"""Bookings and their tag assignments in both client variants, against ``bookamate-mock``.

The mock's bookings follow the upstream examples (bookings.txt), in ``/at/2026/``.
"""

from datetime import date, datetime
from decimal import Decimal

import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, BookamatError, Client
from bookamate.models import AmountGroup, BookingStatus

from ._variants import call, collect


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


@pytest.mark.anyio
async def test_list_returns_the_booked_bookings_typed(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    page = await call(client.account("at", 2026).bookings.list())

    first = page.results[0]
    assert [booking.id for booking in page.results] == [6782, 6783]
    assert first.status is BookingStatus.BOOKED
    assert first.date == date(2026, 1, 1)
    assert first.create_date == datetime(2026, 1, 1, 11, 0, 0, 104512)
    assert first.amounts[0].group is AmountGroup.EXPENSE
    assert first.amounts[0].tax_value == Decimal("80.00")
    assert first.costcentre is not None
    assert first.costcentre.name == "Büro"
    assert requests(bookamate_mock) == [("at/2026/bookings/", {})]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("kind", "path", "status"),
    [
        ("list_open", "open/", BookingStatus.OPEN),
        ("list_deleted", "deleted/", BookingStatus.DELETED),
        ("list_imported", "imported/", BookingStatus.IMPORTED),
    ],
)
async def test_each_other_list_returns_the_bookings_of_its_status(
    client: AsyncClient | Client,
    bookamate_mock: MockServer,
    kind: str,
    path: str,
    status: BookingStatus,
) -> None:
    page = await call(getattr(client.account("at", 2026).bookings, kind)())

    assert page.results
    assert {booking.status for booking in page.results} == {status}
    assert requests(bookamate_mock) == [(f"at/2026/bookings/{path}", {})]


@pytest.mark.anyio
async def test_an_open_booking_has_no_date_and_no_document_number(
    client: AsyncClient | Client,
) -> None:
    page = await call(client.account("at", 2026).bookings.list_open())

    assert (page.results[0].date, page.results[0].document_number) == (None, "")


@pytest.mark.anyio
async def test_filters_and_ordering_reach_the_request_as_bookamat_spells_them(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    page = await call(
        client.account("at", 2026).bookings.list(
            group=AmountGroup.EXPENSE,
            date_from=date(2026, 1, 2),
            has_attachments=False,
            ordering=["date", "id"],
        )
    )

    assert [booking.id for booking in page.results] == [6783]
    assert requests(bookamate_mock) == [
        (
            "at/2026/bookings/",
            {
                "group": "2",
                "date_from": "2026-01-02",
                "has_attachments": "false",
                "ordering": "date,id",
            },
        )
    ]


@pytest.mark.anyio
async def test_the_other_lists_take_the_same_filters(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    await call(client.account("at", 2026).bookings.list_deleted(costaccount=2369, limit=5))

    assert requests(bookamate_mock) == [
        ("at/2026/bookings/deleted/", {"costaccount": "2369", "limit": "5"})
    ]


@pytest.mark.anyio
async def test_iterating_pages_through_every_booking_with_the_filters_kept(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    bookings = bookamate_mock.state.bookings["/at/2026/"]
    bookings.extend({**bookings[1], "id": 7000 + n, "date": "2026-02-01"} for n in range(4))

    page = await call(client.account("at", 2026).bookings.list(group=AmountGroup.EXPENSE, limit=2))
    found = await collect(page)

    assert [booking.id for booking in found] == [6782, 6783, 7000, 7001, 7002, 7003]
    assert [params for _, params in requests(bookamate_mock)] == [
        {"group": "2", "limit": "2"},
        {"group": "2", "limit": "2", "page": "2"},
        {"group": "2", "limit": "2", "page": "3"},
    ]


@pytest.mark.anyio
async def test_get_returns_a_booking_of_any_status(client: AsyncClient | Client) -> None:
    booking = await call(client.account("at", 2026).bookings.get(6790))

    assert booking.status is BookingStatus.OPEN


@pytest.mark.anyio
async def test_get_of_an_unknown_booking_raises_api_404(client: AsyncClient | Client) -> None:
    with pytest.raises(BookamatError) as raised:
        await call(client.account("at", 2026).bookings.get(999_999))

    assert raised.value.code == "api:404"


@pytest.mark.anyio
async def test_booking_tags_list_filtered_by_booking(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    page = await call(client.account("at", 2026).booking_tags.list(booking=6783, ordering=["name"]))

    assert [(tag.id, tag.booking, tag.tag, tag.name) for tag in page.results] == [
        (9723, 6783, 5680, "Server")
    ]
    assert requests(bookamate_mock) == [
        ("at/2026/bookings/tags/", {"booking": "6783", "ordering": "name"})
    ]


@pytest.mark.anyio
async def test_booking_tags_get_returns_one_assignment(client: AsyncClient | Client) -> None:
    tag = await call(client.account("at", 2026).booking_tags.get(9723))

    assert (tag.booking, tag.tag) == (6783, 5680)


@pytest.mark.anyio
async def test_an_imported_booking_parses_with_its_unassigned_amounts(
    client: AsyncClient | Client,
) -> None:
    page = await call(client.account("at", 2026).bookings.list_imported())

    amount = page.results[0].amounts[0]
    assert (amount.costaccount, amount.purchasetaxaccount, amount.group) == (None, None, "")


@pytest.mark.anyio
async def test_an_answer_that_doesnt_fit_the_model_raises_client_invalid_response(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # The documented shape with a status the upstream docs don't list.
    bookamate_mock.state.bookings["/at/2026/"][0]["status"] = "9"

    with pytest.raises(BookamatError) as raised:
        await call(client.account("at", 2026).bookings.get(6782))

    assert raised.value.code == "client:invalid_response"
    assert "status" in raised.value.message
