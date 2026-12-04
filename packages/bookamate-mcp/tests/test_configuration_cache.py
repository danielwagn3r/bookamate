"""``ConfigurationCache`` on its own: overlapping calls and expiry (ADR 0007).

The tool tests in ``test_cache.py`` can't make calls overlap or time pass, so these
drive the cache with a fake bookamat whose fetches wait for a gate.
"""

import asyncio

import pytest
from bookamate import BookamatError
from bookamate.models import Account, ListResponse, Setting

from bookamate_mcp._cache import ConfigurationCache

# user.html, "Accounts" and user.txt, "Grundeinstellungen": the upstream examples' shape.
ACCOUNTS = {
    "count": 1,
    "next": None,
    "previous": None,
    "results": [{"id": 100, "country": "Österreich", "year": 2026, "url": "/at/2026/"}],
}
SETTINGS = {
    "count": 1,
    "next": None,
    "previous": None,
    "results": [
        {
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
    ],
}


class FakeAccounts:
    def __init__(self, bookamat: FakeBookamat) -> None:
        self._bookamat = bookamat

    async def list(self) -> ListResponse[Account]:
        self._bookamat.requests.append("accounts")
        await self._bookamat.gate.wait()
        if self._bookamat.error is not None:
            error, self._bookamat.error = self._bookamat.error, None
            raise error
        return ListResponse[Account].model_validate(ACCOUNTS)


class FakeSettings:
    def __init__(self, bookamat: FakeBookamat, country: str, year: int) -> None:
        self._bookamat = bookamat
        self._package = f"{country}/{year}"

    async def list(self) -> ListResponse[Setting]:
        self._bookamat.requests.append(f"settings {self._package}")
        await self._bookamat.gate.wait()
        return ListResponse[Setting].model_validate(SETTINGS)


class FakeAccount:
    def __init__(self, bookamat: FakeBookamat, country: str, year: int) -> None:
        self.settings = FakeSettings(bookamat, country, year)


class FakeBookamat:
    """Answers like bookamat, records each request, and holds answers while ``gate`` is shut.

    Set ``error`` to have the next Accounts request fail with it.
    """

    def __init__(self) -> None:
        self.requests: list[str] = []
        self.gate = asyncio.Event()
        self.gate.set()
        self.error: BookamatError | None = None
        self.accounts = FakeAccounts(self)

    def account(self, country: str, year: int) -> FakeAccount:
        return FakeAccount(self, country, year)


async def settle() -> None:
    """Let every started task run until it waits."""
    for _ in range(10):
        await asyncio.sleep(0)


@pytest.mark.anyio
async def test_overlapping_calls_on_an_empty_cache_send_one_request() -> None:
    bookamat = FakeBookamat()
    bookamat.gate.clear()
    cache = ConfigurationCache()

    first = asyncio.create_task(cache.accounts(bookamat))
    second = asyncio.create_task(cache.accounts(bookamat))
    await settle()
    bookamat.gate.set()
    results = await asyncio.gather(first, second)

    assert bookamat.requests == ["accounts"]
    assert results[0] == results[1]


@pytest.mark.anyio
async def test_clear_during_a_fetch_is_not_undone_by_it() -> None:
    bookamat = FakeBookamat()
    bookamat.gate.clear()
    cache = ConfigurationCache()
    fetch = asyncio.create_task(cache.accounts(bookamat))
    await settle()

    cleared = asyncio.create_task(cache.clear())
    await settle()
    bookamat.gate.set()
    await asyncio.gather(fetch, cleared)
    await cache.accounts(bookamat)

    assert bookamat.requests == ["accounts", "accounts"]


class FakeClock:
    """A monotonic clock that moves only when a test moves it, in seconds."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.mark.anyio
async def test_accounts_younger_than_15_minutes_come_from_the_cache() -> None:
    bookamat, clock = FakeBookamat(), FakeClock()
    cache = ConfigurationCache(clock=clock)
    await cache.accounts(bookamat)

    clock.now += 15 * 60 - 1
    await cache.accounts(bookamat)

    assert bookamat.requests == ["accounts"]


@pytest.mark.anyio
async def test_accounts_older_than_15_minutes_are_fetched_again() -> None:
    bookamat, clock = FakeBookamat(), FakeClock()
    cache = ConfigurationCache(clock=clock)
    await cache.accounts(bookamat)

    clock.now += 15 * 60 + 1
    await cache.accounts(bookamat)

    assert bookamat.requests == ["accounts", "accounts"]


@pytest.mark.anyio
async def test_settings_older_than_15_minutes_are_fetched_again() -> None:
    bookamat, clock = FakeBookamat(), FakeClock()
    cache = ConfigurationCache(clock=clock)
    await cache.settings(bookamat, "at", 2026)

    clock.now += 15 * 60 + 1
    await cache.settings(bookamat, "at", 2026)

    assert bookamat.requests == ["settings at/2026", "settings at/2026"]


@pytest.mark.anyio
async def test_a_cancelled_call_leaves_the_cache_to_the_next_caller() -> None:
    bookamat = FakeBookamat()
    bookamat.gate.clear()
    cache = ConfigurationCache()
    cancelled = asyncio.create_task(cache.accounts(bookamat))
    await settle()
    waiting = asyncio.create_task(cache.accounts(bookamat))
    await settle()

    cancelled.cancel()
    await settle()
    bookamat.gate.set()
    async with asyncio.timeout(1):  # a lock the cancelled call kept would hang here
        accounts = await waiting

    assert cancelled.cancelled()
    assert accounts.results[0].year == 2026


@pytest.mark.anyio
async def test_a_failed_fetch_stores_nothing_and_the_next_call_fetches_again() -> None:
    bookamat = FakeBookamat()
    # basics.html, "Parallele Requests"
    bookamat.error = BookamatError("api:429", "Parallel requests are not allowed.")
    cache = ConfigurationCache()

    with pytest.raises(BookamatError):
        await cache.accounts(bookamat)
    async with asyncio.timeout(1):  # a lock the failed call kept would hang here
        accounts = await cache.accounts(bookamat)

    assert bookamat.requests == ["accounts", "accounts"]
    assert accounts.results[0].year == 2026
