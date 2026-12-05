"""Inventories and their tag assignments (upstream ``inventories.txt``, ``tags_inventories.txt``).

Field formats as docs/bookamat-api/inventories.md records them: timestamps with
microseconds and without a time zone, ``""`` for strings that aren't set.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, TypedDict

from pydantic import ConfigDict, with_config

from bookamate.models._base import LocalDateTime, Nested, Response
from bookamate.models.bookings import AssignedTag, AttachmentReference, Reference


class Depreciation(Nested):
    """An inventory's depreciation in one year (Absetzbetrag), as bookamat computes it."""

    year: int
    depreciation_percent: Decimal
    """The share of the business amount written off this year, in percent (AfA %)."""
    depreciation_amount: Decimal
    """The amount written off this year, in euros (AfA €)."""
    cumulated_depreciation: Decimal
    """Everything written off up to and including this year (Kumulierte AfA)."""
    residual_value: Decimal
    """The book value left at the end of the year (Restbuchwert)."""


class Inventory(Response):
    """An asset written off over several years (Anlage)."""

    id: int
    title: str
    date_purchase: date
    """When it was bought (Anschaffung)."""
    date_commissioning: date
    """When it was put to use (Inbetriebnahme)."""
    date_disposal: date | None
    """When it left the business, e.g. sold (Abgang); ``None`` while it is in use."""
    amount_after_tax: Decimal
    """The net amount (Nettobetrag)."""
    deductibility_percent: Decimal
    """The business share of the net amount, in percent."""
    deductibility_amount: Decimal
    """The business share of the net amount, in euros."""
    deductibility_declining_percent: Decimal | None
    """The declining-balance rate (AfA % degressiv); only for the type "Degressiv"."""
    deductibility_switch_year: int | None
    """The year it switches from declining to linear; only for the type "Degressiv"."""
    deductibility_years: int
    """Over how many years it is written off; 0 for the type "Keine Abnutzung"."""
    deductibility_type: Reference
    """The depreciation type (Abschreibungsart): "Linear", "Degressiv",
    "Sofortabschreibung" or "Keine Abnutzung"."""
    costaccount: Reference
    """The cost account (Steuerkonto), one for inventories."""
    costcentre: Reference | None
    """The cost centre (Kostenstelle), if any."""
    tags: list[AssignedTag]
    amounts: list[Depreciation]
    """The depreciation per year, from the year of commissioning."""
    attachments: list[AttachmentReference]
    description: str
    """``""`` if not set."""
    seller: str
    """``""`` if not set; can span several lines."""
    create_date: LocalDateTime
    """When it was created, without a time zone."""
    update_date: LocalDateTime
    """When it was last changed, without a time zone."""


class InventoryTag(Response):
    """A tag assigned to an inventory (Anlagentag), from ``/inventories/tags/``."""

    id: int
    inventory: int
    """The inventory's id."""
    tag: int
    """The tag's id."""
    name: str
    """The tag's name."""


type InventoryOrdering = Literal[
    "id", "title", "date_purchase", "date_commissioning", "date_disposal"
]
"""A field inventories can be ordered by, ascending (inventories.txt, "Sortierung")."""

type InventoryTagOrdering = Literal["id", "inventory", "tag", "name"]
"""A field inventory tag assignments can be ordered by, ascending (tags_inventories.txt)."""


@with_config(ConfigDict(use_attribute_docstrings=True))
class InventoryFilters(TypedDict, total=False):
    """The filters of the inventory list (inventories.txt, "Filter"); all are optional.

    Fields ending in _from and _until, or _min and _max, bound a range, inclusive;
    those ending in _contains match part of the text, ignoring case.
    """

    title: str
    """The exact title."""
    title_contains: str
    """Part of the title."""
    date_purchase: date
    """The purchase date."""
    date_purchase_from: date
    """The purchase date, on or after."""
    date_purchase_until: date
    """The purchase date, on or before."""
    date_commissioning: date
    """The commissioning date."""
    date_commissioning_from: date
    """The commissioning date, on or after."""
    date_commissioning_until: date
    """The commissioning date, on or before."""
    date_disposal: date
    """The disposal date."""
    date_disposal_from: date
    """The disposal date, on or after."""
    date_disposal_until: date
    """The disposal date, on or before."""
    amount_after_tax: Decimal
    """The net amount."""
    amount_after_tax_min: Decimal
    """The net amount, at least."""
    amount_after_tax_max: Decimal
    """The net amount, at most."""
    deductibility_percent: Decimal
    """The business share in percent."""
    deductibility_percent_min: Decimal
    """The business share in percent, at least."""
    deductibility_percent_max: Decimal
    """The business share in percent, at most."""
    deductibility_amount: Decimal
    """The business share in euros."""
    deductibility_amount_min: Decimal
    """The business share in euros, at least."""
    deductibility_amount_max: Decimal
    """The business share in euros, at most."""
    deductibility_declining_percent: Decimal
    """The declining-balance rate."""
    deductibility_declining_percent_min: Decimal
    """The declining-balance rate, at least."""
    deductibility_declining_percent_max: Decimal
    """The declining-balance rate, at most."""
    deductibility_switch_year: int
    """The year of the switch from declining to linear."""
    deductibility_switch_year_min: int
    """The year of the switch, at the earliest."""
    deductibility_switch_year_max: int
    """The year of the switch, at the latest."""
    costaccount: int
    """A cost account's id."""
    costcentre: int
    """A cost centre's id."""
    tag: int
    """A tag's id (not a tag assignment's)."""
    description: str
    """The exact description."""
    description_contains: str
    """Part of the description."""
    seller: str
    """The exact seller."""
    seller_contains: str
    """Part of the seller."""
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
