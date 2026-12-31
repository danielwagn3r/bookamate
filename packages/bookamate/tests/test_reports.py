"""The reports in both client variants, against ``bookamate-mock``."""

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from bookamate_mock import MockServer  # noqa: TID251  # typing the fixture (ADR 0002)

from bookamate import AsyncClient, BookamatError, Client

from ._variants import call


def requests(mock: MockServer) -> list[tuple[str, dict[str, str]]]:
    return [(request.path, request.params) for request in mock.state.requests]


@pytest.mark.anyio
async def test_uva_returns_the_whole_year_typed(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    uva = await call(client.account("at", 2026).reports.uva())

    assert (uva.date_from, uva.date_until) == (date(2026, 1, 1), date(2026, 12, 31))
    assert (uva.index_022, uva.index_022_tax) == (Decimal("5000.00"), Decimal("1000.00"))
    assert uva.index_095_tax == Decimal("700.00")
    assert requests(bookamate_mock) == [("at/2026/reports/uva/", {})]


@pytest.mark.anyio
@pytest.mark.parametrize("report", ["uva", "zm"])
@pytest.mark.parametrize(
    ("period", "until"),
    [({"month": 2}, date(2026, 2, 28)), ({"quarter": 1}, date(2026, 3, 31))],
)
async def test_a_period_reaches_the_request(
    client: AsyncClient | Client,
    bookamate_mock: MockServer,
    report: str,
    period: dict[str, int],
    until: date,
) -> None:
    found = await call(getattr(client.account("at", 2026).reports, report)(**period))

    assert found.date_until == until
    expected = {name: str(value) for name, value in period.items()}
    assert requests(bookamate_mock) == [(f"at/2026/reports/{report}/", expected)]


@pytest.mark.anyio
async def test_u1_adds_the_chamber_contribution(client: AsyncClient | Client) -> None:
    u1 = await call(client.account("at", 2026).reports.u1())

    assert (u1.date_from, u1.date_until) == (date(2026, 1, 1), date(2026, 12, 31))
    assert (u1.chambercontribution, u1.chambercontribution_paid) == (True, Decimal("120.00"))
    assert u1.index_022_tax == Decimal("1000.00")


@pytest.mark.anyio
async def test_zm_returns_one_entry_per_vat_number_and_kind(
    client: AsyncClient | Client,
) -> None:
    zm = await call(client.account("at", 2026).reports.zm())

    assert [(e.vatin, e.amount, e.service, e.purchasetax_account) for e in zm.results] == [
        ("DE123456789", Decimal(1235), False, 3475),
        ("DE123456789", Decimal(400), True, 3476),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("given", "costcentre", "tag"),
    [({}, None, None), ({"costcentre": 4512}, 4512, None), ({"tag": 5684}, None, 5684)],
)
async def test_e1a_covers_everything_one_cost_centre_or_one_tag(
    client: AsyncClient | Client,
    bookamate_mock: MockServer,
    given: dict[str, int],
    costcentre: int | None,
    tag: int | None,
) -> None:
    e1a = await call(client.account("at", 2026).reports.e1a(**given))

    assert (e1a.costcentre, e1a.tag) == (costcentre, tag)
    assert (e1a.income_sum, e1a.expense_sum, e1a.total) == (
        Decimal("6634.50"),
        Decimal("1500.00"),
        Decimal("5134.50"),
    )
    expected = {name: str(value) for name, value in given.items()}
    assert requests(bookamate_mock) == [("at/2026/reports/e1a/", expected)]


@pytest.mark.anyio
async def test_a_figure_the_package_does_not_have_is_none(client: AsyncClient | Client) -> None:
    older = client.account("at", 2024).reports
    newer = client.account("at", 2026).reports

    assert (await call(older.uva())).index_124 is None
    assert (await call(older.e1a())).index_9344 is None
    assert (await call(newer.uva())).index_124 == Decimal("0.00")
    assert (await call(newer.e1a())).index_9344 == Decimal("0.00")


@pytest.mark.anyio
async def test_a_missing_figure_every_package_has_is_an_error(
    client: AsyncClient | Client, bookamate_mock: MockServer
) -> None:
    # ``fail_next`` serves any answer, here a 200 without the documented figures.
    bookamate_mock.state.fail_next(200, {"date_from": "2026-01-01", "date_until": "2026-12-31"})

    with pytest.raises(BookamatError, match="index_000") as raised:
        await call(client.account("at", 2026).reports.uva())
    assert raised.value.code == "client:invalid_response"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("report", "given", "message"),
    [
        ("uva", {"month": 1, "quarter": 1}, "either month or quarter, not both"),
        ("zm", {"month": 1, "quarter": 1}, "either month or quarter, not both"),
        ("uva", {"month": 0}, "month must be from 1 to 12, not 0"),
        ("zm", {"month": 13}, "month must be from 1 to 12, not 13"),
        ("uva", {"quarter": 5}, "quarter must be from 1 to 4, not 5"),
        ("e1a", {"costcentre": 4512, "tag": 5684}, "either costcentre or tag, not both"),
    ],
)
async def test_an_impossible_question_is_refused_before_sending(
    client: AsyncClient | Client,
    bookamate_mock: MockServer,
    report: str,
    given: dict[str, Any],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        await call(getattr(client.account("at", 2026).reports, report)(**given))
    assert requests(bookamate_mock) == []


@pytest.mark.anyio
async def test_a_cost_centre_bookamat_does_not_accept_is_its_error(
    client: AsyncClient | Client,
) -> None:
    with pytest.raises(BookamatError) as raised:
        await call(client.account("at", 2026).reports.e1a(costcentre=1))

    assert raised.value.code == "api:400"
    assert raised.value.errors == {"costcentre": ['Invalid pk "1" - object does not exist.']}
