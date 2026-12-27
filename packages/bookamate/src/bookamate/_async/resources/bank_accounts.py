"""Bank accounts, the user's means of payment (upstream ``bank_accounts.txt``)."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._web import AccountPaths, ItemPage, ListPage
from bookamate.models import BankAccount


class BankAccounts(ReadableResource[BankAccount], ListPage, ItemPage):
    """The user's bank accounts and other means of payment (Zahlungsmittelkonten)."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(transport, paths.api_path("preferences/bankaccounts/"), BankAccount)
        ListPage.__init__(self, paths, "einstellungen/zahlungsmittelkonten/")
        ItemPage.__init__(self, paths, "einstellungen/zahlungsmittelkonto/{id}/")
