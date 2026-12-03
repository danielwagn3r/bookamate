"""The session cache of the user's configuration (ADR 0005, ADR 0007).

Only configuration: booking data is never cached. Cached values are shared by every
call of the session: read them, never change them.
"""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from bookamate import Account, ListResponse, Setting

TTL_SECONDS = 15 * 60
"""How long a cached answer is used before it is fetched again (ADR 0007)."""


class ConfigurationSource(Protocol):
    """Where the cache fetches from: ``bookamate.AsyncClient``, or a fake in tests."""

    async def list_accounts(self) -> ListResponse[Account]: ...

    async def list_settings(self, country: str, year: int) -> ListResponse[Setting]: ...


@dataclass(frozen=True)
class _Entry[T]:
    value: T
    fetched_at: float


class ConfigurationCache:
    """The user's Accounts and Settings as bookamat answered them in this MCP session.

    An answer is used for ``TTL_SECONDS``, then fetched again. One lock covers check,
    fetch and store, so overlapping calls fetch once and ``clear`` can't be undone by
    a fetch that was running (ADR 0007).
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        """``clock`` is monotonic seconds; tests pass their own to move time."""
        self._clock = clock
        self._lock = asyncio.Lock()
        self._accounts: _Entry[ListResponse[Account]] | None = None
        self._settings: dict[tuple[str, int], _Entry[ListResponse[Setting]]] = {}

    async def accounts(self, source: ConfigurationSource) -> ListResponse[Account]:
        """Return the cached Accounts, fetching them from ``source`` when missing or expired."""
        async with self._lock:
            entry = self._accounts
            if entry is None or self._expired(entry):
                entry = _Entry(await source.list_accounts(), self._clock())
                self._accounts = entry
            return entry.value

    async def settings(
        self, source: ConfigurationSource, country: str, year: int
    ) -> ListResponse[Setting]:
        """Return the package's cached Settings, fetching them when missing or expired."""
        key = (country, year)
        async with self._lock:
            entry = self._settings.get(key)
            if entry is None or self._expired(entry):
                entry = _Entry(await source.list_settings(country, year), self._clock())
                self._settings[key] = entry
            return entry.value

    async def clear(self) -> None:
        """Forget everything, so the next call for each fetches it from bookamat again.

        Waits for a running fetch, so that fetch can't store its result afterwards.
        """
        async with self._lock:
            self._accounts = None
            self._settings.clear()

    def _expired[T](self, entry: _Entry[T]) -> bool:
        return self._clock() - entry.fetched_at >= TTL_SECONDS
