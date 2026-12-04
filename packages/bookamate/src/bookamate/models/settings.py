"""Settings: the user's default configuration per Account (upstream ``user.txt``,
"Grundeinstellungen")."""

from decimal import Decimal

from bookamate.models._base import Response


class Setting(Response):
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
