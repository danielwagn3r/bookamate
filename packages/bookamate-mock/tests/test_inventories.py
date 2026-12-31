"""Inventories (upstream ``inventories.txt``).

The mock's inventories live in ``/at/2026/``; data follows the upstream examples.
"""

import httpx
import pytest

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}


def test_inventories_come_newest_purchase_first_without_ordering(
    bookamate_mock: MockServer,
) -> None:
    # inventories.txt, "Sortierung": default "-date_purchase".
    inventories = bookamate_mock.state.package("inventories", "at", 2026)
    inventories[:] = [
        {**inventories[0], "id": id, "date_purchase": date}
        for id, date in [(1, "2026-03-01"), (2, "2026-05-01"), (3, "2026-01-01")]
    ]

    response = httpx.get(f"{bookamate_mock.base_url}at/2026/inventories/", headers=AUTH)

    assert [item["id"] for item in response.json()["results"]] == [2, 1, 3]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("date_purchase_from=2026-03-01", [2, 1]),
        ("date_purchase_until=2026-03-01", [1, 3]),
    ],
)
def test_date_filters_include_their_day(
    bookamate_mock: MockServer, query: str, expected: list[int]
) -> None:
    inventories = bookamate_mock.state.package("inventories", "at", 2026)
    inventories[:] = [
        {**inventories[0], "id": id, "date_purchase": date}
        for id, date in [(1, "2026-03-01"), (2, "2026-05-01"), (3, "2026-01-01")]
    ]

    response = httpx.get(f"{bookamate_mock.base_url}at/2026/inventories/?{query}", headers=AUTH)

    assert [item["id"] for item in response.json()["results"]] == expected


@pytest.mark.parametrize("field", ["date_purchase_from", "date_purchase_until"])
def test_a_date_filter_refuses_what_isnt_a_date(bookamate_mock: MockServer, field: str) -> None:
    # docs/bookamat-api/bookings.md, "Invalid filter values"
    response = httpx.get(f"{bookamate_mock.base_url}at/2026/inventories/?{field}=abc", headers=AUTH)

    assert response.status_code == 400
    assert response.json() == {field: ["Enter a valid date."]}
