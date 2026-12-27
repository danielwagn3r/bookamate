# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Cost accounts the user activated (upstream ``cost_accounts.txt``)."""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPaths, ListPage
from bookamate.models import CostAccount


class CostAccounts(ReadableResource[CostAccount], ListPage):
    """The cost accounts the user activated (Steuerkonten), as bookings use them."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(transport, paths.api_path("preferences/costaccounts/"), CostAccount)
        ListPage.__init__(self, paths, "einstellungen/steuerkonten/")
