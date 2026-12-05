"""The session cache of the user's configuration (ADR 0011).

Only configuration, decided by path: booking data, inventories, attachments and their
tag assignments are never cached. Cached values are shared by every call of the
session: read them, never change them.
"""

import asyncio
import re
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from bookamate import BookamatError

TTL_SECONDS = 15 * 60
"""How long a cached answer is used before it is fetched again (ADR 0011)."""

CONFIGURATION_PREFIXES = (
    "configuration/",
    "user/accounts/",
    "user/settings/",
    "user/exemptions/",
    "preferences/",
)
"""The paths whose reads are cached, after any ``<country>/<year>/`` (ADR 0011)."""

_ACCOUNT_PREFIX = re.compile(r"[a-z]{2}/\d{4}/")


class Item(Protocol):
    """An item of a configuration list: everything cached has an ``id``."""

    @property
    def id(self) -> int: ...


class PageSource[T: Item](Protocol):
    """A page of a list that iterates over every item of every page, as ``AsyncPage`` does."""

    def __aiter__(self) -> AsyncIterator[T]: ...


class ListSource[T: Item](Protocol):
    """Where the cache fetches a list from: a ``bookamate`` resource, or a fake in tests."""

    @property
    def path(self) -> str: ...

    async def list(self, *, limit: int | None = None, page: int | None = None) -> PageSource[T]: ...

    async def get(self, id: int) -> T: ...


@dataclass(frozen=True)
class Cached[T]:
    """An answer from the cache, and how old it is."""

    value: T
    cached_at: datetime
    """When bookamat answered it."""
    stale: bool
    """Whether it is expired, served because bookamat answered ``429`` or ``5xx``."""


@dataclass(frozen=True)
class _Entry:
    items: tuple[Any, ...]
    fetched_at: float
    cached_at: datetime


def path_in_account(path: str) -> str:
    """The path within an Account: without its ``<country>/<year>/``, e.g. ``"user/settings/"``."""
    match = _ACCOUNT_PREFIX.match(path)
    return path[match.end() :] if match else path


def is_configuration(path: str) -> bool:
    """Whether reads of ``path`` are cached (ADR 0011)."""
    return path_in_account(path).startswith(CONFIGURATION_PREFIXES)


def _serves_stale(error: BookamatError) -> bool:
    """A reached limit or a server error: an expired entry is better than none."""
    status = error.code.removeprefix("api:")
    return status.isdigit() and (status == "429" or status.startswith("5"))


class ConfigurationCache:
    """The configuration lists bookamat answered in this MCP session, every page of each.

    A list is used for ``TTL_SECONDS``, then fetched again. Calls for one path take
    turns, so overlapping calls fetch once. ``clear`` and ``invalidate`` raise a
    generation: a fetch that started before them doesn't store its answer.
    """

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        """``clock`` is monotonic seconds, ``wall_clock`` the time of day for ``cached_at``.

        Tests pass their own to move time.
        """
        self._clock = clock
        self._wall_clock = wall_clock
        self._entries: dict[str, _Entry] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._generation = 0

    async def list[T: Item](self, source: ListSource[T]) -> Cached[list[T]]:
        """Return every item of ``source``'s list, from the cache or fetched with every page.

        Raises:
            ValueError: If ``source`` isn't configuration (``is_configuration``).
            BookamatError: As the client raises it, unless an expired entry is served.
        """
        path = source.path
        if not is_configuration(path):
            raise ValueError(f"{path} is not configuration; it is never cached")
        async with self._locks.setdefault(path, asyncio.Lock()):
            entry = self._entries.get(path)
            if entry is not None and not self._expired(entry):
                return self._answer(entry, stale=False)
            generation = self._generation
            try:
                page = await source.list(limit=100)
                items = tuple([item async for item in page])
            except BookamatError as error:
                if entry is None or not _serves_stale(error):
                    raise
                return self._answer(entry, stale=True)
            fresh = _Entry(items, self._clock(), self._wall_clock())
            if generation == self._generation:
                self._entries[path] = fresh
            return self._answer(fresh, stale=False)

    async def get[T: Item](self, source: ListSource[T], id: int) -> Cached[T]:
        """Return the item ``id`` from the cached list, or fetched alone if it isn't in it.

        Raises:
            ValueError: As ``list()``.
            BookamatError: As ``list()``; for the item alone, as the client raises it.
        """
        cached = await self.list(source)
        for item in cached.value:
            if item.id == id:
                return Cached(item, cached.cached_at, cached.stale)
        return Cached(await source.get(id), self._wall_clock(), stale=False)

    async def clear(self) -> list[str]:
        """Forget everything; return the paths that were cached."""
        self._generation += 1
        cleared = sorted(self._entries)
        self._entries.clear()
        return cleared

    async def invalidate(self, kind_prefix: str) -> None:
        """Forget one kind in every Account, e.g. ``"user/settings/"``, after a write."""
        self._generation += 1
        for path in list(self._entries):
            if path_in_account(path).startswith(kind_prefix):
                del self._entries[path]

    def _answer(self, entry: _Entry, *, stale: bool) -> Cached[list[Any]]:
        # Typed by the caller: an entry's items come from the ListSource of its path.
        return Cached(list(entry.items), entry.cached_at, stale)

    def _expired(self, entry: _Entry) -> bool:
        return self._clock() - entry.fetched_at >= TTL_SECONDS
