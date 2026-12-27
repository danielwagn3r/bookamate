"""Exemptions, the tax exemptions per Account (upstream ``user.txt``, "Freibeträge")."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._web import AccountPaths
from bookamate.models import Exemption


class Exemptions(ReadableResource[Exemption]):
    """The Account's tax exemptions (Freibeträge), one item."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(transport, paths.api_path("user/exemptions/"), Exemption)
