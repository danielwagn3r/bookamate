"""Query parameters the mock doesn't apply: its own ``501`` instead of a silent guess (ADR 0002)."""

import httpx
import pytest

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}

UNFILTERED_LISTS = [
    "user/accounts/",
    "at/2026/user/settings/",
    "at/2026/user/exemptions/",
    "at/2026/configuration/costaccounts/",
    "at/2026/configuration/purchasetaxaccounts/",
    "at/2026/configuration/deductibilitytypes/",
    "at/2026/preferences/bankaccounts/",
    "at/2026/preferences/costaccounts/",
    "at/2026/preferences/purchasetaxaccounts/",
    "at/2026/preferences/costcentres/",
    "at/2026/preferences/tags/",
    "at/2026/preferences/foreignbusinessbases/",
]


def get(mock: MockServer, path: str) -> httpx.Response:
    return httpx.get(f"{mock.base_url}{path}", headers=AUTH)


@pytest.mark.parametrize("path", UNFILTERED_LISTS)
@pytest.mark.parametrize(
    ("query", "named"), [("year=2026", "filter year"), ("ordering=id", "ordering id")]
)
def test_accounts_and_configuration_lists_answer_501_for_a_filter_or_ordering(
    bookamate_mock: MockServer, path: str, query: str, named: str
) -> None:
    response = get(bookamate_mock, f"{path}?{query}")

    assert response.status_code == 501
    assert response.json() == {"detail": f"not mocked: {named}"}


@pytest.mark.parametrize("path", UNFILTERED_LISTS)
def test_accounts_and_configuration_lists_still_page(bookamate_mock: MockServer, path: str) -> None:
    everything = get(bookamate_mock, path).json()
    page = min(everything["count"], 2)  # Settings and exemptions have one item

    response = get(bookamate_mock, f"{path}?limit=1&page={page}")

    assert response.status_code == 200
    assert response.json()["results"] == everything["results"][page - 1 : page]
    assert response.json()["count"] == everything["count"]


@pytest.mark.parametrize("year", [2026, 2025], ids=["with items", "empty"])
@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("bookings/", "tag"),
        ("bookings/", "costaccount"),
        ("bookings/open/", "tag"),
        ("bookings/tags/", "booking"),
        ("bookings/tags/", "tag"),
        ("bookings/attachments/", "booking"),
        ("inventories/", "tag"),
        ("inventories/", "costaccount"),
        ("inventories/tags/", "inventory"),
        ("inventories/tags/", "tag"),
        ("inventories/attachments/", "inventory"),
    ],
)
def test_an_id_filter_answers_501_for_a_value_that_isnt_a_number(
    bookamate_mock: MockServer, path: str, name: str, year: int
) -> None:
    response = get(bookamate_mock, f"at/{year}/{path}?{name}=abc")

    assert response.status_code == 501
    assert response.json() == {"detail": f"not mocked: filter {name}=abc"}
