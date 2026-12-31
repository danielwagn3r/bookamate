"""``check_models.py`` reads a probe in the split layout."""

import sys
from pathlib import Path
from typing import Any

import pytest
from check_models import load_probe, main
from fetch_api_docs import write_folder
from probe_api import page_files

from ._samples import PAGE


def test_the_probe_reads_as_every_path_with_its_answers(tmp_path: Path) -> None:
    other: dict[str, Any] = {
        "/user/accounts/": {"GET": {"status": 200, "headers": {}, "body": "integer"}}
    }
    folder = write_folder(tmp_path, "probe", page_files({"tags": PAGE, "user": other}))

    assert load_probe(folder) == PAGE | other


# A booking attachment's write schema and item shape, as the maintainer's probe of
# 2026-12-05 recorded them (live/latest/attachments_bookings/), labels left out:
# ``file`` is writable, and no GET answer sends it.
ATTACHMENT_WRITES = {
    "POST": {
        "id": {"type": "integer", "required": False, "read_only": True},
        "booking": {"type": "field", "required": True, "read_only": False},
        "name": {"type": "string", "required": True, "read_only": False, "max_length": 50},
        "size": {"type": "integer", "required": False, "read_only": True},
        "file": {"type": "field", "required": True, "read_only": False},
    }
}
ATTACHMENT = {"id": "integer", "booking": "integer", "name": "string", "size": "integer"}

LACKS_FILE = "  OPTIONS lists 'file' (field, writable); the model lacks it"
WRITE_ONLY_FILE = "  write-only per OPTIONS and GET: 'file'"


def attachments_page(items: dict[str, Any] | None) -> dict[str, Any]:
    """``/bookings/attachments/`` with ``items`` as each list item's shape, None for none."""
    return {
        "/bookings/attachments/": {
            "OPTIONS": {"status": 200, "headers": {}, "body": {"actions": ATTACHMENT_WRITES}},
            "GET": {
                "status": 200,
                "headers": {},
                "body": {"object": {"count": "integer", "results": {"list": items}}},
            },
        }
    }


def check_booking_attachments(
    tmp_path: Path,
    page: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> tuple[int, list[str]]:
    """Run check_models.py on a probe of the booking attachments page alone.

    Its exit code and every line it reports; the other resources have nothing to
    compare.
    """
    folder = write_folder(tmp_path, "probe", page_files({"attachments_bookings": page}))
    monkeypatch.setattr(sys, "argv", ["check_models.py", "--probe", str(folder)])
    code = main()
    return code, capsys.readouterr().out.splitlines()


def test_a_writable_field_no_get_answer_sends_is_write_only_not_a_difference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, report = check_booking_attachments(
        tmp_path, attachments_page({"object": ATTACHMENT}), monkeypatch, capsys
    )

    assert "/bookings/attachments/ (BookingAttachment): matches" in report
    assert WRITE_ONLY_FILE in report
    assert LACKS_FILE not in report
    assert code == 0


def test_without_get_answers_a_writable_field_the_model_lacks_is_still_a_difference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # An empty list, as probe_api.py records it: nothing shows that ``file`` is
    # write-only rather than missing from the model.
    code, report = check_booking_attachments(tmp_path, attachments_page(None), monkeypatch, capsys)

    assert LACKS_FILE in report
    assert WRITE_ONLY_FILE not in report
    assert code == 1


def test_a_field_some_get_answer_sends_is_compared_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The detail answer sends ``file``: not write-only, so the model lacks it.
    page = attachments_page({"object": ATTACHMENT})
    page["/bookings/attachments/{id}/"] = {
        "GET": {"status": 200, "headers": {}, "body": {"object": ATTACHMENT | {"file": "string"}}}
    }

    code, report = check_booking_attachments(tmp_path, page, monkeypatch, capsys)

    assert LACKS_FILE in report
    assert WRITE_ONLY_FILE not in report
    assert code == 1


def test_a_report_is_compared_as_a_single_object(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A ZM as the maintainer's probe of 2026-12-26 recorded it, plus a field the model lacks.
    shape = {
        "date_from": "string (date)",
        "date_until": "string (date)",
        "results": {"list": None},
        "corrected": "boolean",
    }
    page: dict[str, Any] = {
        "/reports/zm/": {"GET": {"status": 200, "headers": {}, "body": {"object": shape}}}
    }
    folder = write_folder(tmp_path, "probe", page_files({"reports": page}))
    monkeypatch.setattr(sys, "argv", ["check_models.py", "--probe", str(folder)])

    code = main()

    report = capsys.readouterr().out
    assert "/reports/zm/ (ZmReport):\n  bookamat sends 'corrected' (boolean)" in report
    assert "/reports/uva/ (UvaReport): not in the probe; not compared" in report
    assert code == 1
