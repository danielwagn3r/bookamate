"""Behaviour shared by every mocked and unmocked endpoint."""

import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer dev:dummy"}])
def test_a_missing_header_and_another_scheme_answer_403_alike(
    bookamate_mock: MockServer, headers: dict[str, str]
) -> None:
    # docs/bookamat-api/basics.md, "Rejected credentials"
    response = httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=headers)

    assert response.status_code == 403
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": "Authentication credentials were not provided."}


def test_unmocked_endpoint_answers_501_and_names_it(bookamate_mock: MockServer) -> None:
    response = httpx.post(f"{bookamate_mock.base_url}at/2026/bookings/", headers=AUTH)

    assert response.status_code == 501
    assert response.json() == {"detail": "not mocked: POST /api/v1/at/2026/bookings/"}


def test_base_url_is_the_api_root(bookamate_mock: MockServer) -> None:
    assert bookamate_mock.base_url.endswith("/api/v1/")


def test_user_accounts_lists_active_packages_without_a_prefix(bookamate_mock: MockServer) -> None:
    response = httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == len(body["results"]) > 1
    assert body["next"] is None
    assert body["previous"] is None
    assert body["results"][0] == {
        "id": 100,
        "country": "Österreich",
        "year": 2026,
        "url": "/at/2026/",
    }


def test_fail_next_answers_the_next_request_with_the_given_error(
    bookamate_mock: MockServer,
) -> None:
    body = {"detail": "Parallel requests are not allowed."}
    bookamate_mock.state.fail_next(429, body, headers={"Retry-After": "2"})

    failed = httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)
    after = httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)

    assert (failed.status_code, failed.json(), failed.headers["Retry-After"]) == (429, body, "2")
    assert after.status_code == 200


def test_reset_drops_an_unused_fail_next(bookamate_mock: MockServer) -> None:
    bookamate_mock.state.fail_next(500, {"detail": "x"})

    bookamate_mock.state.reset()

    response = httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)
    assert response.status_code == 200


def test_fail_next_queues_errors_in_order(bookamate_mock: MockServer) -> None:
    bookamate_mock.state.fail_next(503, {})
    bookamate_mock.state.fail_next(502, {})

    statuses = [
        httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH).status_code
        for _ in range(3)
    ]

    assert statuses == [503, 502, 200]


def test_delay_next_holds_the_next_answer(bookamate_mock: MockServer) -> None:
    bookamate_mock.state.delay_next(0.3)

    started = time.monotonic()
    delayed = httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)
    took = time.monotonic() - started
    started = time.monotonic()
    httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)

    assert delayed.status_code == 200
    assert took >= 0.3
    assert time.monotonic() - started < 0.3


def test_a_request_while_another_of_the_same_user_is_in_flight_answers_429(
    bookamate_mock: MockServer,
) -> None:
    # basics.txt, "Parallele Requests": status, header and body as documented.
    bookamate_mock.state.delay_next(0.5)
    with ThreadPoolExecutor() as pool:
        first = pool.submit(httpx.get, f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)
        time.sleep(0.1)
        second = httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)

    assert first.result().status_code == 200
    assert second.status_code == 429
    assert "Retry-After" in second.headers
    assert second.json() == {
        "detail": "Parallel requests are not allowed. "
        "Please wait for the response of your previous request."
    }


def test_another_users_request_is_not_parallel(bookamate_mock: MockServer) -> None:
    bookamate_mock.state.delay_next(0.5)
    with ThreadPoolExecutor() as pool:
        first = pool.submit(httpx.get, f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)
        time.sleep(0.1)
        other = httpx.get(
            f"{bookamate_mock.base_url}user/accounts/",
            headers={"Authorization": "ApiKey other:dummy"},
        )

    assert (first.result().status_code, other.status_code) == (200, 200)


def test_reset_drops_an_unused_delay(bookamate_mock: MockServer) -> None:
    bookamate_mock.state.delay_next(1.0)

    bookamate_mock.state.reset()

    started = time.monotonic()
    httpx.get(f"{bookamate_mock.base_url}user/accounts/", headers=AUTH)
    assert time.monotonic() - started < 1.0


def test_user_settings_answer_the_upstream_example_for_an_active_package(
    bookamate_mock: MockServer,
) -> None:
    response = httpx.get(f"{bookamate_mock.base_url}at/2025/user/settings/", headers=AUTH)

    assert response.status_code == 200
    body = response.json()
    assert (body["count"], body["next"], body["previous"]) == (1, None, None)
    # user.txt, "Grundeinstellungen"; only the id is synthetic.
    assert body["results"] == [
        {
            "id": 101,
            "group": "1",
            "purchasetax": True,
            "purchasetax_range": "1",
            "accounting_method": "cash",
            "ic_report_range": "1",
            "tax_percent": "20.00",
            "deductibility_tax_percent": "100.00",
            "deductibility_amount_percent": "100.00",
        }
    ]


# 2027 is the year after the newest Account's.
@pytest.mark.parametrize("year", [2019, 2027])
def test_a_year_bookamat_offers_without_an_active_package_answers_403(
    bookamate_mock: MockServer, year: int
) -> None:
    # docs/bookamat-api/basics.md, "Packages without access"
    response = httpx.get(f"{bookamate_mock.base_url}at/{year}/user/settings/", headers=AUTH)

    assert response.status_code == 403
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": "No active package."}


@pytest.mark.parametrize("year", [1980, 2017, 2028])
def test_a_year_bookamat_doesnt_offer_answers_404_not_found(
    bookamate_mock: MockServer, year: int
) -> None:
    # docs/bookamat-api/basics.md, "Packages without access"
    response = httpx.get(f"{bookamate_mock.base_url}at/{year}/user/settings/", headers=AUTH)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": "Not found."}


@pytest.mark.parametrize(
    ("path", "model"),
    [
        # Verified; the other model names are assumptions (docs/bookamat-api/basics.md,
        # "Unknown ids").
        ("at/2026/preferences/tags/", "Tag"),
        ("user/accounts/", "Account"),
        ("at/2026/user/settings/", "Setting"),
        ("at/2026/bookings/", "Booking"),
        ("at/2026/bookings/tags/", "BookingTag"),
        ("at/2026/bookings/attachments/", "BookingAttachment"),
        ("at/2026/inventories/", "Inventory"),
        ("at/2026/inventories/tags/", "InventoryTag"),
        ("at/2026/inventories/attachments/", "InventoryAttachment"),
        ("at/2026/preferences/costcentres/", "CostCentre"),
    ],
)
def test_an_unknown_id_answers_404_naming_the_model(
    bookamate_mock: MockServer, path: str, model: str
) -> None:
    response = httpx.get(f"{bookamate_mock.base_url}{path}999999/", headers=AUTH)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": f"No {model} matches the given query."}
