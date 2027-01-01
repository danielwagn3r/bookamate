"""The MCP Registry listing, ``server.json``, against the settings the server reads."""

import json
from pathlib import Path
from typing import Any

import pytest
from bookamate import BookamateSettings

SERVER_JSON = Path(__file__).parent.parent / "server.json"
# For tests against bookamate-mock, not for users of the listing.
NOT_LISTED = {"base_url"}


@pytest.mark.parametrize("registry_type", ["pypi", "oci"])
def test_lists_every_setting_with_its_default(registry_type: str) -> None:
    settings = {
        f"BOOKAMATE_{name.upper()}": field.default
        for name, field in BookamateSettings.model_fields.items()
        if name not in NOT_LISTED
    }

    listing: dict[str, Any] = json.loads(SERVER_JSON.read_text())
    [package] = [p for p in listing["packages"] if p["registryType"] == registry_type]
    listed = {
        variable["name"]: float(variable["default"]) if "default" in variable else None
        for variable in package["environmentVariables"]
    }

    assert listed == settings, (
        "update server.json, and the settings tables in the repository's README.md"
        " and in packages/bookamate-mcp/README.md"
    )
