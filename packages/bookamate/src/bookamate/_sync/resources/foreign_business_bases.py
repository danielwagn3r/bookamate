# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Foreign business bases, for IOSS and EU-OSS (upstream ``foreign_business_bases.txt``)."""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPages
from bookamate.models import ForeignBusinessBase


class ForeignBusinessBases(ReadableResource[ForeignBusinessBase]):
    """The user's foreign business bases (Betriebsstätten); no web UI page is recorded."""

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(
            transport,
            f"{pages.country}/{pages.year}/preferences/foreignbusinessbases/",
            ForeignBusinessBase,
        )
