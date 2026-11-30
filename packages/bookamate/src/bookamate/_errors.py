"""``BookamatError``, the one error the client raises (ADR 0004), shared by both variants."""

import json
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
    """

    def __init__(self, code: str, message: str, errors: dict[str, list[str]] | None = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.errors: dict[str, list[str]] = errors or {}

    @classmethod
    def from_response(cls, response: httpx.Response) -> BookamatError:
        """Build the error for a bookamat response with a non-2xx status.

        Status codes and error bodies follow the upstream docs ("Fehlermeldungen"):
        ``{"detail": "..."}`` for a rejected request, a field-keyed body for a
        failed validation.
        """
        code = f"api:{response.status_code}"
        message = f"bookamat answered {response.status_code} {response.reason_phrase}".rstrip()
        try:
            body: Any = response.json()
        except json.JSONDecodeError:
            return cls(code, message)
        if not isinstance(body, dict):
            return cls(code, message)
        fields: dict[str, Any] = body  # pyright: ignore[reportUnknownVariableType]
        detail = fields.pop("detail", None)
        if isinstance(detail, str):
            message = detail
        return cls(code, message, {name: _messages(value) for name, value in fields.items()})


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
