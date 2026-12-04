"""``BookamatError``, the one error the client raises (ADR 0004), shared by both variants."""

import json
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx


class BookamatError(Exception):
    """An error from bookamat (``api:<status>``) or from the client (``client:<reason>``).

    Attributes:
        code: ``api:`` and the HTTP status (e.g. ``"api:429"``), or ``client:`` and a
            reason. Filter by source with ``code.startswith("api:")``.
        message: A human-readable summary: bookamat's ``detail`` if it sent one.
        errors: Field errors as bookamat sent them, keyed by field name or
            ``"non_field_errors"``; empty if there are none.
        retry_after: Seconds bookamat asked to wait before the next request
            (``Retry-After``, e.g. with ``api:429``); ``None`` if it didn't say.
    """

    def __init__(
        self,
        code: str,
        message: str,
        errors: dict[str, list[str]] | None = None,
        retry_after: float | None = None,
    ) -> None:
        wait = "" if retry_after is None else f" (retry after {retry_after:g} s)"
        super().__init__(f"{code}: {message}{wait}")
        self.code = code
        self.message = message
        self.errors: dict[str, list[str]] = errors or {}
        self.retry_after = retry_after

    @classmethod
    def from_response(cls, response: httpx.Response) -> BookamatError:
        """Build the error for a bookamat response with a non-2xx status.

        Status codes and error bodies follow the upstream docs ("Fehlermeldungen"):
        ``{"detail": "..."}`` for a rejected request, a field-keyed body for a
        failed validation.
        """
        code = f"api:{response.status_code}"
        message = f"bookamat answered {response.status_code} {response.reason_phrase}".rstrip()
        wait = retry_after(response)
        try:
            body: Any = response.json()
        except json.JSONDecodeError:
            return cls(code, message, retry_after=wait)
        if not isinstance(body, dict):
            return cls(code, message, retry_after=wait)
        fields: dict[str, Any] = body  # pyright: ignore[reportUnknownVariableType]
        detail = fields.pop("detail", None)
        if isinstance(detail, str):
            message = detail
        errors = {name: _messages(value) for name, value in fields.items()}
        return cls(code, message, errors, retry_after=wait)


def retry_after(response: httpx.Response) -> float | None:
    """The wait ``Retry-After`` asks for, in seconds: a number or an HTTP date."""
    value = response.headers.get("retry-after")
    if value is None:
        return None
    try:
        return max(float(value), 0.0)
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
    except TypeError, ValueError:
        return None
    return max((when - datetime.now(UTC)).total_seconds(), 0.0)


def _messages(value: Any) -> list[str]:
    """A field's error messages as a list of strings, whatever shape bookamat sent."""
    if isinstance(value, list):
        items: list[Any] = value  # pyright: ignore[reportUnknownVariableType]
        return [str(item) for item in items]
    return [value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)]


def raise_for_status(response: httpx.Response) -> httpx.Response:
    """Return ``response``, or raise ``BookamatError`` if its status isn't 2xx."""
    if not response.is_success:
        raise BookamatError.from_response(response)
    return response
