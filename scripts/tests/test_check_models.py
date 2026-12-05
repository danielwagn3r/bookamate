"""``check_models.py`` reads a probe in the split layout."""

from pathlib import Path
from typing import Any

from check_models import load_probe
from probe_api import page_files, write_folder

from ._samples import PAGE


def test_the_probe_reads_as_every_path_with_its_answers(tmp_path: Path) -> None:
    other: dict[str, Any] = {
        "/user/accounts/": {"GET": {"status": 200, "headers": {}, "body": "integer"}}
    }
    folder = write_folder(tmp_path, "probe", page_files({"tags": PAGE, "user": other}))

    assert load_probe(folder) == PAGE | other
