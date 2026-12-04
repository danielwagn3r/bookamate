# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""The bookamat client.

``_async/client.py`` is the source; ``_sync/client.py`` is generated from it by
``scripts/generate_sync.py``. Keep to constructs unasync can rewrite, and keep
docstrings true for both variants: unasync leaves strings alone.
"""

from types import TracebackType
from typing import Self, TypedDict

import httpx
from pydantic import SecretStr

from bookamate import _web
from bookamate._settings import BookamateSettings, env_name
from bookamate._sync._transport import Transport
from bookamate._sync.resources.accounts import Accounts
from bookamate._sync.resources.settings import Settings


class _Arguments(TypedDict, total=False):
    """The settings passed to the constructor; the rest come from the environment."""

    username: str
    api_key: SecretStr
    base_url: str
    subdomain: str


class AccountClient:
    """The resources of one Account, under ``/<country>/<year>/`` (ADR 0009).

    Get one from ``client.account(country, year)``.
    """

    def __init__(
        self, transport: Transport, country: str, year: int, subdomain: str | None
    ) -> None:
        self._pages = _web.AccountPages(subdomain, _web.normalize_country(country), year)
        self.country = self._pages.country
        """The Account's Country Code, e.g. ``"at"``."""
        self.year = year
        """The Account's year."""
        self.settings = Settings(transport, self._pages)
        """The Account's Settings (Grundeinstellungen)."""

    def web_url(self) -> str:
        """The address of the Account's dashboard in the web UI.

        Raises:
            RuntimeError: If the client has no Subdomain.
        """
        return self._pages.url("dashboard/")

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
                ``https://<subdomain>.bookamat.com/``. The API doesn't use it; only
                links into the web UI (``web_url()``) need it.
            http_client: An httpx client to send requests with, for custom
                transports or timeouts. It stays the caller's: the client neither
                changes its base URL or headers nor closes it.

        Raises:
            RuntimeError: If the username or API key is neither passed nor set.
            ValueError: If a passed value is empty or invalid.
        """
        # Only what was passed: a None would override the environment variable.
        given: _Arguments = {}
        if username is not None:
            given["username"] = username
        if api_key is not None:
            given["api_key"] = SecretStr(api_key)
        if base_url is not None:
            given["base_url"] = base_url
        if subdomain is not None:
            given["subdomain"] = subdomain
        settings = BookamateSettings(**given)
        missing = [name for name in ("username", "api_key") if getattr(settings, name) is None]
        if settings.username is None or settings.api_key is None:
            raise RuntimeError(
                "missing "
                + " and ".join(f"{name} (pass {name}= or set {env_name(name)})" for name in missing)
            )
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
        return AccountClient(self._transport, country, year, self.subdomain)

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
