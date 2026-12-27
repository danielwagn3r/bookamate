"""Configuration lists per package: settings, exemptions, the predefined lists and the preferences.

Each answers the upstream page's example, with synthetic ids where the example has
none per package, in the formats of docs/bookamat-api/configuration.md, "Field formats".
The examples don't join by id across pages, nor do they here
(docs/bookamat-api/configuration.md, "Upstream examples disagree on ids").
"""

import copy
from typing import Any

# user.txt, "Grundeinstellungen": the upstream example, one per package, with the
# package's id as a synthetic id.
_SETTING: dict[str, Any] = {
    "group": "1",
    "purchasetax": True,
    "purchasetax_range": "1",
    "accounting_method": "cash",
    "ic_report_range": "1",
    "tax_percent": "20.00",
    "deductibility_tax_percent": "100.00",
    "deductibility_amount_percent": "100.00",
}


# user.txt, "Freibeträge": the upstream example, one per package, with the package's id
# as a synthetic id.
_EXEMPTION: dict[str, Any] = {
    "exemption_9221": "2500.00",
    "exemption_9227": "0.00",
    "exemption_9229": "0.00",
    "exemption_9276": "0.00",
    "exemption_9277": "0.00",
    "exemption_9344": "0.00",
    "exemption_9345": "0.00",
    "exemption_9259": "0.00",
}


# configuration.txt, "Vordefinierte Steuerkonten": the upstream examples.
# docs/bookamat-api/configuration.md, "More than 100 predefined cost accounts": synthetic
# expense accounts follow, so the list takes more than one page, as live.
_PREDEFINED_COST_ACCOUNTS: list[dict[str, Any]] = [
    {
        "id": 120,
        "name": "Einnahmen",
        "section": "Betriebseinnahmen",
        "group": "1",
        "inventory": False,
        "index_incometax": ["9040"],
        "deductibility_tax_percent": "100.00",
        "deductibility_amount_percent": "100.00",
        "description": "Alle Einnahmen im Inland ...",
        "purchasetaxaccounts": [
            {"id": 211, "name": "Umsatzsteuer Inland"},
            {"id": 212, "name": "Umsatzsteuerfrei Inland (ohne Vorsteuerabzug)"},
        ],
    },
    {
        "id": 121,
        "name": "Betriebliche Versicherungen",
        "section": "Versicherungen und Beiträge",
        "group": "2",
        "inventory": False,
        "index_incometax": ["9230"],
        "deductibility_tax_percent": None,
        "deductibility_amount_percent": None,
        "description": "Hier werden Aufwendungen für Güter- und Personen ...",
        "purchasetaxaccounts": [{"id": 213, "name": "Keine Vorsteuer"}],
    },
]
_SYNTHETIC_COST_ACCOUNTS = 108

# configuration.txt, "Vordefinierte Umsatzsteuerkonten": the upstream example.
_PREDEFINED_PURCHASETAX_ACCOUNTS: list[dict[str, Any]] = [
    {
        "id": 211,
        "name": "Umsatzsteuer Inland",
        "section": "Inland",
        "group": "1",
        "reverse_charge": False,
        "ic_report": False,
        "ic_delivery": False,
        "ic_service": False,
        "ioss_report": False,
        "eu_oss_report": False,
        "tax_values": ["20.00", "10.00", "13.00", "4.90"],
        "index_purchasetax": ["000", "022", "124", "029", "006"],
        "description": "Dieses Umsatzsteuerkonto verwendest du für Einnahmen ...",
    },
    {
        "id": 212,
        "name": "Vorsteuer Inland",
        "section": "Inland",
        "group": "2",
        "reverse_charge": False,
        "ic_report": False,
        "ic_delivery": False,
        "ic_service": False,
        "ioss_report": False,
        "eu_oss_report": False,
        "tax_values": ["20.00", "10.00", "13.00", "4.90"],
        "index_purchasetax": ["060"],
        "description": "Dieses Umsatzsteuerkonto verwendest du für Ausgaben ...",
    },
]

# configuration.txt, "Abschreibungsarten": the upstream example.
_DEDUCTIBILITY_TYPES: list[dict[str, Any]] = [
    {"id": 1, "name": "Linear", "position": 0},
    {"id": 2, "name": "Degressiv", "position": 1},
    {"id": 3, "name": "Sofortabschreibung", "position": 2},
    {"id": 4, "name": "Keine Abnutzung", "position": 3},
]


_COUNTERS = {
    "counter_booked_bookings": 0,
    "counter_open_bookings": 0,
    "counter_deleted_bookings": 0,
    "counter_bookingtemplates": 0,
}

# The examples of each page's list section, one page per preference resource.
_PREFERENCES: dict[str, list[dict[str, Any]]] = {
    # bank_accounts.txt, "Liste der Zahlungsmittelkonten"
    "preferences/bankaccounts/": [
        {
            "id": 1254,
            "name": "Bankkonto",
            "position": 0,
            "flag_balance": True,
            "opening_balance": "-999.99",
            **_COUNTERS,
            "counter_booked_bookings": 20,
            "counter_open_bookings": 5,
            "counter_deleted_bookings": 5,
            "counter_bookingtemplates": 10,
        },
        {
            "id": 1255,
            "name": "Kreditkarte",
            "position": 1,
            "flag_balance": False,
            "opening_balance": "0.00",
            **_COUNTERS,
            "counter_booked_bookings": 30,
            "counter_bookingtemplates": 5,
        },
    ],
    # cost_accounts.txt, "Liste der Steuerkonten"
    "preferences/costaccounts/": [
        {
            **_PREDEFINED_COST_ACCOUNTS[0],
            "id": 2361,
            "costaccount": 120,
            "active": True,
            "purchasetaxaccounts": [
                {"id": 3475, "name": "Umsatzsteuer Inland"},
                {"id": 3476, "name": "Umsatzsteuerfrei Inland (ohne Vorsteuerabzug)"},
            ],
            **_COUNTERS,
            "counter_booked_bookings": 10,
        },
        {
            **_PREDEFINED_COST_ACCOUNTS[1],
            "id": 2362,
            "costaccount": 121,
            "active": True,
            "purchasetaxaccounts": [{"id": 3477, "name": "Keine Vorsteuer"}],
            **_COUNTERS,
            "counter_booked_bookings": 2,
        },
    ],
    # purchasetax_accounts.txt, "Liste der Umsatzsteuerkonten"
    "preferences/purchasetaxaccounts/": [
        {
            **_PREDEFINED_PURCHASETAX_ACCOUNTS[0],
            "id": 3475,
            "purchasetaxaccount": 210,
            "active": True,
            "counter_booked_bookings": 10,
            "counter_open_bookings": 2,
            "counter_deleted_bookings": 3,
            "counter_bookingtemplates": 0,
        },
        {
            **_PREDEFINED_PURCHASETAX_ACCOUNTS[1],
            "id": 3476,
            "purchasetaxaccount": 211,
            "active": True,
            "counter_booked_bookings": 16,
            "counter_open_bookings": 15,
            "counter_deleted_bookings": 2,
            "counter_bookingtemplates": 12,
        },
    ],
    # cost_centres.txt, "Liste der Kostenstellen"
    "preferences/costcentres/": [
        {
            "id": 4512,
            "name": "Architekturbüro Holzbau",
            "position": 0,
            **_COUNTERS,
            "counter_booked_bookings": 2,
            "counter_inventories": 0,
        },
        {
            "id": 4513,
            "name": "Solaris Datentechnik",
            "position": 1,
            **_COUNTERS,
            "counter_booked_bookings": 1,
            "counter_open_bookings": 1,
            "counter_inventories": 0,
        },
    ],
    # tags.txt, "Liste der Tags"
    "preferences/tags/": [
        {
            "id": 5684,
            "name": "Dienstreise",
            **_COUNTERS,
            "counter_booked_bookings": 17,
            "counter_inventories": 0,
        },
        {
            "id": 5685,
            "name": "Rechnung fehlt",
            **_COUNTERS,
            "counter_booked_bookings": 9,
            "counter_open_bookings": 1,
            "counter_inventories": 0,
        },
    ],
    # foreign_business_bases.txt, "Liste der Betriebsstätten"
    "preferences/foreignbusinessbases/": [
        {
            "id": 9801,
            "vatin": "DE123456788",
            "position": 0,
            **_COUNTERS,
            "counter_booked_bookings": 2,
        },
        {
            "id": 9802,
            "vatin": "DE234567899",
            "position": 1,
            **_COUNTERS,
            "counter_booked_bookings": 1,
            "counter_open_bookings": 1,
        },
    ],
}


def _predefined_cost_accounts() -> list[dict[str, Any]]:
    synthetic = [
        {**_PREDEFINED_COST_ACCOUNTS[1], "id": 200 + n, "name": f"Aufwand {n}"}
        for n in range(1, _SYNTHETIC_COST_ACCOUNTS + 1)
    ]
    return [*_PREDEFINED_COST_ACCOUNTS, *synthetic]


CONFIGURATION_MODELS = {
    "user/settings/": "Setting",
    "user/exemptions/": "Exemption",
    "configuration/costaccounts/": "PredefinedCostAccount",
    "configuration/purchasetaxaccounts/": "PredefinedPurchaseTaxAccount",
    "configuration/deductibilitytypes/": "DeductibilityType",
    "preferences/bankaccounts/": "BankAccount",
    "preferences/costaccounts/": "CostAccount",
    "preferences/purchasetaxaccounts/": "PurchaseTaxAccount",
    "preferences/costcentres/": "CostCentre",
    "preferences/tags/": "Tag",
    "preferences/foreignbusinessbases/": "ForeignBusinessBase",
}
"""The lists served, by their path within a package, with the model name an unknown id's
``404`` gives (docs/bookamat-api/basics.md, "Unknown ids").

ASSUMPTION (docs/bookamat-api/basics.md, "Unknown ids"): every name but ``Tag``."""


def initial_configuration(package_id: int) -> dict[str, list[dict[str, Any]]]:
    """Every configuration list of one package, by its path within the package.

    A deep copy each time: tests may change it.
    """
    return copy.deepcopy(
        {
            "user/settings/": [{"id": package_id, **_SETTING}],
            "user/exemptions/": [{"id": package_id, **_EXEMPTION}],
            "configuration/costaccounts/": _predefined_cost_accounts(),
            "configuration/purchasetaxaccounts/": _PREDEFINED_PURCHASETAX_ACCOUNTS,
            "configuration/deductibilitytypes/": _DEDUCTIBILITY_TYPES,
            **_PREFERENCES,
        }
    )
