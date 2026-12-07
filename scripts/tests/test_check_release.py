"""``check_release.py`` on a copy of both packages' metadata, run as from the command line."""

import re
import shutil
import sys
from pathlib import Path

import pytest
from check_release import PYPROJECTS, main

ROOT = Path(__file__).resolve().parents[2]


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
