"""Exemptions, the tax exemptions per Account (upstream ``user.txt``, "Freibeträge")."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._web import AccountPages
from bookamate.models import Exemption


class Exemptions(ReadableResource[Exemption]):
    """The Account's tax exemptions (Freibeträge), one item."""

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(transport, f"{pages.country}/{pages.year}/user/exemptions/", Exemption)
