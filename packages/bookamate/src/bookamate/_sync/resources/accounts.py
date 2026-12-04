# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Accounts, the user's active annual packages (upstream ``user.txt``, "Accounts").

Unlike every other resource, ``/user/accounts/`` has no ``<country>/<year>/`` prefix.
"""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate.models import Account


class Accounts(ReadableResource[Account]):
    """The user's Accounts, their active annual packages."""

    def __init__(self, transport: Transport) -> None:
        super().__init__(transport, "user/accounts/", Account)
