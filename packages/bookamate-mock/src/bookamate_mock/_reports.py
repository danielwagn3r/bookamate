"""Reports (reports.txt): UVA, U1, ZM and E1a.

MOCK ONLY: fixed synthetic figures per package, not calculated from the mock's bookings. A
period changes only ``date_from`` and ``date_until``, a filter only ``costcentre`` or ``tag``.
"""

from calendar import monthrange
from collections.abc import Collection, Mapping
from typing import Any, NamedTuple

from bookamate_mock._select import NotMocked


class _Totals(NamedTuple):
    """The figures that differ between the packages."""

    sales: str  # net, in Austria at 20 %
    tax: str  # the VAT of the sales
    income: str  # all net income
    income_sum: str  # the UVA's sum
    payable: str  # the UVA's amount payable
    profit: str


# MOCK ONLY: per package. All include the ZM's two entries, and the amount payable and the
# profit an input tax of 300.00 and expenses of 1500.00.
_TOTALS = {
    2024: _Totals("3000.00", "600.00", "4634.50", "4234.50", "300.00", "3134.50"),
    2025: _Totals("4000.00", "800.00", "5634.50", "5234.50", "500.00", "4134.50"),
    2026: _Totals("5000.00", "1000.00", "6634.50", "6234.50", "700.00", "5134.50"),
}

# reports.txt, "Umsatzsteuervoranmeldung (UVA)": the example's figures in its order, and
# index_009 and index_010, which it describes but doesn't show, left out: only in the
# packages 2020 and 2021, which the mock doesn't have.
_UVA = [
    "index_000",
    "index_001",
    "index_021",
    "index_income_sum",
    "index_011",
    "index_015",
    "index_017",
    "index_016",
    "index_020",
    "index_022",
    "index_022_tax",
    "index_029",
    "index_029_tax",
    "index_006",
    "index_006_tax",
    "index_124",
    "index_124_tax",
    "index_057_tax",
    "index_048_tax",
    "index_032_tax",
    "index_070",
    "index_072",
    "index_072_tax",
    "index_073",
    "index_073_tax",
    "index_008",
    "index_008_tax",
    "index_125",
    "index_125_tax",
    "index_060_tax",
    "index_061_tax",
    "index_083_tax",
    "index_065_tax",
    "index_066_tax",
    "index_082_tax",
    "index_089_tax",
    "index_067_tax",
    "index_090_tax",
    "index_095_tax",
]

# reports.txt, "Einkommensteuererklärung (E1a)": the example's figures in its order.
_E1A = [
    "index_9040",
    "index_9050",
    "index_9060",
    "index_9090",
    "income_sum",
    "index_9100",
    "index_9110",
    "index_9120",
    "index_9130",
    "index_9134",
    "index_9135",
    "index_9150",
    "index_9160",
    "index_9165",
    "index_9170",
    "index_9180",
    "index_9190",
    "index_9200",
    "index_9210",
    "index_9275",
    "index_9215",
    "index_9216",
    "index_9217",
    "index_9220",
    "index_9225",
    "index_9243",
    "index_9244",
    "index_9245",
    "index_9246",
    "index_9230",
    "index_9259",
    "expense_sum",
    "profitloss",
    "index_9221",
    "index_9227",
    "index_9229",
    "index_9276",
    "index_9277",
    "index_9344",
    "index_9345",
    "exemption_sum",
    "total",
]

# reports.txt, "Anmerkung" of each figure: the packages that have it, of those the mock has.
_ONLY_IN: dict[str, Collection[int]] = {
    **dict.fromkeys(("index_124", "index_124_tax", "index_125", "index_125_tax"), (2026,)),
    **dict.fromkeys(("index_9344", "index_9345"), (2025, 2026)),
}


class InvalidParameter(Exception):
    """A period or filter bookamat refuses, with its message for the field."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(field, message)
        self.field = field
        self.message = message


def uva(year: int, params: Mapping[str, str]) -> dict[str, Any]:
    """The UVA of the package ``year`` (reports.txt, "Umsatzsteuervoranmeldung (UVA)")."""
    return {**_period(year, params), **_vat_figures(year)}


def u1(year: int, params: Mapping[str, str]) -> dict[str, Any]:
    """The U1 of the package ``year`` (reports.txt, "Umsatzsteuererklärung (U1)")."""
    _only(params)
    return {
        **_period(year, {}),
        **_vat_figures(year),
        "chambercontribution": True,
        "chambercontribution_paid": "120.00",
    }


def zm(year: int, params: Mapping[str, str]) -> dict[str, Any]:
    """The ZM of the package ``year`` (reports.txt, "Zusammenfassende Meldung (ZM)").

    The example's entries, with the ids of the mock's own purchase tax accounts.
    """
    entry = {"vatin": "DE123456789"}
    return {
        **_period(year, params),
        "results": [
            {**entry, "amount": "1235", "service": False, "purchasetax_account": 3475},
            {**entry, "amount": "400", "service": True, "purchasetax_account": 3476},
        ],
    }


def e1a(
    year: int, params: Mapping[str, str], costcentres: Collection[int], tags: Collection[int]
) -> dict[str, Any]:
    """The E1a of the package ``year`` (reports.txt, "Einkommensteuererklärung (E1a)").

    ASSUMPTION (reports.txt, "Einkommensteuererklärung (E1a)"): every one of the mock's
    ``costcentres`` and ``tags`` is activated for filtering in reports; the API doesn't show it.
    """
    _only(params, "costcentre", "tag")
    # docs/bookamat-api/reports.md, "Periods and filters": refused even if neither exists.
    if "costcentre" in params and "tag" in params:
        raise InvalidParameter("costcentre", "Use either costcentre or tag, not both.")
    totals = _TOTALS[year]
    return {
        "costcentre": _existing(params, "costcentre", costcentres),
        "tag": _existing(params, "tag", tags),
        **_figures(
            year,
            _E1A,
            index_9040=totals.income,
            income_sum=totals.income,
            index_9230="1500.00",
            expense_sum="1500.00",
            profitloss=totals.profit,
            total=totals.profit,
        ),
    }


def _vat_figures(year: int) -> dict[str, str]:
    """The figures UVA and U1 share."""
    totals = _TOTALS[year]
    return _figures(
        year,
        _UVA,
        index_000=totals.income,
        index_021="400.00",  # the ZM's service
        index_income_sum=totals.income_sum,
        index_017="1234.50",  # the ZM's delivery, there rounded to whole euros
        index_022=totals.sales,
        index_022_tax=totals.tax,
        index_060_tax="300.00",
        index_095_tax=totals.payable,
    )


def _figures(year: int, names: Collection[str], **values: str) -> dict[str, str]:
    """``names`` with their ``values``, else ``"0.00"``, without those ``year`` doesn't have.

    reports.txt, introduction: a figure the package doesn't have is left out, any other is
    always sent.
    """
    return {
        name: values.get(name, "0.00")
        for name in names
        if name not in _ONLY_IN or year in _ONLY_IN[name]
    }


def _period(year: int, params: Mapping[str, str]) -> dict[str, str]:
    """``date_from`` and ``date_until`` of the period asked for (reports.txt, "Zeitraum")."""
    _only(params, "month", "quarter")
    if "month" in params and "quarter" in params:
        raise InvalidParameter("month", "Use either month or quarter, not both.")
    first, last = 1, 12
    if "month" in params:
        first = last = _number(params, "month", 12)
    elif "quarter" in params:
        last = 3 * _number(params, "quarter", 4)
        first = last - 2
    return {
        "date_from": f"{year}-{first:02}-01",
        "date_until": f"{year}-{last:02}-{monthrange(year, last)[1]}",
    }


def _number(params: Mapping[str, str], name: str, highest: int) -> int:
    """The month or quarter ``name``, from 1 to ``highest`` (reports.txt, "Fehlermeldungen").

    ASSUMPTION (reports.txt, "Fehlermeldungen"): a value that isn't a plain number gets the
    same message.
    """
    value = params[name]
    if value not in map(str, range(1, highest + 1)):
        raise InvalidParameter(name, f'"{value}" is not a valid {name} (1-{highest}).')
    return int(value)


def _existing(params: Mapping[str, str], name: str, ids: Collection[int]) -> int | None:
    """The id ``name`` filters by, or None without that filter.

    reports.txt, "Fehlermeldungen"; docs/bookamat-api/reports.md, "Periods and filters", for
    a value that isn't a number.
    """
    value = params.get(name)
    if value is None:
        return None
    if value not in map(str, ids):
        raise InvalidParameter(name, f'Invalid pk "{value}" - object does not exist.')
    return int(value)


def _only(params: Mapping[str, str], *known: str) -> None:
    """MOCK ONLY: refuse a parameter the report doesn't document, which bookamat may ignore."""
    for name in params:
        if name not in known:
            raise NotMocked(f"filter {name}")
