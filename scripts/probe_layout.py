"""The layout of a recorded live probe, shared by ``probe_api.py`` and ``check_models.py``.

A probe folder holds one folder per upstream page with three files, split by purpose
so an agent reads only what its work needs:

- ``reads.json``: per path, what GET answered: its status and body (the shape of a
  successful answer, bookamat's message of an error).
- ``writes.json``: per path, the write schemas OPTIONS announces (its ``actions``),
  by method.
- ``http.json``: the rest: headers of every method, the status of OPTIONS and HEAD,
  the rest of the OPTIONS body, and paths that were skipped, with the reason.

Together they hold exactly the answers of the page, each part in one file only.
"""

import copy
import json
from pathlib import Path
from typing import Any, TypedDict, cast

type Answers = dict[str, Any]
"""One page's answers: per path, per method (or ``skipped``), what was recorded."""


class PageFiles(TypedDict):
    """The contents of a page's three files."""

    reads: Answers
    writes: Answers
    http: Answers


FILES: tuple[str, ...] = tuple(PageFiles.__annotations__)
"""The files of a page, without ``.json``."""


def file_path(page: str, name: str) -> str:
    """The path of one of a page's files in a probe folder, e.g. ``bookings/reads.json``."""
    return f"{page}/{name}.json"


def page_of(path: str) -> str:
    """The page a file in a probe folder belongs to: ``bookings`` for ``bookings/reads.json``."""
    return path.split("/", 1)[0]


def read_page(folder: Path) -> PageFiles:
    """Read the three files of the page in ``folder``, a page's folder in a probe."""
    files = {name: json.loads((folder / f"{name}.json").read_text()) for name in FILES}
    return cast(PageFiles, files)


def split_page(page: Answers) -> PageFiles:
    """Split one page's answers into the contents of its three files."""
    reads: Answers = {}
    writes: Answers = {}
    http: Answers = copy.deepcopy(page)
    for path, methods in http.items():
        get = methods.get("GET")
        if get is not None:
            reads[path] = {key: get.pop(key) for key in ("status", "body") if key in get}
        body = methods.get("OPTIONS", {}).get("body")
        if isinstance(body, dict) and "actions" in body:
            writes[path] = cast(Answers, body).pop("actions")
    return {"reads": reads, "writes": writes, "http": http}


def merge_page(files: PageFiles) -> Answers:
    """Join the contents of a page's three files back into its answers."""
    page: Answers = copy.deepcopy(files["http"])
    for path, get in files["reads"].items():
        page.setdefault(path, {}).setdefault("GET", {}).update(copy.deepcopy(get))
    for path, actions in files["writes"].items():
        options = page.setdefault(path, {}).setdefault("OPTIONS", {})
        options.setdefault("body", {})["actions"] = copy.deepcopy(actions)
    return page
