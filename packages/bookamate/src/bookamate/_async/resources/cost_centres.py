"""Cost centres (upstream ``cost_centres.txt``)."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._web import AccountPaths, ListPage
from bookamate.models import CostCentre


class CostCentres(ReadableResource[CostCentre], ListPage):
    """The user's cost centres (Kostenstellen)."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(transport, paths.api_path("preferences/costcentres/"), CostCentre)
        ListPage.__init__(self, paths, "einstellungen/kostenstellen/")
