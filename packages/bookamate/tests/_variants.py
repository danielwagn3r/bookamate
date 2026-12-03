"""Helpers for tests that run against both client variants."""

import inspect
from collections.abc import Awaitable


async def call[T](result: T | Awaitable[T]) -> T:
    """Await the async variant's result; the sync variant's is already there."""
    if inspect.isawaitable(result):
        return await result
    return result
