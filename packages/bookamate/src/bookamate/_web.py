"""Links into the bookamat web UI, shared by the async and sync clients.

The web UI lives under the user's Subdomain, e.g.
``https://<subdomain>.bookamat.com/at/2026/dashboard/``. The API doesn't expose
it, so it is configured alongside the credentials. Links go to the pages listed in
docs/bookamat-api/web-ui.md, never to a path the caller makes up (ADR 0013).
"""

import re
from dataclasses import dataclass

from bookamate._settings import env_name

# One DNS label: what bookamat can put in front of ``.bookamat.com``. Checked so a
# configured value can't turn a link into one to another host.
_SUBDOMAIN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_COUNTRY = re.compile(r"[a-z]{2}")


def normalize_subdomain(subdomain: str) -> str:
    """Return ``subdomain`` lowercased, or raise ``ValueError`` if it isn't a DNS label."""
    normalized = subdomain.strip().lower()
    if not _SUBDOMAIN.fullmatch(normalized):
        raise ValueError(
            f"subdomain must be a bookamat subdomain such as 'example', not {subdomain!r}"
        )
    return normalized


def normalize_country(country: str) -> str:
    """Return the Country Code lowercased, or raise ``ValueError`` if it isn't two letters.

    Checked wherever a Country Code goes into a URL, so it can't change the path.
    """
    normalized = country.lower()
    if not _COUNTRY.fullmatch(normalized):
        raise ValueError(f"country must be a two-letter code such as 'at', not {country!r}")
    return normalized


@dataclass(frozen=True)
class AccountPaths:
    """Where one Account's resources live: API paths, and pages in the web UI (web-ui.md)."""

    subdomain: str | None
    """The user's Subdomain, normalized; ``None`` if none is configured."""
    country: str
    """The Account's Country Code, normalized."""
    year: int
    """The Account's year."""

    def api_path(self, path: str) -> str:
        """The API path of ``path`` within the Account (e.g. ``"bookings/"``)."""
        return f"{self.country}/{self.year}/{path}"

    def web_url(self, page: str) -> str:
        """The address of ``page``, relative to the Account (e.g. ``"dashboard/"``).

        Raises:
            RuntimeError: If no Subdomain is configured.
        """
        if self.subdomain is None:
            raise RuntimeError(f"no subdomain set; pass subdomain= or set {env_name('subdomain')}")
        return f"https://{self.subdomain}.bookamat.com/{self.country}/{self.year}/{page}"


class ListPage:
    """The capability of a resource whose items have a list page in the web UI."""

    def __init__(self, paths: AccountPaths, path: str) -> None:
        self._paths = paths
        self._web_path = path

    def web_url(self) -> str:
        """The address of the web UI page that lists the items.

        Raises:
            RuntimeError: If no Subdomain is configured.
        """
        return self._paths.web_url(self._web_path)


class ItemPage:
    """The capability of a resource whose items each have a page in the web UI."""

    def __init__(self, paths: AccountPaths, path: str) -> None:
        """``path`` holds ``{id}`` where the item's id goes, e.g. ``"buchung/{id}/editieren/"``."""
        self._item_paths = paths
        self._item_path = path

    def item_web_url(self, id: int) -> str:
        """The address of the web UI page of the item with ``id``.

        Raises:
            RuntimeError: If no Subdomain is configured.
        """
        return self._item_paths.web_url(self._item_path.format(id=int(id)))
