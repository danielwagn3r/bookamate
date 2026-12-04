"""The base of every response model (ADR 0009).

Responses are parsed tolerantly (CODING_STANDARDS.md): fields bookamat adds later are
ignored rather than rejected, so a new upstream field doesn't break the client, and
results keep the shape documented here.
"""

from pydantic import BaseModel, ConfigDict


class Response(BaseModel):
    """A model of what bookamat answers; parsed tolerantly, immutable."""

    # The JSON schema describes what a model serializes to, computed fields included,
    # e.g. for the MCP server's advertised output schemas.
    model_config = ConfigDict(
        extra="ignore", frozen=True, json_schema_mode_override="serialization"
    )
