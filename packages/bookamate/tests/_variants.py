"""Helpers for tests that run against both client variants."""

import inspect
from collections.abc import AsyncIterable, Awaitable, Iterable


async def call[T](result: T | Awaitable[T]) -> T:
    """Await the async variant's result; the sync variant's is already there."""
    if inspect.isawaitable(result):
        return await result
    return result


async def collect[T](
    items: Iterable[T] | AsyncIterable[T], stop_after: int | None = None
) -> list[T]:
    """Iterate either variant's page, stopping after ``stop_after`` items if given."""
    collected: list[T] = []
    if isinstance(items, AsyncIterable):
        async for item in items:
            collected.append(item)
            if len(collected) == stop_after:
                break
    else:
        for item in items:
            collected.append(item)
            if len(collected) == stop_after:
                break
    return collected
