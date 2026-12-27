"""Pytest fixtures for tests that need bookamat, registered via the ``pytest11`` entry point.

One mock server runs per test session; its state is reset before each test.
Tests point the code under test at it, never at a ``.env`` file: that holds a developer's
real credentials, parallel runs would race on it, and CI has none.
"""

from collections.abc import Iterator

import pytest

from bookamate_mock.server import MockServer

MOCK_USERNAME = "dev"
MOCK_API_KEY = "dummy"


@pytest.fixture(scope="session")
def _bookamate_mock_server() -> Iterator[MockServer]:  # pyright: ignore[reportUnusedFunction]
    with MockServer() as server:
        yield server


@pytest.fixture
def bookamate_mock(_bookamate_mock_server: MockServer) -> MockServer:
    """The running mock, with its state reset. Give ``base_url`` to the code under test."""
    _bookamate_mock_server.state.reset()
    return _bookamate_mock_server


@pytest.fixture
def bookamate_mock_env(
    bookamate_mock: MockServer, monkeypatch: pytest.MonkeyPatch
) -> dict[str, str]:
    """Point ``BOOKAMATE_*`` at the mock for this test, for code that reads the environment.

    Returns the variables, to pass on as the ``env`` of code under test that runs in a
    subprocess.
    """
    env = {
        "BOOKAMATE_BASE_URL": bookamate_mock.base_url,
        "BOOKAMATE_USERNAME": MOCK_USERNAME,
        "BOOKAMATE_API_KEY": MOCK_API_KEY,
    }
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return env
