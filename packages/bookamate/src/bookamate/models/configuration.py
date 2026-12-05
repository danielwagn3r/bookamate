"""Configuration: exemptions, bookamat's predefined lists and the user's preferences.

Upstream ``user.txt`` ("Freibeträge"), ``configuration.txt``, and one page per
preference (``cost_accounts.txt``, ``purchasetax_accounts.txt``, ``bank_accounts.txt``,
``cost_centres.txt``, ``tags.txt``, ``foreign_business_bases.txt``).

Notes and Deviations: docs/bookamat-api/configuration.md.
"""

from decimal import Decimal

from bookamate.models._base import Choice, Response
from bookamate.models.bookings import Reference


class Exemption(Response):
    """An Account's tax exemptions (Freibeträge), named by their income tax return index."""

    id: int
    exemption_9221: Decimal
    """Basic exemption (Grundfreibetrag)."""
    exemption_9227: Decimal
    """Investment-related profit exemption for assets (Gewinnfreibetrag, Wirtschaftsgüter)."""
    exemption_9229: Decimal
    """Investment-related profit exemption for securities (für Wertpapiere)."""
    exemption_9276: Decimal
    """Investment exemption 10% (Investitionsfreibetrag)."""
    exemption_9277: Decimal
    """Eco investment exemption 15% (Öko-Investitionsfreibetrag)."""
    exemption_9344: Decimal
    """Temporarily raised investment exemption 20%."""
    exemption_9345: Decimal
    """Temporarily raised eco investment exemption 22%."""
    exemption_9259: Decimal
    """Flat-rate operating expenses (Pauschalierte Betriebsausgaben)."""


class AccountGroup(Choice):
    """Whether a cost or purchase tax account is used for income or expense.

    "1": income (Einnahme); "2": expense (Ausgabe).
    """

    INCOME = "1"
    """Income (Einnahme)."""
    EXPENSE = "2"
    """Expense (Ausgabe)."""


class PredefinedCostAccount(Response):
    """A cost account bookamat offers (Vordefiniertes Steuerkonto), activated or not.

    Bookings take the id of the user's activated cost account (``CostAccount``), not
    this one.
    """

    id: int
    name: str
    section: str
    """The area it belongs to, e.g. ``"Betriebseinnahmen"``."""
    group: AccountGroup
    inventory: bool
    """Whether it can be used for inventories (Anlagen)."""
    index_incometax: list[str]
    """Its indexes (Kennzahlen) in the income tax return, e.g. ``["9040"]``."""
    deductibility_tax_percent: Decimal | None
    """The deductible VAT %, only where no other value is allowed."""
    deductibility_amount_percent: Decimal | None
    """The deductible net amount %, only where no other value is allowed."""
    description: str
    purchasetaxaccounts: list[Reference]
    """The purchase tax accounts it can be booked with."""


class PredefinedPurchaseTaxAccount(Response):
    """A purchase tax account bookamat offers (Vordefiniertes Umsatzsteuerkonto), activated or not.

    Bookings take the id of the user's activated one (``PurchaseTaxAccount``).
    """

    id: int
    name: str
    section: str
    """The area it belongs to, e.g. ``"Inland"``."""
    group: AccountGroup
    reverse_charge: bool
    """Whether the tax liability passes to the recipient (Übergang der Steuerschuld)."""
    ic_report: bool
    """Whether it goes into the recapitulative statement (Zusammenfassende Meldung)."""
    ic_delivery: bool
    """Whether it goes into the recapitulative statement as a delivery (Lieferung)."""
    ic_service: bool
    """Whether it goes into the recapitulative statement as a service (Leistung)."""
    ioss_report: bool
    """Whether it belongs to IOSS."""
    eu_oss_report: bool
    """Whether it belongs to EU-OSS."""
    tax_values: list[str]
    """The VAT rates allowed in the Account's year, e.g. ``["20.00", "10.00"]``."""
    index_purchasetax: list[str]
    """Its indexes (Kennzahlen) in the VAT return (UVA)."""
    description: str


class DeductibilityType(Response):
    """A depreciation type for inventories (Abschreibungsart); ids differ per year."""

    id: int
    name: str
    """``"Linear"``, ``"Degressiv"``, ``"Sofortabschreibung"`` or ``"Keine Abnutzung"``."""
    position: int


class CostAccount(PredefinedCostAccount):
    """A cost account the user activated (Steuerkonto); bookings take its ``id``."""

    costaccount: int
    """The id of the predefined cost account it activates."""
    active: bool
    """``False`` only if bookamat deactivated it; then nothing can be booked on it."""
    counter_booked_bookings: int
    """How many booked bookings (their amounts, for accounts) use it."""
    counter_open_bookings: int
    counter_deleted_bookings: int
    counter_bookingtemplates: int


class PurchaseTaxAccount(PredefinedPurchaseTaxAccount):
    """A purchase tax account the user activated (Umsatzsteuerkonto); bookings take its ``id``."""

    purchasetaxaccount: int
    """The id of the predefined purchase tax account it activates."""
    active: bool
    """``False`` only if bookamat deactivated it; then nothing can be booked on it."""
    counter_booked_bookings: int
    """How many booked bookings (their amounts, for accounts) use it."""
    counter_open_bookings: int
    counter_deleted_bookings: int
    counter_bookingtemplates: int


class BankAccount(Response):
    """An account money comes in and goes out of (Zahlungsmittelkonto), e.g. a bank account."""

    id: int
    name: str
    position: int
    flag_balance: bool
    """Whether it appears in the list of balances (Saldenliste)."""
    opening_balance: Decimal
    counter_booked_bookings: int
    """How many booked bookings (their amounts, for accounts) use it."""
    counter_open_bookings: int
    counter_deleted_bookings: int
    counter_bookingtemplates: int


class CostCentre(Response):
    """A category for bookings and inventories (Kostenstelle)."""

    id: int
    name: str
    position: int
    counter_booked_bookings: int
    """How many booked bookings (their amounts, for accounts) use it."""
    counter_open_bookings: int
    counter_deleted_bookings: int
    counter_bookingtemplates: int
    counter_inventories: int


class Tag(Response):
    """A keyword for bookings and inventories (Tag)."""

    id: int
    name: str
    counter_booked_bookings: int
    """How many booked bookings (their amounts, for accounts) use it."""
    counter_open_bookings: int
    counter_deleted_bookings: int
    counter_bookingtemplates: int
    counter_inventories: int


class ForeignBusinessBase(Response):
    """A foreign business base (Ausländische Betriebsstätte), for IOSS and EU-OSS bookings."""

    id: int
    vatin: str
    """Its VAT identification number."""
    position: int
    counter_booked_bookings: int
    """How many booked bookings (their amounts, for accounts) use it."""
    counter_open_bookings: int
    counter_deleted_bookings: int
    counter_bookingtemplates: int
