"""Paging of every list (basics.txt, "Pagination"; docs/bookamat-api/bookings.md, "Pagination").

Shown on ``/user/accounts/``, with synthetic Accounts added until the list spans pages.
"""

from typing import Any

import httpx
import pytest

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}


@pytest.fixture
def accounts_25(bookamate_mock: MockServer) -> MockServer:
    """25 Accounts: the mock's 3, then 22 more years."""
    bookamate_mock.state.accounts.extend(
        {"id": 200 + n, "country": "Österreich", "year": 2000 + n, "url": f"/at/{2000 + n}/"}
        for n in range(22)
    )
    return bookamate_mock


def get(mock: MockServer, query: str = "") -> dict[str, Any]:
    response = httpx.get(f"{mock.base_url}user/accounts/{query}", headers=AUTH)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def test_a_list_pages_10_results_by_default(accounts_25: MockServer) -> None:
    body = get(accounts_25)

    assert body["count"] == 25
    assert len(body["results"]) == 10
    assert body["next"] == f"{accounts_25.base_url}user/accounts/?page=2"
    assert body["previous"] is None


def test_the_link_back_to_page_1_has_no_page_parameter(accounts_25: MockServer) -> None:
    body = get(accounts_25, "?page=2")

    assert body["previous"] == f"{accounts_25.base_url}user/accounts/"
    assert body["next"] == f"{accounts_25.base_url}user/accounts/?page=3"


def test_the_last_page_has_no_next_and_links_back_with_its_page(
    accounts_25: MockServer,
) -> None:
    body = get(accounts_25, "?page=3")

    assert [account["id"] for account in body["results"]] == [217, 218, 219, 220, 221]
    assert body["next"] is None
    assert body["previous"] == f"{accounts_25.base_url}user/accounts/?page=2"


def test_limit_sets_the_page_size_and_is_kept_in_the_links(accounts_25: MockServer) -> None:
    body = get(accounts_25, "?limit=4&page=2")

    assert [account["id"] for account in body["results"]] == [201, 202, 203, 204]
    assert body["next"] == f"{accounts_25.base_url}user/accounts/?limit=4&page=3"
    assert body["previous"] == f"{accounts_25.base_url}user/accounts/?limit=4"


def test_limit_is_capped_at_100(bookamate_mock: MockServer) -> None:
    bookamate_mock.state.accounts.extend(
        {"id": 200 + n, "country": "Österreich", "year": 1900 + n, "url": f"/at/{1900 + n}/"}
        for n in range(120)
    )

    body = get(bookamate_mock, "?limit=500")

    assert len(body["results"]) == 100
    assert body["next"] == f"{bookamate_mock.base_url}user/accounts/?limit=500&page=2"


def test_a_page_past_the_end_answers_404_invalid_page(accounts_25: MockServer) -> None:
    response = httpx.get(f"{accounts_25.base_url}user/accounts/?page=4", headers=AUTH)

    assert response.status_code == 404
    assert response.json() == {"detail": "Invalid page."}


def test_the_request_log_holds_each_authenticated_request_in_order(
    bookamate_mock: MockServer,
) -> None:
    httpx.get(f"{bookamate_mock.base_url}user/accounts/?limit=5", headers=AUTH)
    httpx.get(f"{bookamate_mock.base_url}at/2026/user/settings/", headers=AUTH)
    httpx.get(f"{bookamate_mock.base_url}user/accounts/")  # unauthenticated: not logged

    assert [(r.method, r.path, r.params) for r in bookamate_mock.state.requests] == [
        ("GET", "user/accounts/", {"limit": "5"}),
        ("GET", "at/2026/user/settings/", {}),
    ]


def test_reset_empties_the_request_log(bookamate_mock: MockServer) -> None:
    httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)

    bookamate_mock.state.reset()

    assert bookamate_mock.state.requests == []
