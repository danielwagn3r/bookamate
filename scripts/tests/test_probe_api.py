"""``probe_api.py``'s files, folder and change report, on sample probes.

Nothing here sends a request: only the maintainer runs a probe (AGENTS.md).
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from fetch_api_docs import write_folder
from probe_api import documented_paths, page_files, read_files, report

from ._samples import PAGE


def probe(page: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {"tags": page, "user": {"/user/accounts/": {"skipped": "sample"}}}


def test_each_page_becomes_three_files() -> None:
    files = page_files(probe(PAGE))

    assert sorted(files) == [
        "tags/http.json",
        "tags/reads.json",
        "tags/writes.json",
        "user/http.json",
        "user/reads.json",
        "user/writes.json",
    ]
    assert json.loads(files["user/reads.json"]) == {}


def test_a_written_folder_reads_back_the_same(tmp_path: Path) -> None:
    files = page_files(probe(PAGE))

    folder = write_folder(tmp_path, "2026-12-05T120000Z", files)

    assert read_files(folder) == files
    assert not list(tmp_path.glob(".*.partial"))


def test_the_report_names_the_changed_file(capsys: pytest.CaptureFixture[str]) -> None:
    changed = copy.deepcopy(PAGE)
    changed["/preferences/tags/"]["OPTIONS"]["body"]["actions"]["POST"]["name"]["max_length"] = 50

    assert report(page_files(probe(PAGE)), page_files(probe(changed))) is True

    out = capsys.readouterr().out
    assert "changed: tags/writes.json" in out
    assert "+++ new/tags/writes.json" in out
    assert "reads.json" not in out


def test_no_change_is_reported_as_none() -> None:
    assert report(page_files(probe(PAGE)), page_files(probe(PAGE))) is False


def test_documented_paths_keep_digits(tmp_path: Path) -> None:
    # reports.txt, as upstream writes its paths: two of them carry a digit.
    (tmp_path / "reports.txt").write_text(
        "Reports\n\n   /reports/uva/\n\n   /reports/u1/\n\n   /reports/zm/\n\n"
        "   /reports/e1a/\n\n   /reports/u1/, /reports/u1/{id}/\n",
        encoding="utf-8",
    )

    assert documented_paths(tmp_path)["reports"] == [
        "/reports/uva/",
        "/reports/u1/",
        "/reports/zm/",
        "/reports/e1a/",
        "/reports/u1/{id}/",
    ]
