"""A caller's own httpx client (``http_client=``), in both client variants.

The caller owns it: the client sends with it but neither changes nor closes it.
"""

import httpx
import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, Client


def test_async_client_leaves_the_callers_http_client_unchanged() -> None:
    http = httpx.AsyncClient(base_url="https://example.com/", headers={"X-Caller": "yes"})

    AsyncClient(username="dev", api_key="secret-key", http_client=http)

    assert http.base_url == "https://example.com/"
    assert "Authorization" not in http.headers
    assert http.headers["X-Caller"] == "yes"


def test_client_leaves_the_callers_http_client_unchanged() -> None:
    http = httpx.Client(base_url="https://example.com/", headers={"X-Caller": "yes"})

    Client(username="dev", api_key="secret-key", http_client=http)

    assert http.base_url == "https://example.com/"
    assert "Authorization" not in http.headers
    assert http.headers["X-Caller"] == "yes"


@pytest.mark.anyio
async def test_async_client_sends_through_the_callers_http_client(
    bookamate_mock: MockServer,
) -> None:
    async with httpx.AsyncClient(base_url="https://example.com/") as http:
        client = AsyncClient(
            username="dev", api_key="dummy", base_url=bookamate_mock.base_url, http_client=http
        )

        accounts = await client.list_accounts()

    assert accounts.count == 3


def test_client_sends_through_the_callers_http_client(bookamate_mock: MockServer) -> None:
    with httpx.Client(base_url="https://example.com/") as http:
        client = Client(
            username="dev", api_key="dummy", base_url=bookamate_mock.base_url, http_client=http
        )

        accounts = client.list_accounts()

    assert accounts.count == 3


@pytest.mark.anyio
async def test_async_client_leaves_the_callers_http_client_open() -> None:
    async with httpx.AsyncClient() as http:
        async with AsyncClient(username="dev", api_key="dummy", http_client=http):
            pass

        assert not http.is_closed


def test_client_leaves_the_callers_http_client_open() -> None:
    with httpx.Client() as http:
        with Client(username="dev", api_key="dummy", http_client=http):
            pass

        assert not http.is_closed


@pytest.mark.anyio
async def test_async_client_closes_the_http_client_it_created(bookamate_mock: MockServer) -> None:
    client = AsyncClient(username="dev", api_key="dummy", base_url=bookamate_mock.base_url)

    await client.aclose()

    with pytest.raises(RuntimeError, match="closed"):
        await client.list_accounts()


def test_client_closes_the_http_client_it_created(bookamate_mock: MockServer) -> None:
    client = Client(username="dev", api_key="dummy", base_url=bookamate_mock.base_url)

    client.close()

    with pytest.raises(RuntimeError, match="closed"):
        client.list_accounts()
