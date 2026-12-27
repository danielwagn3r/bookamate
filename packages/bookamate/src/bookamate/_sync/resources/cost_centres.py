# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Cost centres (upstream ``cost_centres.txt``)."""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPaths, ListPage
from bookamate.models import CostCentre


class CostCentres(ReadableResource[CostCentre], ListPage):
    """The user's cost centres (Kostenstellen)."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(transport, paths.api_path("preferences/costcentres/"), CostCentre)
        ListPage.__init__(self, paths, "einstellungen/kostenstellen/")
