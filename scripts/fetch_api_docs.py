"""Mirror bookamat's upstream docs into dated folders under ``docs/bookamat-api/upstream/``.

Every page linked from the index is saved verbatim as ``<page>.txt``, from the plain-text
source Sphinx serves beside it. A fetch that finds changes writes them to a new folder
named after the fetch time (UTC, ``YYYY-MM-DDTHHMMSSZ``), points ``upstream/latest`` at
it and adds an entry to ``docs/bookamat-api/upstream-changes.md``. A fetch without
changes writes nothing, and an existing folder is never written to again. Nothing is
written unless every page downloads.

Agents run it with ``--dry-run`` only; a real refresh needs the maintainer's consent.
"""

import argparse
import difflib
import http.client
import os
import re
import shutil
import sys
import urllib.request
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

DEFAULT_BASE_URL = "https://www.bookamat.com/dokumentation/api/v1/"
DOCS = Path(__file__).resolve().parent.parent / "docs/bookamat-api"
TARGET = DOCS / "upstream"
LOG = DOCS / "upstream-changes.md"
IMPACT = DOCS / "impact.md"
LATEST = "latest"
FOLDER_FORMAT = "%Y-%m-%dT%H%M%SZ"  # sorts by time; no colons, for Windows
SKIP = {"genindex", "search", "index"}  # Sphinx's own pages, and the index itself
CHANGELOG = "changelog"
CHANGELOG_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})$", re.MULTILINE)
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/142.0.0.0 Safari/537.36 docs-mirror/1.0"
)

type Pages = dict[str, bytes]


def fetch(url: str) -> bytes:
    """Return the body of ``url``; raise on any HTTP or network error."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def page_names(index_html: str) -> list[str]:
    """Return the names of the pages the index links to, without Sphinx's own pages."""
    names = set(re.findall(r'href="([\w-]+)\.html[#"]', index_html))
    return sorted(names - SKIP)


def folder_name(moment: datetime) -> str:
    """Name a version's folder after ``moment``, in UTC."""
    return moment.astimezone(UTC).strftime(FOLDER_FORMAT)


def read_pages(folder: Path | None) -> Pages:
    """Read a version's pages by name; none if there is no folder."""
    if folder is None:
        return {}
    return {path.stem: path.read_bytes() for path in folder.glob("*.txt")}


def current_folder(target: Path) -> Path | None:
    """Return the folder of the current version, or ``None`` if there is no mirror yet.

    That is the folder ``latest`` points at, or ``target`` itself if it still holds the
    flat layout (``*.txt`` directly in it, no dated folders), or ``None`` if there is no
    mirror yet.
    """
    latest = target / LATEST
    if latest.is_symlink():
        return latest.resolve()
    if any(target.glob("*.txt")):
        return target
    return None


def point_latest(target: Path, name: str) -> None:
    """Point ``latest`` at ``name`` by replacing the link in one step."""
    temporary = target / f".{LATEST}.tmp"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(name, target_is_directory=True)
    os.replace(temporary, target / LATEST)


def migrate_flat_layout(target: Path) -> Path:
    """Move the flat layout into a dated folder and point ``latest`` at it.

    The folder is named after the files' newest modification time.
    """
    files = sorted(target.glob("*.txt"))
    newest = max(path.stat().st_mtime for path in files)
    folder = target / folder_name(datetime.fromtimestamp(newest, UTC))
    folder.mkdir()
    for path in files:
        shutil.move(path, folder / path.name)
    point_latest(target, folder.name)
    return folder


def write_folder(target: Path, name: str, files: Mapping[str, bytes]) -> Path:
    """Write ``files``, by path within the folder, to a new folder ``name``.

    Fails if it already exists. The folder appears under its name only once every
    file is written.
    """
    folder = target / name
    if folder.exists():
        raise FileExistsError(f"{folder} already exists")
    partial = target / f".{name}.partial"
    shutil.rmtree(partial, ignore_errors=True)  # left behind by a run that crashed
    partial.mkdir(parents=True)
    for file, content in files.items():
        (partial / file).parent.mkdir(exist_ok=True)
        (partial / file).write_bytes(content)
    partial.rename(folder)
    return folder


def print_diff(diff: PageDiff) -> None:
    """Print each non-empty group of ``diff``: added, removed, changed."""
    for label, group in zip(diff._fields, diff, strict=True):
        if group:
            print(f"{label}: {', '.join(group)}")


def changelog_entries(pages: Pages) -> list[tuple[str, str]]:
    """Return the changelog's ``(date, text)`` entries, in the page's order."""
    if CHANGELOG not in pages:
        return []
    parts = CHANGELOG_DATE.split(pages[CHANGELOG].decode())
    return [(date, text.strip()) for date, text in zip(parts[1::2], parts[2::2], strict=True)]


def newest_changelog_date(pages: Pages) -> str | None:
    """Return the newest ``YYYY-MM-DD`` in the changelog, or ``None`` without one."""
    return max((date for date, _ in changelog_entries(pages)), default=None)


class PageDiff(NamedTuple):
    """Page names added, removed and changed between two versions."""

    added: list[str]
    removed: list[str]
    changed: list[str]


def compare(old: Pages, new: Pages) -> PageDiff:
    """Return the pages added, removed and changed from ``old`` to ``new``, sorted."""
    return PageDiff(
        added=sorted(new.keys() - old.keys()),
        removed=sorted(old.keys() - new.keys()),
        changed=sorted(page for page in new.keys() & old.keys() if new[page] != old[page]),
    )


def line_counts(old: bytes, new: bytes) -> tuple[int, int]:
    """Return the lines added and removed between two versions of a page."""
    diff = list(
        difflib.unified_diff(old.decode().splitlines(), new.decode().splitlines(), lineterm="", n=0)
    )[2:]  # skip the ---/+++ header
    added = sum(1 for line in diff if line.startswith("+"))
    removed = sum(1 for line in diff if line.startswith("-"))
    return added, removed


def page_title(content: bytes) -> str:
    """Return the page's first non-empty line, its Sphinx title."""
    return content.decode().strip().splitlines()[0].strip() if content.strip() else ""


def is_covered(page: str, content: bytes, quoted: str) -> bool:
    """Whether the quoted changelog entries name ``page``, by its title or its name."""
    if page == CHANGELOG:
        return bool(quoted)
    terms = [term for term in (page_title(content), page) if term]
    # Whole words only, so "Steuerkonten" doesn't match "Umsatzsteuerkonten".
    return any(re.search(rf"\b{re.escape(term)}\b", quoted, re.IGNORECASE) for term in terms)


def log_entry(name: str, base_name: str, old: Pages, new: Pages) -> str:
    """Return the ``upstream-changes.md`` entry for version ``name``.

    It compares the version with the one in folder ``base_name``.
    """
    since = newest_changelog_date(old)
    previous = since or "the previous version"
    entries = [entry for entry in changelog_entries(new) if since is None or entry[0] > since]
    quoted = "\n\n".join(f"{date}\n\n{text}" for date, text in entries)

    lines = [f"## {name}", "", f"Compared with `{base_name}`.", ""]
    if entries:
        lines += [
            f"Upstream changelog entries newer than {previous}, quoted from `changelog.txt`:",
            "",
            "```text",
            quoted,
            "```",
            "",
        ]
    else:
        lines += [f"No upstream changelog entries newer than {previous}.", ""]

    diff = compare(old, new)
    lines += ["Evidence:", ""]
    for label, group in (("Added", diff.added), ("Removed", diff.removed)):
        if group:
            lines.append(f"- {label}: {', '.join(f'`{page}`' for page in group)}")
    if diff.changed:
        lines.append("- Changed:")
        for page in diff.changed:
            plus, minus = line_counts(old[page], new[page])
            covered = is_covered(page, new[page], quoted)
            note = "" if covered else "; not named in the changelog entries above"
            lines.append(f"  - `{page}`: +{plus} / -{minus} lines{note}")
    lines += [
        "",
        "Affects: TODO, before committing: update docs/bookamat-api/impact.md and link it"
        ' here, or write "nothing in current code".',
        "",
    ]
    return "\n".join(lines)


def add_log_entry(log: Path, entry: str) -> None:
    """Insert ``entry`` above the newest entry in ``log``, below its introduction."""
    text = log.read_text(encoding="utf-8") if log.exists() else "# Upstream docs changes\n\n"
    match = re.search(r"^## ", text, re.MULTILINE)
    position = match.start() if match else len(text)
    log.write_text(text[:position] + entry + "\n" + text[position:], encoding="utf-8")


def main() -> int:
    """Fetch the upstream docs and write or report the new version; return the exit status."""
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

    base = current_folder(TARGET)
    if base == TARGET and not args.dry_run:
        base = migrate_flat_layout(TARGET)
        print(f"moved the flat mirror into {base.name}, {LATEST} points at it")
    old = read_pages(base)
    diff = compare(old, new)

    compared = "nothing" if base is None else "the flat mirror" if base == TARGET else base.name
    print(f"{len(new)} pages downloaded, compared with {compared}")
    print_diff(diff)
    if CHANGELOG in new:
        print(f"changelog: {newest_changelog_date(new) or 'no dates found'}")

    if not any(diff):
        print("no changes, nothing written")
    elif args.dry_run:
        print("dry run, nothing written")
    else:
        TARGET.mkdir(parents=True, exist_ok=True)
        files = {f"{page}.txt": content for page, content in new.items()}
        folder = write_folder(TARGET, folder_name(datetime.now(UTC)), files)
        point_latest(TARGET, folder.name)
        print(f"wrote {folder.name}, {LATEST} points at it")
        if base is None:
            print(f"first version on this machine, nothing to compare: {LOG.name} unchanged")
        else:
            add_log_entry(LOG, log_entry(folder.name, base.name, old, new))
            print(
                f"added an entry to {LOG.relative_to(DOCS.parent.parent)}; update"
                f" {IMPACT.relative_to(DOCS.parent.parent)} and fill in Affects:"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
