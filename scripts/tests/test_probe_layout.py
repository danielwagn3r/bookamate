"""The layout of a recorded probe: one folder per page, its answers split by purpose.

The samples follow what ``probe_api.py`` records (shapes only, no values); the split
must keep every part of them, in exactly one of the three files.
"""

import json

from probe_layout import FILES, merge_page, split_page

from ._samples import PAGE


def test_split_and_merge_give_back_the_page() -> None:
    assert merge_page(split_page(PAGE)) == PAGE


def test_reads_hold_each_get_answer_writes_the_write_schemas() -> None:
    parts = split_page(PAGE)

    assert set(parts) == set(FILES)
    assert parts["reads"] == {
        "/preferences/tags/": {
            "status": 200,
            "body": {"object": {"count": "integer", "results": {"list": {"object": {}}}}},
        },
        "/configuration/costaccounts/{id}/": {"status": 404, "body": {"detail": "Not found."}},
    }
    assert parts["writes"] == {
        "/preferences/tags/": {
            "POST": {"name": {"type": "string", "required": True, "max_length": 40}}
        }
    }


def test_http_holds_the_rest_and_nothing_twice() -> None:
    parts = split_page(PAGE)

    http = json.dumps(parts["http"])
    assert '"actions"' not in http
    assert '"results"' not in http
    assert parts["http"]["/preferences/tags/{id}/"] == {
        "skipped": "its list answered GET 200 without entries"
    }
    assert parts["http"]["/preferences/tags/"]["GET"] == {
        "headers": {"allow": "GET, POST, HEAD, OPTIONS"}
    }
