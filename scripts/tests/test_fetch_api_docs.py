"""``fetch_api_docs.py``: the endpoints from the HTML's method badges, and a fetch as a whole.

No test uses the network: upstream is a dict of URLs.
"""

import json
import sys
from pathlib import Path

import fetch_api_docs
import pytest
from fetch_api_docs import MissingBadges, endpoints_file, main, page_endpoints

BASE_URL = "https://docs.example/v1/"


def badge(methods: str, paths: str) -> str:
    """A path as upstream's HTML shows it, in the badge of its methods."""
    return (
        f'<div class="method-{methods} docutils container">\n'
        '<div class="highlight-console notranslate"><div class="highlight"><pre><span></span>'
        f'<span class="go">{paths}</span>\n</pre></div>\n</div>\n</div>\n'
    )


def test_each_badge_gives_its_method_and_path() -> None:
    html = badge("get", "/bookings/") + "<p>POST</p>" + badge("post", "/bookings/{id}/restore/")

    assert page_endpoints(html) == [("GET", "/bookings/"), ("POST", "/bookings/{id}/restore/")]


def test_a_badge_of_two_methods_gives_both() -> None:
    assert page_endpoints(badge("patch-put", "/bookings/{id}/")) == [
        ("PATCH", "/bookings/{id}/"),
        ("PUT", "/bookings/{id}/"),
    ]


def test_a_badge_of_several_paths_gives_each() -> None:
    # configuration.html, "Steuerkonten".
    html = badge("get", "/configuration/costaccounts/, /configuration/costaccounts/{id}/")

    assert page_endpoints(html) == [
        ("GET", "/configuration/costaccounts/"),
        ("GET", "/configuration/costaccounts/{id}/"),
    ]


def test_an_example_url_in_a_badge_is_no_endpoint() -> None:
    # basics.html, "Pagination".
    html = badge("get", "https://www.bookamat.com/api/v1/at/2026/bookings/?limit=50&amp;page=2")

    assert page_endpoints(html) == []


def test_a_page_with_path_lines_but_no_badge_fails_naming_it() -> None:
    texts = {"general": b"Allgemein\n", "tags": b"Tags\n\n   /preferences/tags/\n"}
    html = "<div class='verb-get'><pre>/preferences/tags/</pre></div>"

    with pytest.raises(MissingBadges, match="tags"):
        endpoints_file(texts, {"general": "<p>Allgemein</p>", "tags": html})


def test_the_file_lists_the_endpoints_by_page_one_per_line() -> None:
    texts = {"general": b"Allgemein\n", "tags": b"Tags\n\n   /preferences/tags/\n"}
    html = badge("get", "/preferences/tags/") + badge("post", "/preferences/tags/")

    content = endpoints_file(texts, {"general": "<p>Allgemein</p>", "tags": html})

    assert json.loads(content) == {
        "tags": [["GET", "/preferences/tags/"], ["POST", "/preferences/tags/"]]
    }
    assert '    ["POST", "/preferences/tags/"]\n' in content.decode()


@pytest.fixture
def upstream(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """The docs' answers by URL; a test may change them between two fetches."""
    answers = {
        BASE_URL: b'<a href="tags.html">Tags</a>',
        f"{BASE_URL}_sources/tags.rst.txt": b"Tags\n\n   /preferences/tags/\n",
        f"{BASE_URL}tags.html": badge("get", "/preferences/tags/").encode(),
    }
    monkeypatch.setattr(fetch_api_docs, "fetch", answers.__getitem__)
    return answers


@pytest.fixture
def docs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty ``docs/bookamat-api/`` whose mirror holds the page's text, no endpoints."""
    folder = tmp_path / "docs/bookamat-api"
    old = folder / "upstream/2026-12-26T202452Z"
    old.mkdir(parents=True)
    (old / "tags.txt").write_bytes(b"Tags\n\n   /preferences/tags/\n")
    (folder / "upstream/latest").symlink_to(old.name, target_is_directory=True)
    for name, path in (
        ("DOCS", folder),
        ("TARGET", folder / "upstream"),
        ("LOG", folder / "upstream-changes.md"),
        ("IMPACT", folder / "impact.md"),
    ):
        monkeypatch.setattr(fetch_api_docs, name, path)
    return folder


def fetch_docs(monkeypatch: pytest.MonkeyPatch, *options: str) -> int:
    monkeypatch.setattr(sys, "argv", ["fetch_api_docs.py", "--base-url", BASE_URL, *options])
    return main()


@pytest.mark.usefixtures("upstream")
def test_a_dry_run_reports_the_new_endpoints_and_writes_nothing(
    docs: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = sorted(docs.rglob("*"))

    assert fetch_docs(monkeypatch, "--dry-run") == 0

    out = capsys.readouterr().out
    assert "added: endpoints.json" in out
    assert '+    ["GET", "/preferences/tags/"]' in out
    assert sorted(docs.rglob("*")) == before


@pytest.fixture
def docs_with_endpoints(docs: Path, upstream: dict[str, bytes]) -> Path:
    """``docs``, whose mirror also holds the endpoints as upstream has them."""
    html = upstream[f"{BASE_URL}tags.html"].decode()
    content = endpoints_file({"tags": b""}, {"tags": html})
    (docs / "upstream/latest/endpoints.json").write_bytes(content)
    return docs


def test_unchanged_endpoints_write_nothing(
    docs_with_endpoints: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = sorted(docs_with_endpoints.rglob("*"))

    assert fetch_docs(monkeypatch) == 0

    assert "no changes" in capsys.readouterr().out
    assert sorted(docs_with_endpoints.rglob("*")) == before


def test_a_changed_badge_alone_makes_a_new_version_with_a_log_entry(
    docs_with_endpoints: Path, upstream: dict[str, bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    upstream[f"{BASE_URL}tags.html"] = badge("post", "/preferences/tags/").encode()

    assert fetch_docs(monkeypatch) == 0

    latest = docs_with_endpoints / "upstream/latest"
    assert sorted(path.name for path in latest.iterdir()) == ["endpoints.json", "tags.txt"]
    assert json.loads((latest / "endpoints.json").read_text()) == {
        "tags": [["POST", "/preferences/tags/"]]
    }
    log = (docs_with_endpoints / "upstream-changes.md").read_text()
    assert "- `endpoints.json`: +1 / -1 lines" in log


def test_a_page_without_badges_stops_the_fetch(
    docs: Path,
    upstream: dict[str, bytes],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    upstream[f"{BASE_URL}tags.html"] = b"<pre>/preferences/tags/</pre>"
    before = sorted(docs.rglob("*"))

    assert fetch_docs(monkeypatch) == 1

    assert "tags" in capsys.readouterr().err
    assert sorted(docs.rglob("*")) == before
