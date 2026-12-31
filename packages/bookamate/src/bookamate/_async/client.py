"""The bookamat client.

``_async/client.py`` is the source; ``_sync/client.py`` is generated from it by
``scripts/generate_sync.py``. Keep to constructs unasync can rewrite, and keep
docstrings true for both variants: unasync leaves strings alone.
"""

from types import TracebackType
from typing import Self, TypedDict

import httpx
from pydantic import SecretStr

from bookamate import _web
from bookamate._async._transport import Transport
from bookamate._async.resources.accounts import Accounts
from bookamate._async.resources.attachments import BookingAttachments, InventoryAttachments
from bookamate._async.resources.bank_accounts import BankAccounts
from bookamate._async.resources.bookings import Bookings, BookingTags
from bookamate._async.resources.configuration import (
    DeductibilityTypes,
    PredefinedCostAccounts,
    PredefinedPurchaseTaxAccounts,
)
from bookamate._async.resources.cost_accounts import CostAccounts
from bookamate._async.resources.cost_centres import CostCentres
from bookamate._async.resources.exemptions import Exemptions
from bookamate._async.resources.foreign_business_bases import ForeignBusinessBases
from bookamate._async.resources.inventories import Inventories, InventoryTags
from bookamate._async.resources.purchasetax_accounts import PurchaseTaxAccounts
from bookamate._async.resources.reports import Reports
from bookamate._async.resources.settings import Settings
from bookamate._async.resources.tags import Tags
from bookamate._settings import BookamateSettings, env_name


class _Arguments(TypedDict, total=False):
    """The settings passed to the constructor; the rest come from the environment."""

    username: str
    api_key: SecretStr
    base_url: str
    subdomain: str
    retry_attempts: int
    retry_timeout: float
    connect_timeout: float
    read_timeout: float


class AsyncAccountClient:
    """The resources of one Account, under ``/<country>/<year>/`` (ADR 0009).

    Get one from ``client.account(country, year)``.
    """

    def __init__(
        self, transport: Transport, country: str, year: int, subdomain: str | None
    ) -> None:
        self._paths = _web.AccountPaths(subdomain, _web.normalize_country(country), year)
        self.country = self._paths.country
        """The Account's Country Code, e.g. ``"at"``."""
        self.year = year
        """The Account's year."""
        self.settings = Settings(transport, self._paths)
        """The Account's Settings (Grundeinstellungen)."""
        self.bookings = Bookings(transport, self._paths)
        """The Account's bookings (Buchungen), of every status."""
        self.booking_tags = BookingTags(transport, self._paths)
        """The tags assigned to the Account's bookings (Buchungstags)."""
        self.booking_attachments = BookingAttachments(transport, self._paths)
        """The files attached to the Account's bookings (Buchungsanhänge)."""
        self.inventories = Inventories(transport, self._paths)
        """The Account's inventories (Anlagen), assets written off over several years."""
        self.inventory_tags = InventoryTags(transport, self._paths)
        """The tags assigned to the Account's inventories (Anlagentags)."""
        self.inventory_attachments = InventoryAttachments(transport, self._paths)
        """The files attached to the Account's inventories (Anlagenanhänge)."""
        self.reports = Reports(transport, self._paths)
        """The tax returns bookamat calculates from the bookings (Reports: UVA, U1, ZM, E1a)."""
        self.exemptions = Exemptions(transport, self._paths)
        """The Account's tax exemptions (Freibeträge), one item."""
        self.predefined_cost_accounts = PredefinedCostAccounts(transport, self._paths)
        """Every cost account bookamat offers (Vordefinierte Steuerkonten), over 100."""
        self.predefined_purchasetax_accounts = PredefinedPurchaseTaxAccounts(transport, self._paths)
        """Every purchase tax account bookamat offers (Vordefinierte Umsatzsteuerkonten)."""
        self.deductibility_types = DeductibilityTypes(transport, self._paths)
        """The depreciation types for inventories (Abschreibungsarten)."""
        self.bank_accounts = BankAccounts(transport, self._paths)
        """The user's bank accounts and other means of payment (Zahlungsmittelkonten)."""
        self.cost_accounts = CostAccounts(transport, self._paths)
        """The cost accounts the user activated (Steuerkonten)."""
        self.purchasetax_accounts = PurchaseTaxAccounts(transport, self._paths)
        """The purchase tax accounts the user activated (Umsatzsteuerkonten)."""
        self.cost_centres = CostCentres(transport, self._paths)
        """The user's cost centres (Kostenstellen)."""
        self.tags = Tags(transport, self._paths)
        """The user's tags (Tags)."""
        self.foreign_business_bases = ForeignBusinessBases(transport, self._paths)
        """The user's foreign business bases (Betriebsstätten)."""

    def web_url(self) -> str:
        """The address of the Account's dashboard in the web UI.

        Raises:
            RuntimeError: If the client has no Subdomain.
        """
        return self._paths.web_url("dashboard/")

    def __repr__(self) -> str:
        return f"{type(self).__name__}(country={self.country!r}, year={self.year!r})"


class AsyncClient:
    """Talks to bookamat over HTTP with a user's username and personal API key.

    User-level resources hang off the client (``client.accounts``); everything under
    an Account is reached through ``client.account(country, year)``.

    Use it as a context manager, or close it when done.
    """

    def __init__(
        self,
        *,
        username: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        subdomain: str | None = None,
        retry_attempts: int | None = None,
        retry_timeout: float | None = None,
        connect_timeout: float | None = None,
        read_timeout: float | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        """Create a client.

        Every argument but ``http_client`` left out is taken from its ``BOOKAMATE_*``
        environment variable (the argument's name in capitals, e.g.
        ``BOOKAMATE_API_KEY``), then from its default. No ``.env`` file is read.

        Each request is sent one at a time per client and retried as ADR 0010 allows:
        connection errors always; read timeouts, ``502``, ``503`` and ``504`` only for
        GET, HEAD, OPTIONS, PUT and DELETE; a ``429`` after its ``Retry-After`` if
        that fits the budget.

        Args:
            username: The bookamat username.
            api_key: The user's personal API key, found under "Mein Account".
            base_url: The API root, before the country and year segments. Point it
                at ``bookamate-mock`` in tests and manual trials.
            subdomain: The user's Subdomain, ``<subdomain>`` in
                ``https://<subdomain>.bookamat.com/``. The API doesn't use it; only
                links into the web UI (``web_url()``) need it.
            retry_attempts: Attempts per request, the first included (default 3).
            retry_timeout: Seconds all attempts of one request may take (default 30).
            connect_timeout: Seconds to wait for a connection (default 5).
            read_timeout: Seconds to wait for an answer (default 30).
            http_client: An httpx client to send requests with, for custom
                transports or timeouts. It stays the caller's: the client neither
                changes its base URL, headers or timeouts nor closes it.

        Raises:
            RuntimeError: If the username or API key is neither passed nor set.
            ValueError: If a passed value is empty or invalid.
        """
        # Only what was passed: a None would override the environment variable.
        given: _Arguments = {}
        if username is not None:
            given["username"] = username
        if api_key is not None:
            given["api_key"] = SecretStr(api_key)
        if base_url is not None:
            given["base_url"] = base_url
        if subdomain is not None:
            given["subdomain"] = subdomain
        if retry_attempts is not None:
            given["retry_attempts"] = retry_attempts
        if retry_timeout is not None:
            given["retry_timeout"] = retry_timeout
        if connect_timeout is not None:
            given["connect_timeout"] = connect_timeout
        if read_timeout is not None:
            given["read_timeout"] = read_timeout
        settings = BookamateSettings(**given)
        missing = [name for name in ("username", "api_key") if getattr(settings, name) is None]
        if settings.username is None or settings.api_key is None:
            raise RuntimeError(
                "missing "
                + " and ".join(f"{name} (pass {name}= or set {env_name(name)})" for name in missing)
            )
        key = settings.api_key.get_secret_value()
        if not settings.username or not key:
            raise ValueError("username and api_key must not be empty")
        self.settings = settings
        """The settings in effect: arguments, else environment, else defaults."""
        self.base_url = settings.base_url
        self.subdomain = (
            None if settings.subdomain is None else _web.normalize_subdomain(settings.subdomain)
        )
        self._transport = Transport(settings, f"ApiKey {settings.username}:{key}", http_client)
        self.accounts = Accounts(self._transport)
        """The user's Accounts, their active annual packages."""

    def account(self, country: str, year: int) -> AsyncAccountClient:
        """Return the resources of the Account for ``country`` and ``year``.

        Args:
            country: The Account's Country Code, as in ``Account.country_code``
                (e.g. ``"at"``).
            year: The Account's year.

        Raises:
            ValueError: If ``country`` isn't a two-letter code.
        """
        return AsyncAccountClient(self._transport, country, year, self.subdomain)

    def __repr__(self) -> str:
        # Never include the API key (CWE-532).
        return f"{type(self).__name__}(base_url={self.base_url!r})"

    async def aclose(self) -> None:
        """Close the underlying HTTP connections, unless the caller passed ``http_client``."""
        await self._transport.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()
