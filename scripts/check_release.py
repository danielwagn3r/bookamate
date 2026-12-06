"""Check that a release tag may release its package, before anything is uploaded (#24).

A tag ``bookamate-vX.Y.Z`` releases ``bookamate``, ``bookamate-mcp-vX.Y.Z`` releases
``bookamate-mcp``. It may only if:

- its version is ``X.Y.Z`` (SemVer, CODING_STANDARDS.md), so final: no ``.devN``,
  ``aN``, ``bN``, ``rcN``, post-release or local part;
- the package's ``pyproject.toml`` has the same version;
- for ``bookamate-mcp``: it requires ``bookamate`` with a lower bound, and that
  ``bookamate`` version is on PyPI, so ``uvx bookamate-mcp`` resolves.

On success it prints ``package=<name>`` and ``version=<version>``, lines for
``$GITHUB_OUTPUT``; otherwise why not, to stderr. Standard library only.

Usage:
    uv run python scripts/check_release.py bookamate-v0.1.0
"""

import argparse
import re
import sys
import tomllib
import urllib.error
from pathlib import Path
from typing import Any
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
PYPROJECTS = {
    "bookamate": Path("packages/bookamate/pyproject.toml"),
    "bookamate-mcp": Path("packages/bookamate-mcp/pyproject.toml"),
}
TAG = re.compile(r"(?P<package>bookamate|bookamate-mcp)-v(?P<version>.+)")
# SemVer's X.Y.Z, which under PEP 440 is a final release.
FINAL = re.compile(r"\d+\.\d+\.\d+")
CLIENT = "bookamate"
LOWER_BOUND = re.compile(r">=\s*([^\s,;]+)")
REQUIREMENT_NAME = re.compile(r"[A-Za-z0-9._-]+")


def normalized(name: str) -> str:
    """A project name as PyPI compares it (PEP 503)."""
    return re.sub(r"[-_.]+", "-", name).lower()


class ReleaseError(Exception):
    """Why the tag mustn't release its package."""


def project(root: Path, package: str) -> dict[str, Any]:
    """The ``[project]`` table of ``package``'s pyproject.toml."""
    return tomllib.loads((root / PYPROJECTS[package]).read_text())["project"]


def required_client(root: Path) -> str:
    """The lowest ``bookamate`` version ``bookamate-mcp`` accepts."""
    dependencies: list[str] = project(root, "bookamate-mcp").get("dependencies", [])
    for dependency in dependencies:
        name = REQUIREMENT_NAME.match(dependency)
        if name and normalized(name[0]) == CLIENT:
            bound = LOWER_BOUND.search(dependency)
            if bound:
                return bound[1]
            break
    raise ReleaseError(
        f"{PYPROJECTS['bookamate-mcp']}: requires {CLIENT!r} without a lower bound;"
        f" it must require {CLIENT}>=X.Y.Z, a version on PyPI"
    )


def on_pypi(name: str, version: str) -> bool:
    """Whether PyPI has ``version`` of the project ``name``."""
    url = f"https://pypi.org/pypi/{name}/{version}/json"
    try:
        with urlopen(url, timeout=30):
            return True
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise ReleaseError(f"PyPI answered {error.code} for {url}") from error
    except urllib.error.URLError as error:
        raise ReleaseError(f"couldn't reach PyPI for {url}: {error.reason}") from error


def check(tag: str, root: Path) -> tuple[str, str]:
    """The package and version ``tag`` releases; raises ``ReleaseError`` if it mustn't."""
    match = TAG.fullmatch(tag)
    if not match:
        raise ReleaseError(f"tag {tag!r} is neither bookamate-vX.Y.Z nor bookamate-mcp-vX.Y.Z")
    package, version = match["package"], match["version"]
    if not FINAL.fullmatch(version):
        raise ReleaseError(
            f"tag {tag!r}: version {version!r} isn't a final release (X.Y.Z);"
            " development and pre-releases are never published"
        )
    declared = project(root, package)["version"]
    if declared != version:
        raise ReleaseError(
            f"{PYPROJECTS[package]} says {declared!r}, the tag {tag!r} says {version!r}"
        )
    if package == "bookamate-mcp":
        client = required_client(root)
        if not on_pypi(CLIENT, client):
            raise ReleaseError(
                f"{PYPROJECTS['bookamate-mcp']} requires {CLIENT}>={client}, but {CLIENT}"
                f" {client} isn't on PyPI; release {CLIENT}-v{client} first"
            )
    return package, version


def main() -> int:
    """Print the package and version for ``$GITHUB_OUTPUT``, or return 1 and say why not."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("tag", help="the release tag, e.g. bookamate-v0.1.0")
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository to check")
    args = parser.parse_args()
    try:
        package, version = check(args.tag, args.root)
    except ReleaseError as error:
        print(f"This tag mustn't release: {error}.", file=sys.stderr)
        return 1
    print(f"package={package}\nversion={version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
