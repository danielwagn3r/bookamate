"""Inventories and their tag assignments in both client variants, against ``bookamate-mock``.

The mock's inventories follow the upstream examples (inventories.txt), in ``/at/2026/``.
"""

from datetime import date, datetime
from decimal import Decimal

import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, Client

from ._variants import call, collect


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


@pytest.mark.anyio
async def test_list_returns_the_inventories_typed_with_their_depreciation(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    page = await call(client.account("at", 2026).inventories.list())

    # inventories.txt, "Sortierung": without `ordering`, newest purchase first.
    assert [inventory.id for inventory in page.results] == [7897, 7896]
    # "Liste der Anlagen": the first example, moved to 2026.
    laptop = page.results[1]
    assert (laptop.title, laptop.date_purchase, laptop.date_disposal) == (
        "Laptop",
        date(2026, 1, 14),
        None,
    )
    assert laptop.deductibility_type.name == "Linear"
    assert laptop.costcentre is not None
    assert laptop.costcentre.name == "Marketing"
    assert [(a.year, a.residual_value) for a in laptop.amounts] == [
        (2026, Decimal("2000.00")),
        (2027, Decimal("1000.00")),
        (2028, Decimal("0.00")),
    ]
    assert [(t.id, t.tag, t.name) for t in laptop.tags] == [(8915, 5680, "Hardware")]
    assert [(a.id, a.size) for a in laptop.attachments] == [(8914, 10700)]
    assert laptop.create_date == datetime(2026, 1, 16, 17, 0, 0, 120345)
    assert requests(bookamate_mock) == [("at/2026/inventories/", {})]


@pytest.mark.anyio
async def test_filters_and_ordering_reach_the_request_as_bookamat_spells_them(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    page = await call(
        client.account("at", 2026).inventories.list(
            date_purchase_from=date(2026, 5, 1),
            has_attachments=False,
            ordering=["date_purchase", "id"],
            limit=5,
        )
    )

    assert [inventory.id for inventory in page.results] == [7897]
    assert requests(bookamate_mock) == [
        (
            "at/2026/inventories/",
            {
                "date_purchase_from": "2026-05-01",
                "has_attachments": "false",
                "ordering": "date_purchase,id",
                "limit": "5",
            },
        )
    ]


@pytest.mark.anyio
async def test_get_returns_one_inventory(client: AsyncClient | Client) -> None:
    monitor = await call(client.account("at", 2026).inventories.get(7897))

    assert (monitor.title, monitor.costcentre, monitor.tags) == ("Monitor", None, [])


@pytest.mark.anyio
async def test_inventory_tags_list_filtered_by_inventory(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    page = await call(
        client.account("at", 2026).inventory_tags.list(inventory=7896, ordering=["name"])
    )

    assert [(tag.id, tag.inventory, tag.tag, tag.name) for tag in page.results] == [
        (8915, 7896, 5680, "Hardware")
    ]
    assert requests(bookamate_mock) == [
        ("at/2026/inventories/tags/", {"inventory": "7896", "ordering": "name"})
    ]


@pytest.mark.anyio
async def test_inventory_tags_get_returns_one_assignment(client: AsyncClient | Client) -> None:
    tag = await call(client.account("at", 2026).inventory_tags.get(8915))

    assert (tag.inventory, tag.tag) == (7896, 5680)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("resource", "path", "ids"),
    [
        ("inventories", "inventories/", [7897, 7896]),
        ("inventory_tags", "inventories/tags/", [8915, 8916]),
        ("inventory_attachments", "inventories/attachments/", [8914, 8916]),
        ("booking_attachments", "bookings/attachments/", [8904, 8905]),
    ],
)
async def test_iterating_pages_through_every_item(
    client: AsyncClient | Client,
    bookamate_mock: MockServer,
    resource: str,
    path: str,
    ids: list[int],
) -> None:
    # The monitor gets a tag and an attachment, so each list has two items.
    monitor = bookamate_mock.state.inventories["/at/2026/"][1]
    monitor["tags"] = [{"id": 8916, "tag": 5684, "name": "Dienstreise"}]
    monitor["attachments"] = [{"id": 8916, "name": "beleg.jpg", "size": 60300}]

    page = await call(getattr(client.account("at", 2026), resource).list(limit=1))
    found = await collect(page)

    assert [item.id for item in found] == ids
    assert requests(bookamate_mock) == [
        (f"at/2026/{path}", {"limit": "1"}),
        (f"at/2026/{path}", {"limit": "1", "page": "2"}),
    ]
