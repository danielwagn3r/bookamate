"""The bookamat client.

``_async/client.py`` is the source; ``_sync/client.py`` is generated from it by
``scripts/generate_sync.py``. Keep to constructs unasync can rewrite, and keep
docstrings true for both variants: unasync leaves strings alone.
"""

import os
from types import TracebackType
from typing import Self

import httpx

from bookamate import _web
from bookamate._config import (
    DEFAULT_BASE_URL,
    ENV_ACCOUNT,
    ENV_API_KEY,
    ENV_BASE_URL,
    ENV_USERNAME,
)
from bookamate._errors import raise_for_status
from bookamate._models import Account, ListResponse, Setting


class AsyncClient:
    """Talks to bookamat over HTTP with a user's username and personal API key.

    Use it as a context manager, or close it when done.
    """

    def __init__(
        self,
        *,
        username: str,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        account: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        """Create a client.

        Args:
            username: The bookamat username.
            api_key: The user's personal API key, found under "Mein Account".
            base_url: The API root, before the country and year segments. Point it
                at ``bookamate-mock`` in tests and manual trials.
            account: The account's subdomain in the web UI, ``<account>`` in
                ``https://<account>.bookamat.com/``. The API doesn't expose it;
                it is needed only for ``web_url()``.
            http_client: An httpx client to send requests with, for custom
                transports or timeouts. It stays the caller's: the client neither
                changes its base URL or headers nor closes it.
        """
        if not username or not api_key:
            raise ValueError("username and api_key must not be empty")
        self.base_url = base_url
        self.account = None if account is None else _web.normalize_account(account)
        self._api_root = base_url if base_url.endswith("/") else f"{base_url}/"
        self._auth_headers = {"Authorization": f"ApiKey {username}:{api_key}"}
        self._owns_http_client = http_client is None
        self._http = http_client or httpx.AsyncClient()

    @classmethod
    def from_env(cls) -> Self:
        """Create a client from the ``BOOKAMATE_*`` environment variables.

        Reads ``BOOKAMATE_USERNAME``, ``BOOKAMATE_API_KEY`` and, if set,
        ``BOOKAMATE_BASE_URL`` and ``BOOKAMATE_ACCOUNT`` from the process
        environment; never a ``.env`` file.
        """
        try:
            username = os.environ[ENV_USERNAME]
            api_key = os.environ[ENV_API_KEY]
        except KeyError as missing:
            raise RuntimeError(f"environment variable {missing.args[0]} is not set") from None
        base_url = os.environ.get(ENV_BASE_URL) or DEFAULT_BASE_URL
        account = os.environ.get(ENV_ACCOUNT) or None
        return cls(username=username, api_key=api_key, base_url=base_url, account=account)

    def web_url(self, country: str, year: int, path: str = "dashboard/") -> str:
        """Build a link into the bookamat web UI, e.g. to show the user a page.

        Args:
            country: The two-letter country code, as in API URLs (e.g. ``"at"``).
            year: The year of the annual package.
            path: The page within that year, relative (e.g. ``"dashboard/"``).

        Raises:
            RuntimeError: If the client has no ``account``.
        """
        if self.account is None:
            raise RuntimeError(f"no account set; pass account= or set {ENV_ACCOUNT}")
        return _web.web_url(self.account, country, year, path)

    async def list_accounts(self) -> ListResponse[Account]:
        """List the user's active packages (Accounts), one per country and year.

        Unlike every other resource, ``/user/accounts/`` has no ``<country>/<year>/``
        prefix. Returns the first page only.

        Raises:
            BookamatError: If bookamat answers with an error status (``api:<status>``).
        """
        response = raise_for_status(await self._request("GET", "user/accounts/"))
        return ListResponse[Account].model_validate_json(response.content)

    async def list_settings(self, country: str, year: int) -> ListResponse[Setting]:
        """List the user's default configuration (Settings) for one package.

        Args:
            country: The package's Country Code, as in ``Account.country_code``
                (e.g. ``"at"``).
            year: The package's year.

        Returns:
            The first page of the package's Settings; the upstream example has one.

        Raises:
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                e.g. ``api:403`` for a year bookamat offers but the user has no
                package for, ``api:404`` for a year it doesn't offer.
        """
        response = raise_for_status(await self._request("GET", f"{country}/{year}/user/settings/"))
        return ListResponse[Setting].model_validate_json(response.content)

    async def _request(self, method: str, path: str) -> httpx.Response:
        """Send to ``path``, relative to the API root, with the user's credentials."""
        return await self._http.request(method, self._api_root + path, headers=self._auth_headers)

    def __repr__(self) -> str:
        # Never include the API key (CWE-532).
        return f"{type(self).__name__}(base_url={self.base_url!r})"

    async def aclose(self) -> None:
        """Close the underlying HTTP connections, unless the caller passed ``http_client``."""
        if self._owns_http_client:
            await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()
