"""Attachments of bookings (attachments_bookings.txt) and inventories (attachments_inventories.txt).

The attachments are those the mock's bookings and inventories list.
"""

import mimetypes
from typing import Any

from bookamate_mock._select import Selection, by_id

# attachments_bookings.txt, "Buchungsanhang Download", and attachments_inventories.txt,
# "Anlagenanhang Download": the start of the examples' ``file``, "bookamat test".
_CONTENT = "Ym9va2FtYXQgdGVzdA=="


def download(attachment: dict[str, Any]) -> dict[str, Any]:
    """The attachment as its download answers it, with ``mimetype`` and ``file``.

    attachments_bookings.txt, "Buchungsanhang Download", and attachments_inventories.txt,
    "Anlagenanhang Download".

    MOCK ONLY: the MIME type is guessed from the file name's extension, ``text/plain`` if
    it is unknown, and every file has the same content, whatever ``size`` says.
    """
    mimetype, _ = mimetypes.guess_type(attachment["name"])
    return {**attachment, "mimetype": mimetype or "text/plain", "file": _CONTENT}


# attachments_bookings.txt, "Filter" and "Sortierung", its default ``id`` included.
BOOKING_ATTACHMENTS = Selection(
    id_filters={"booking": by_id("booking")},
    ordering=("id", "booking", "name", "size"),
    default=("id",),
)
# attachments_inventories.txt, "Filter" and "Sortierung", its default ``id`` included.
INVENTORY_ATTACHMENTS = Selection(
    id_filters={"inventory": by_id("inventory")},
    ordering=("id", "inventory", "name", "size"),
    default=("id",),
)
