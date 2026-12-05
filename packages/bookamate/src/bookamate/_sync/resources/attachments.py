# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Attachments of bookings and inventories (``attachments_bookings.txt``, ``…_inventories.txt``).

Never cached by the client: every call sends a request.
"""

from collections.abc import Sequence

from bookamate._errors import parse_response
from bookamate._query import query
from bookamate._sync._pagination import Page
from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPages, ListPage
from bookamate.models import (
    BookingAttachment,
    BookingAttachmentDownload,
    BookingAttachmentOrdering,
    InventoryAttachment,
    InventoryAttachmentDownload,
    InventoryAttachmentOrdering,
)
from bookamate.models._base import Response


class _Attachments[T: Response, D: Response](ReadableResource[T]):
    """Attachments of one kind: listed and read like any resource, and downloaded."""

    def __init__(self, transport: Transport, path: str, model: type[T], download: type[D]) -> None:
        super().__init__(transport, path, model)
        self._download_model = download

    def download(self, id: int) -> D:
        """Return the attachment with ``id`` together with its file, Base64-encoded.

        Raises:
            BookamatError: If bookamat answers with an error status, e.g. ``api:404``
                for an id that doesn't exist, or with an answer that doesn't fit the
                model (``client:invalid_response``).
        """
        response = self._transport.get(f"{self.path}{id}/download/")
        return parse_response(self._download_model, response)


class BookingAttachments(_Attachments[BookingAttachment, BookingAttachmentDownload], ListPage):
    """The files attached to the Account's bookings (Buchungsanhänge).

    In the web UI, ``web_url()`` is the list of all months' attachments
    (docs/bookamat-api/web-ui.md).
    """

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(
            transport,
            f"{pages.country}/{pages.year}/bookings/attachments/",
            BookingAttachment,
            BookingAttachmentDownload,
        )
        ListPage.__init__(self, pages, "buchungen/anhaenge/alle-monate/")

    def list(
        self,
        *,
        booking: int | None = None,
        ordering: Sequence[BookingAttachmentOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
    ) -> Page[BookingAttachment]:
        """Return a page of the attachments, without their files.

        Args:
            booking: Only those of this booking's id.
            ordering: Fields to order by, ascending, the first first.
            limit: Items per page, from 1 to 100; bookamat's default is 10.
            page: The page to return, counted from 1 (default 1).

        Raises:
            ValueError: If ``limit`` or ``page`` is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        filters = {} if booking is None else {"booking": booking}
        return self._list(query(filters, ordering), limit=limit, page=page)


class InventoryAttachments(
    _Attachments[InventoryAttachment, InventoryAttachmentDownload], ListPage
):
    """The files attached to the Account's inventories (Anlagenanhänge).

    In the web UI, ``web_url()`` is the list of the attachments
    (docs/bookamat-api/web-ui.md).
    """

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(
            transport,
            f"{pages.country}/{pages.year}/inventories/attachments/",
            InventoryAttachment,
            InventoryAttachmentDownload,
        )
        ListPage.__init__(self, pages, "anlagen/anhaenge/")

    def list(
        self,
        *,
        inventory: int | None = None,
        ordering: Sequence[InventoryAttachmentOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
    ) -> Page[InventoryAttachment]:
        """Return a page of the attachments, without their files.

        Args:
            inventory: Only those of this inventory's id.
            ordering: Fields to order by, ascending, the first first.
            limit: Items per page, from 1 to 100; bookamat's default is 10.
            page: The page to return, counted from 1 (default 1).

        Raises:
            ValueError: If ``limit`` or ``page`` is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        filters = {} if inventory is None else {"inventory": inventory}
        return self._list(query(filters, ordering), limit=limit, page=page)
