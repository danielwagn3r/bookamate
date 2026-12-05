"""Sending requests to bookamat: credentials, one at a time, retries, errors.

Every resource reaches bookamat through one ``Transport`` (ADR 0009), so the
resilience rules of ADR 0010 apply to every request in one place.
"""

from collections.abc import Mapping

import httpx
import stamina

from bookamate._errors import BookamatError, raise_for_status
from bookamate._locks import AsyncRequestLock
from bookamate._retry import RetryPolicy
from bookamate._settings import BookamateSettings


class Transport:
    """Sends requests relative to the API root, with the user's credentials."""

    def __init__(
        self, settings: BookamateSettings, authorization: str, http_client: httpx.AsyncClient | None
    ) -> None:
        """``authorization`` is the header value, from credentials the client checked."""
        base_url = settings.base_url
        self._api_root = base_url if base_url.endswith("/") else f"{base_url}/"
        self._auth_headers = {"Authorization": authorization}
        self._attempts = settings.retry_attempts
        self._retry_timeout = settings.retry_timeout
        self._owns_http_client = http_client is None
        # A caller's own HTTP client keeps its own timeouts.
        self._http = http_client or httpx.AsyncClient(
            timeout=httpx.Timeout(settings.read_timeout, connect=settings.connect_timeout)
        )
        # bookamat answers 429 to a request sent while another of the same user is in
        # flight ("Parallele Requests"): one request at a time per client, retries
        # included.
        self._lock = AsyncRequestLock()

    async def get(
        self, path: str, *, params: Mapping[str, str | int] | None = None
    ) -> httpx.Response:
        """GET ``path``, relative to the API root, with ``params`` as its query.

        Raises:
            BookamatError: As ``request()``.
        """
        return await self.request("GET", path, params=params)

    async def get_link(self, url: str) -> httpx.Response:
        """GET an absolute URL bookamat sent, such as a page's ``next`` link.

        Followed only within the API root, so the credentials never go to a host or
        path taken from a response.

        Raises:
            BookamatError: ``client:foreign_link`` if ``url`` is outside the API root;
                otherwise as ``request()``.
        """
        if not url.startswith(self._api_root):
            raise BookamatError(
                "client:foreign_link", f"bookamat linked outside the API root: {url}"
            )
        return await self.request("GET", url.removeprefix(self._api_root))

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str | int] | None = None,
        json: Mapping[str, object] | None = None,
    ) -> httpx.Response:
        """Send one request, retried as ADR 0010 allows, and return a 2xx answer.

        Raises:
            BookamatError: ``api:<status>`` for an error answer, after any retries;
                ``client:timeout`` or ``client:connection`` if no answer came.
        """
        policy = RetryPolicy(method, self._retry_timeout)
        async with self._lock:
            try:
                async for attempt in stamina.retry_context(
                    on=policy, attempts=self._attempts, timeout=self._retry_timeout
                ):
                    with attempt:
                        response = await self._http.request(
                            method,
                            self._api_root + path,
                            params=params,
                            headers=self._auth_headers,
                            json=json,
                        )
                        return raise_for_status(response)
            except httpx.TimeoutException as error:
                raise BookamatError(
                    "client:timeout", f"no answer from bookamat in time: {error}"
                ) from error
            except httpx.TransportError as error:
                raise BookamatError(
                    "client:connection", f"could not reach bookamat: {error}"
                ) from error
        raise AssertionError("stamina ended without an attempt")  # pragma: no cover

    async def aclose(self) -> None:
        """Close the HTTP connections, unless the caller passed its own HTTP client."""
        if self._owns_http_client:
            await self._http.aclose()
