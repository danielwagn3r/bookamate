import os
from collections.abc import AsyncIterator

import pytest

from bookamate import AsyncClient, Client


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def _no_bookamate_variables(monkeypatch: pytest.MonkeyPatch) -> None:  # pyright: ignore[reportUnusedFunction]
    """Start every test without ``BOOKAMATE_*``, whatever the developer's shell sets."""
    for name in list(os.environ):
        if name.startswith("BOOKAMATE_"):
            monkeypatch.delenv(name)


@pytest.fixture(params=[AsyncClient, Client])
async def client(
    request: pytest.FixtureRequest, bookamate_mock_env: dict[str, str]
) -> AsyncIterator[AsyncClient | Client]:
    """Each client variant, pointed at ``bookamate-mock`` and closed afterwards."""
    variant: type[AsyncClient | Client] = request.param
    instance = variant()
    yield instance
    if isinstance(instance, AsyncClient):
        await instance.aclose()
    else:
        instance.close()
