# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""The bookamat client.

``_async/client.py`` is the source; ``_sync/client.py`` is generated from it by
``scripts/generate_sync.py``. Keep to constructs unasync can rewrite, and keep
docstrings true for both variants: unasync leaves strings alone.
"""

from types import TracebackType
from typing import Any, Self

import httpx
from pydantic import SecretStr

from bookamate import _web
from bookamate._settings import BookamateSettings, env_name
from bookamate._sync._transport import Transport
from bookamate._sync.resources.accounts import Accounts
from bookamate._sync.resources.settings import Settings


class AccountClient:
    """The resources of one Account, under ``/<country>/<year>/`` (ADR 0009).

    Get one from ``client.account(country, year)``.
    """

    def __init__(self, transport: Transport, country: str, year: int) -> None:
        self.country = _web.normalize_country(country)
        """The Account's Country Code, e.g. ``"at"``."""
        self.year = year
        """The Account's year."""
        prefix = f"{self.country}/{year}/"
        self.settings = Settings(transport, prefix)
        """The Account's Settings (Grundeinstellungen)."""

    def __repr__(self) -> str:
        return f"{type(self).__name__}(country={self.country!r}, year={self.year!r})"


class Client:
    """Talks to bookamat over HTTP with a user's username and personal API key.

    User-level resources hang off the client (``client.accounts``); everything under
    an Account is reached through ``client.account(country, year)``.

    Use it as a context manager, or close it when done.
    """

    def __init__(
        self,
        *,
        username: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        subdomain: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        """Create a client.

        Every argument left out is taken from its ``BOOKAMATE_*`` environment variable
        (``BOOKAMATE_USERNAME``, ``BOOKAMATE_API_KEY``, ``BOOKAMATE_BASE_URL``,
        ``BOOKAMATE_SUBDOMAIN``), then from its default. No ``.env`` file is read.

        Args:
            username: The bookamat username.
            api_key: The user's personal API key, found under "Mein Account".
            base_url: The API root, before the country and year segments. Point it
                at ``bookamate-mock`` in tests and manual trials.
            subdomain: The user's Subdomain, ``<subdomain>`` in
                ``https://<subdomain>.bookamat.com/``. The API doesn't use it; it is
                needed only for ``web_url()``.
            http_client: An httpx client to send requests with, for custom
                transports or timeouts. It stays the caller's: the client neither
                changes its base URL or headers nor closes it.

        Raises:
            RuntimeError: If the username or API key is neither passed nor set.
            ValueError: If a passed value is empty or invalid.
        """
        given: dict[str, Any] = {
            "username": username,
            "api_key": None if api_key is None else SecretStr(api_key),
            "base_url": base_url,
            "subdomain": subdomain,
        }
        # Only what was passed: a None would override the environment variable.
        settings = BookamateSettings(**{n: v for n, v in given.items() if v is not None})
        if settings.username is None or settings.api_key is None:
            missing = "username" if settings.username is None else "api_key"
            raise RuntimeError(f"no {missing}: pass {missing}= or set {env_name(missing)}")
        key = settings.api_key.get_secret_value()
        if not settings.username or not key:
            raise ValueError("username and api_key must not be empty")
        self.base_url = settings.base_url
        self.subdomain = (
            None if settings.subdomain is None else _web.normalize_subdomain(settings.subdomain)
        )
        self._transport = Transport(
            self.base_url, {"Authorization": f"ApiKey {settings.username}:{key}"}, http_client
        )
        self.accounts = Accounts(self._transport)
        """The user's Accounts, their active annual packages."""

    def account(self, country: str, year: int) -> AccountClient:
        """Return the resources of the Account for ``country`` and ``year``.

        Args:
            country: The Account's Country Code, as in ``Account.country_code``
                (e.g. ``"at"``).
            year: The Account's year.

        Raises:
            ValueError: If ``country`` isn't a two-letter code.
        """
        return AccountClient(self._transport, country, year)

    def web_url(self, country: str, year: int, path: str = "dashboard/") -> str:
        """Build a link into the bookamat web UI, e.g. to show the user a page.

        Args:
            country: The two-letter country code, as in API URLs (e.g. ``"at"``).
            year: The year of the annual package.
            path: The page within that year, relative (e.g. ``"dashboard/"``).

        Raises:
            RuntimeError: If the client has no Subdomain.
        """
        if self.subdomain is None:
            raise RuntimeError(f"no subdomain set; pass subdomain= or set {env_name('subdomain')}")
        return _web.web_url(self.subdomain, country, year, path)

    def __repr__(self) -> str:
        # Never include the API key (CWE-532).
        return f"{type(self).__name__}(base_url={self.base_url!r})"

    def close(self) -> None:
        """Close the underlying HTTP connections, unless the caller passed ``http_client``."""
        self._transport.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
