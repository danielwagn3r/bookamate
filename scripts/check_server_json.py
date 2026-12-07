"""Check the shared version and bookamate-mcp's MCP Registry listing (ADR 0003, ADR 0014).

Both packages are released together under one version, and the MCP Registry accepts
the PyPI package as the listed server's only if the package's README names the server
in a marker, ``<!-- mcp-name: <server name> -->``, and it reads the listing from
``server.json``. These must agree:

- ``server.json``'s ``version`` and its package's ``version`` with
  ``bookamate-mcp``'s ``pyproject.toml``;
- ``server.json``'s ``name`` with the README's marker, of which there is exactly one;
- its package with the PyPI project ``bookamate-mcp``;
- the ``bookamate`` client's ``pyproject.toml`` with the same version, and
  ``bookamate-mcp`` requiring exactly it, ``bookamate==<version>``;
- and the ``bookamate`` client's README carries no marker: it isn't the server.

Each failure names the file and the values that disagree. Standard library only.

Usage:
    uv run python scripts/check_server_json.py
"""

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = Path("packages/bookamate-mcp")
CLIENT_README = Path("packages/bookamate/README.md")
CLIENT_PYPROJECT = Path("packages/bookamate/pyproject.toml")
CLIENT = "bookamate"
README = PACKAGE_DIR / "README.md"
PYPROJECT = PACKAGE_DIR / "pyproject.toml"
SERVER_JSON = PACKAGE_DIR / "server.json"
PYPI_PROJECT = "bookamate-mcp"

# An HTML comment, so it doesn't show on GitHub or PyPI. The MCP Registry's rule: the
# name ends at whitespace, a newline, an HTML tag or "-->".
MARKER = re.compile(r"<!--[ \t]*mcp-name:[ \t]*([^\s<]+?)(?=\s|<|-->|$)", re.MULTILINE)


def disagreements(root: Path) -> list[str]:
    """Every disagreement between the files under ``root``, one line each."""
    project = tomllib.loads((root / PYPROJECT).read_text())["project"]
    version = project["version"]
    client_version = tomllib.loads((root / CLIENT_PYPROJECT).read_text())["project"]["version"]
    listing: dict[str, Any] = json.loads((root / SERVER_JSON).read_text())
    markers = MARKER.findall((root / README).read_text())
    found: list[str] = []

    if listing.get("version") != version:
        found.append(
            f"{SERVER_JSON}: version is {listing.get('version')!r}, {PYPROJECT} says {version!r}"
        )
    packages: list[dict[str, Any]] = listing.get("packages") or []
    if len(packages) != 1:
        found.append(f"{SERVER_JSON}: {len(packages)} packages, expected one")
    for index, package in enumerate(packages):
        where = f"{SERVER_JSON}: packages[{index}]"
        expected = {"registryType": "pypi", "identifier": PYPI_PROJECT, "version": version}
        found += [
            f"{where}.{field} is {package.get(field)!r}, expected {value!r}"
            + (f" ({PYPROJECT})" if field == "version" else "")
            for field, value in expected.items()
            if package.get(field) != value
        ]

    if len(markers) != 1:
        found.append(
            f"{README}: {len(markers)} markers '<!-- mcp-name: ... -->', expected exactly one"
        )
    elif markers[0] != listing.get("name"):
        found.append(
            f"{SERVER_JSON}: name is {listing.get('name')!r}, {README}'s marker says {markers[0]!r}"
        )
    if client_version != version:
        found.append(
            f"{CLIENT_PYPROJECT}: version is {client_version!r}, {PYPROJECT} says {version!r}"
        )
    pin = f"{CLIENT}=={version}"
    requirements = [
        dependency
        for dependency in project.get("dependencies", [])
        if re.match(rf"{CLIENT}(?![A-Za-z0-9._-])", dependency)
    ]
    if [requirement.replace(" ", "") for requirement in requirements] != [pin]:
        found.append(
            f"{PYPROJECT}: requires {', '.join(map(repr, requirements)) or 'no ' + CLIENT},"
            f" expected exactly {pin!r}"
        )
    if MARKER.search((root / CLIENT_README).read_text()):
        found.append(f"{CLIENT_README}: carries a marker 'mcp-name:'; only the server's may")
    return found


def main() -> int:
    """Return 1 and print each disagreement to stderr, 0 if the files agree."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository to check")
    found = disagreements(parser.parse_args().root)
    if found:
        print("The packages' versions or bookamate-mcp's listing disagree:", file=sys.stderr)
        print("\n".join(f"  {line}" for line in found), file=sys.stderr)
        print(
            f"Set one version in {CLIENT_PYPROJECT} and {PYPROJECT}, pin {CLIENT}==<it>"
            f" in the latter, and copy it to both versions in {SERVER_JSON}.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
