"""Check the shared version and bookamate-mcp's MCP Registry listing (ADR 0003, 0014, 0015).

Both packages are released together under one version. The MCP Registry reads the
listing from ``server.json`` and accepts the PyPI package as the listed server's only if
the package's README names the server in a marker, ``<!-- mcp-name: <server name> -->``,
and the container image only if its label ``io.modelcontextprotocol.server.name`` does.
These must agree:

- ``server.json``'s ``version`` and its PyPI package's ``version`` with
  ``bookamate-mcp``'s ``pyproject.toml``;
- ``server.json``'s ``name`` with the README's marker, of which there is exactly one,
  and with the Dockerfile's label, of which there is exactly one;
- its packages: exactly one PyPI package ``bookamate-mcp`` and one OCI package
  ``ghcr.io/danielwagn3r/bookamate-mcp:<version>``, without a ``version`` field (the MCP
  Registry rejects one there), both with the same environment variables;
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
DOCKERFILE = PACKAGE_DIR / "Dockerfile"
PYPI_PROJECT = "bookamate-mcp"
IMAGE = "ghcr.io/danielwagn3r/bookamate-mcp"

# An HTML comment, so it doesn't show on GitHub or PyPI. The MCP Registry's rule: the
# name ends at whitespace, a newline, an HTML tag or "-->".
MARKER = re.compile(r"<!--[ \t]*mcp-name:[ \t]*([^\s<]+?)(?=\s|<|-->|$)", re.MULTILINE)
# The image's claim to the name, on a LABEL line of its own (ADR 0015).
LABEL = re.compile(r'^LABEL[ \t]+io\.modelcontextprotocol\.server\.name="([^"]*)"[ \t]*$', re.M)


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
    found += package_disagreements(listing.get("packages") or [], version)
    labels = LABEL.findall((root / DOCKERFILE).read_text())
    if len(labels) != 1:
        found.append(
            f"{DOCKERFILE}: {len(labels)} labels 'io.modelcontextprotocol.server.name',"
            " expected exactly one"
        )
    elif labels[0] != listing.get("name"):
        found.append(
            f"{DOCKERFILE}: label io.modelcontextprotocol.server.name is {labels[0]!r},"
            f" {SERVER_JSON}'s name is {listing.get('name')!r}"
        )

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


def package_disagreements(packages: list[dict[str, Any]], version: str) -> list[str]:
    """Exactly one PyPI and one OCI package, at ``version``, with the same variables."""
    expected: dict[str, dict[str, str]] = {
        "pypi": {"identifier": PYPI_PROJECT, "version": version},
        # The MCP Registry rejects a version field on OCI packages: the tag carries it.
        "oci": {"identifier": f"{IMAGE}:{version}"},
    }
    found: list[str] = []
    for registry_type, fields in expected.items():
        indices = [i for i, p in enumerate(packages) if p.get("registryType") == registry_type]
        if len(indices) != 1:
            found.append(
                f"{SERVER_JSON}: {len(indices) or 'no'} {registry_type!r} package"
                f"{'s' if len(indices) > 1 else ''}, expected one"
            )
        for index in indices:
            where = f"{SERVER_JSON}: packages[{index}]"
            found += [
                f"{where}.{field} is {packages[index].get(field)!r}, expected {value!r}"
                + (f" ({PYPROJECT})" if field == "version" else "")
                for field, value in fields.items()
                if packages[index].get(field) != value
            ]
            if registry_type == "oci" and "version" in packages[index]:
                found.append(f"{where} has a 'version'; an OCI package's tag carries it")
    others = [
        f"{p.get('registryType')!r}" for p in packages if p.get("registryType") not in expected
    ]
    if others:
        found.append(f"{SERVER_JSON}: unexpected packages {', '.join(others)}")
    variables = [p.get("environmentVariables") for p in packages]
    found += [
        f"{SERVER_JSON}: packages[{index}].environmentVariables differ from packages[0]'s"
        for index in range(1, len(packages))
        if variables[index] != variables[0]
    ]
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
