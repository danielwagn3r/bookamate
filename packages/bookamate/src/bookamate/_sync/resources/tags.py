# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Tags, keywords for bookings and inventories (upstream ``tags.txt``)."""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPages, ListPage
from bookamate.models import Tag


class Tags(ReadableResource[Tag], ListPage):
    """The user's tags (Tags)."""

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(transport, f"{pages.country}/{pages.year}/preferences/tags/", Tag)
        ListPage.__init__(self, pages, "einstellungen/tags/")
