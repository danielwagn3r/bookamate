"""The session cache of the user's configuration (ADR 0005).

Only configuration: booking data is never cached.
"""

from bookamate import Account, AsyncClient, ListResponse, Setting


class ConfigurationCache:
    """The user's Accounts and Settings as bookamat first answered them in this MCP session."""

    def __init__(self) -> None:
        self._accounts: ListResponse[Account] | None = None
        self._settings: dict[tuple[str, int], ListResponse[Setting]] = {}

    async def accounts(self, client: AsyncClient) -> ListResponse[Account]:
        """Return the cached Accounts, fetching them with ``client`` on the first call."""
        if self._accounts is None:
            self._accounts = await client.list_accounts()
        return self._accounts

    async def settings(self, client: AsyncClient, country: str, year: int) -> ListResponse[Setting]:
        """Return the package's cached Settings, fetching them on the first call for it."""
        key = (country, year)
        if key not in self._settings:
            self._settings[key] = await client.list_settings(country, year)
        return self._settings[key]

    def clear(self) -> None:
        """Forget everything, so the next call for each fetches it from bookamat again."""
        self._accounts = None
        self._settings.clear()
