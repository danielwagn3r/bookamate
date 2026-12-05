"""Bookings (upstream ``bookings.txt``) and their tag assignments (``tags_bookings.txt``).

Data follows the upstream examples, with synthetic years and ids, in the formats
docs/bookamat-api/bookings.md records: timestamps with microseconds, ``""`` for
unset strings. Filters the mock doesn't apply answer ``501``, so a test can't rest
on a filter that is silently ignored.
"""

from typing import Any

from bookamate_mock._select import Selection, by_id

# bookings.txt, "Liste der Buchungen": the two examples, moved to 2026. The second
# example's cost account has its own id here (upstream repeats 2369 with another name).
_BOOKED: list[dict[str, Any]] = [
    {
        "id": 6782,
        "status": "1",
        "title": "Büromiete",
        "document_number": "1-1",
        "date": "2026-01-01",
        "date_invoice": None,
        "date_delivery": None,
        "date_order": None,
        "costcentre": {"id": 4523, "name": "Büro"},
        "amounts": [
            {
                "group": "2",
                "bankaccount": {"id": 1254, "name": "Bankkonto"},
                "costaccount": {"id": 2369, "name": "Miete und Pacht"},
                "purchasetaxaccount": {"id": 3476, "name": "Vorsteuer Inland"},
                "amount": "400.00",
                "amount_after_tax": "400.00",
                "tax_percent": "20.00",
                "tax_value": "80.00",
                "deductibility_tax_percent": "100.00",
                "deductibility_tax_value": "80.00",
                "deductibility_amount_percent": "100.00",
                "deductibility_amount_value": "400.00",
                "foreign_business_base": None,
                "country_dep": "",
                "country_rec": "",
            }
        ],
        "tags": [],
        "attachments": [{"id": 8904, "name": "Rechnung.pdf", "size": 10700}],
        "vatin": "",
        "country": "",
        "description": "",
        "create_date": "2026-01-01T11:00:00.104512",
        "update_date": "2026-01-01T11:00:00.104512",
    },
    {
        "id": 6783,
        "status": "1",
        "title": "Servermiete",
        "document_number": "1-2",
        "date": "2026-01-02",
        "date_invoice": "2026-01-02",
        "date_delivery": "2026-01-02",
        "date_order": None,
        "costcentre": None,
        "amounts": [
            {
                "group": "2",
                "bankaccount": {"id": 1255, "name": "Kreditkarte"},
                "costaccount": {"id": 2370, "name": "Lizenzgebühren"},
                "purchasetaxaccount": {"id": 3477, "name": "IG Erwerb von Leistungen"},
                "amount": "400.00",
                "amount_after_tax": "400.00",
                "tax_percent": "20.00",
                "tax_value": "80.00",
                "deductibility_tax_percent": "100.00",
                "deductibility_tax_value": "80.00",
                "deductibility_amount_percent": "100.00",
                "deductibility_amount_value": "400.00",
                "foreign_business_base": None,
                "country_dep": "",
                "country_rec": "",
            }
        ],
        "tags": [{"id": 9723, "tag": 5680, "name": "Server"}],
        "attachments": [],
        "vatin": "DE123456789",
        "country": "DE",
        "description": "",
        "create_date": "2026-01-02T12:00:00.583920",
        "update_date": "2026-01-02T12:00:00.583920",
    },
]


def _other_status(booking: dict[str, Any], id: int, status: str, **fields: Any) -> dict[str, Any]:
    """A booking of another status, made from an example.

    Only status "1" has a document number (bookings.txt, "document_number").
    """
    return {**booking, "id": id, "status": status, "document_number": "", **fields}


# bookings.md, "Field formats": as the live open, deleted and imported lists show them.
_OTHERS: list[dict[str, Any]] = [
    _other_status(
        _BOOKED[0], 6790, "2", title="Reisekosten", date=None, costcentre=None, attachments=[]
    ),
    # attachments_bookings.txt, "Liste der Anhänge für Buchungen": the second example.
    _other_status(
        _BOOKED[0],
        6791,
        "3",
        title="Fehlbuchung",
        attachments=[{"id": 8905, "name": "beleg.jpg", "size": 60300}],
    ),
    _other_status(
        _BOOKED[1],
        6792,
        "4",
        title="Bankimport",
        tags=[],
        date_invoice=None,
        date_delivery=None,
        vatin="",
        country="",
        # bookings.md, "Imported bookings": not yet assigned, so no cost or purchase
        # tax account and no group.
        amounts=[
            {
                **_BOOKED[1]["amounts"][0],
                "group": "",
                "costaccount": None,
                "purchasetaxaccount": None,
            }
        ],
    ),
]


def initial_bookings() -> list[dict[str, Any]]:
    """Fresh copies of the mock's bookings in ``/at/2026/``, every status."""
    return [_copy(booking) for booking in [*_BOOKED, *_OTHERS]]


def _copy(booking: dict[str, Any]) -> dict[str, Any]:
    return {
        **booking,
        "amounts": [dict(amount) for amount in booking["amounts"]],
        "tags": [dict(tag) for tag in booking["tags"]],
        "attachments": [dict(attachment) for attachment in booking["attachments"]],
    }


def _amounts(booking: dict[str, Any], field: str) -> set[Any]:
    """The values of ``field`` across the booking's amounts, ids for objects."""
    values = (amount[field] for amount in booking["amounts"])
    return {value["id"] if isinstance(value, dict) else value for value in values}


# bookings.txt, "Filter": only those tests use; the rest answer 501. "Sortierung":
# without ``ordering``, by ``date`` (bookings.md, "Default ordering"); the order among
# equal dates is unspecified live, by ``id`` here.
BOOKINGS = Selection(
    filters={
        "group": lambda booking, value: value in _amounts(booking, "group"),
        "title_contains": lambda booking, value: value.lower() in booking["title"].lower(),
        "date_from": lambda booking, value: (
            booking["date"] is not None and booking["date"] >= value
        ),
        "date_until": lambda booking, value: (
            booking["date"] is not None and booking["date"] <= value
        ),
        "costaccount": lambda booking, value: int(value) in _amounts(booking, "costaccount"),
        "tag": lambda booking, value: int(value) in {tag["tag"] for tag in booking["tags"]},
        "has_attachments": lambda booking, value: bool(booking["attachments"]) == (value == "true"),
    },
    ordering=("id", "title", "date", "date_invoice", "date_delivery", "create_date", "update_date"),
    default="date,id",
)

# tags_bookings.txt, "Filter" and "Sortierung"; without ``ordering`` by ``id``
# (assumption).
BOOKING_TAGS = Selection(
    filters={"booking": by_id("booking"), "tag": by_id("tag")},
    ordering=("id", "booking", "tag", "name"),
    default="id",
)


def tag_assignments(bookings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every tag of every booking, as ``/bookings/tags/`` lists them (by id)."""
    return assignments(bookings, "tags", "booking")


def assignments(owners: list[dict[str, Any]], field: str, owner: str) -> list[dict[str, Any]]:
    """Every entry of each owner's ``field`` with the owner's id as ``owner``, by id.

    E.g. a booking's ``tags`` as ``/bookings/tags/`` lists them, with ``booking``.
    """
    found = [{**entry, owner: item["id"]} for item in owners for entry in item[field]]
    return sorted(found, key=lambda entry: entry["id"])
