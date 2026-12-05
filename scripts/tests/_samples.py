"""A sample page of a probe, as ``probe_api.py`` records it: shapes only, no values."""

from typing import Any

# The shape of one page as probe_api.py recorded it before the split: a list path
# with GET, HEAD and OPTIONS (write schema included), an item path, a skipped path.
PAGE: dict[str, Any] = {
    "/preferences/tags/": {
        "OPTIONS": {
            "status": 200,
            "headers": {"allow": "GET, POST, HEAD, OPTIONS", "content-type": "application/json"},
            "body": {
                "name": "Tag List",
                "description": "",
                "renders": ["application/json"],
                "parses": ["application/json"],
                "actions": {
                    "POST": {"name": {"type": "string", "required": True, "max_length": 40}}
                },
            },
        },
        "HEAD": {"status": 200, "headers": {"allow": "GET, POST, HEAD, OPTIONS"}},
        "GET": {
            "status": 200,
            "headers": {"allow": "GET, POST, HEAD, OPTIONS"},
            "body": {"object": {"count": "integer", "results": {"list": {"object": {}}}}},
        },
    },
    "/preferences/tags/{id}/": {"skipped": "its list answered GET 200 without entries"},
    "/configuration/costaccounts/{id}/": {
        "OPTIONS": {"status": 200, "headers": {}, "body": {"name": "Detail"}},
        "HEAD": {"status": 404, "headers": {}},
        "GET": {"status": 404, "headers": {}, "body": {"detail": "Not found."}},
    },
}
