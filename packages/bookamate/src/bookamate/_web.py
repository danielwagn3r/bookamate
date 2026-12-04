"""Links into the bookamat web UI, shared by the async and sync clients.

The web UI lives under the user's Subdomain, e.g.
``https://<subdomain>.bookamat.com/at/2026/dashboard/``. The API doesn't expose
it, so it is configured alongside the credentials.
"""

import re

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


def web_url(subdomain: str, country: str, year: int, path: str = "dashboard/") -> str:
    """Build a link into the web UI under ``subdomain`` for one country and year.

    Args:
        subdomain: The user's Subdomain, already normalized.
        country: The two-letter country code, as in API URLs (e.g. ``"at"``).
        year: The year of the annual package.
        path: The page within that year, relative (e.g. ``"dashboard/"``).
    """
    country = normalize_country(country)
    return f"https://{subdomain}.bookamat.com/{country}/{year}/{path.lstrip('/')}"
