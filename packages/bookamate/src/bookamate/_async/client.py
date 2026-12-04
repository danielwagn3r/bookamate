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
from bookamate._errors import raise_for_status
from bookamate._models import Account, ListResponse, Setting
from bookamate._settings import BookamateSettings, env_name


class AsyncClient:
    """Talks to bookamat over HTTP with a user's username and personal API key.

    Use it as a context manager, or close it when done.
    """

    def __init__(
        self,
        *,
        username: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        subdomain: str | None = None,
        http_client: httpx.AsyncClient | None = None,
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
        self._api_root = self.base_url if self.base_url.endswith("/") else f"{self.base_url}/"
        self._auth_headers = {"Authorization": f"ApiKey {settings.username}:{key}"}
        self._owns_http_client = http_client is None
        self._http = http_client or httpx.AsyncClient()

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
