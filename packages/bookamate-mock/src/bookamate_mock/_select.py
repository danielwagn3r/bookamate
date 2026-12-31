"""Filtering and ordering a list as its query asks, for every list the mock serves.

Also ``assignments()``: the lists made from what other items list, e.g. tag
assignments from the bookings' ``tags``.

basics.txt, "Filter, Sortierung": filters combine, and ``ordering`` takes several fields
separated by commas. What each list takes is on its own page, under "Filter" and
"Sortierung".

MOCK ONLY: a filter or an ordering the mock doesn't apply, a descending one included,
answers ``501``, so a test can't rest on one that is silently ignored. So does a value
that should be an id but isn't a number.

docs/bookamat-api/bookings.md, "Invalid filter values": a date that isn't one answers
``400``.
"""

import dataclasses
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

type Filter = Callable[[dict[str, Any], str], bool]
"""Whether an item passes a filter with the query's value."""

type IdFilter = Callable[[dict[str, Any], int], bool]
"""Whether an item passes a filter with the id the query gives."""

type DateFilter = Callable[[dict[str, Any], date], bool]
"""Whether an item passes a filter with the date the query gives."""

# basics.txt, "Pagination".
PAGING = frozenset({"limit", "page"})


@dataclass(frozen=True)
class Selection:
    """What a list can be filtered and ordered by: nothing, unless given."""

    filters: Mapping[str, Filter] = dataclasses.field(default_factory=dict[str, Filter])
    """The filters the mock applies, by query parameter."""
    id_filters: Mapping[str, IdFilter] = dataclasses.field(default_factory=dict[str, IdFilter])
    """The same, for filters whose value is an id."""
    date_filters: Mapping[str, DateFilter] = dataclasses.field(
        default_factory=dict[str, DateFilter]
    )
    """The same, for filters whose value is a date."""
    ordering: tuple[str, ...] = ()
    """The fields ``ordering`` takes (each page's "Sortierung"), ascending only."""
    default: tuple[str, ...] = ()
    """The order without ``ordering`` (each page's "Sortierung", "Default"). May name fields
    ``ordering`` doesn't take, and start one with ``-`` for descending. Empty: the data's
    order."""


class NotMocked(Exception):
    """A query parameter, or a value of one, that the mock doesn't apply."""


class InvalidParameter(Exception):
    """A query parameter bookamat refuses, with its message for the field."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(field, message)
        self.field = field
        self.message = message


def by_id(field: str) -> IdFilter:
    """A filter on an id field, e.g. ``booking=6782`` (attachments_bookings.txt, "Filter")."""
    return lambda item, id: item[field] == id


def date_from(field: str) -> DateFilter:
    """The item's date ``field`` is this day or later.

    ASSUMPTION (bookings.txt, "Filter", and inventories.txt, "Filter"): the day itself is
    included, and an item without the date is left out.
    """
    return lambda item, day: item[field] is not None and date.fromisoformat(item[field]) >= day


def date_until(field: str) -> DateFilter:
    """The item's date ``field`` is this day or earlier; otherwise as ``date_from``."""
    return lambda item, day: item[field] is not None and date.fromisoformat(item[field]) <= day


def title_contains(item: dict[str, Any], value: str) -> bool:
    """``title_contains``: the title contains the value.

    bookings.txt, "Filter", and inventories.txt, "Filter".

    ASSUMPTION (bookings.txt, "Filter", and inventories.txt, "Filter"): case is ignored.
    The pages don't say so; ``description=Honorarnote`` beside
    ``description_contains=honorar`` suggests it.
    """
    return value.lower() in item["title"].lower()


def has_tag(item: dict[str, Any], id: int) -> bool:
    """``tag``: one of the item's tags is the one with this id.

    bookings.txt, "Filter", and inventories.txt, "Filter": the tag's id, not the
    assignment's.
    """
    return id in {tag["tag"] for tag in item["tags"]}


def has_attachments(item: dict[str, Any], value: str) -> bool:
    """``has_attachments``: whether the item has attachments, as ``true`` or ``false``.

    bookings.txt, "Filter", and inventories.txt, "Filter".

    ASSUMPTION (bookings.txt, "Filter", and inventories.txt, "Filter"): any value but
    ``true`` means ``false``; the pages only show ``true``.
    """
    return bool(item["attachments"]) == (value == "true")


def assignments(owners: list[dict[str, Any]], field: str, owner: str) -> list[dict[str, Any]]:
    """Every entry of each owner's ``field`` with the owner's id as ``owner``, by id.

    E.g. a booking's ``tags`` as ``/bookings/tags/`` lists them, with ``booking``.
    """
    found = [{**entry, owner: item["id"]} for item in owners for entry in item[field]]
    return sorted(found, key=lambda entry: entry["id"])


def select(
    items: list[dict[str, Any]], query: Mapping[str, str], selection: Selection
) -> list[dict[str, Any]]:
    """The items ``query``'s filters select, in its ``ordering``.

    Raises:
        InvalidParameter: For a date that isn't one.
        NotMocked: For a filter or ordering field the mock doesn't apply, or an id that
            isn't a number.
    """
    order = tuple(query["ordering"].split(",")) if "ordering" in query else selection.default
    given = {name: value for name, value in query.items() if name not in {*PAGING, "ordering"}}
    # What isn't mocked first, so that it answers 501 beside an invalid date too.
    mocked = {*selection.filters, *selection.id_filters, *selection.date_filters}
    for name in given:
        if name not in mocked:
            raise NotMocked(f"filter {name}")
    if "ordering" in query:
        for field in order:
            if field not in selection.ordering:
                raise NotMocked(f"ordering {field}")
    ids = {name: _id(name, given[name]) for name in given if name in selection.id_filters}
    days = {name: _date(name, given[name]) for name in given if name in selection.date_filters}

    def passes(item: dict[str, Any]) -> bool:
        return (
            all(selection.id_filters[name](item, id) for name, id in ids.items())
            and all(selection.date_filters[name](item, day) for name, day in days.items())
            and all(
                applies(item, given[name])
                for name, applies in selection.filters.items()
                if name in given
            )
        )

    selected = [item for item in items if passes(item)]
    # Sorting is stable: the last field first leaves the first one deciding.
    for field in reversed(order):
        name = field.removeprefix("-")
        selected = sorted(
            selected,
            key=lambda item, name=name: _sortable(item[name]),
            reverse=field.startswith("-"),
        )
    return selected


def _id(name: str, value: str) -> int:
    """The id the filter ``name`` gives as ``value``.

    Raises:
        NotMocked: If it isn't a number.
    """
    try:
        return int(value)
    except ValueError:
        raise NotMocked(f"filter {name}={value}") from None


def _date(name: str, value: str) -> date:
    """The date the filter ``name`` gives as ``value``.

    ASSUMPTION (docs/bookamat-api/bookings.md, "Invalid filter values", verified for
    ``date_from`` with ``abc``): every date filter answers so, for anything that isn't an
    existing day as ``YYYY-MM-DD``.

    Raises:
        InvalidParameter: If it isn't a date.
    """
    try:
        day = date.fromisoformat(value)
    except ValueError:
        day = None
    # fromisoformat() also takes other ISO 8601 forms, e.g. 20260105.
    if day is None or day.isoformat() != value:
        raise InvalidParameter(name, "Enter a valid date.")
    return day


def _sortable(value: Any) -> tuple[bool, Any]:
    """Sort ``None`` first, then by value, text ignoring case.

    docs/bookamat-api/bookings.md, "Default ordering": case is ignored, verified for titles.

    ASSUMPTION (bookings.txt, "Sortierung", and inventories.txt, "Sortierung"): items
    without a date come first, umlauts sort last, and other text ignores case as titles do;
    the pages say none of it.
    """
    if isinstance(value, str):
        value = value.casefold()
    return (value is not None, value if value is not None else 0)
