"""Accounts: the user's active annual packages (upstream ``user.txt``, "Accounts")."""

from pydantic import computed_field

from bookamate.models._base import Response


class Account(Response):
    """A user's active annual package for one country and year (Paket)."""

    id: int
    country: str
    """The country's name exactly as bookamat returns it, e.g. ``"Österreich"``."""
    year: int
    url: str
    """The package's path in the web UI, e.g. ``"/at/2026/"``."""

    @computed_field
    @property
    def country_code(self) -> str:
        """The two-letter Country Code used in API URLs, taken from ``url``."""
        return self.url.strip("/").split("/")[0].lower()
