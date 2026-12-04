# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Sending requests to bookamat: the API root, credentials, errors (ADR 0009).

Every resource reaches bookamat through one ``Transport``, so cross-cutting behaviour
(errors now; the lock, retries and timeouts of ADR 0010 later) lives in one place.
"""

import httpx

from bookamate._errors import raise_for_status


class Transport:
    """Sends requests relative to the API root, with the user's credentials."""

    def __init__(
        self, api_root: str, auth_headers: dict[str, str], http_client: httpx.Client | None
    ) -> None:
        self._api_root = api_root if api_root.endswith("/") else f"{api_root}/"
        self._auth_headers = auth_headers
        self._owns_http_client = http_client is None
        self._http = http_client or httpx.Client()

    def get(self, path: str) -> httpx.Response:
        """GET ``path``, relative to the API root.

        Raises:
            BookamatError: If bookamat answers with an error status (``api:<status>``).
        """
        response = self._http.request("GET", self._api_root + path, headers=self._auth_headers)
        return raise_for_status(response)

    def close(self) -> None:
        """Close the HTTP connections, unless the caller passed its own HTTP client."""
        if self._owns_http_client:
            self._http.close()
