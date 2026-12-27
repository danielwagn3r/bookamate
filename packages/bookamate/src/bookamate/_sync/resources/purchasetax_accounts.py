# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Purchase tax accounts the user activated (upstream ``purchasetax_accounts.txt``)."""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPaths, ListPage
from bookamate.models import PurchaseTaxAccount


class PurchaseTaxAccounts(ReadableResource[PurchaseTaxAccount], ListPage):
    """The purchase tax accounts the user activated (Umsatzsteuerkonten), as bookings use them."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(
            transport,
            paths.api_path("preferences/purchasetaxaccounts/"),
            PurchaseTaxAccount,
        )
        ListPage.__init__(self, paths, "einstellungen/umsatzsteuerkonten/")
