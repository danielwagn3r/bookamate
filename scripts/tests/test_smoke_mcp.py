"""``smoke_mcp.py`` against server commands, run as from the command line."""

import os
import sys

import pytest
from smoke_mcp import main


def smoke(
    command: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    timeout: int = 30,
) -> tuple[int, str]:
    """The smoke test's exit code and its report (stdout and stderr), for ``command``."""
    monkeypatch.setattr(sys, "argv", ["smoke_mcp.py", "--timeout", str(timeout), "--", *command])
    code = main()
    out = capsys.readouterr()
    return code, out.out + out.err


def test_the_workspace_server_passes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, report = smoke([sys.executable, "-m", "bookamate_mcp"], monkeypatch, capsys)

    assert code == 0, report
    assert "tools, as in this workspace" in report
    assert "list_user_accounts: the mock's accounts" in report


def test_a_server_that_exits_fails_naming_the_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, report = smoke([sys.executable, "-c", "pass"], monkeypatch, capsys)

    assert code == 1
    assert "Smoke test failed" in report
    assert sys.executable in report


def test_a_server_that_never_answers_fails_on_the_timeout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    command = [sys.executable, "-c", "import time; time.sleep(60)"]

    code, report = smoke(command, monkeypatch, capsys, timeout=2)

    assert code == 1
    assert "2 s" in report


def test_the_mock_settings_dont_outlive_the_run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = dict(os.environ)

    smoke([sys.executable, "-c", "pass"], monkeypatch, capsys)

    assert dict(os.environ) == before
