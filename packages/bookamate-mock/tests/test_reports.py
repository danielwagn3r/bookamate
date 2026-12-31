"""Reports (upstream ``reports.txt``; docs/bookamat-api/reports.md)."""

import httpx
import pytest

from bookamate_mock import MockServer

AUTH = {"Authorization": "ApiKey dev:dummy"}


def get(mock: MockServer, path: str) -> httpx.Response:
    return httpx.get(f"{mock.base_url}{path}", headers=AUTH)


@pytest.mark.parametrize(
    ("path", "error"),
    [
        ("uva/?month=1&quarter=1", {"month": ["Use either month or quarter, not both."]}),
        ("zm/?month=1&quarter=1", {"month": ["Use either month or quarter, not both."]}),
        ("uva/?month=13", {"month": ['"13" is not a valid month (1-12).']}),
        ("zm/?month=0", {"month": ['"0" is not a valid month (1-12).']}),
        ("uva/?quarter=5", {"quarter": ['"5" is not a valid quarter (1-4).']}),
        (
            "e1a/?costcentre=1&tag=1",
            {"costcentre": ["Use either costcentre or tag, not both."]},
        ),
        ("e1a/?costcentre=1", {"costcentre": ['Invalid pk "1" - object does not exist.']}),
        ("e1a/?tag=1", {"tag": ['Invalid pk "1" - object does not exist.']}),
        ("e1a/?tag=Hardware", {"tag": ['Invalid pk "Hardware" - object does not exist.']}),
    ],
)
def test_an_invalid_period_or_filter_answers_the_documented_error(
    bookamate_mock: MockServer, path: str, error: dict[str, list[str]]
) -> None:
    response = get(bookamate_mock, f"at/2026/reports/{path}")

    assert (response.status_code, response.json()) == (400, error)


@pytest.mark.parametrize(
    ("query", "period"),
    [
        ("", ("2024-01-01", "2024-12-31")),
        ("?month=2", ("2024-02-01", "2024-02-29")),
        ("?quarter=4", ("2024-10-01", "2024-12-31")),
    ],
)
@pytest.mark.parametrize("report", ["uva", "zm"])
def test_a_period_changes_only_its_dates(
    bookamate_mock: MockServer, report: str, query: str, period: tuple[str, str]
) -> None:
    whole_year = get(bookamate_mock, f"at/2024/reports/{report}/").json()

    answer = get(bookamate_mock, f"at/2024/reports/{report}/{query}").json()

    assert (answer["date_from"], answer["date_until"]) == period
    assert answer == whole_year | {"date_from": period[0], "date_until": period[1]}


@pytest.mark.parametrize(
    ("report", "figure", "years"),
    [
        ("uva", "index_124", [2026]),
        ("u1", "index_125_tax", [2026]),
        ("e1a", "index_9344", [2025, 2026]),
    ],
)
def test_a_figure_is_left_out_of_the_packages_without_it(
    bookamate_mock: MockServer, report: str, figure: str, years: list[int]
) -> None:
    answers = {
        year: get(bookamate_mock, f"at/{year}/reports/{report}/").json()
        for year in (2024, 2025, 2026)
    }

    assert [year for year, answer in answers.items() if figure in answer] == years


@pytest.mark.parametrize("report", ["uva", "u1", "zm", "e1a"])
def test_a_report_of_a_package_without_access_answers_403(
    bookamate_mock: MockServer, report: str
) -> None:
    response = get(bookamate_mock, f"at/2020/reports/{report}/")

    assert (response.status_code, response.json()) == (403, {"detail": "No active package."})


@pytest.mark.parametrize("path", ["u1/?month=1", "e1a/?quarter=1", "uva/?tag=5684", "zm/?limit=1"])
def test_a_parameter_the_report_does_not_document_answers_501(
    bookamate_mock: MockServer, path: str
) -> None:
    assert get(bookamate_mock, f"at/2026/reports/{path}").status_code == 501
