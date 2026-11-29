"""Mirror bookamat's upstream docs into ``docs/bookamat-api/upstream/``.

Run ``uv run python scripts/fetch_api_docs.py`` before working on a resource, or after a
new upstream changelog entry. Every page linked from the index is saved verbatim as
``<page>.txt``, from the plain-text source Sphinx serves beside it. Nothing is written
unless every page downloads.
"""

import argparse
import http.client
import re
import sys
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = "https://www.bookamat.com/dokumentation/api/v1/"
TARGET = Path(__file__).resolve().parent.parent / "docs/bookamat-api/upstream"
SKIP = {"genindex", "search", "index"}  # Sphinx's own pages, and the index itself
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/142.0.0.0 Safari/537.36 docs-mirror/1.0"
)


def fetch(url: str) -> bytes:
    """Return the body of ``url``; raise on any HTTP or network error."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def page_names(index_html: str) -> list[str]:
    """Return the names of the pages the index links to, without Sphinx's own pages."""
    names = set(re.findall(r'href="([\w-]+)\.html[#"]', index_html))
    return sorted(names - SKIP)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url", default=DEFAULT_BASE_URL, help=f"docs root (default: {DEFAULT_BASE_URL})"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="download and report changes, write nothing"
    )
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/") + "/"

    try:
        names = page_names(fetch(base_url).decode())
        if not names:
            print(f"No pages linked from {base_url}", file=sys.stderr)
            return 1
        new = {name: fetch(f"{base_url}_sources/{name}.rst.txt") for name in names}
    except (OSError, http.client.HTTPException, UnicodeDecodeError) as error:
        print(f"Download failed, mirror unchanged: {error}", file=sys.stderr)
        return 1

    old = {path.stem: path.read_bytes() for path in TARGET.glob("*.txt")}
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    changed = sorted(name for name in new.keys() & old.keys() if new[name] != old[name])

    if args.dry_run:
        outcome = "nothing written" if old else "no mirror yet, nothing written"
        print(f"{len(new)} pages downloaded; dry run, {outcome}")
    else:
        TARGET.mkdir(parents=True, exist_ok=True)
        for path in TARGET.iterdir():
            path.unlink()
        for name, content in new.items():
            (TARGET / f"{name}.txt").write_bytes(content)
        print(f"{len(new)} pages in {TARGET}")
    for label, group in (("added", added), ("changed", changed), ("removed", removed)):
        if group:
            print(f"{label}: {', '.join(group)}")
    if not (added or changed or removed):
        print("no changes")
    if "changelog" in new:
        dates = re.findall(r"^(\d{4}-\d{2}-\d{2})$", new["changelog"].decode(), re.MULTILINE)
        print(f"changelog: {max(dates, default='no dates found')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
