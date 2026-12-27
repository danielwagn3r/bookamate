# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""bookamat's predefined lists per Account (upstream ``configuration.txt``).

The same for every user; activating a predefined account makes a preference
(``cost_accounts``, ``purchasetax_accounts``).
"""

from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPaths
from bookamate.models import DeductibilityType, PredefinedCostAccount, PredefinedPurchaseTaxAccount


class PredefinedCostAccounts(ReadableResource[PredefinedCostAccount]):
    """Every cost account bookamat offers (Vordefinierte Steuerkonten), over 100."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(
            transport,
            paths.api_path("configuration/costaccounts/"),
            PredefinedCostAccount,
        )


class PredefinedPurchaseTaxAccounts(ReadableResource[PredefinedPurchaseTaxAccount]):
    """Every purchase tax account bookamat offers (Vordefinierte Umsatzsteuerkonten)."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(
            transport,
            paths.api_path("configuration/purchasetaxaccounts/"),
            PredefinedPurchaseTaxAccount,
        )


class DeductibilityTypes(ReadableResource[DeductibilityType]):
    """The depreciation types for inventories (Abschreibungsarten); ids differ per year."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(
            transport,
            paths.api_path("configuration/deductibilitytypes/"),
            DeductibilityType,
        )
