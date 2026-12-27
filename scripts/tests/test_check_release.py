"""``check_release.py`` on a copy of both packages' metadata, run as from the command line.

PyPI and the MCP Registry are ``FakeIndexes``: no test uses the network.
"""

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

CLIENT_ON_PYPI = "https://pypi.org/pypi/bookamate/1.2.3/json"
SERVER_ON_PYPI = "https://pypi.org/pypi/bookamate-mcp/1.2.3/json"
SERVER_IN_REGISTRY = (
    "https://registry.modelcontextprotocol.io/v0.1/servers/"
    "name.wagners%2Fbookamate-mcp/versions/1.2.3"
)


class FakeIndexes:
    """Answers as PyPI and the MCP Registry: 200 for each URL in ``published``, else 404."""

    def __init__(self) -> None:
        self.published: set[str] = set()
        self.errors: dict[str, Exception] = {}

    @contextmanager
    def urlopen(self, url: str, timeout: float) -> Generator[object]:
        if url in self.errors:
            raise self.errors[url]
        if url not in self.published:
            raise urllib.error.HTTPError(url, 404, "Not Found", email.message.Message(), None)
        yield object()


@pytest.fixture(autouse=True)
def indexes(monkeypatch: pytest.MonkeyPatch) -> FakeIndexes:
    """Nothing is published yet."""
    fake = FakeIndexes()
    monkeypatch.setattr(check_release, "urlopen", fake.urlopen)
    return fake


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A copy of both packages' pyproject.toml, as committed."""
    for path in PYPROJECTS:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / path, tmp_path / path)
    return tmp_path


def set_version(root: Path, path: Path, version: str) -> None:
    file = root / path
    text, count = re.subn(
        r'^version = ".*"$', f'version = "{version}"', file.read_text(), count=1, flags=re.M
    )
    assert count == 1
    file.write_text(text)


def set_versions(root: Path, version: str) -> None:
    for path in PYPROJECTS:
        set_version(root, path, version)


def release(
    tag: str, root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, str]:
    """The check's exit code, stdout and stderr for ``tag``."""
    monkeypatch.setattr(sys, "argv", ["check_release.py", tag, "--root", str(root)])
    code = main()
    out = capsys.readouterr()
    return code, out.out, out.err


def test_a_tag_of_both_packages_version_releases_it(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    set_versions(root, "1.2.3")

    assert release("v1.2.3", root, monkeypatch, capsys) == (0, "version=1.2.3\n", "")


@pytest.mark.parametrize(
    ("tag", "version", "named"),
    [
        ("v1.2.4", "1.2.3", ["packages/bookamate/pyproject.toml", "'1.2.3'", "'v1.2.4'"]),
        ("v1.2.3.dev0", "1.2.3.dev0", ["'v1.2.3.dev0'", "vX.Y.Z"]),
        ("v1.2.3a1", "1.2.3a1", ["'v1.2.3a1'", "vX.Y.Z"]),
        ("v1.2.3b2", "1.2.3b2", ["'v1.2.3b2'", "vX.Y.Z"]),
        ("v1.2.3rc1", "1.2.3rc1", ["'v1.2.3rc1'", "vX.Y.Z"]),
        ("v1.2.3+local", "1.2.3+local", ["'v1.2.3+local'", "vX.Y.Z"]),
        ("v1.2.3.post1", "1.2.3.post1", ["'v1.2.3.post1'", "vX.Y.Z"]),
        ("v1.2", "1.2", ["'v1.2'", "vX.Y.Z"]),
        ("1.2.3", "1.2.3", ["'1.2.3'", "vX.Y.Z"]),
        ("bookamate-v1.2.3", "1.2.3", ["'bookamate-v1.2.3'", "vX.Y.Z"]),
        ("v", "1.2.3", ["'v'", "vX.Y.Z"]),
    ],
    ids=[
        "tag differs from the packages",
        "dev",
        "alpha",
        "beta",
        "release candidate",
        "local",
        "post-release",
        "two parts",
        "no v",
        "a package tag",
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
    set_versions(root, version)

    code, out, err = release(tag, root, monkeypatch, capsys)

    assert (code, out) == (1, "")
    for text in named:
        assert text in err


def test_a_package_left_behind_fails_naming_it(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    set_versions(root, "1.2.3")
    set_version(root, Path("packages/bookamate-mcp/pyproject.toml"), "1.2.2")

    code, out, err = release("v1.2.3", root, monkeypatch, capsys)

    assert (code, out) == (1, "")
    assert "packages/bookamate-mcp/pyproject.toml says '1.2.2'" in err
    assert "packages/bookamate/pyproject.toml" not in err


@pytest.mark.parametrize(
    ("published", "named"),
    [
        ([CLIENT_ON_PYPI], ["bookamate on PyPI"]),
        ([SERVER_ON_PYPI], ["bookamate-mcp on PyPI"]),
        ([SERVER_IN_REGISTRY], ["name.wagners/bookamate-mcp in the MCP Registry"]),
        (
            [CLIENT_ON_PYPI, SERVER_ON_PYPI, SERVER_IN_REGISTRY],
            [
                "bookamate on PyPI",
                "bookamate-mcp on PyPI",
                "name.wagners/bookamate-mcp in the MCP Registry",
            ],
        ),
    ],
    ids=["client on PyPI", "server on PyPI", "server in the MCP Registry", "everywhere"],
)
def test_a_version_already_published_fails_naming_where(
    root: Path,
    indexes: FakeIndexes,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    published: list[str],
    named: list[str],
) -> None:
    set_versions(root, "1.2.3")
    indexes.published.update(published)

    assert release("v1.2.3", root, monkeypatch, capsys) == (
        1,
        "",
        f"This tag mustn't release: 1.2.3 is already published: {', '.join(named)}.\n",
    )


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (
            urllib.error.HTTPError(
                SERVER_ON_PYPI, 503, "Service Unavailable", email.message.Message(), None
            ),
            "HTTP Error 503: Service Unavailable",
        ),
        (urllib.error.URLError("no route to host"), "no route to host"),
        (TimeoutError("timed out"), "timed out"),
    ],
    ids=["server error", "unreachable", "timeout"],
)
def test_an_index_that_cant_say_fails_naming_it(
    root: Path,
    indexes: FakeIndexes,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
    reason: str,
) -> None:
    set_versions(root, "1.2.3")
    indexes.errors[SERVER_ON_PYPI] = error

    code, out, err = release("v1.2.3", root, monkeypatch, capsys)

    assert (code, out) == (1, "")
    assert SERVER_ON_PYPI in err
    assert reason in err
