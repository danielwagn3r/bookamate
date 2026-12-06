"""``check_release.py`` on a copy of the packages' metadata, with PyPI answered in-process."""

import email.message
import re
import shutil
import sys
import urllib.error
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import check_release
import pytest
from check_release import PYPROJECTS, main

ROOT = Path(__file__).resolve().parents[2]


class FakePyPI:
    """Answers PyPI's JSON API for the releases it holds; records each URL asked."""

    def __init__(self, *releases: str) -> None:
        self.releases = set(releases)
        self.asked: list[str] = []

    @contextmanager
    def urlopen(self, url: str, timeout: float) -> Generator[object]:
        self.asked.append(url)
        match = re.fullmatch(r"https://pypi\.org/pypi/([^/]+)/([^/]+)/json", url)
        if not match or f"{match[1]}=={match[2]}" not in self.releases:
            raise urllib.error.HTTPError(url, 404, "Not Found", email.message.Message(), None)
        yield object()


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A copy of both packages' pyproject.toml, as committed."""
    for path in PYPROJECTS.values():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / path, tmp_path / path)
    return tmp_path


@pytest.fixture
def pypi(monkeypatch: pytest.MonkeyPatch) -> FakePyPI:
    fake = FakePyPI("bookamate==0.1.0")
    monkeypatch.setattr(check_release, "urlopen", fake.urlopen)
    return fake


def set_version(root: Path, package: str, version: str) -> None:
    path = root / PYPROJECTS[package]
    text, count = re.subn(
        r'^version = ".*"$', f'version = "{version}"', path.read_text(), count=1, flags=re.M
    )
    assert count == 1
    path.write_text(text)


def require_bookamate(root: Path, requirement: str) -> None:
    path = root / PYPROJECTS["bookamate-mcp"]
    # "bookamate" alone or with a specifier; not the project name "bookamate-mcp".
    text, count = re.subn(
        r'"bookamate(?:[<>=!~ ][^"]*)?"', f'"{requirement}"', path.read_text(), count=1
    )
    assert count == 1
    path.write_text(text)


def release(
    tag: str, root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, str]:
    """The check's exit code, stdout and stderr for ``tag``."""
    monkeypatch.setattr(sys, "argv", ["check_release.py", tag, "--root", str(root)])
    code = main()
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.mark.usefixtures("pypi")
def test_a_bookamate_tag_names_the_package(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    set_version(root, "bookamate", "1.2.3")

    assert release("bookamate-v1.2.3", root, monkeypatch, capsys) == (
        0,
        "package=bookamate\nversion=1.2.3\n",
        "",
    )


def test_a_bookamate_release_asks_pypi_nothing(
    root: Path,
    pypi: FakePyPI,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    set_version(root, "bookamate", "1.2.3")

    release("bookamate-v1.2.3", root, monkeypatch, capsys)

    assert pypi.asked == []


@pytest.mark.usefixtures("pypi")
def test_a_server_tag_names_the_package(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    set_version(root, "bookamate-mcp", "0.2.0")
    require_bookamate(root, "bookamate>=0.1.0")

    assert release("bookamate-mcp-v0.2.0", root, monkeypatch, capsys) == (
        0,
        "package=bookamate-mcp\nversion=0.2.0\n",
        "",
    )


def test_a_server_tag_asks_pypi_for_the_required_client(
    root: Path,
    pypi: FakePyPI,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    set_version(root, "bookamate-mcp", "0.2.0")
    require_bookamate(root, "Bookamate >= 0.1.0")

    release("bookamate-mcp-v0.2.0", root, monkeypatch, capsys)

    assert pypi.asked == ["https://pypi.org/pypi/bookamate/0.1.0/json"]


@pytest.mark.usefixtures("pypi")
@pytest.mark.parametrize(
    ("tag", "version", "named"),
    [
        ("bookamate-v1.2.4", "1.2.3", ["packages/bookamate/pyproject.toml", "'1.2.3'", "'1.2.4'"]),
        ("bookamate-v1.2.3.dev0", "1.2.3.dev0", ["'1.2.3.dev0'", "final"]),
        ("bookamate-v1.2.3a1", "1.2.3a1", ["'1.2.3a1'", "final"]),
        ("bookamate-v1.2.3b2", "1.2.3b2", ["'1.2.3b2'", "final"]),
        ("bookamate-v1.2.3rc1", "1.2.3rc1", ["'1.2.3rc1'", "final"]),
        ("bookamate-v1.2.3+local", "1.2.3+local", ["'1.2.3+local'", "final"]),
        ("bookamate-v1.2.3.post1", "1.2.3.post1", ["'1.2.3.post1'", "X.Y.Z"]),
        ("bookamate-v1.2", "1.2", ["'1.2'", "X.Y.Z"]),
        ("bookamate-1.2.3", "1.2.3", ["'bookamate-1.2.3'", "bookamate-vX.Y.Z"]),
        ("bookamate-mock-v1.2.3", "1.2.3", ["'bookamate-mock-v1.2.3'", "bookamate-vX.Y.Z"]),
        ("bookamate-v", "1.2.3", ["'bookamate-v'", "bookamate-vX.Y.Z"]),
    ],
    ids=[
        "tag differs from pyproject",
        "dev",
        "alpha",
        "beta",
        "release candidate",
        "local",
        "post-release",
        "two parts",
        "no v",
        "unknown package",
        "no version",
    ],
)
def test_a_tag_that_mustnt_release_fails_naming_why(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tag: str,
    version: str,
    named: list[str],
) -> None:
    set_version(root, "bookamate", version)

    code, out, err = release(tag, root, monkeypatch, capsys)

    assert (code, out) == (1, "")
    for text in named:
        assert text in err


@pytest.mark.usefixtures("pypi")
@pytest.mark.parametrize(
    ("requirement", "named"),
    [
        ("bookamate>=0.2.0", ["bookamate 0.2.0", "isn't on PyPI"]),
        ("bookamate", ["bookamate>=", "lower bound"]),
        ("bookamate<1", ["bookamate>=", "lower bound"]),
    ],
    ids=["required version not on PyPI", "no version", "no lower bound"],
)
def test_a_server_tag_fails_without_a_released_client(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    requirement: str,
    named: list[str],
) -> None:
    set_version(root, "bookamate-mcp", "0.2.0")
    require_bookamate(root, requirement)

    code, out, err = release("bookamate-mcp-v0.2.0", root, monkeypatch, capsys)

    assert (code, out) == (1, "")
    for text in named:
        assert text in err
