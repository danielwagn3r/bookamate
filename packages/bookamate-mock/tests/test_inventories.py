"""Inventories (upstream ``inventories.txt``).

The mock's inventories live in ``/at/2026/``; data follows the upstream examples.
"""

import httpx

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
