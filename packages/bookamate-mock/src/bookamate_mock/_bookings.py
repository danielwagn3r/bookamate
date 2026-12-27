"""Bookings (bookings.txt) and their tag assignments (tags_bookings.txt).

Data follows the upstream examples, with synthetic years and ids, in the formats of
docs/bookamat-api/bookings.md, "Field formats": timestamps with microseconds, ``""`` for
unset strings.
"""

from typing import Any

from bookamate_mock._select import Selection, by_id, has_attachments, has_tag, title_contains

# bookings.txt, "Liste der Buchungen": the two examples, moved to 2026. The second
# example's cost and purchase tax accounts have their own ids here (upstream repeats the
# first example's with other names).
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

    Only status "1" has a document number (bookings.txt, "Felder").
    """
    return {**booking, "id": id, "status": status, "document_number": "", **fields}


# bookings.txt, "Liste der offenen Buchungen", "Liste der gelöschten Buchungen" and "Liste
# der importierten Buchungen": the same fields as the booked list, without examples.
# MOCK ONLY: these bookings are made up.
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
        # bookings.txt, "Liste der importierten Buchungen": not yet assigned, so no cost
        # or purchase tax account and no group.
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
    """Fresh copies of the mock's bookings, every status."""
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


# bookings.txt, "Filter".
# MOCK ONLY: just the filters tests use; the rest answer 501.
# ASSUMPTION (bookings.txt, "Filter"): ``date_from`` and ``date_until`` include their day and
# leave out bookings without a date, and one matching amount is enough for ``group`` and
# ``costaccount``.
# bookings.txt, "Sortierung": without ``ordering``, by date, title and document number
# ("Belegnummer"), which ``ordering`` doesn't take.
# ASSUMPTION (bookings.txt, "Sortierung"): the number is compared as text, "1-10" before "1-9".
BOOKINGS = Selection(
    filters={
        "group": lambda booking, value: value in _amounts(booking, "group"),
        "title_contains": title_contains,
        "date_from": lambda booking, value: (
            booking["date"] is not None and booking["date"] >= value
        ),
        "date_until": lambda booking, value: (
            booking["date"] is not None and booking["date"] <= value
        ),
        "has_attachments": has_attachments,
    },
    id_filters={
        "costaccount": lambda booking, id: id in _amounts(booking, "costaccount"),
        "tag": has_tag,
    },
    ordering=("id", "title", "date", "date_invoice", "date_delivery", "create_date", "update_date"),
    default=("date", "title", "document_number"),
)

# tags_bookings.txt, "Filter" and "Sortierung", its default ``id`` included.
BOOKING_TAGS = Selection(
    id_filters={"booking": by_id("booking"), "tag": by_id("tag")},
    ordering=("id", "booking", "tag", "name"),
    default=("id",),
)
