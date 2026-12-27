"""Bookings (upstream ``bookings.txt``) and their tag assignments (``tags_bookings.txt``).

Never cached by the client: every call sends a request.
"""

from collections.abc import Sequence
from typing import Unpack

from bookamate._async._pagination import AsyncPage
from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._query import query
from bookamate._web import AccountPages, ItemPage, ListPage
from bookamate.models import (
    Booking,
    BookingFilters,
    BookingOrdering,
    BookingTag,
    BookingTagOrdering,
)


class Bookings(ReadableResource[Booking], ListPage, ItemPage):
    """The Account's bookings: four lists by status, one detail URL for all of them.

    Every list takes the same filters (``BookingFilters``) and ``ordering``, by one
    or more fields, ascending. Without ``ordering``, bookamat orders by ``date``,
    ``title`` and ``document_number``. Only booked bookings have a number, so others
    can tie: pass ``ordering`` (e.g. ``["date", "id"]``) when paging.

    In the web UI, ``web_url()`` is the list of all months' bookings and
    ``item_web_url(id)`` a booking's edit page (docs/bookamat-api/web-ui.md).
    """

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(
            transport,
            f"{pages.country}/{pages.year}/bookings/",
            Booking,
            other_lists=("open/", "deleted/", "imported/"),
        )
        ListPage.__init__(self, pages, "buchungen/alle-monate/")
        ItemPage.__init__(self, pages, "buchung/{id}/editieren/")

    async def list(
        self,
        *,
        ordering: Sequence[BookingOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
        **filters: Unpack[BookingFilters],
    ) -> AsyncPage[Booking]:
        """Return a page of the booked bookings (status "1").

        Args:
            ordering: Fields to order by, ascending, the first first.
            limit: Items per page, from 1 to 100; bookamat's default is 10.
            page: The page to return, counted from 1 (default 1).
            **filters: The filters to apply (``BookingFilters``).

        Raises:
            ValueError: If ``limit`` or ``page`` is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        return await self._list_kind("", ordering, limit, page, filters)

    async def list_open(
        self,
        *,
        ordering: Sequence[BookingOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
        **filters: Unpack[BookingFilters],
    ) -> AsyncPage[Booking]:
        """Return a page of the open bookings (status "2"); arguments as ``list()``.

        Raises:
            ValueError: As ``list()``.
            BookamatError: As ``list()``.
        """
        return await self._list_kind("open/", ordering, limit, page, filters)

    async def list_deleted(
        self,
        *,
        ordering: Sequence[BookingOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
        **filters: Unpack[BookingFilters],
    ) -> AsyncPage[Booking]:
        """Return a page of the deleted bookings (status "3"); arguments as ``list()``.

        Raises:
            ValueError: As ``list()``.
            BookamatError: As ``list()``.
        """
        return await self._list_kind("deleted/", ordering, limit, page, filters)

    async def list_imported(
        self,
        *,
        ordering: Sequence[BookingOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
        **filters: Unpack[BookingFilters],
    ) -> AsyncPage[Booking]:
        """Return a page of the imported bookings (status "4"); arguments as ``list()``.

        Raises:
            ValueError: As ``list()``.
            BookamatError: As ``list()``.
        """
        return await self._list_kind("imported/", ordering, limit, page, filters)

    async def _list_kind(
        self,
        kind: str,
        ordering: Sequence[BookingOrdering] | None,
        limit: int | None,
        page: int | None,
        filters: BookingFilters,
    ) -> AsyncPage[Booking]:
        return await self._list(
            query(filters, ordering), limit=limit, page=page, path=f"{self.path}{kind}"
        )


class BookingTags(ReadableResource[BookingTag]):
    """The tags assigned to the Account's bookings (Buchungstags)."""

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(transport, f"{pages.country}/{pages.year}/bookings/tags/", BookingTag)

    async def list(
        self,
        *,
        booking: int | None = None,
        tag: int | None = None,
        ordering: Sequence[BookingTagOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
    ) -> AsyncPage[BookingTag]:
        """Return a page of the tag assignments, by default ordered by ``id``.

        Args:
            booking: Only those of this booking's id.
            tag: Only those of this tag's id.
            ordering: Fields to order by, ascending, the first first.
            limit: Items per page, from 1 to 100; bookamat's default is 10.
            page: The page to return, counted from 1 (default 1).

        Raises:
            ValueError: If ``limit`` or ``page`` is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        filters = {
            name: value for name, value in (("booking", booking), ("tag", tag)) if value is not None
        }
        return await self._list(query(filters, ordering), limit=limit, page=page)
