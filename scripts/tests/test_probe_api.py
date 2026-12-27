"""``probe_api.py``'s files, folder and change report, on sample probes.

Nothing here sends a request: only the maintainer runs a probe (AGENTS.md).
"""

import copy
import json
import sys
from pathlib import Path
from typing import Any

import probe_api
import pytest
from fetch_api_docs import Endpoints, write_folder
from probe_api import (
    documented_paths,
    main,
    method_differences,
    page_files,
    read_files,
    report,
)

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


def test_documented_paths_come_once_each_under_their_first_page() -> None:
    endpoints: Endpoints = {
        "basics": [("GET", "/bookings/")],  # quotes other pages' paths
        "reports": [("GET", "/reports/u1/"), ("GET", "/reports/e1a/")],
        "tags": [
            ("GET", "/preferences/tags/"),
            ("POST", "/preferences/tags/"),
            ("GET", "/reports/u1/"),
        ],
    }

    assert documented_paths(endpoints) == {
        "reports": ["/reports/u1/", "/reports/e1a/"],
        "tags": ["/preferences/tags/"],
    }


def answers(allow: str) -> dict[str, Any]:
    return {"OPTIONS": {"status": 200, "headers": {"allow": allow}}}


def test_a_badge_that_disagrees_with_allow_is_reported() -> None:
    endpoints: Endpoints = {
        "cost_centres": [
            ("GET", "/preferences/costcentres/"),
            ("GET", "/preferences/costcentres/"),  # "Kostenstelle hinzufügen"
            ("GET", "/preferences/costcentres/{id}/"),
            ("PATCH", "/preferences/costcentres/{id}/"),
        ]
    }
    files = page_files(
        {
            "cost_centres": {
                "/preferences/costcentres/": answers("GET, POST, HEAD, OPTIONS"),
                "/preferences/costcentres/{id}/": answers("GET, PATCH, HEAD, OPTIONS"),
            }
        }
    )

    assert method_differences(endpoints, files) == [
        "/preferences/costcentres/: documented GET, Allow GET, POST"
    ]


def test_a_path_without_an_allow_header_is_not_compared() -> None:
    endpoints: Endpoints = {
        "tags": [("DELETE", path) for path in PAGE],
        "user": [("GET", "/user/accounts/")],
    }

    differences = method_differences(endpoints, page_files(probe(PAGE)))

    # Skipped paths, and one whose recorded headers have no Allow.
    assert differences == ["/preferences/tags/: documented DELETE, Allow GET, POST"]


@pytest.mark.parametrize("endpoints", [None, "{}"], ids=["no file", "empty file"])
def test_a_mirror_without_endpoints_stops_the_probe_before_any_request(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    endpoints: str | None,
) -> None:
    def no_request(*_: object) -> None:
        pytest.fail("the probe sent a request")

    (tmp_path / "tags.txt").write_text("Tags\n\n   /preferences/tags/\n")
    if endpoints is not None:
        (tmp_path / "endpoints.json").write_text(endpoints)
    monkeypatch.setattr(probe_api, "UPSTREAM", tmp_path)
    monkeypatch.setattr(probe_api, "TARGET", tmp_path / "live")
    monkeypatch.setattr(probe_api.Probe, "request", no_request)
    monkeypatch.setenv("BOOKAMATE_USERNAME", "dev")
    monkeypatch.setenv("BOOKAMATE_API_KEY", "dummy")
    monkeypatch.setenv("BOOKAMATE_BASE_URL", "http://127.0.0.1:9/api/v1/")
    monkeypatch.setattr(sys, "argv", ["probe_api.py", "--dry-run"])

    assert main() == 1

    assert "endpoints.json" in capsys.readouterr().err
