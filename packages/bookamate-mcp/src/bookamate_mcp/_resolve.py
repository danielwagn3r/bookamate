"""Choosing the Account a per-package tool works on (GLOSSARY.md: Default Year, Default Country)."""

from collections.abc import Sequence

from bookamate import BookamatError
from bookamate.models import Account


def resolve_account(
    accounts: Sequence[Account], *, country: str | None, year: int | None
) -> Account:
    """Return the Account for ``year`` and ``country``, filling in the defaults."""
    # Not seen live: every user keeps at least the package from signup.
    if not accounts:
        raise BookamatError("client:no_account", "the user has no active package")
    if country is not None:
        country = country.lower()
    if year is None:
        year = max(account.year for account in accounts)
    in_year = [account for account in accounts if account.year == year]
    if country is not None:
        in_year = [account for account in in_year if account.country_code == country]
    elif len(in_year) > 1:
        countries = ", ".join(sorted(account.country_code for account in in_year))
        raise BookamatError(
            "client:ambiguous_country", f"{year} has packages in {countries}; pass a country"
        )
    if not in_year:
        wanted = str(year) if country is None else f"{country}/{year}"
        available = ", ".join(f"{account.country_code}/{account.year}" for account in accounts)
        raise BookamatError(
            "client:unknown_account", f"no package for {wanted}; available: {available}"
        )
    return in_year[0]
