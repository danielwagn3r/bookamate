"""Settings (``/<country>/<year>/user/settings/``) in both client variants, against the mock."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from bookamate import AsyncClient, BookamatError, Client
from bookamate.models import AccountingMethod, ReportingPeriod, Setting, UserGroup

from ._variants import call

# user.txt, "Grundeinstellungen": the upstream example.
SETTING = {
    "id": 100,
    "group": "1",
    "purchasetax": True,
    "purchasetax_range": "1",
    "accounting_method": "cash",
    "ic_report_range": "1",
    "tax_percent": "20.00",
    "deductibility_tax_percent": "100.00",
    "deductibility_amount_percent": "100.00",
}


@pytest.mark.anyio
async def test_settings_list_returns_the_packages_settings(client: AsyncClient | Client) -> None:
    settings = await call(client.account("at", 2025).settings.list())

    assert settings.count == 1
    [setting] = settings.results
    # user.txt, "Grundeinstellungen"; the mock's id for at/2025 is 101.
    assert (setting.id, setting.group, setting.purchasetax) == (
        101,
        UserGroup.INPUT_TAX_DEDUCTIBLE,
        True,
    )
    assert (setting.purchasetax_range, setting.accounting_method, setting.ic_report_range) == (
        ReportingPeriod.MONTHLY,
        AccountingMethod.CASH,
        ReportingPeriod.MONTHLY,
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


def test_settings_serialize_to_bookamats_codes() -> None:
    setting = Setting.model_validate(SETTING | {"purchasetax_range": "2", "group": "2"})

    assert setting.model_dump(mode="json") == SETTING | {"purchasetax_range": "2", "group": "2"}
    assert setting.purchasetax_range is ReportingPeriod.QUARTERLY
    assert setting.group is UserGroup.NOT_INPUT_TAX_DEDUCTIBLE


@pytest.mark.parametrize(
    "field", ["group", "purchasetax_range", "ic_report_range", "accounting_method"]
)
def test_an_undocumented_code_is_rejected(field: str) -> None:
    with pytest.raises(ValidationError, match=field):
        Setting.model_validate(SETTING | {field: "9"})
