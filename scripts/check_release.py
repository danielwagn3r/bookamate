"""Check that a release tag may release both packages, before anything is uploaded.

Both packages share one version and one tag ``vX.Y.Z`` (ADR 0014, #100). The tag may
release only if its version is ``X.Y.Z`` (SemVer, CODING_STANDARDS.md), so final: no
``.devN``, ``aN``, ``bN``, ``rcN``, post-release or local part; and both packages'
``pyproject.toml`` have that version; and neither PyPI nor the MCP Registry has it yet
(#102): ``release.yml``'s upload skips files PyPI already has, so it wouldn't notice.
``check_server_json.py`` checks the rest: the listing's versions and ``bookamate-mcp``'s
pin on ``bookamate``.

On success it prints ``version=<version>``, a line for ``$GITHUB_OUTPUT``; otherwise
why not, to stderr. Standard library only.

Usage:
    uv run python scripts/check_release.py v0.1.1
"""

import argparse
import re
import sys
import tomllib
import urllib.error
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
PYPROJECTS = (
    Path("packages/bookamate/pyproject.toml"),
    Path("packages/bookamate-mcp/pyproject.toml"),
)
# SemVer's X.Y.Z, which under PEP 440 is a final release.
TAG = re.compile(r"v(?P<version>\d+\.\d+\.\d+)")
# Where a release publishes its version for good, and the URL that answers 404 until then.
INDEXES = {
    "bookamate on PyPI": "https://pypi.org/pypi/bookamate/{version}/json",
    "bookamate-mcp on PyPI": "https://pypi.org/pypi/bookamate-mcp/{version}/json",
    "name.wagners/bookamate-mcp in the MCP Registry": (
        "https://registry.modelcontextprotocol.io/v0.1/servers/"
        "name.wagners%2Fbookamate-mcp/versions/{version}"
    ),
}


class ReleaseError(Exception):
    """Why the tag mustn't release."""


def is_published(url: str) -> bool:
    """Whether ``url``, one of ``INDEXES``, answers with success rather than 404.

    Raises ``ReleaseError`` on any other answer or none: a guess could let the tag pass.
    """
    try:
        with urlopen(url, timeout=30):
            return True
    except OSError as error:  # HTTPError, URLError and timeouts
        if isinstance(error, urllib.error.HTTPError) and error.code == 404:
            return False
        raise ReleaseError(f"can't tell what is published, {url}: {error}") from error


def check(tag: str, root: Path) -> str:
    """The version ``tag`` releases; raises ``ReleaseError`` if it mustn't.

    Asks PyPI and the MCP Registry, once the tag and the packages agree.
    """
    match = TAG.fullmatch(tag)
    if not match:
        raise ReleaseError(
            f"tag {tag!r} isn't vX.Y.Z; development, pre- and post-releases are never published"
        )
    version = match["version"]
    behind = [
        f"{path} says {declared!r}"
        for path in PYPROJECTS
        if (declared := tomllib.loads((root / path).read_text())["project"]["version"]) != version
    ]
    if behind:
        raise ReleaseError(f"the tag {tag!r} says {version!r}, but " + "; ".join(behind))
    published = [
        where for where, url in INDEXES.items() if is_published(url.format(version=version))
    ]
    if published:
        raise ReleaseError(f"{version} is already published: {', '.join(published)}")
    return version


def main() -> int:
    """Print the version for ``$GITHUB_OUTPUT``, or return 1 and say why not."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("tag", help="the release tag, e.g. v0.1.1")
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository to check")
    args = parser.parse_args()
    try:
        version = check(args.tag, args.root)
    except ReleaseError as error:
        print(f"This tag mustn't release: {error}.", file=sys.stderr)
        return 1
    print(f"version={version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
