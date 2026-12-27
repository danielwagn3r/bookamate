"""Filtering and ordering a list as its query asks, for every list the mock serves.

Also ``assignments()``: the lists made from what other items list, e.g. tag
assignments from the bookings' ``tags``.

basics.txt, "Filter, Sortierung": filters combine, and ``ordering`` takes several fields
separated by commas. What each list takes is on its own page, under "Filter" and
"Sortierung".

MOCK ONLY: a filter or an ordering the mock doesn't apply, a descending one included,
answers ``501``, so a test can't rest on one that is silently ignored. So does a value
that should be an id but isn't a number.
"""

import dataclasses
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

type Filter = Callable[[dict[str, Any], str], bool]
"""Whether an item passes a filter with the query's value."""

type IdFilter = Callable[[dict[str, Any], int], bool]
"""Whether an item passes a filter with the id the query gives."""

# basics.txt, "Pagination".
PAGING = frozenset({"limit", "page"})


@dataclass(frozen=True)
class Selection:
    """What a list can be filtered and ordered by: nothing, unless given."""

    filters: Mapping[str, Filter] = dataclasses.field(default_factory=dict[str, Filter])
    """The filters the mock applies, by query parameter."""
    id_filters: Mapping[str, IdFilter] = dataclasses.field(default_factory=dict[str, IdFilter])
    """The same, for filters whose value is an id."""
    ordering: tuple[str, ...] = ()
    """The fields ``ordering`` takes (each page's "Sortierung"), ascending only."""
    default: tuple[str, ...] = ()
    """The order without ``ordering`` (each page's "Sortierung", "Default"). May name fields
    ``ordering`` doesn't take, and start one with ``-`` for descending. Empty: the data's
    order."""


class NotMocked(Exception):
    """A query parameter, or a value of one, that the mock doesn't apply."""


def by_id(field: str) -> IdFilter:
    """A filter on an id field, e.g. ``booking=6782`` (attachments_bookings.txt, "Filter")."""
    return lambda item, id: item[field] == id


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
        NotMocked: For a filter or ordering field the mock doesn't apply, or an id that
            isn't a number.
    """
    selected = items
    for name, value in query.items():
        if name in PAGING or name == "ordering":
            continue
        if name in selection.id_filters:
            id = _id(name, value)
            selected = [item for item in selected if selection.id_filters[name](item, id)]
        elif name in selection.filters:
            selected = [item for item in selected if selection.filters[name](item, value)]
        else:
            raise NotMocked(f"filter {name}")
    order = selection.default
    if "ordering" in query:
        order = tuple(query["ordering"].split(","))
        for field in order:
            if field not in selection.ordering:
                raise NotMocked(f"ordering {field}")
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


def _sortable(value: Any) -> tuple[bool, Any]:
    """Sort ``None`` first, then by value.

    ASSUMPTION (bookings.txt, "Sortierung", and inventories.txt, "Sortierung"): items
    without a date come first, and text sorts by character code, capitals before small
    letters and umlauts last; the pages say neither.
    """
    return (value is not None, value if value is not None else 0)
