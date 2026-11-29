"""Links into the bookamat web UI, shared by the async and sync clients.

The web UI lives on a subdomain per account, e.g.
``https://<account>.bookamat.com/at/2026/dashboard/``. The API doesn't expose
the account name, so it is configured alongside the credentials.
"""

import re

# One DNS label: what bookamat can put in front of ``.bookamat.com``. Checked so a
# configured value can't turn a link into one to another host.
_ACCOUNT = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_COUNTRY = re.compile(r"[a-z]{2}")


def normalize_account(account: str) -> str:
    """Return ``account`` lowercased, or raise ``ValueError`` if it isn't a subdomain label."""
    normalized = account.strip().lower()
    if not _ACCOUNT.fullmatch(normalized):
        raise ValueError(f"account must be a bookamat subdomain such as 'example', not {account!r}")
    return normalized


def web_url(account: str, country: str, year: int, path: str = "dashboard/") -> str:
    """Build a link into the web UI of ``account`` for one country and year.

    Args:
        account: The account's subdomain, already normalized.
        country: The two-letter country code, as in API URLs (e.g. ``"at"``).
        year: The year of the annual package.
        path: The page within that year, relative (e.g. ``"dashboard/"``).
    """
    country = country.lower()
    if not _COUNTRY.fullmatch(country):
        raise ValueError(f"country must be a two-letter code such as 'at', not {country!r}")
    return f"https://{account}.bookamat.com/{country}/{year}/{path.lstrip('/')}"
