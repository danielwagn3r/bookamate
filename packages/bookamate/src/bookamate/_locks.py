"""The lock each client sends its requests under, one per variant (ADR 0010).

Outside ``_async/``, whose imports must survive unasync: the async core uses
``AsyncRequestLock``, which the generated sync client sees as ``RequestLock``
(``scripts/generate_sync.py``).
"""

import threading

import anyio

AsyncRequestLock = anyio.Lock
"""For the async client: works under asyncio and trio alike."""

RequestLock = threading.Lock
"""For the sync client: one thread at a time."""
