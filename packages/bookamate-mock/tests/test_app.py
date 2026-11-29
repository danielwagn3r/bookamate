"""Behaviour shared by every mocked and unmocked endpoint."""

import httpx

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}


def test_rejects_requests_without_api_key(bookamate_mock: MockServer) -> None:
    response = httpx.get(f"{bookamate_mock.base_url}at/2026/bookings/")

    assert response.status_code == 401


def test_rejects_malformed_api_key(bookamate_mock: MockServer) -> None:
    response = httpx.get(
        f"{bookamate_mock.base_url}at/2026/bookings/", headers={"Authorization": "Bearer x"}
    )

    assert response.status_code == 401


def test_unmocked_endpoint_answers_501_and_names_it(bookamate_mock: MockServer) -> None:
    response = httpx.post(f"{bookamate_mock.base_url}at/2026/bookings/", headers=AUTH)

    assert response.status_code == 501
    assert response.json() == {"detail": "not mocked: POST /api/v1/at/2026/bookings/"}


def test_base_url_is_the_api_root(bookamate_mock: MockServer) -> None:
    assert bookamate_mock.base_url.endswith("/api/v1/")
