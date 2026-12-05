"""``BookamatError``, the one error the client raises (ADR 0004), shared by both variants."""

import json
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError


class BookamatError(Exception):
    """An error from bookamat (``api:<status>``) or from the client (``client:<reason>``).

    Attributes:
        code: ``api:`` and the HTTP status (e.g. ``"api:429"``), or ``client:`` and a
            reason. Filter by source with ``code.startswith("api:")``.
        message: A human-readable summary: bookamat's ``detail`` if it sent one.
        errors: Field errors as bookamat sent them, keyed by field name or
            ``"non_field_errors"``; empty if there are none.

    If bookamat asked to wait (``Retry-After``, e.g. with ``api:429``), ``message``
    ends with the wait: ``(retry after 3600 s)``.
    """

    def __init__(self, code: str, message: str, errors: dict[str, list[str]] | None = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.errors: dict[str, list[str]] = errors or {}
        # For the retry policy only; ADR 0004 keeps the wait in the message.
        self._retry_after: float | None = None

    @classmethod
    def from_response(cls, response: httpx.Response) -> BookamatError:
        """Build the error for a bookamat response with a non-2xx status.

        Status codes and error bodies follow the upstream docs ("Fehlermeldungen"):
        ``{"detail": "..."}`` for a rejected request, a field-keyed body for a
        failed validation.
        """
        code = f"api:{response.status_code}"
        message = f"bookamat answered {response.status_code} {response.reason_phrase}".rstrip()
        errors: dict[str, list[str]] = {}
        try:
            body: Any = response.json()
        except json.JSONDecodeError:
            body = None
        if isinstance(body, dict):
            fields: dict[str, Any] = body  # pyright: ignore[reportUnknownVariableType]
            detail = fields.pop("detail", None)
            if isinstance(detail, str):
                message = detail
            errors = {name: _messages(value) for name, value in fields.items()}
        wait = _retry_after(response)
        if wait is not None:
            message = f"{message} (retry after {wait:g} s)"
        error = cls(code, message, errors)
        error._retry_after = wait
        return error


def requested_wait(error: BookamatError) -> float | None:
    """Seconds bookamat asked to wait before the next request, if it said."""
    return error._retry_after  # pyright: ignore[reportPrivateUsage]  # its one reader


def _retry_after(response: httpx.Response) -> float | None:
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


def parse_response[T: BaseModel](model: type[T], response: httpx.Response) -> T:
    """Parse a 2xx answer as ``model``.

    Raises:
        BookamatError: ``client:invalid_response`` if the answer doesn't fit ``model``,
            e.g. a field bookamat leaves empty where the model expects a value; the
            message names the fields, up to three.
    """
    try:
        return model.model_validate_json(response.content)
    except ValidationError as error:
        problems = error.errors(include_url=False, include_input=False)
        fields = "; ".join(
            f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
            for problem in problems[:3]
        )
        more = f" (and {len(problems) - 3} more)" if len(problems) > 3 else ""
        raise BookamatError(
            "client:invalid_response",
            f"bookamat's answer doesn't fit {model.__name__}: {fields}{more}",
        ) from error
