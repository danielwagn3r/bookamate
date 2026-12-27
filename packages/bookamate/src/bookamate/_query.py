"""Query parameters as bookamat spells them (upstream ``bookings.txt``, "Filter").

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
