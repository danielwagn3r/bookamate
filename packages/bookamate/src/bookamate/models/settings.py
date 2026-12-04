"""Settings: the user's default configuration per Account (upstream ``user.txt``)."""

from decimal import Decimal

from bookamate.models._base import Choice, Response


class UserGroup(Choice):
    """Whether the user may deduct input tax (Benutzergruppe).

    "1": input tax deductible (vorsteuerabzugsberechtigt); "2": not input tax
    deductible (e.g. small businesses, medical professions).
    """

    INPUT_TAX_DEDUCTIBLE = "1"
    """Entitled to deduct input tax (vorsteuerabzugsberechtigt)."""
    NOT_INPUT_TAX_DEDUCTIBLE = "2"
    """Not entitled to deduct input tax (Kleinunternehmen, ärztliche Berufe etc.)."""


class ReportingPeriod(Choice):
    """How often a tax report is filed.

    "1": monthly (Monatliche Meldung); "2": quarterly (Vierteljährliche Meldung).
    """

    MONTHLY = "1"
    """Monthly (Monatliche Meldung)."""
    QUARTERLY = "2"
    """Quarterly (Vierteljährliche Meldung)."""


class AccountingMethod(Choice):
    """When VAT is due (Methode der Umsatzbesteuerung).

    "cash": on payment (IST-Besteuerung); "accrual": on invoicing (SOLL-Besteuerung).
    """

    CASH = "cash"
    """VAT due on payment (IST-Besteuerung)."""
    ACCRUAL = "accrual"
    """VAT due on invoicing (SOLL-Besteuerung)."""


class Setting(Response):
    """A user's default configuration for one Account (Grundeinstellung).

    The choice fields are enums whose values are bookamat's codes, as documented
    upstream ("Grundeinstellungen"); a code the docs don't list is rejected.
    """

    id: int
    group: UserGroup
    """Whether the user may deduct input tax."""
    purchasetax: bool
    """Whether the user may deduct input tax (Vorsteuerabzugsberechtigung)."""
    purchasetax_range: ReportingPeriod
    """How often the VAT return (UVA) is filed."""
    accounting_method: AccountingMethod
    """When VAT is due."""
    ic_report_range: ReportingPeriod
    """How often the recapitulative statement (Zusammenfassende Meldung) is filed."""
    tax_percent: Decimal
    """Initial VAT % for bookings, e.g. ``Decimal("20.00")``."""
    deductibility_tax_percent: Decimal
    """Initial deductible VAT % for bookings, ``0.00`` to ``100.00``."""
    deductibility_amount_percent: Decimal
    """Initial deductible amount % for bookings, ``0.00`` to ``100.00``."""
