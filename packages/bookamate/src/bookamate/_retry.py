"""When a failed request is sent again, shared by both clients (ADR 0010)."""

import time
from collections.abc import Callable

import httpx

from bookamate._errors import BookamatError

# A request with one of these methods does the same when sent twice; a POST or a
# PATCH that reached bookamat might create or change something a second time.
_IDEMPOTENT = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
_GATEWAY_ERRORS = frozenset({"api:502", "api:503", "api:504"})


class RetryPolicy:
    """Decides, for each failed attempt of one request, whether to send it again.

    Called by stamina with the error: ``False`` raises it, ``True`` waits with
    exponential backoff, a number waits that many seconds (a ``429``'s
    ``Retry-After``).
    """

    def __init__(
        self, method: str, budget: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._idempotent = method.upper() in _IDEMPOTENT
        self._clock = clock
        self._deadline = clock() + budget

    def __call__(self, error: BaseException) -> bool | float:
        if isinstance(error, (httpx.ConnectError, httpx.ConnectTimeout)):
            return True  # the request never reached bookamat
        if isinstance(error, httpx.TimeoutException):
            return self._idempotent
        if not isinstance(error, BookamatError):
            return False
        if error.code in _GATEWAY_ERRORS:
            return self._idempotent
        if error.code == "api:429":
            if error.retry_after is None:
                return True
            # A wait beyond the budget (a reached limit) is raised at once, with the
            # wait in the error, instead of blocking the caller.
            return error.retry_after if error.retry_after <= self.remaining() else False
        return False

    def remaining(self) -> float:
        """Seconds left of the request's budget."""
        return self._deadline - self._clock()
