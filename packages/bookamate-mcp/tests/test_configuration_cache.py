"""``ConfigurationCache`` on its own: overlap, generations, expiry, stale-if-error (ADR 0011).

The tool tests in ``test_cache.py`` can't make calls overlap or time pass, so these
drive the cache with a fake bookamat whose fetches wait for a gate (ADR 0008).
"""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from bookamate import BookamatError
from bookamate.models import Account, Setting
from bookamate.models._base import Response

from bookamate_mcp._cache import ConfigurationCache

from ._clock import FakeClock

# user.html, "Accounts" and user.txt, "Grundeinstellungen": the upstream examples' shape.
ACCOUNT = {"id": 100, "country": "Österreich", "year": 2026, "url": "/at/2026/"}
SETTING = {
    "id": 100,
    "group": "1",
    "purchasetax": True,
    "purchasetax_range": "1",
    "accounting_method": "cash",
    "ic_report_range": "1",
    "tax_percent": "20.00",
    "deductibility_tax_percent": "100.00",
    "deductibility_amount_percent": "100.00",
}
# basics.html, "Parallele Requests"
PARALLEL = "Parallel requests are not allowed."


class FakeBookamat:
    """Records each request, and holds answers while ``gate`` is shut.

    Queue errors in ``errors`` to have the next requests fail with them, in order.
    """

    def __init__(self) -> None:
        self.requests: list[str] = []
        self.gate = asyncio.Event()
        self.gate.set()
        self.errors: list[BookamatError] = []

    async def answer(self, request: str) -> None:
        self.requests.append(request)
        await self.gate.wait()
        if self.errors:
            raise self.errors.pop(0)


class FakePage[T: Response]:
    """One page holding the whole list, as ``AsyncPage`` iterates it."""

    def __init__(self, results: list[T]) -> None:
        self.count = len(results)
        self.results = results

    async def __aiter__(self) -> AsyncIterator[T]:
        for item in self.results:
            yield item


class FakeResource[T: Response]:
    """A resource as ``ReadableResource`` offers it: its path, list and get."""

    def __init__(
        self, bookamat: FakeBookamat, path: str, model: type[T], items: list[dict[str, Any]]
    ) -> None:
        self._bookamat = bookamat
        self.path = path
        self._model = model
        self.items = items

    async def list(self, *, limit: int | None = None, page: int | None = None) -> FakePage[T]:
        await self._bookamat.answer(f"list {self.path}")
        return FakePage([self._model.model_validate(item) for item in self.items])

    async def get(self, id: int) -> T:
        await self._bookamat.answer(f"get {self.path}{id}/")
        return self._model.model_validate({**self.items[0], "id": id})


def accounts(bookamat: FakeBookamat) -> FakeResource[Account]:
    return FakeResource(bookamat, "user/accounts/", Account, [ACCOUNT])


def settings(bookamat: FakeBookamat, year: int = 2026) -> FakeResource[Setting]:
    return FakeResource(bookamat, f"at/{year}/user/settings/", Setting, [SETTING])


START = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


class FakeWallClock:
    """The time of day, moved together with a ``FakeClock``."""

    def __init__(self, clock: FakeClock) -> None:
        self._clock = clock

    def __call__(self) -> datetime:
        return START + timedelta(seconds=self._clock.now - 1000.0)


def timed_cache() -> tuple[ConfigurationCache, FakeClock]:
    clock = FakeClock()
    return ConfigurationCache(clock=clock, wall_clock=FakeWallClock(clock)), clock


async def settle() -> None:
    """Let every started task run until it waits."""
    for _ in range(10):
        await asyncio.sleep(0)


@pytest.mark.anyio
async def test_a_list_is_fetched_once_and_then_answered_from_the_cache() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()

    await cache.list(accounts(bookamat))
    cached = await cache.list(accounts(bookamat))

    assert bookamat.requests == ["list user/accounts/"]
    assert [account.year for account in cached.value] == [2026]
    assert cached.stale is False


@pytest.mark.anyio
async def test_the_answer_carries_when_it_was_fetched() -> None:
    bookamat, (cache, clock) = FakeBookamat(), timed_cache()
    await cache.list(accounts(bookamat))

    clock.now += 60
    cached = await cache.list(accounts(bookamat))

    assert cached.cached_at == START


@pytest.mark.anyio
async def test_overlapping_calls_on_an_empty_cache_send_one_request() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    bookamat.gate.clear()

    first = asyncio.create_task(cache.list(accounts(bookamat)))
    second = asyncio.create_task(cache.list(accounts(bookamat)))
    await settle()
    bookamat.gate.set()
    results = await asyncio.gather(first, second)

    assert bookamat.requests == ["list user/accounts/"]
    assert results[0].value == results[1].value


@pytest.mark.anyio
async def test_different_paths_are_cached_apart() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()

    await cache.list(settings(bookamat, 2026))
    await cache.list(settings(bookamat, 2025))
    await cache.list(settings(bookamat, 2026))

    assert bookamat.requests == ["list at/2026/user/settings/", "list at/2025/user/settings/"]


@pytest.mark.anyio
async def test_clear_during_a_fetch_is_not_undone_by_it() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    bookamat.gate.clear()
    fetch = asyncio.create_task(cache.list(accounts(bookamat)))
    await settle()

    await cache.clear()
    bookamat.gate.set()
    await fetch
    await cache.list(accounts(bookamat))

    assert bookamat.requests == ["list user/accounts/", "list user/accounts/"]


@pytest.mark.anyio
async def test_clear_names_the_paths_it_forgot() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    await cache.list(accounts(bookamat))
    await cache.list(settings(bookamat))

    cleared = await cache.clear()

    assert cleared == ["at/2026/user/settings/", "user/accounts/"]


@pytest.mark.anyio
async def test_invalidate_forgets_one_kind_in_every_account() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    for resource in (accounts(bookamat), settings(bookamat, 2026), settings(bookamat, 2025)):
        await cache.list(resource)

    await cache.invalidate("user/settings/")
    for resource in (accounts(bookamat), settings(bookamat, 2026), settings(bookamat, 2025)):
        await cache.list(resource)

    assert bookamat.requests[3:] == ["list at/2026/user/settings/", "list at/2025/user/settings/"]


@pytest.mark.anyio
async def test_invalidate_during_a_fetch_is_not_undone_by_it() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    bookamat.gate.clear()
    fetch = asyncio.create_task(cache.list(settings(bookamat)))
    await settle()

    await cache.invalidate("user/settings/")
    bookamat.gate.set()
    await fetch
    await cache.list(settings(bookamat))

    assert len(bookamat.requests) == 2


@pytest.mark.anyio
async def test_a_list_younger_than_15_minutes_comes_from_the_cache() -> None:
    bookamat, (cache, clock) = FakeBookamat(), timed_cache()
    await cache.list(accounts(bookamat))

    clock.now += 15 * 60 - 1
    await cache.list(accounts(bookamat))

    assert len(bookamat.requests) == 1


@pytest.mark.anyio
async def test_a_list_older_than_15_minutes_is_fetched_again() -> None:
    bookamat, (cache, clock) = FakeBookamat(), timed_cache()
    await cache.list(accounts(bookamat))

    clock.now += 15 * 60
    cached = await cache.list(accounts(bookamat))

    assert len(bookamat.requests) == 2
    assert cached.cached_at == START + timedelta(minutes=15)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "error",
    [
        BookamatError("api:429", PARALLEL),
        BookamatError("api:503", "bookamat answered 503 Service Unavailable"),
    ],
)
async def test_after_expiry_a_limit_or_server_error_serves_the_old_entry_as_stale(
    error: BookamatError,
) -> None:
    bookamat, (cache, clock) = FakeBookamat(), timed_cache()
    await cache.list(accounts(bookamat))
    clock.now += 15 * 60
    bookamat.errors.append(error)

    cached = await cache.list(accounts(bookamat))

    assert (cached.stale, cached.cached_at) == (True, START)
    assert [account.year for account in cached.value] == [2026]


@pytest.mark.anyio
async def test_a_stale_answer_is_not_stored_so_the_next_call_fetches_again() -> None:
    bookamat, (cache, clock) = FakeBookamat(), timed_cache()
    await cache.list(accounts(bookamat))
    clock.now += 15 * 60
    bookamat.errors.append(BookamatError("api:429", PARALLEL))
    await cache.list(accounts(bookamat))

    cached = await cache.list(accounts(bookamat))

    assert len(bookamat.requests) == 3
    assert cached.stale is False


@pytest.mark.anyio
async def test_after_expiry_another_error_goes_through() -> None:
    bookamat, (cache, clock) = FakeBookamat(), timed_cache()
    await cache.list(accounts(bookamat))
    clock.now += 15 * 60
    bookamat.errors.append(BookamatError("api:400", "bookamat answered 400 Bad Request"))

    with pytest.raises(BookamatError) as raised:
        await cache.list(accounts(bookamat))

    assert raised.value.code == "api:400"


@pytest.mark.anyio
async def test_without_an_entry_a_limit_error_goes_through() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    bookamat.errors.append(BookamatError("api:429", PARALLEL))

    with pytest.raises(BookamatError) as raised:
        await cache.list(accounts(bookamat))

    assert raised.value.code == "api:429"


@pytest.mark.anyio
async def test_a_failed_fetch_stores_nothing_and_the_next_call_fetches_again() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    bookamat.errors.append(BookamatError("api:429", PARALLEL))

    with pytest.raises(BookamatError):
        await cache.list(accounts(bookamat))
    async with asyncio.timeout(1):  # a lock the failed call kept would hang here
        cached = await cache.list(accounts(bookamat))

    assert len(bookamat.requests) == 2
    assert cached.value[0].year == 2026


@pytest.mark.anyio
async def test_a_cancelled_call_leaves_the_cache_to_the_next_caller() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    bookamat.gate.clear()
    cancelled = asyncio.create_task(cache.list(accounts(bookamat)))
    await settle()
    waiting = asyncio.create_task(cache.list(accounts(bookamat)))
    await settle()

    cancelled.cancel()
    await settle()
    bookamat.gate.set()
    async with asyncio.timeout(1):  # a lock the cancelled call kept would hang here
        cached = await waiting

    assert cancelled.cancelled()
    assert cached.value[0].year == 2026


@pytest.mark.anyio
async def test_get_of_an_id_in_the_cached_list_sends_no_request() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    await cache.list(accounts(bookamat))

    cached = await cache.get(accounts(bookamat), 100)

    assert bookamat.requests == ["list user/accounts/"]
    assert cached.value.year == 2026


@pytest.mark.anyio
async def test_get_of_an_id_not_in_the_list_asks_bookamat_for_it() -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    await cache.list(accounts(bookamat))

    cached = await cache.get(accounts(bookamat), 555)

    assert bookamat.requests == ["list user/accounts/", "get user/accounts/555/"]
    assert cached.value.id == 555


@pytest.mark.anyio
@pytest.mark.parametrize(
    "path",
    [
        "at/2026/configuration/costaccounts/",
        "at/2026/user/exemptions/",
        "at/2026/preferences/tags/",
    ],
)
async def test_every_configuration_path_is_cached(path: str) -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()
    resource = FakeResource(bookamat, path, Account, [ACCOUNT])

    await cache.list(resource)
    await cache.list(resource)

    assert len(bookamat.requests) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("path", ["at/2026/bookings/", "at/2026/bookings/tags/"])
async def test_a_path_outside_the_configuration_is_refused(path: str) -> None:
    bookamat, cache = FakeBookamat(), ConfigurationCache()

    with pytest.raises(ValueError, match="not configuration"):
        await cache.list(FakeResource(bookamat, path, Account, [ACCOUNT]))

    assert bookamat.requests == []
