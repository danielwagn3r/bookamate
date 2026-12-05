# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Purchase tax accounts the user activated (upstream ``purchasetax_accounts.txt``)."""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPages, ListPage
from bookamate.models import PurchaseTaxAccount


class PurchaseTaxAccounts(ReadableResource[PurchaseTaxAccount], ListPage):
    """The purchase tax accounts the user activated (Umsatzsteuerkonten), as bookings use them."""

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(
            transport,
            f"{pages.country}/{pages.year}/preferences/purchasetaxaccounts/",
            PurchaseTaxAccount,
        )
        ListPage.__init__(self, pages, "einstellungen/umsatzsteuerkonten/")
