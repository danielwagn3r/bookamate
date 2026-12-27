"""The base of every response model (ADR 0009).

Responses are parsed tolerantly (CODING_STANDARDS.md): fields bookamat adds later are
ignored rather than rejected, so a new upstream field doesn't break the client, and
results keep the shape documented here.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, GetCoreSchemaHandler, WithJsonSchema
from pydantic_core import CoreSchema

LocalDateTime = Annotated[
    datetime,
    # Not "format: date-time": RFC 3339 requires a time zone, and MCP clients that
    # check formats reject bookamat's timestamps against it.
    WithJsonSchema(
        {
            "type": "string",
            "pattern": r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?$",
            "description": "Date and time, ISO 8601 without a time zone, as bookamat sends"
            " it; bookamat doesn't say which time zone it means.",
        }
    ),
]
"""A timestamp as bookamat sends it, without a time zone (bookings.md, "Field formats").

A naive ``datetime`` in Python; in the JSON schema a string with a pattern instead
of ``format: date-time``.
"""


class Response(BaseModel):
    """A model of what bookamat answers; parsed tolerantly, immutable."""

    # The JSON schema describes what a model serializes to, computed fields included,
    # e.g. for the MCP server's advertised output schemas.
    model_config = ConfigDict(
        extra="ignore", frozen=True, json_schema_mode_override="serialization"
    )


def _inlined(source: type[Any], handler: GetCoreSchemaHandler) -> CoreSchema:
    """``source``'s core schema without its ``ref``, so it is inlined at each field.

    Works around a pydantic 2.14 bug: with json_schema_mode_override="serialization",
    a model or enum a schema references twice raises a KeyError.
    """
    schema = handler(source)
    schema.pop("ref", None)
    return schema


class Nested(Response):
    """A model that only occurs inside another response, e.g. a booking's amounts.

    Inlined at each field instead of a shared $ref (``_inlined``), e.g. a booking's
    bank, cost and purchase tax accounts.
    """

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: type[Any], handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return _inlined(source, handler)


class Choice(StrEnum):
    """A field with a closed set of codes ("String (Auswahl)" upstream).

    The members' values are bookamat's codes; the class docstring, which names each
    code's meaning, becomes the field's description in the JSON schema. A code the
    upstream docs don't list fails validation.
    """

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: type[Any], handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        # Inline at each field instead of a shared $ref (``_inlined``), e.g. Setting's
        # two reporting periods.
        return _inlined(source, handler)
