"""One request at a time, retries and timeouts (ADR 0010), against ``bookamate-mock``.

The mock enforces bookamat's parallel-request rule (basics.txt, "Parallele Requests")
and can queue errors and hold answers.
"""

import asyncio
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
import stamina
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, BookamatError, Client
from bookamate._async._transport import Transport as AsyncTransport
from bookamate._sync._transport import Transport as SyncTransport

from ._variants import call


@pytest.mark.anyio
async def test_concurrent_calls_on_one_async_client_never_overlap(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    bookamate_mock.state.delay_next(0.2)
    # One attempt: a retried 429 would hide an overlap.
    async with AsyncClient(retry_attempts=1) as client:
        results = await asyncio.gather(*(client.accounts.list() for _ in range(3)))

    assert [result.count for result in results] == [3, 3, 3]


def test_threads_sharing_one_client_never_overlap(
    bookamate_mock: MockServer, bookamate_mock_env: dict[str, str]
) -> None:
    bookamate_mock.state.delay_next(0.2)
    with Client(retry_attempts=1) as client, ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(client.accounts.list) for _ in range(3)]
        results = [future.result() for future in futures]

    assert [result.count for result in results] == [3, 3, 3]


PARALLEL = (
    "Parallel requests are not allowed. Please wait for the response of your previous request."
)


@pytest.fixture(autouse=True)
def _no_backoff() -> Iterator[None]:  # pyright: ignore[reportUnusedFunction]
    """Run stamina in testing mode: no waits, the client's own number of attempts."""
    with stamina.set_testing(True, attempts=100, cap=True):
        yield


class FailingFirst(httpx.AsyncBaseTransport, httpx.BaseTransport):
    """Raises the queued errors on the first requests, then sends for real."""

    def __init__(self, *errors: Exception) -> None:
        self.errors = list(errors)
        self.sent: list[str] = []
        self._async = httpx.AsyncHTTPTransport()
        self._sync = httpx.HTTPTransport()

    def _fail(self, request: httpx.Request) -> None:
        self.sent.append(request.method)
        if self.errors:
            raise self.errors.pop(0)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self._fail(request)
        return await self._async.handle_async_request(request)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self._fail(request)
        return self._sync.handle_request(request)


def connect_error() -> httpx.ConnectError:
    return httpx.ConnectError("connection refused")


def read_timeout() -> httpx.ReadTimeout:
    return httpx.ReadTimeout("timed out")


def transport_of(client: AsyncClient | Client) -> AsyncTransport | SyncTransport:
    # No public POST yet (booking writes come later): the transport is where the
    # method rules live.
    return client._transport  # pyright: ignore[reportPrivateUsage]


@pytest.mark.anyio
async def test_a_503_then_success_returns_the_result_for_a_get(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    bookamate_mock.state.fail_next(503, {})

    accounts = await call(client.accounts.list())

    assert accounts.count == 3


@pytest.mark.anyio
@pytest.mark.parametrize("status", [502, 503, 504])
async def test_a_5xx_for_a_post_raises_without_retry(
    client: AsyncClient | Client, bookamate_mock: MockServer, status: int
) -> None:
    bookamate_mock.state.fail_next(status, {})
    bookamate_mock.state.fail_next(status, {})

    with pytest.raises(BookamatError) as raised:
        await call(transport_of(client).request("POST", "at/2026/bookings/", json={}))

    assert raised.value.code == f"api:{status}"
    assert len(bookamate_mock.state.errors) == 1  # the second error was never asked for


@pytest.mark.anyio
@pytest.mark.parametrize("method", ["GET", "POST", "PATCH", "DELETE"])
async def test_a_connection_error_is_retried_for_every_method(
    variant: type[AsyncClient | Client], bookamate_mock_env: dict[str, str], method: str
) -> None:
    transport = FailingFirst(connect_error())
    client = make(variant, transport)

    with pytest.raises(BookamatError) as raised:  # the mock doesn't mock inventories: 501
        await call(transport_of(client).request(method, "at/2026/inventories/1/"))

    assert transport.sent == [method, method]
    assert raised.value.code == "api:501"


@pytest.mark.anyio
async def test_a_read_timeout_is_retried_for_a_get(
    variant: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    transport = FailingFirst(read_timeout())

    accounts = await call(make(variant, transport).accounts.list())

    assert (accounts.count, transport.sent) == (3, ["GET", "GET"])


@pytest.mark.anyio
async def test_a_read_timeout_for_a_post_raises_client_timeout_without_retry(
    variant: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    transport = FailingFirst(read_timeout())

    with pytest.raises(BookamatError) as raised:
        await call(transport_of(make(variant, transport)).request("POST", "at/2026/bookings/"))

    assert (raised.value.code, transport.sent) == ("client:timeout", ["POST"])


@pytest.mark.anyio
async def test_connection_errors_beyond_the_attempts_raise_client_connection(
    variant: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    transport = FailingFirst(connect_error(), connect_error(), connect_error())

    with pytest.raises(BookamatError) as raised:
        await call(make(variant, transport).accounts.list())

    assert (raised.value.code, len(transport.sent)) == ("client:connection", 3)


@pytest.mark.anyio
async def test_a_429_with_a_short_retry_after_is_retried(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "1"})

    accounts = await call(client.accounts.list())

    assert accounts.count == 3


@pytest.mark.anyio
async def test_a_429_beyond_the_budget_raises_api_429_with_the_wait_at_once(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # general.txt, "Limitierung der Zugriffe": a reached limit; 1 h is beyond 30 s.
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "3600"})
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "3600"})

    with pytest.raises(BookamatError) as raised:
        await call(client.accounts.list())

    assert raised.value.code == "api:429"
    assert raised.value.message == f"{PARALLEL} (retry after 3600 s)"
    assert len(bookamate_mock.state.errors) == 1


@pytest.mark.anyio
async def test_a_429_for_a_post_raises_without_retry(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # ADR 0010: POST and PATCH are never sent twice; whether bookamat processed a
    # rejected write isn't documented.
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "1"})
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL}, headers={"Retry-After": "1"})

    with pytest.raises(BookamatError) as raised:
        await call(transport_of(client).request("POST", "at/2026/bookings/", json={}))

    assert raised.value.code == "api:429"
    assert len(bookamate_mock.state.errors) == 1


@pytest.mark.anyio
async def test_a_429_without_retry_after_is_retried_for_a_get(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    bookamate_mock.state.fail_next(429, {"detail": PARALLEL})

    accounts = await call(client.accounts.list())

    assert accounts.count == 3


@pytest.mark.anyio
async def test_read_timeouts_beyond_the_attempts_raise_client_timeout(
    variant: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    transport = FailingFirst(read_timeout(), read_timeout(), read_timeout())

    with pytest.raises(BookamatError) as raised:
        await call(make(variant, transport).accounts.list())

    assert (raised.value.code, transport.sent) == ("client:timeout", ["GET", "GET", "GET"])


@pytest.mark.anyio
async def test_an_answer_beyond_the_read_timeout_raises_client_timeout(
    variant: type[AsyncClient | Client],
    bookamate_mock: MockServer,
    bookamate_mock_env: dict[str, str],
) -> None:
    bookamate_mock.state.delay_next(0.5)
    client = variant(read_timeout=0.1, retry_attempts=1)

    with pytest.raises(BookamatError) as raised:
        await call(client.accounts.list())

    assert raised.value.code == "client:timeout"


@pytest.mark.anyio
async def test_retry_attempts_come_from_the_argument(
    variant: type[AsyncClient | Client],
    bookamate_mock: MockServer,
    bookamate_mock_env: dict[str, str],
) -> None:
    bookamate_mock.state.fail_next(503, {})

    with pytest.raises(BookamatError) as raised:
        await call(variant(retry_attempts=1).accounts.list())

    assert raised.value.code == "api:503"


@pytest.mark.anyio
async def test_retry_attempts_come_from_the_environment(
    variant: type[AsyncClient | Client],
    bookamate_mock: MockServer,
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BOOKAMATE_RETRY_ATTEMPTS", "1")
    bookamate_mock.state.fail_next(503, {})

    with pytest.raises(BookamatError) as raised:
        await call(variant().accounts.list())

    assert raised.value.code == "api:503"


@pytest.mark.parametrize("variant", [AsyncClient, Client])
def test_budget_and_timeouts_default_to_adr_0010(variant: type[AsyncClient | Client]) -> None:
    settings = variant(username="dev", api_key="dummy").settings

    assert (
        settings.retry_attempts,
        settings.retry_timeout,
        settings.connect_timeout,
        settings.read_timeout,
    ) == (3, 30.0, 5.0, 30.0)


@pytest.mark.parametrize("variant", [AsyncClient, Client])
def test_budget_and_timeouts_come_from_the_environment(
    variant: type[AsyncClient | Client], monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in {
        "RETRY_ATTEMPTS": "5",
        "RETRY_TIMEOUT": "60",
        "CONNECT_TIMEOUT": "2",
        "READ_TIMEOUT": "10",
    }.items():
        monkeypatch.setenv(f"BOOKAMATE_{name}", value)

    settings = variant(username="dev", api_key="dummy", read_timeout=12).settings

    assert (
        settings.retry_attempts,
        settings.retry_timeout,
        settings.connect_timeout,
        settings.read_timeout,
    ) == (5, 60.0, 2.0, 12.0)


@pytest.fixture(params=[AsyncClient, Client])
def variant(request: pytest.FixtureRequest) -> type[AsyncClient | Client]:
    variant: type[AsyncClient | Client] = request.param
    return variant


def make(variant: type[AsyncClient | Client], transport: FailingFirst) -> AsyncClient | Client:
    if variant is AsyncClient:
        return AsyncClient(http_client=httpx.AsyncClient(transport=transport))
    return Client(http_client=httpx.Client(transport=transport))
