"""Query parameters as bookamat spells them (upstream ``bookings.txt``, "Filter"), and checks.

Shared by the async and sync clients.
"""

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from enum import Enum


def query_value(value: object) -> str:
    """One filter value as bookamat reads it.

    Booleans are ``true``/``false`` (``has_attachments=true``), dates and times ISO
    8601, Choice codes their value, numbers as written.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Enum):
        return str(value.value)
    return str(value)


def query(
    filters: Mapping[str, object], ordering: Sequence[str] | None = None
) -> dict[str, str | int]:
    """The query of a list: its filters, and ``ordering`` joined by commas (``id,date``).

    A filter that is ``None`` is left out: the caller didn't set it.
    """
    params: dict[str, str | int] = {
        name: query_value(value) for name, value in filters.items() if value is not None
    }
    if ordering:
        params["ordering"] = ",".join(ordering)
    return params


def check_one_of(**values: object) -> None:
    """Raise ``ValueError`` if more than one of ``values`` is set."""
    if sum(value is not None for value in values.values()) > 1:
        raise ValueError(f"use either {' or '.join(values)}, not both")


def check_range(name: str, value: int | None, highest: int) -> None:
    """Raise ``ValueError`` if ``value`` is set but not from 1 to ``highest``."""
    if value is not None and not 1 <= value <= highest:
        raise ValueError(f"{name} must be from 1 to {highest}, not {value}")
