"""Bookings and their tag assignments (upstream ``bookings.txt``, ``tags_bookings.txt``).

The mock's bookings live in ``/at/2026/``; data follows the upstream examples, in the
formats docs/bookamat-api/bookings.md records.
"""

from typing import Any

import httpx
import pytest

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}


def get(mock: MockServer, path: str) -> httpx.Response:
    return httpx.get(f"{mock.base_url}at/2026/{path}", headers=AUTH)


def ids(response: httpx.Response) -> list[int]:
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return [item["id"] for item in body["results"]]


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("bookings/", "1"),
        ("bookings/open/", "2"),
        ("bookings/deleted/", "3"),
        ("bookings/imported/", "4"),
    ],
)
def test_each_list_holds_the_bookings_of_its_status(
    bookamate_mock: MockServer, path: str, status: str
) -> None:
    response = get(bookamate_mock, path)

    results = response.json()["results"]
    assert results
    assert {booking["status"] for booking in results} == {status}


def test_a_booked_booking_has_the_live_formats(bookamate_mock: MockServer) -> None:
    booking = get(bookamate_mock, "bookings/").json()["results"][0]

    assert booking["id"] == 6782
    assert booking["document_number"] == "1-1"
    assert booking["create_date"] == "2026-01-01T11:00:00.104512"
    assert booking["vatin"] == ""
    assert booking["amounts"][0]["costaccount"] == {"id": 2369, "name": "Miete und Pacht"}


def test_an_open_booking_has_no_date_and_an_empty_document_number(
    bookamate_mock: MockServer,
) -> None:
    booking = get(bookamate_mock, "bookings/open/").json()["results"][0]

    assert (booking["date"], booking["document_number"]) == (None, "")


def test_an_imported_booking_is_not_yet_assigned(bookamate_mock: MockServer) -> None:
    # docs/bookamat-api/bookings.md, "Imported bookings": as the live probe shows them.
    amount = get(bookamate_mock, "bookings/imported/").json()["results"][0]["amounts"][0]

    assert (amount["costaccount"], amount["purchasetaxaccount"], amount["group"]) == (
        None,
        None,
        "",
    )


def test_the_detail_url_answers_a_booking_of_any_status(bookamate_mock: MockServer) -> None:
    open_id = ids(get(bookamate_mock, "bookings/open/"))[0]

    response = get(bookamate_mock, f"bookings/{open_id}/")

    assert response.status_code == 200
    assert response.json()["status"] == "2"


def test_an_unknown_booking_answers_404(bookamate_mock: MockServer) -> None:
    assert get(bookamate_mock, "bookings/999999/").status_code == 404


def test_bookings_come_by_date_title_and_document_number_without_ordering(
    bookamate_mock: MockServer,
) -> None:
    # bookings.txt, "Sortierung": default "date", "title", Belegnummer.
    bookings = bookamate_mock.state.package("bookings", "at", 2026)
    booked = bookings[0]
    bookings[:] = [
        {**booked, "id": id, "date": date, "title": title, "document_number": number}
        for id, date, title, number in [
            (1, "2026-01-02", "Miete", "1-1"),
            (2, "2026-01-01", "Strom", "1-2"),
            (3, "2026-01-01", "Miete", "1-4"),
            (4, "2026-01-01", "Miete", "1-3"),
        ]
    ]

    assert ids(get(bookamate_mock, "bookings/")) == [4, 3, 2, 1]


@pytest.mark.parametrize("query", ["", "?ordering=title"])
def test_titles_sort_ignoring_case(bookamate_mock: MockServer, query: str) -> None:
    # docs/bookamat-api/bookings.md, "Default ordering"
    bookings = bookamate_mock.state.package("bookings", "at", 2026)
    booked = bookings[0]
    bookings[:] = [
        {**booked, "id": id, "title": title}
        for id, title in [(1, "Strom"), (2, "miete"), (3, "Bahn")]
    ]

    assert ids(get(bookamate_mock, f"bookings/{query}")) == [3, 2, 1]


@pytest.mark.parametrize("field", ["document_number", "-date"])
def test_an_ordering_the_mock_doesnt_apply_answers_501(
    bookamate_mock: MockServer, field: str
) -> None:
    response = get(bookamate_mock, f"bookings/?ordering=date,{field}")

    assert response.status_code == 501
    assert response.json() == {"detail": f"not mocked: ordering {field}"}


def test_ordering_sorts_by_the_given_fields(bookamate_mock: MockServer) -> None:
    assert ids(get(bookamate_mock, "bookings/?ordering=title,id")) == [6782, 6783]
    assert ids(get(bookamate_mock, "bookings/?ordering=update_date")) == [6782, 6783]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("group=2", [6782, 6783]),
        ("group=1", []),
        ("date_from=2026-01-02", [6783]),
        ("date_until=2026-01-01", [6782]),
        ("costaccount=2370", [6783]),
        ("tag=5680", [6783]),
        ("has_attachments=true", [6782]),
        ("has_attachments=false", [6783]),
        ("title_contains=SERVER", [6783]),
    ],
)
def test_filters_select_bookings(
    bookamate_mock: MockServer, query: str, expected: list[int]
) -> None:
    assert ids(get(bookamate_mock, f"bookings/?{query}")) == expected


@pytest.mark.parametrize("path", ["bookings/", "bookings/open/"])
@pytest.mark.parametrize("field", ["date_from", "date_until"])
@pytest.mark.parametrize("value", ["abc", "2026-02-30", "2026-1-5", "20260105"])
def test_a_date_filter_refuses_what_isnt_a_date(
    bookamate_mock: MockServer, path: str, field: str, value: str
) -> None:
    # docs/bookamat-api/bookings.md, "Invalid filter values"
    response = get(bookamate_mock, f"{path}?{field}={value}")

    assert response.status_code == 400
    assert response.json() == {field: ["Enter a valid date."]}


def test_a_date_filter_refuses_what_isnt_a_date_on_an_empty_list(
    bookamate_mock: MockServer,
) -> None:
    bookamate_mock.state.package("bookings", "at", 2026).clear()

    assert get(bookamate_mock, "bookings/?date_from=abc").status_code == 400


@pytest.mark.parametrize("unsupported", ["vatin_contains=DE", "ordering=-date", "tag=abc"])
def test_what_isnt_mocked_answers_501_even_beside_an_invalid_date(
    bookamate_mock: MockServer, unsupported: str
) -> None:
    response = get(bookamate_mock, f"bookings/?date_from=abc&{unsupported}")

    assert response.status_code == 501


def test_a_filter_the_mock_doesnt_apply_answers_501(bookamate_mock: MockServer) -> None:
    response = get(bookamate_mock, "bookings/?vatin_contains=DE")

    assert response.status_code == 501
    assert response.json() == {"detail": "not mocked: filter vatin_contains"}


def test_bookings_of_another_offered_year_are_empty(bookamate_mock: MockServer) -> None:
    response = httpx.get(f"{bookamate_mock.base_url}at/2025/bookings/", headers=AUTH)

    assert response.json()["count"] == 0


def test_a_year_without_a_package_answers_403(bookamate_mock: MockServer) -> None:
    response = httpx.get(f"{bookamate_mock.base_url}at/2019/bookings/", headers=AUTH)

    assert response.status_code == 403


def test_tag_assignments_list_each_tag_of_a_booking(bookamate_mock: MockServer) -> None:
    response = get(bookamate_mock, "bookings/tags/")

    assert response.json()["results"] == [
        {"id": 9723, "booking": 6783, "tag": 5680, "name": "Server"}
    ]


def test_tag_assignments_filter_by_booking_and_tag(bookamate_mock: MockServer) -> None:
    assert ids(get(bookamate_mock, "bookings/tags/?booking=6783")) == [9723]
    assert ids(get(bookamate_mock, "bookings/tags/?booking=6782")) == []
    assert ids(get(bookamate_mock, "bookings/tags/?tag=5680&ordering=name")) == [9723]


def test_a_tag_assignment_has_a_detail_url(bookamate_mock: MockServer) -> None:
    response = get(bookamate_mock, "bookings/tags/9723/")

    assert response.json() == {"id": 9723, "booking": 6783, "tag": 5680, "name": "Server"}
