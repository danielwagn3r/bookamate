# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""The generic resource base: every resource is a declaration on it (ADR 0009).

A declaration names its path, relative to the API root (including the Account's
``<country>/<year>/`` prefix where it has one), and its model; the operations are
implemented here once.
"""

from collections.abc import Mapping

from bookamate._errors import parse_response
from bookamate._sync._pagination import Page, check_paging, fetch_page
from bookamate._sync._transport import Transport
from bookamate.models import ListResponse
from bookamate.models._base import Response


class ReadableResource[T: Response]:
    """A resource that can be listed and read by id."""

    def __init__(
        self, transport: Transport, path: str, model: type[T], other_lists: tuple[str, ...] = ()
    ) -> None:
        """``other_lists`` are further lists of the same items, relative to ``path``.

        For example ``"open/"`` for bookings.
        """
        self._transport = transport
        self._path = path
        self._other_lists = other_lists
        self._model = model
        # Parametrized at runtime, so pydantic validates the items as ``model``.
        self._list_model = ListResponse[model]

    @property
    def path(self) -> str:
        """The resource's path relative to the API root, e.g. ``"at/2026/user/settings/"``."""
        return self._path

    @property
    def list_paths(self) -> tuple[str, ...]:
        """Every list of the resource's items, relative to the API root, its own first."""
        return (self._path, *(f"{self._path}{other}" for other in self._other_lists))

    @property
    def model(self) -> type[T]:
        """The model the resource's items are parsed into."""
        return self._model

    def list(self, *, limit: int | None = None, page: int | None = None) -> Page[T]:
        """Return one page of the list; iterate over it for every item of every page.

        Args:
            limit: Items per page, from 1 to 100; bookamat's default is 10.
            page: The page to return, counted from 1 (default 1).

        Raises:
            ValueError: If ``limit`` or ``page`` is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        return self._list({}, limit=limit, page=page)

    def _list(
        self,
        params: dict[str, str | int],
        *,
        limit: int | None,
        page: int | None,
        path: str | None = None,
    ) -> Page[T]:
        """Fetch a page with ``params`` (a resource's filters) besides ``limit`` and ``page``.

        ``path`` is another list of the same items, e.g. ``bookings/open/``; by default
        the resource's own.
        """
        check_paging(limit, page)
        if limit is not None:
            params["limit"] = limit
        if page is not None:
            params["page"] = page
        return fetch_page(self._transport, self._list_model, path or self._path, params)

    def get(self, id: int) -> T:
        """Return the item with ``id``.

        Raises:
            BookamatError: If bookamat answers with an error status, e.g. ``api:404``
                for an id that doesn't exist, or with an answer that doesn't fit the
                model (``client:invalid_response``).
        """
        response = self._transport.get(f"{self._path}{id}/")
        return parse_response(self._model, response)


class SingleObject[T: Response]:
    """A path that answers with one object, neither a list nor read by id, e.g. a report."""

    def __init__(self, transport: Transport, path: str, model: type[T]) -> None:
        self._transport = transport
        self._path = path
        self._model = model

    @property
    def path(self) -> str:
        """The path relative to the API root, e.g. ``"at/2026/reports/uva/"``."""
        return self._path

    @property
    def model(self) -> type[T]:
        """The model the object is parsed into."""
        return self._model

    def get(self, params: Mapping[str, str | int]) -> T:
        """Return the object, asked for with ``params`` as the query.

        Raises:
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        response = self._transport.get(self._path, params=params)
        return parse_response(self._model, response)
