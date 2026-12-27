"""Bookings and their tag assignments (upstream ``bookings.txt``, ``tags_bookings.txt``).

Field formats as docs/bookamat-api/bookings.md records them: timestamps with
microseconds and without a time zone, ``""`` for strings that aren't set.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, TypedDict

from pydantic import ConfigDict, with_config

from bookamate.models._base import Choice, LocalDateTime, Nested, Response


class BookingStatus(Choice):
    """A booking's status (Buchungsstatus).

    "1": booked (gebucht); "2": open (offen); "3": deleted (gelöscht); "4": imported
    (importiert).
    """

    BOOKED = "1"
    """Booked (gebucht), with a document number."""
    OPEN = "2"
    """Open (offen): without a booking date yet."""
    DELETED = "3"
    """Deleted (gelöscht): restorable."""
    IMPORTED = "4"
    """Imported (importiert), e.g. from a bank statement; bookamat doesn't let it be changed."""


class AmountGroup(Choice):
    """Whether an amount is income or expense (Einnahme oder Ausgabe).

    "1": income (Einnahme); "2": expense (Ausgabe).
    """

    INCOME = "1"
    """Income (Einnahme)."""
    EXPENSE = "2"
    """Expense (Ausgabe)."""


class Reference(Nested):
    """Another resource a booking refers to, by id and name."""

    id: int
    name: str


class ForeignBusinessBaseReference(Nested):
    """A foreign business base (Ausländische Betriebsstätte) an amount refers to."""

    id: int
    vatin: str


class Amount(Nested):
    """One amount of a booking (Betrag); a booking has 1 to 10.

    Amounts are gross unless named otherwise; they can be negative (credit notes,
    refunds).
    """

    group: AmountGroup | Literal[""]
    """Income or expense, set by the cost account; ``""`` while it has none."""
    bankaccount: Reference
    """The bank account (Zahlungsmittelkonto)."""
    costaccount: Reference | None
    """The cost account (Steuerkonto); ``None`` on an imported booking not yet assigned."""
    purchasetaxaccount: Reference | None
    """The purchase tax account (Umsatzsteuerkonto); ``None`` like ``costaccount``."""
    amount: Decimal
    """Gross amount (Bruttobetrag)."""
    amount_after_tax: Decimal
    """Net amount (Nettobetrag); equals ``amount`` for reverse-charge accounts."""
    tax_percent: Decimal
    """VAT rate in percent."""
    tax_value: Decimal
    """VAT in euros."""
    deductibility_tax_percent: Decimal
    """Business share of the VAT in percent."""
    deductibility_tax_value: Decimal
    """Business share of the VAT in euros."""
    deductibility_amount_percent: Decimal
    """Business share of the net amount in percent."""
    deductibility_amount_value: Decimal
    """Business share of the net amount in euros."""
    foreign_business_base: ForeignBusinessBaseReference | None
    """The foreign business base, if any."""
    country_dep: str
    """Country of departure (Abgangsland), a Country Code; ``""`` if not set."""
    country_rec: str
    """Member state of consumption (Mitgliedstaat des Verbrauchs); ``""`` if not set."""


class AssignedTag(Nested):
    """A tag on a booking or an inventory, as it lists its tags."""

    id: int
    """The tag assignment's id (``BookingTag.id``, ``InventoryTag.id``), not the tag's."""
    tag: int
    """The tag's id."""
    name: str
    """The tag's name."""


class AttachmentReference(Nested):
    """An attachment of a booking or an inventory, as it lists its attachments."""

    id: int
    name: str
    size: int
    """In bytes."""


class Booking(Response):
    """A taxable income or expense (Buchung), of any status."""

    id: int
    status: BookingStatus
    title: str
    document_number: str
    """Month and a running number (e.g. ``"1-2"``); ``""`` unless booked."""
    date: date | None
    """The booking date; ``None`` for an open booking."""
    date_invoice: date | None
    date_delivery: date | None
    date_order: date | None
    costcentre: Reference | None
    """The cost centre (Kostenstelle), if any."""
    amounts: list[Amount]
    tags: list[AssignedTag]
    attachments: list[AttachmentReference]
    vatin: str
    """VAT identification number; ``""`` if not set."""
    country: str
    """Country Code (upper case); ``""`` if not set."""
    description: str
    """Line breaks are ``\\r\\n``; ``""`` if not set."""
    create_date: LocalDateTime
    """When it was created, without a time zone."""
    update_date: LocalDateTime
    """When it was last changed, without a time zone."""


class BookingTag(Response):
    """A tag assigned to a booking (Buchungstag), from ``/bookings/tags/``."""

    id: int
    booking: int
    """The booking's id."""
    tag: int
    """The tag's id."""
    name: str
    """The tag's name."""


type BookingOrdering = Literal[
    "id", "title", "date", "date_invoice", "date_delivery", "create_date", "update_date"
]
"""A field bookings can be ordered by, ascending (bookings.txt, "Sortierung")."""

type BookingTagOrdering = Literal["id", "booking", "tag", "name"]
"""A field tag assignments can be ordered by, ascending (tags_bookings.txt)."""


@with_config(ConfigDict(use_attribute_docstrings=True))
class BookingFilters(TypedDict, total=False):
    """The filters of every booking list (bookings.txt, "Filter"); all are optional.

    Fields ending in _from and _until, or _min and _max, bound a range, inclusive;
    those ending in _contains match part of the text, ignoring case.
    """

    group: AmountGroup
    """Income or expense."""
    title: str
    """The exact title."""
    title_contains: str
    """Part of the title."""
    date: date
    """The booking date."""
    date_from: date
    """The booking date, on or after."""
    date_until: date
    """The booking date, on or before."""
    date_invoice: date
    """The invoice date."""
    date_invoice_from: date
    """The invoice date, on or after."""
    date_invoice_until: date
    """The invoice date, on or before."""
    date_delivery: date
    """The delivery date."""
    date_delivery_from: date
    """The delivery date, on or after."""
    date_delivery_until: date
    """The delivery date, on or before."""
    date_order: date
    """The order date."""
    date_order_from: date
    """The order date, on or after."""
    date_order_until: date
    """The order date, on or before."""
    amount: Decimal
    """The gross amount."""
    amount_min: Decimal
    """The gross amount, at least."""
    amount_max: Decimal
    """The gross amount, at most."""
    amount_after_tax: Decimal
    """The net amount."""
    amount_after_tax_min: Decimal
    """The net amount, at least."""
    amount_after_tax_max: Decimal
    """The net amount, at most."""
    bankaccount: int
    """A bank account's id."""
    costaccount: int
    """A cost account's id."""
    purchasetaxaccount: int
    """A purchase tax account's id."""
    costcentre: int
    """A cost centre's id."""
    foreign_business_base: int
    """A foreign business base's id."""
    country_dep: str
    """Country of departure, a Country Code in upper case (e.g. "DE")."""
    country_rec: str
    """Member state of consumption, a Country Code in upper case (e.g. "DE")."""
    tag: int
    """A tag's id (not a tag assignment's)."""
    vatin: str
    """The exact VAT identification number."""
    vatin_contains: str
    """Part of the VAT identification number."""
    description: str
    """The exact description."""
    description_contains: str
    """Part of the description."""
    create_date: date
    """The day it was created."""
    create_date_from: date | datetime
    """Created at or after; a date or a date and time."""
    create_date_until: date | datetime
    """Created at or before; a date or a date and time."""
    update_date: date
    """The day it was last changed."""
    update_date_from: date | datetime
    """Changed at or after; a date or a date and time."""
    update_date_until: date | datetime
    """Changed at or before; a date or a date and time."""
    has_attachments: bool
    """Whether it has attachments."""
