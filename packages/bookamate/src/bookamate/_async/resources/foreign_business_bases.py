"""Foreign business bases, for IOSS and EU-OSS (upstream ``foreign_business_bases.txt``)."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._web import AccountPaths
from bookamate.models import ForeignBusinessBase


class ForeignBusinessBases(ReadableResource[ForeignBusinessBase]):
    """The user's foreign business bases (Betriebsstätten); no web UI page is recorded."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(
            transport,
            paths.api_path("preferences/foreignbusinessbases/"),
            ForeignBusinessBase,
        )
