"""Cost centres (upstream ``cost_centres.txt``)."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._web import AccountPages, ListPage
from bookamate.models import CostCentre


class CostCentres(ReadableResource[CostCentre], ListPage):
    """The user's cost centres (Kostenstellen)."""

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(
            transport, f"{pages.country}/{pages.year}/preferences/costcentres/", CostCentre
        )
        ListPage.__init__(self, pages, "einstellungen/kostenstellen/")
