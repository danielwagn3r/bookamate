"""Choosing the Account a per-package tool works on (GLOSSARY.md: Default Year, Default Country)."""

import pytest
from bookamate import BookamatError
from bookamate.models import Account

from bookamate_mcp._resolve import resolve_account


def account(country_code: str, year: int) -> Account:
    country = {"at": "Österreich", "de": "Deutschland"}[country_code]
    return Account(id=year, country=country, year=year, url=f"/{country_code}/{year}/")


AUSTRIA = [account("at", 2026), account("at", 2025), account("at", 2024)]


def test_without_year_and_country_uses_the_newest_account() -> None:
    chosen = resolve_account(AUSTRIA, year=None, country=None)

    assert (chosen.country_code, chosen.year) == ("at", 2026)


def test_an_explicit_year_and_country_choose_that_account() -> None:
    chosen = resolve_account(AUSTRIA, year=2025, country="at")

    assert (chosen.country_code, chosen.year) == ("at", 2025)


def test_without_country_two_countries_in_the_year_are_ambiguous() -> None:
    accounts = [account("at", 2026), account("de", 2026), account("at", 2025)]

    with pytest.raises(BookamatError) as raised:
        resolve_account(accounts, year=None, country=None)

    assert raised.value.code == "client:ambiguous_country"
    assert raised.value.message == "2026 has packages in at, de; pass a country"


def test_a_year_without_a_package_names_the_available_ones() -> None:
    with pytest.raises(BookamatError) as raised:
        resolve_account(AUSTRIA, year=2019, country=None)

    assert raised.value.code == "client:unknown_account"
    assert raised.value.message == "no package for 2019; available: at/2026, at/2025, at/2024"


def test_a_country_without_a_package_in_the_year_names_the_available_ones() -> None:
    with pytest.raises(BookamatError) as raised:
        resolve_account(AUSTRIA, year=2026, country="de")

    assert raised.value.code == "client:unknown_account"
    assert raised.value.message == "no package for de/2026; available: at/2026, at/2025, at/2024"


def test_a_country_without_a_year_uses_the_default_year() -> None:
    accounts = [account("at", 2026), account("de", 2026), account("at", 2025)]

    chosen = resolve_account(accounts, year=None, country="de")

    assert (chosen.country_code, chosen.year) == ("de", 2026)


def test_the_country_code_is_case_insensitive() -> None:
    chosen = resolve_account(AUSTRIA, year=2025, country="AT")

    assert (chosen.country_code, chosen.year) == ("at", 2025)


def test_without_any_account_there_is_nothing_to_choose() -> None:
    with pytest.raises(BookamatError) as raised:
        resolve_account([], year=None, country=None)

    assert raised.value.code == "client:no_account"
    assert raised.value.message == "the user has no active package"
