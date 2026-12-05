"""Exemptions, the predefined configuration lists and the preferences, against the mock.

Each is read the same way: ``list()`` and ``get(id)`` on the Account's resource. The
expected values are the upstream examples the mock serves.
"""

from decimal import Decimal

import pytest

from bookamate import AsyncClient, Client

from ._variants import call, collect


@pytest.mark.anyio
async def test_exemptions_list_and_get_the_accounts_exemptions(
    client: AsyncClient | Client,
) -> None:
    exemptions = client.account("at", 2026).exemptions

    page = await call(exemptions.list())
    [exemption] = page.results
    # user.txt, "Freibeträge": the upstream example; the mock's id for at/2026 is 100.
    assert (exemption.id, exemption.exemption_9221, exemption.exemption_9259) == (
        100,
        Decimal("2500.00"),
        Decimal("0.00"),
    )
    assert await call(exemptions.get(100)) == exemption


@pytest.mark.anyio
async def test_predefined_cost_accounts_iterate_past_100_and_get_one(
    client: AsyncClient | Client,
) -> None:
    accounts = client.account("at", 2026).predefined_cost_accounts

    every = await collect(await call(accounts.list(limit=100)))
    # More than 100: the live probe's ?limit=100 answered with a next page.
    assert len(every) > 100
    # configuration.txt, "Vordefinierte Steuerkonten": the upstream example, with the
    # nested purchase tax accounts as id and name only (configuration.md).
    insurance = await call(accounts.get(121))
    assert (insurance.name, insurance.group, insurance.index_incometax) == (
        "Betriebliche Versicherungen",
        "2",
        ["9230"],
    )
    assert insurance.deductibility_tax_percent is None
    assert [(p.id, p.name) for p in insurance.purchasetaxaccounts] == [(213, "Keine Vorsteuer")]


@pytest.mark.anyio
async def test_predefined_purchasetax_accounts_list_and_get_with_their_tax_values(
    client: AsyncClient | Client,
) -> None:
    accounts = client.account("at", 2026).predefined_purchasetax_accounts

    page = await call(accounts.list())
    # configuration.txt, "Vordefinierte Umsatzsteuerkonten": the upstream example.
    domestic = page.results[0]
    assert await call(accounts.get(211)) == domestic
    assert (domestic.id, domestic.name, domestic.group) == (211, "Umsatzsteuer Inland", "1")
    assert domestic.tax_values == ["20.00", "10.00", "13.00", "4.90"]
    assert (domestic.reverse_charge, domestic.ic_report) == (False, False)


@pytest.mark.anyio
async def test_deductibility_types_list_and_get(client: AsyncClient | Client) -> None:
    types = client.account("at", 2026).deductibility_types

    page = await call(types.list())
    # configuration.txt, "Abschreibungsarten": the upstream example.
    assert [(t.id, t.name, t.position) for t in page.results] == [
        (1, "Linear", 0),
        (2, "Degressiv", 1),
        (3, "Sofortabschreibung", 2),
        (4, "Keine Abnutzung", 3),
    ]
    assert (await call(types.get(3))).name == "Sofortabschreibung"


# The first item of each upstream page's example ("Liste der …") and the field that
# names it: foreign business bases have a VAT id instead of a name.
PREFERENCES = [
    ("bank_accounts", 1254, "name", "Bankkonto"),
    ("cost_accounts", 2361, "name", "Einnahmen"),
    ("purchasetax_accounts", 3475, "name", "Umsatzsteuer Inland"),
    ("cost_centres", 4512, "name", "Architekturbüro Holzbau"),
    ("tags", 5684, "name", "Dienstreise"),
    ("foreign_business_bases", 9801, "vatin", "DE123456788"),
]


@pytest.mark.anyio
@pytest.mark.parametrize(("resource", "id", "field", "value"), PREFERENCES)
async def test_preferences_list_and_get_the_users_items(
    client: AsyncClient | Client, resource: str, id: int, field: str, value: str
) -> None:
    preferences = getattr(client.account("at", 2026), resource)

    page = await call(preferences.list())
    first = page.results[0]
    assert (first.id, getattr(first, field)) == (id, value)
    assert await call(preferences.get(id)) == first


@pytest.mark.anyio
async def test_a_cost_account_names_its_predefined_one_and_its_bookings(
    client: AsyncClient | Client,
) -> None:
    account = await call(client.account("at", 2026).cost_accounts.get(2361))

    # cost_accounts.txt, "Liste der Steuerkonten": the upstream example.
    assert (account.costaccount, account.active, account.counter_booked_bookings) == (
        120,
        True,
        10,
    )
    assert [p.id for p in account.purchasetaxaccounts] == [3475, 3476]
