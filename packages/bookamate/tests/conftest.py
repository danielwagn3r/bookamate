from collections.abc import AsyncIterator

import pytest

from bookamate import AsyncClient, Client


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(params=[AsyncClient, Client])
async def client(
    request: pytest.FixtureRequest, bookamate_mock_env: dict[str, str]
) -> AsyncIterator[AsyncClient | Client]:
    """Each client variant, pointed at ``bookamate-mock`` and closed afterwards."""
    variant: type[AsyncClient | Client] = request.param
    instance = variant.from_env()
    yield instance
    if isinstance(instance, AsyncClient):
        await instance.aclose()
    else:
        instance.close()
