"""Inventories (upstream ``inventories.txt``) and their tag assignments (``tags_inventories.txt``).

Data follows the upstream examples, with synthetic years, in the formats
docs/bookamat-api/inventories.md records: timestamps with microseconds, ``""`` for
unset strings.
"""

import copy
from typing import Any

from bookamate_mock._bookings import assignments
from bookamate_mock._select import Selection, by_id

# inventories.txt, "Liste der Anlagen": the two examples, moved from 2015 to 2026.
# Upstream's create and update dates lack the "T" in two places; written as the
# live API sends them here.
_INVENTORIES: list[dict[str, Any]] = [
    {
        "id": 7896,
        "title": "Laptop",
        "date_purchase": "2026-01-14",
        "date_commissioning": "2026-01-15",
        "date_disposal": None,
        "amount_after_tax": "3000.00",
        "deductibility_percent": "100.00",
        "deductibility_amount": "3000.00",
        "deductibility_declining_percent": None,
        "deductibility_switch_year": None,
        "deductibility_years": 3,
        "deductibility_type": {"id": 1, "name": "Linear"},
        "costaccount": {"id": 2388, "name": "Betriebs- und Geschäftsausstattung"},
        "costcentre": {"id": 4512, "name": "Marketing"},
        "tags": [{"id": 8915, "tag": 5680, "name": "Hardware"}],
        "amounts": [
            {
                "year": 2026,
                "depreciation_percent": "33.33",
                "depreciation_amount": "1000.00",
                "cumulated_depreciation": "1000.00",
                "residual_value": "2000.00",
            },
            {
                "year": 2027,
                "depreciation_percent": "33.33",
                "depreciation_amount": "1000.00",
                "cumulated_depreciation": "2000.00",
                "residual_value": "1000.00",
            },
            {
                "year": 2028,
                "depreciation_percent": "33.33",
                "depreciation_amount": "1000.00",
                "cumulated_depreciation": "3000.00",
                "residual_value": "0.00",
            },
        ],
        "attachments": [{"id": 8914, "name": "Rechnung.pdf", "size": 10700}],
        "description": "",
        "seller": "",
        "create_date": "2026-01-16T17:00:00.120345",
        "update_date": "2026-01-16T17:00:00.120345",
    },
    {
        "id": 7897,
        "title": "Monitor",
        "date_purchase": "2026-05-14",
        "date_commissioning": "2026-05-15",
        "date_disposal": None,
        "amount_after_tax": "400.00",
        "deductibility_percent": "100.00",
        "deductibility_amount": "400.00",
        "deductibility_declining_percent": None,
        "deductibility_switch_year": None,
        "deductibility_years": 1,
        "deductibility_type": {"id": 3, "name": "Sofortabschreibung"},
        "costaccount": {"id": 2389, "name": "Geringwertige WG (Abschreibung)"},
        "costcentre": None,
        "tags": [],
        "amounts": [
            {
                "year": 2026,
                "depreciation_percent": "100.00",
                "depreciation_amount": "400.00",
                "cumulated_depreciation": "400.00",
                "residual_value": "0.00",
            }
        ],
        "attachments": [],
        "description": "",
        "seller": "",
        "create_date": "2026-05-16T17:00:00.498211",
        "update_date": "2026-05-16T17:00:00.498211",
    },
]


def initial_inventories() -> list[dict[str, Any]]:
    """Fresh copies of the mock's inventories in ``/at/2026/``."""
    return copy.deepcopy(_INVENTORIES)


# inventories.txt, "Filter": only those tests use; the rest answer 501. "Sortierung":
# no default upstream; by ``id`` here (assumption, inventories.md).
INVENTORIES = Selection(
    filters={
        "title_contains": lambda item, value: value.lower() in item["title"].lower(),
        "date_purchase_from": lambda item, value: item["date_purchase"] >= value,
        "date_purchase_until": lambda item, value: item["date_purchase"] <= value,
        "costaccount": lambda item, value: item["costaccount"]["id"] == int(value),
        "tag": lambda item, value: int(value) in {tag["tag"] for tag in item["tags"]},
        "has_attachments": lambda item, value: bool(item["attachments"]) == (value == "true"),
    },
    ordering=("id", "title", "date_purchase", "date_commissioning", "date_disposal"),
    default="id",
)

# tags_inventories.txt, "Filter" and "Sortierung"; without ``ordering`` by ``id``
# (assumption).
INVENTORY_TAGS = Selection(
    filters={"inventory": by_id("inventory"), "tag": by_id("tag")},
    ordering=("id", "inventory", "tag", "name"),
    default="id",
)


def inventory_tags(inventories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every tag of every inventory, as ``/inventories/tags/`` lists them (by id)."""
    return assignments(inventories, "tags", "inventory")
