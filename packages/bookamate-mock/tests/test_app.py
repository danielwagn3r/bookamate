"""Behaviour shared by every mocked and unmocked endpoint."""

import httpx

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}


def test_rejects_requests_without_api_key(bookamate_mock: MockServer) -> None:
    response = httpx.get(f"{bookamate_mock.base_url}at/2026/bookings/")

    assert response.status_code == 403
    assert response.json() == {"detail": "Anmeldedaten fehlen."}


def test_rejects_malformed_api_key(bookamate_mock: MockServer) -> None:
    response = httpx.get(
        f"{bookamate_mock.base_url}at/2026/bookings/", headers={"Authorization": "Bearer x"}
    )

    assert response.status_code == 403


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
