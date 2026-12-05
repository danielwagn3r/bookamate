"""Attachments of bookings and inventories (``attachments_bookings.txt``, ``…_inventories.txt``).

Notes: docs/bookamat-api/attachments.md.
"""

from typing import Literal

from bookamate.models._base import Response


class BookingAttachment(Response):
    """A file attached to a booking (Buchungsanhang); at most 3 per booking."""

    id: int
    booking: int
    """The booking's id."""
    name: str
    """The file name."""
    size: int
    """In bytes."""


class InventoryAttachment(Response):
    """A file attached to an inventory (Anlagenanhang); at most 3 per inventory."""

    id: int
    inventory: int
    """The inventory's id."""
    name: str
    """The file name."""
    size: int
    """In bytes."""


class AttachmentFile(Response):
    """What a download adds to an attachment: the file's type and content."""

    mimetype: str
    """The file's MIME type, e.g. ``"application/pdf"`` or ``"image/jpeg"``."""
    file: str
    """The file's content, Base64-encoded."""


class BookingAttachmentDownload(BookingAttachment, AttachmentFile):
    """A booking's attachment with its file, as a download returns it."""


class InventoryAttachmentDownload(InventoryAttachment, AttachmentFile):
    """An inventory's attachment with its file, as a download returns it."""


type BookingAttachmentOrdering = Literal["id", "booking", "name", "size"]
"""A field booking attachments can be ordered by, ascending (attachments_bookings.txt)."""

type InventoryAttachmentOrdering = Literal["id", "inventory", "name", "size"]
"""A field inventory attachments can be ordered by, ascending (attachments_inventories.txt)."""
