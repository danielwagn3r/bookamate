"""``check_server_json.py`` on a copy of the files it reads, run as from the command line."""

import json
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from check_server_json import CLIENT_README, PYPROJECT, README, SERVER_JSON, main

ROOT = Path(__file__).resolve().parents[2]
MARKER = "<!-- mcp-name: name.wagners/bookamate-mcp -->"

type Edit = Callable[[Path], None]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A copy of the repo's four files the check reads, as committed."""
    for path in (README, PYPROJECT, SERVER_JSON, CLIENT_README):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / path, tmp_path / path)
    return tmp_path


def check(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    """The check's exit code and what it printed to stderr, on ``root``."""
    monkeypatch.setattr(sys, "argv", ["check_server_json.py", "--root", str(root)])
    code = main()
    return code, capsys.readouterr().err


def test_the_committed_files_agree(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert check(root, monkeypatch, capsys) == (0, "")


def set_listing(field: str, value: str) -> Edit:
    """Set a top-level field of server.json."""

    def edit(root: Path) -> None:
        path = root / SERVER_JSON
        listing: dict[str, Any] = json.loads(path.read_text())
        listing[field] = value
        path.write_text(json.dumps(listing))

    return edit


def set_package(field: str, value: str) -> Edit:
    """Set a field of server.json's one package entry."""

    def edit(root: Path) -> None:
        path = root / SERVER_JSON
        listing: dict[str, Any] = json.loads(path.read_text())
        listing["packages"][0][field] = value
        path.write_text(json.dumps(listing))

    return edit


def set_pyproject_version(root: Path) -> None:
    path = root / PYPROJECT
    text = path.read_text()
    assert 'version = "0.1.0.dev0"' in text
    path.write_text(text.replace('version = "0.1.0.dev0"', 'version = "9.9.9"', 1))


def drop_marker(root: Path) -> None:
    path = root / README
    path.write_text(path.read_text().replace(MARKER, ""))


def add_marker(path: Path) -> Edit:
    def edit(root: Path) -> None:
        (root / path).write_text((root / path).read_text() + f"\n{MARKER}\n")

    return edit


@pytest.mark.parametrize(
    ("edit", "named"),
    [
        (set_pyproject_version, [str(SERVER_JSON), "'0.1.0.dev0'", str(PYPROJECT), "'9.9.9'"]),
        (set_listing("version", "9.9.9"), [f"{SERVER_JSON}: version is '9.9.9'", "'0.1.0.dev0'"]),
        (set_package("version", "9.9.9"), [f"{SERVER_JSON}: packages[0].version is '9.9.9'"]),
        (
            set_listing("name", "name.wagners/x"),
            ["'name.wagners/x'", "'name.wagners/bookamate-mcp'"],
        ),
        (drop_marker, [f"{README}: 0 markers"]),
        (add_marker(README), [f"{README}: 2 markers"]),
        (set_package("identifier", "bookamate"), ["packages[0].identifier is 'bookamate'"]),
        (set_package("registryType", "npm"), ["packages[0].registryType is 'npm'"]),
        (add_marker(CLIENT_README), [f"{CLIENT_README}: carries a marker"]),
    ],
    ids=[
        "pyproject version",
        "server version",
        "package version",
        "server name",
        "no marker",
        "two markers",
        "identifier",
        "registry type",
        "marker in the client's README",
    ],
)
def test_each_disagreement_fails_naming_the_file_and_values(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    edit: Edit,
    named: list[str],
) -> None:
    edit(root)

    code, err = check(root, monkeypatch, capsys)

    assert code == 1
    for text in named:
        assert text in err


def test_mcp_name_in_plain_text_is_no_marker(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = root / README
    path.write_text(path.read_text() + "\nThe marker reads mcp-name: followed by the name.\n")

    assert check(root, monkeypatch, capsys) == (0, "")
