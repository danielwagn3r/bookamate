"""Response models, shared by the async and sync clients.

Responses are parsed tolerantly (CODING_STANDARDS.md): fields bookamat adds later are
ignored rather than rejected, so a new upstream field doesn't break the client, and
results keep the shape documented here.
"""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, computed_field


class _Response(BaseModel):
    # The JSON schema describes what a model serializes to, computed fields included,
    # e.g. for the MCP server's advertised output schemas.
    model_config = ConfigDict(
        extra="ignore", frozen=True, json_schema_mode_override="serialization"
    )


class ListResponse[T](_Response):
    """One page of a list (upstream "Pagination")."""

    count: int
    """How many objects the whole list has, across all pages."""
    next: str | None
    """URL of the next page, or ``None`` on the last one."""
    previous: str | None
    """URL of the previous page, or ``None`` on the first one."""
    results: list[T]


class Account(_Response):
    """A user's active annual package for one country and year (Paket)."""

    id: int
    country: str
    """The country's name exactly as bookamat returns it, e.g. ``"Österreich"``."""
    year: int
    url: str
    """The package's path in the web UI, e.g. ``"/at/2026/"``."""

    @computed_field
    @property
    def country_code(self) -> str:
        """The two-letter Country Code used in API URLs, taken from ``url``."""
        return self.url.strip("/").split("/")[0].lower()


class Setting(_Response):
    """A user's default configuration for one package (Grundeinstellung).

    The choice fields keep bookamat's codes as strings; the upstream docs
    ("Grundeinstellungen") list their meanings, given here.
    """

    id: int
    group: str
    """``"1"`` entitled to deduct input tax, ``"2"`` not (e.g. small businesses)."""
    purchasetax: bool
    """Whether the user may deduct input tax (Vorsteuerabzugsberechtigung)."""
    purchasetax_range: str
    """VAT return period (UVA): ``"1"`` monthly, ``"2"`` quarterly."""
    accounting_method: str
    """VAT accounting method: ``"cash"`` (IST) or ``"accrual"`` (SOLL)."""
    ic_report_range: str
    """Recapitulative statement period (ZM): ``"1"`` monthly, ``"2"`` quarterly."""
    tax_percent: Decimal
    """Initial VAT % for bookings, e.g. ``Decimal("20.00")``."""
    deductibility_tax_percent: Decimal
    """Initial deductible VAT % for bookings, ``0.00`` to ``100.00``."""
    deductibility_amount_percent: Decimal
    """Initial deductible amount % for bookings, ``0.00`` to ``100.00``."""
