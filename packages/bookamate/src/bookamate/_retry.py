"""When a failed request is sent again, shared by both clients (ADR 0010)."""

import time
from collections.abc import Callable

import httpx

from bookamate._errors import BookamatError, requested_wait

# A request with one of these methods does the same when sent twice; a POST or a
# PATCH that reached bookamat might create or change something a second time.
_IDEMPOTENT = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
_GATEWAY_ERRORS = frozenset({"api:502", "api:503", "api:504"})


class RetryPolicy:
    """Decides, for each failed attempt of one request, whether to send it again.

    Called by stamina with the error: ``False`` raises it, ``True`` waits with
    exponential backoff, a number waits that many seconds (a ``429``'s
    ``Retry-After``). Only the connection errors are retried for POST and PATCH:
    whether bookamat processed a rejected write isn't documented.
    """

    def __init__(
        self, method: str, retry_timeout: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._idempotent = method.upper() in _IDEMPOTENT
        self._clock = clock
        self._deadline = clock() + retry_timeout

    def __call__(self, error: BaseException) -> bool | float:
        if isinstance(error, (httpx.ConnectError, httpx.ConnectTimeout)):
            return True  # the request never reached bookamat
        if isinstance(error, httpx.TimeoutException):
            return self._idempotent
        if not isinstance(error, BookamatError) or not self._idempotent:
            return False
        if error.code in _GATEWAY_ERRORS:
            return True
        if error.code == "api:429":
            wait = requested_wait(error)
            if wait is None:
                return True  # no wait asked for: back off as for a 503
            # A wait beyond the time left (a reached limit) is raised at once, with
            # the wait in the message, instead of blocking the caller.
            return wait if wait <= self.remaining() else False
        return False

    def remaining(self) -> float:
        """Seconds left of the request's ``retry_timeout``."""
        return self._deadline - self._clock()
