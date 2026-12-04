"""Pages of a list (upstream ``basics.txt``, "Pagination")."""

from bookamate.models._base import Response


class ListResponse[T](Response):
    """One page of a list (upstream "Pagination")."""

    count: int
    """How many objects the whole list has, across all pages."""
    next: str | None
    """URL of the next page, or ``None`` on the last one."""
    previous: str | None
    """URL of the previous page, or ``None`` on the first one."""
    results: list[T]
