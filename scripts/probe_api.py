"""Record how the live bookamat API answers read-only requests, under ``docs/bookamat-api/live/``.

Every path the upstream mirror documents (``upstream/latest/endpoints.json``) is requested with
OPTIONS, HEAD and GET, one request at a time. Each answer is reduced before anything is
kept: status, the headers worth documenting, OPTIONS bodies and error bodies verbatim,
and of a successful GET only its shape (keys, JSON types, string formats), never a
value. A ``{id}`` path uses the first id of its list; the id itself is not kept.

A run that finds changes writes them to a new folder named after the run time (UTC,
``YYYY-MM-DDTHHMMSSZ``), one folder per upstream page with its answers split by
purpose (``reads.json``, ``writes.json``, ``http.json``; see ``probe_layout.py``), and
points ``live/latest`` at it. A run without changes writes nothing. Nothing is written unless
every request is answered, and nothing at all for a base URL other than bookamat's.
Each run also reports the paths whose documented methods differ from the ``Allow`` header.

It calls the real account (about 130 requests): only the maintainer runs it, by hand,
with ``uv run --env-file .env``. ``--dry-run`` still sends every request; it only
writes nothing.
"""

import argparse
import http.client
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from fetch_api_docs import (
    DOCS,
    ENDPOINTS,
    LATEST,
    Endpoints,
    compare,
    current_folder,
    folder_name,
    point_latest,
    print_diff,
    print_file_diff,
    read_endpoints,
    write_folder,
)
from probe_layout import FILES, file_path, page_of, split_page

DEFAULT_BASE_URL = "https://www.bookamat.com/api/v1/"
ENV_USERNAME = "BOOKAMATE_USERNAME"
ENV_API_KEY = "BOOKAMATE_API_KEY"
ENV_BASE_URL = "BOOKAMATE_BASE_URL"
UPSTREAM = DOCS / "upstream" / LATEST
TARGET = DOCS / "live"
METHODS = ("OPTIONS", "HEAD", "GET")
LIST_LIMIT = 100  # upstream's maximum page size: more items, a fuller shape
# Pages that only quote other pages' paths as examples.
SKIP_PAGES = {"basics", "general", "changelog"}
UNPREFIXED = "/user/accounts/"  # user.txt, "Accounts": no <country>/<year>/ prefix
HEADERS = {
    "allow",
    "cache-control",
    "content-language",
    "content-type",
    "etag",
    "expires",
    "last-modified",
    "location",
    "retry-after",
    "vary",
    "www-authenticate",
}
RATE_LIMIT_HEADER = re.compile(r"^(x-)?rate-?limit", re.IGNORECASE)

type Shape = str | dict[str, Any]
type Files = dict[str, bytes]
"""A probe's files by their path in its folder, e.g. ``bookings/reads.json``."""


class RateLimited(Exception):
    """bookamat answered ``429``; the probe stops rather than wait."""


def documented_methods(endpoints: Endpoints) -> dict[str, dict[str, set[str]]]:
    """Return each documented path with its methods, by the first page that documents it.

    A path's methods are those of all pages together. ``SKIP_PAGES`` are left out.
    """
    pages: dict[str, dict[str, set[str]]] = {}
    methods: dict[str, set[str]] = {}
    for page, found in endpoints.items():
        if page in SKIP_PAGES:
            continue
        for method, path in found:
            if path not in methods:
                methods[path] = pages.setdefault(page, {})[path] = set()
            methods[path].add(method)
    return pages


def documented_paths(endpoints: Endpoints) -> dict[str, list[str]]:
    """Return the paths to probe, by page, in the page's order."""
    return {page: list(paths) for page, paths in documented_methods(endpoints).items()}


def method_differences(endpoints: Endpoints, files: Files) -> list[str]:
    """Name each probed path whose documented methods differ from its ``Allow`` header.

    ``OPTIONS`` and ``HEAD`` aside, which upstream doesn't document per path.
    """
    differences: list[str] = []
    for page, paths in documented_methods(endpoints).items():
        answers = json.loads(files.get(file_path(page, "http"), b"{}"))
        for path, documented in paths.items():
            allow = answers.get(path, {}).get("OPTIONS", {}).get("headers", {}).get("allow")
            if allow is None:  # skipped, not probed, or no such header
                continue
            allowed = set(allow.split(", ")) - {"OPTIONS", "HEAD"}
            if allowed != documented:
                differences.append(
                    f"{path}: documented {', '.join(sorted(documented))},"
                    f" Allow {', '.join(sorted(allowed))}"
                )
    return differences


def list_path(path: str) -> str:
    """Return the list path a ``{id}`` path belongs to.

    For example ``/bookings/{id}/restore/`` → ``/bookings/``.
    """
    return path.split("{id}")[0]


class Probe:
    """Sends the requests, one at a time, without following redirects."""

    def __init__(self, base_url: str, username: str, api_key: str, delay: float) -> None:
        parts = urlsplit(base_url)
        self.https = parts.scheme == "https"
        self.host = parts.netloc
        self.root = parts.path.rstrip("/")
        self.headers = {
            "Authorization": f"ApiKey {username}:{api_key}",
            "Accept": "application/json",
        }
        self.delay = delay
        self.count = 0

    def request(self, method: str, path: str) -> tuple[int, dict[str, str], bytes]:
        """Send one request after the delay; return status, headers and body.

        Raises:
            RateLimited: If bookamat answers ``429``.
        """
        if self.count:
            time.sleep(self.delay)
        self.count += 1
        connection_type = http.client.HTTPSConnection if self.https else http.client.HTTPConnection
        connection = connection_type(self.host, timeout=30)
        try:
            connection.request(method, self.root + path, headers=self.headers)
            response = connection.getresponse()
            body = response.read()
            headers = {name.lower(): value for name, value in response.getheaders()}
        finally:
            connection.close()
        if response.status == 429:
            raise RateLimited(f"{method} {path}: 429, Retry-After {headers.get('retry-after')}")
        return response.status, headers, body


def string_format(value: str) -> str:
    """Describe a string by its format, never its content."""
    patterns = [
        (r"", "empty"),
        (r"-?\d+\.\d{2}", "decimal, 2 places"),
        (r"\d+", "digits"),
        (r"\d{4}-\d{2}-\d{2}", "date"),
        (r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", "datetime"),
        (r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}", "datetime, microseconds"),
        (r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})", "datetime, zone"),
        (r"[A-Z]{2}", "2 capitals"),
        (r"/[a-z]{2}/\d{4}/", "package path"),
    ]
    for pattern, label in patterns:
        if re.fullmatch(pattern, value):
            return f"string ({label})"
    if re.match(r"https?://", value):
        query = "&".join(
            f"{key}=<{'n' if item.isdigit() else 'v'}>"
            for key, item in parse_qsl(urlsplit(value).query)
        )
        return f"string (url{', ?' + query if query else ''})"
    if "\n" in value:
        return "string (multi-line)"
    return "string"


def shape(value: Any) -> Shape:
    """Reduce a JSON value to its shape."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return string_format(value)
    if isinstance(value, list):
        items: list[Any] = value  # pyright: ignore[reportUnknownVariableType]
        if not items:
            return {"list": None}
        item = shape(items[0])
        for other in items[1:]:
            item = merge(item, shape(other))
        return {"list": item}
    fields: dict[str, Any] = value
    return {"object": {key: shape(item) for key, item in fields.items()}}


def alternatives(item: Shape) -> list[Shape]:
    """Return ``item`` itself, or each alternative of an ``anyOf``."""
    return list(item["anyOf"]) if isinstance(item, dict) and "anyOf" in item else [item]


def merge(first: Shape, second: Shape) -> Shape:
    """Return the shape that covers both.

    Objects and lists are merged, other kinds side by side under ``anyOf``. A key
    missing from one object gets the alternative ``missing``.
    """
    every = alternatives(first) + alternatives(second)
    labels = sorted({item for item in every if isinstance(item, str)})
    objects = [item["object"] for item in every if isinstance(item, dict) and "object" in item]
    lists = [item["list"] for item in every if isinstance(item, dict) and "list" in item]
    merged: list[Shape] = list(labels)
    if objects:
        keys = list(dict.fromkeys(key for fields in objects for key in fields))
        fields: dict[str, Shape] = {}
        for key in keys:
            values = [obj.get(key, "missing") for obj in objects]
            combined = values[0]
            for other in values[1:]:
                combined = merge(combined, other)
            fields[key] = combined
        merged.append({"object": fields})
    if lists:
        items = [item for item in lists if item is not None]
        combined_item: Shape | None = items[0] if items else None
        for other in items[1:]:
            combined_item = merge(combined_item, other) if combined_item else other
        merged.append({"list": combined_item})
    return merged[0] if len(merged) == 1 else {"anyOf": merged}


def reduce(
    method: str, status: int, headers: dict[str, str], body: bytes, record_id: str | None
) -> dict[str, Any]:
    """Keep what documents the answer and nothing that is the account's data."""
    kept = {
        name: value
        for name, value in sorted(headers.items())
        if name in HEADERS or RATE_LIMIT_HEADER.match(name)
    }
    if record_id and "location" in kept:
        kept["location"] = kept["location"].replace(f"/{record_id}/", "/{id}/")
    answer: dict[str, Any] = {"status": status, "headers": kept}
    if not body or method == "HEAD":
        return answer
    if not headers.get("content-type", "").startswith("application/json"):
        answer["body"] = f"<{len(body)} bytes, not JSON>"
        return answer
    try:
        parsed = json.loads(body)
    except ValueError:
        answer["body"] = "<invalid JSON>"
        return answer
    # OPTIONS describes the view; an error body is bookamat's message. A successful
    # GET is the account's data: only its shape.
    answer["body"] = parsed if method == "OPTIONS" or status >= 400 else shape(parsed)
    if record_id:  # a message may quote the URL
        masked = json.dumps(answer, ensure_ascii=False).replace(f"/{record_id}/", "/{id}/")
        answer = json.loads(masked)
    return answer


def first_id(body: bytes) -> str | None:
    """Return the ``id`` of a list's first result, to probe its item path; ``None`` if empty."""
    try:
        results: list[dict[str, Any]] = json.loads(body).get("results") or []
    except ValueError, AttributeError:
        return None
    return str(results[0]["id"]) if results and "id" in results[0] else None


def newest_package(body: bytes) -> str:
    """Return the newest Account's package prefix, e.g. ``/at/2026``."""
    accounts = json.loads(body)["results"]
    if not accounts:
        raise ValueError("the account has no packages")
    return max(accounts, key=lambda account: account["year"])["url"].rstrip("/")


def run(probe: Probe, pages: dict[str, list[str]], package: str | None) -> Files:
    """Probe every path; return each page's answers split into its files."""
    ids: dict[str, str] = {}
    no_id: dict[str, str] = {}  # list path: why there is no id
    result: dict[str, dict[str, Any]] = {}
    prefix = package
    if prefix is None:
        status, _, body = probe.request("GET", f"{UNPREFIXED}?limit={LIST_LIMIT}")
        if status != 200:
            raise ValueError(f"GET {UNPREFIXED}: {status}; check the credentials")
        prefix = newest_package(body)
    print(f"package {prefix.strip('/')}")
    # List paths first, so that their ids are known before the {id} paths.
    ordered = sorted(
        ((page, path) for page, paths in pages.items() for path in paths),
        key=lambda item: "{id}" in item[1],
    )
    for page, path in ordered:
        url = path if path.startswith(UNPREFIXED) else prefix + path
        record_id = None
        if "{id}" in path:
            record_id = ids.get(list_path(path))
            if record_id is None:
                reason = no_id.get(list_path(path), "its list isn't documented")
                result.setdefault(page, {})[path] = {"skipped": reason}
                print(f"  {path}: skipped, {reason}")
                continue
            url = url.replace("{id}", record_id)
        answers: dict[str, Any] = {}
        for method in METHODS:
            query = f"?limit={LIST_LIMIT}" if method == "GET" and "{id}" not in path else ""
            status, headers, body = probe.request(method, url + query)
            answers[method] = reduce(method, status, headers, body, record_id)
            if method == "GET" and "{id}" not in path:
                found = first_id(body) if status == 200 else None
                if found:
                    ids[path] = found
                else:
                    no_id[path] = f"its list answered GET {status}" + (
                        " without entries" if status == 200 else ""
                    )
        result.setdefault(page, {})[path] = answers
        print(f"  {path}: " + ", ".join(f"{m} {a['status']}" for m, a in answers.items()))
    return page_files(result)


def page_files(result: dict[str, dict[str, Any]]) -> Files:
    """Each page's answers, split by purpose, as the files of a probe folder."""
    return {
        file_path(page, name): (json.dumps(content, indent=2, ensure_ascii=False) + "\n").encode()
        for page, paths in sorted(result.items())
        for name, content in split_page(paths).items()
    }


def read_files(folder: Path | None) -> Files:
    """Read a probe's files by their path in its folder; none if there is no folder."""
    if folder is None:
        return {}
    return {
        file_path(page.name, name): (page / f"{name}.json").read_bytes()
        for page in sorted(folder.iterdir())
        if page.is_dir()
        for name in FILES
        if (page / f"{name}.json").exists()
    }


def report(old: Files, new: Files) -> bool:
    """Print what changed from ``old`` to ``new``; return whether anything did.

    Each changed file gets a diff, so it shows whether reads, writes or HTTP changed.
    """
    diff = compare(old, new)
    print_diff(diff)
    for file in diff.changed:
        print_file_diff(file, old[file], new[file])
    return any(diff)


def main() -> int:
    """Probe the live API and write or report the result; return the exit status."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="send the requests and report changes, write nothing"
    )
    parser.add_argument(
        "--page",
        action="append",
        help="probe only this upstream page (repeatable); implies --dry-run",
    )
    parser.add_argument(
        "--package", help="the package to probe, e.g. at/2026 (default: the newest Account)"
    )
    parser.add_argument(
        "--delay", type=float, default=1.0, help="seconds between requests (default: 1)"
    )
    args = parser.parse_args()

    username, api_key = os.environ.get(ENV_USERNAME), os.environ.get(ENV_API_KEY)
    if not username or not api_key:
        print(
            f"Set {ENV_USERNAME} and {ENV_API_KEY}, e.g. with uv run --env-file .env",
            file=sys.stderr,
        )
        return 1
    base_url = os.environ.get(ENV_BASE_URL) or DEFAULT_BASE_URL
    dry_run = args.dry_run or bool(args.page) or base_url != DEFAULT_BASE_URL

    try:
        endpoints = read_endpoints(UPSTREAM)
    except FileNotFoundError:
        print(
            f"No {ENDPOINTS} in {UPSTREAM}: no mirror, or an older one;"
            " refresh it with fetch_api_docs.py first",
            file=sys.stderr,
        )
        return 1
    pages = documented_paths(endpoints)
    if not pages:
        print(f"No paths in {UPSTREAM / ENDPOINTS}; check the last refresh", file=sys.stderr)
        return 1
    if args.page:
        unknown = set(args.page) - pages.keys()
        if unknown:
            print(f"Unknown pages: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 1
        pages = {page: paths for page, paths in pages.items() if page in args.page}

    probe = Probe(base_url, username, api_key, args.delay)
    package = f"/{args.package.strip('/')}" if args.package else None
    print(f"probing {sum(map(len, pages.values()))} paths at {base_url}")
    try:
        new = run(probe, pages, package)
    except (OSError, http.client.HTTPException, RateLimited, ValueError, KeyError) as error:
        print(
            f"Probe failed after {probe.count} requests, nothing written: {error}", file=sys.stderr
        )
        return 1
    print(f"{probe.count} requests")
    for difference in method_differences(endpoints, new):
        print(f"methods differ: {difference}")

    base = current_folder(TARGET)
    old = read_files(base)
    if args.page:
        probed = {page_of(file) for file in new}
        old = {file: content for file, content in old.items() if page_of(file) in probed}
    if not report(old, new):
        print("no changes, nothing written")
    elif dry_run:
        reason = (
            "--page"
            if args.page
            else "not bookamat's API"
            if base_url != DEFAULT_BASE_URL
            else "dry run"
        )
        print(f"{reason}, nothing written")
    else:
        folder = write_folder(TARGET, folder_name(datetime.now(UTC)), new)
        point_latest(TARGET, folder.name)
        print(f"wrote {folder.relative_to(DOCS.parent.parent)}, {LATEST} points at it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
