import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def no_subdomain(monkeypatch: pytest.MonkeyPatch) -> None:
    """No ``BOOKAMATE_SUBDOMAIN``, whatever the developer's environment sets."""
    monkeypatch.delenv("BOOKAMATE_SUBDOMAIN", raising=False)
