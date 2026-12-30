# Reports: our notes

Notes on the upstream page `upstream/latest/reports.txt` (Reports), new in the upstream change of 2026-12-21. Upstream is the reference; this file records what the live API shows where upstream is unclear or says nothing. The client reads them with `client.account(...).reports`; the MCP server with `get_uva_report`, `get_u1_report`, `get_zm_report` and `get_e1a_report`.

## Endpoints

- **Upstream:** four reports, GET only, each a single object without pagination: `/reports/uva/` (Umsatzsteuervoranmeldung), `/reports/u1/` (Umsatzsteuererklärung), `/reports/zm/` (Zusammenfassende Meldung), `/reports/e1a/` (Einkommensteuererklärung). UVA and ZM take `month` (`1`–`12`) or `quarter` (`1`–`4`), not both; without either the whole year. E1a is always the whole year and filters by `costcentre` or `tag`. Figures a year package doesn't have are left out of the response ("Nur bei den Jahrespaketen 2020 und 2021", "… 2025 und 2026"); all others are sent, also when `"0.00"`.
- **Live:** all four answer `Allow: GET, HEAD, OPTIONS` and `200` with the keys of upstream's example: UVA 41, U1 43, E1a 44. `date_from` and `date_until` are dates and the figures decimal strings with two places. U1's `chambercontribution` is a boolean, as documented. E1a's `costcentre` and `tag` are `null` without a filter. The ZM has `date_from`, `date_until` and `results`, a list (empty in the probed package; see "Entries of the ZM").
- **Verified:** 2026-12-26, run by the maintainer via `scripts/probe_api.py`, GET, HEAD and OPTIONS on the four paths without query parameters; shapes only (`live/2026-12-26T205308Z/reports/`). An earlier run that day (`live/2026-12-26T202758Z/`) skipped `/reports/u1/` and `/reports/e1a/`: `probe_api.py`'s path pattern took letters only.
- **Open:** nothing about the paths; for what the first probe left open, see the sections below.

## Periods and filters

- **Upstream:** one error message each for `month` with `quarter`, an invalid `month`, an invalid `quarter`, `costcentre` with `tag`, and a `costcentre` or `tag` that doesn't exist ("Fehlermeldungen"). It doesn't give the status or the body's shape there; `basics.txt`, "Fehlermeldungen", has `400` with a body keyed by field name.
- **Live:** as documented, each message in a list under its field:
  - `?quarter=1`: `200`; `date_from` and `date_until` are the quarter's first and last day.
  - `?month=1&quarter=1`: `400`, `{"month": ["Use either month or quarter, not both."]}`
  - `?month=13`: `400`, `{"month": ["\"13\" is not a valid month (1-12)."]}`
  - `?quarter=5`: `400`, `{"quarter": ["\"5\" is not a valid quarter (1-4)."]}`
  - `?costcentre=1&tag=1`: `400`, `{"costcentre": ["Use either costcentre or tag, not both."]}`, although neither exists.
  - `?costcentre=1`: `400`, `{"costcentre": ["Invalid pk \"1\" - object does not exist."]}`; the same for `tag`, and also for a tag that isn't a number (`?tag=<name>`).
  - `?costcentre=<id>`: `200`, `costcentre` the id as an integer, `tag` `null`. Before the maintainer ticked the cost centre's checkbox for use as a filter in the web UI (Einstellungen, Kostenstellen), the same id got the `400` for one that doesn't exist.
  - `?tag=<id>`: `200`, `tag` the id as an integer, `costcentre` `null`. Tags need the same checkbox (Einstellungen, Tags).
- **Verified:** 2026-12-27, run by the maintainer via the REST Client (`http/reports.http`), UVA and E1a of `/at/2026/`; name replaced. The `200` with a cost centre and with a tag: 2026-12-30, the same way; ids replaced.
- **Open:** how to see over the API which cost centres and tags are activated. Neither `reports.txt`, `cost_centres.txt`, `tags.txt` nor `basics.txt` says so.

## Figures per year package

- **Upstream:** a figure the year package doesn't have is left out of the response, not sent as `null` or `"0.00"`; each such field names its years ("Anmerkung").
- **Live:** `/at/2024/` answers UVA without `index_124`, `index_124_tax`, `index_125` and `index_125_tax` (from 2026 on), and E1a without `index_9344` and `index_9345` (2025 and 2026 only). Every other documented figure is there, except the UVA's `index_009` and `index_010` with their `_tax` (2020 and 2021 only), as documented. Without a period, the UVA covers the whole year.
- **Verified:** 2026-12-27, run by the maintainer via the REST Client (`http/reports.http`).

## Entries of the ZM

- **Upstream:** one entry per VAT number and kind, with `vatin`, `amount` (whole euros), `service` and `purchasetax_account`.
- **Live:** as documented: `amount` is a string without decimals (`"1235"`), `service` a boolean, `purchasetax_account` an integer. Seen for services (`"service": true`) only.
- **Verified:** 2026-12-27, run by the maintainer via the REST Client (`http/reports.http`), ZM of `/at/2024/`; amount replaced.
