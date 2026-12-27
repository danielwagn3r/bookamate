"""Inventories (inventories.txt) and their tag assignments (tags_inventories.txt).

Data follows the upstream examples, with synthetic years, in the formats of
docs/bookamat-api/inventories.md, "Field formats": timestamps with microseconds, ``""`` for
unset strings.
"""

import copy
from typing import Any

from bookamate_mock._select import Selection, by_id, has_attachments, has_tag, title_contains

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
    """Fresh copies of the mock's inventories."""
    return copy.deepcopy(_INVENTORIES)


# inventories.txt, "Filter".
# MOCK ONLY: just the filters tests use; the rest answer 501.
# ASSUMPTION (inventories.txt, "Filter"): ``date_purchase_from`` and ``date_purchase_until``
# include their day.
# inventories.txt, "Sortierung": without ``ordering``, newest purchase first.
# ASSUMPTION (docs/bookamat-api/inventories.md, "Default ordering"): inventories bought on
# the same day keep the data's order.
INVENTORIES = Selection(
    filters={
        "title_contains": title_contains,
        "date_purchase_from": lambda item, value: item["date_purchase"] >= value,
        "date_purchase_until": lambda item, value: item["date_purchase"] <= value,
        "has_attachments": has_attachments,
    },
    id_filters={
        "costaccount": lambda item, id: item["costaccount"]["id"] == id,
        "tag": has_tag,
    },
    ordering=("id", "title", "date_purchase", "date_commissioning", "date_disposal"),
    default=("-date_purchase",),
)

# tags_inventories.txt, "Filter" and "Sortierung", its default ``id`` included.
INVENTORY_TAGS = Selection(
    id_filters={"inventory": by_id("inventory"), "tag": by_id("tag")},
    ordering=("id", "inventory", "tag", "name"),
    default=("id",),
)
