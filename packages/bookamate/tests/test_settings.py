"""Settings (``/<country>/<year>/user/settings/``) in both client variants, against the mock."""

from decimal import Decimal

import pytest

from bookamate import AsyncClient, BookamatError, Client

from ._variants import call


@pytest.mark.anyio
async def test_settings_list_returns_the_packages_settings(client: AsyncClient | Client) -> None:
    settings = await call(client.account("at", 2025).settings.list())

    assert settings.count == 1
    [setting] = settings.results
    # user.txt, "Grundeinstellungen"; the mock's id for at/2025 is 101.
    assert (setting.id, setting.group, setting.purchasetax) == (101, "1", True)
    assert (setting.purchasetax_range, setting.accounting_method, setting.ic_report_range) == (
        "1",
        "cash",
        "1",
    )
    assert (
        setting.tax_percent,
        setting.deductibility_tax_percent,
        setting.deductibility_amount_percent,
    ) == (Decimal("20.00"), Decimal("100.00"), Decimal("100.00"))


@pytest.mark.anyio
async def test_a_year_without_a_package_raises_api_403_inactive_user(
    client: AsyncClient | Client,
) -> None:
    # docs/bookamat-api/basics.md, "Packages without access"
    with pytest.raises(BookamatError) as raised:
        await call(client.account("at", 2019).settings.list())

    assert (raised.value.code, raised.value.message) == ("api:403", "Inactive user.")


@pytest.mark.anyio
async def test_a_year_bookamat_doesnt_offer_raises_api_404_despite_the_html_body(
    client: AsyncClient | Client,
) -> None:
    # docs/bookamat-api/basics.md, "Packages without access"
    with pytest.raises(BookamatError) as raised:
        await call(client.account("at", 2028).settings.list())

    assert (raised.value.code, raised.value.message) == (
        "api:404",
        "bookamat answered 404 Not Found",
    )


@pytest.mark.anyio
async def test_settings_get_returns_one_setting_by_id(client: AsyncClient | Client) -> None:
    setting = await call(client.account("at", 2025).settings.get(101))

    assert (setting.id, setting.accounting_method) == (101, "cash")


def test_account_rejects_a_country_that_is_not_a_code() -> None:
    client = AsyncClient(username="dev", api_key="dummy")

    with pytest.raises(ValueError, match="two-letter"):
        client.account("at/../x", 2026)
