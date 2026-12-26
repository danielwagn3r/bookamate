# Reports: our notes

Notes on the upstream page `upstream/latest/reports.txt` (Reports), new in the upstream change of 2026-12-21. Upstream is the reference; this file records what the live API shows where upstream is unclear or says nothing. Neither the client nor the MCP server reads reports yet (`impact.md`).

## Endpoints

- **Upstream:** four reports, GET only, each a single object without pagination: `/reports/uva/` (Umsatzsteuervoranmeldung), `/reports/u1/` (Umsatzsteuererklärung), `/reports/zm/` (Zusammenfassende Meldung), `/reports/e1a/` (Einkommensteuererklärung). UVA and ZM take `month` (`1`–`12`) or `quarter` (`1`–`4`), not both; without either the whole year. E1a is always the whole year and filters by `costcentre` or `tag`. Figures a year package doesn't have are left out of the response ("Nur bei den Jahrespaketen 2020 und 2021", "… 2025 und 2026"); all others are sent, also when `"0.00"`.
- **Live:** `/reports/uva/` and `/reports/zm/` answer `Allow: GET, HEAD, OPTIONS`. The UVA has the 41 keys of upstream's example, `date_from` and `date_until` as dates and every figure a decimal string with two places. The ZM has `date_from`, `date_until` and `results`, a list (empty in the probed package, so its entries aren't seen live).
- **Verified:** 2026-12-26, run by the maintainer via `scripts/probe_api.py`, GET, HEAD and OPTIONS on `/reports/uva/` and `/reports/zm/` without query parameters; shapes only (`live/2026-12-26T202758Z/reports/`).
- **Not probed:** `/reports/u1/` and `/reports/e1a/`. `probe_api.py` read the documented paths with a pattern that took letters only (`PATH_LINE`), so it skipped a path with a digit. It takes digits now; the next probe covers both.
- **Open:** the ZM's entries (`vatin`, `amount` in whole euros as a string, `service`, `purchasetax_account`); the error bodies for `month` and `quarter`; how a report answers for a year package without the figures noted per package.
