"""Reading a tool's result in tests."""

from typing import Any

from mcp.types import CallToolResult


def structured(result: CallToolResult) -> dict[str, Any]:
    """The structured result of a call that succeeded."""
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content
