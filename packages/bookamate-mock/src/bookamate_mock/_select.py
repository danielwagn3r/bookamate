"""Filtering and ordering a list as its query asks, for every list the mock serves.

Also ``assignments()``: the lists made from what other items list, e.g. tag
assignments from the bookings' ``tags``.

Filters the mock doesn't apply answer ``501``, so a test can't rest on a filter that
is silently ignored.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

type Filter = Callable[[dict[str, Any], str], bool]
"""Whether an item passes a filter with the query's value."""

PAGING = frozenset({"limit", "page"})


@dataclass(frozen=True)
class Selection:
    """What a list can be filtered and ordered by."""

    filters: Mapping[str, Filter]
    """The filters the mock applies, by query parameter."""
    ordering: tuple[str, ...]
    """The fields ``ordering`` takes (upstream "Sortierung"), ascending only."""
    default: tuple[str, ...]
    """The order without ``ordering`` (upstream "Sortierung", "Default"). May name fields
    ``ordering`` doesn't take, and start one with ``-`` for descending."""


class NotMocked(Exception):
    """A query parameter the mock doesn't apply."""


def by_id(field: str) -> Filter:
    """A filter on an id field, e.g. ``booking=6782``."""
    return lambda item, value: item[field] == int(value)


def title_contains(item: dict[str, Any], value: str) -> bool:
    """``title_contains``: the title contains the value, ignoring case."""
    return value.lower() in item["title"].lower()


def has_tag(item: dict[str, Any], value: str) -> bool:
    """``tag``: one of the item's tags is the one with this id."""
    return int(value) in {tag["tag"] for tag in item["tags"]}


def has_attachments(item: dict[str, Any], value: str) -> bool:
    """``has_attachments``: whether the item has attachments, as ``true`` or ``false``."""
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
        NotMocked: For a filter or ordering field the mock doesn't apply.
    """
    selected = items
    for name, value in query.items():
        if name in PAGING or name == "ordering":
            continue
        if name not in selection.filters:
            raise NotMocked(f"filter {name}")
        check = selection.filters[name]
        selected = [item for item in selected if check(item, value)]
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


def _sortable(value: Any) -> tuple[bool, Any]:
    """Sort ``None`` first, then by value."""
    return (value is not None, value if value is not None else 0)
