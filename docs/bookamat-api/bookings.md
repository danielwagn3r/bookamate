# Bookings: our notes

Notes on the upstream page `upstream/latest/bookings.txt` (Buchungen). Upstream is the reference; this file records where the live API differs from it, and what it shows where upstream says nothing. The client covers the four lists, the detail and the tag assignments (`client.account(...).bookings`, `.booking_tags`); the MCP server reads them with `list_bookings` and `get_booking`.

Behaviour that applies to every resource (trailing slash, `OPTIONS`, `Content-Type`) is in [`basics.md`](basics.md).

## List

- **Verified:** 2026-12-04, run by the maintainer via VS Code REST Client, `GET /api/v1/at/2026/bookings/` with valid credentials and no query parameters; a package with more bookings than one page holds. Only the structure is recorded here, no values from the response.

### Pagination: page numbers, 10 per page

- **Upstream:** `basics.txt`, "Pagination": lists answer `count`, `next`, `previous`, `results`; the `limit` query parameter sets the page size, at most 100. Since 2026-12-21 it also documents 10 results per page by default and the `page` parameter, counted from 1 (`?limit=50&page=2`), as seen live below.
- **Live:** without parameters a page holds 10 results. `next` is an absolute URL with a page number, `https://www.bookamat.com/api/v1/at/2026/bookings/?page=2`; `previous` is `null` on the first page. On page 2, `previous` is the list URL without `page` (`https://www.bookamat.com/api/v1/at/2026/bookings/`); on later pages it carries `page=<n-1>`. On the last page (`?page=9` of 81 bookings), `next` is `null`. This is Django REST Framework's `PageNumberPagination`: a link to page 1 leaves `page` out.
- **Verified (pages 2 and 9):** 2026-12-05, run by the maintainer via VS Code REST Client, `GET /api/v1/at/2026/bookings/?page=2` and `?page=9`, valid credentials, no other query parameters; `count`, `next` and `previous` only.
- **`limit` with `page`:** both combine, as documented, and the links keep `limit`: on `?limit=2&page=2`, `next` ends in `?limit=2&page=3` and `previous` in `?limit=2`.
- **A page past the end:** `?page=9999` answers `404` with `{"detail": "Invalid page."}`, not an empty list; neither `bookings.txt` nor `basics.txt` says so.
- **Verified (`limit` with `page`, a page past the end):** 2026-12-31, run by the maintainer via the REST Client (`http/bookings.http`), on `/at/2026/`; links and error only.
- **Reading:** a client can follow `next` and `previous` as they come; the page number of a link is its `page` parameter, or 1 without one.
- **Reported upstream:** #32, section 6; resolved on 2026-12-21.

### Default ordering

- **Upstream:** "Sortierung": `ordering` with `id`, `title`, `date`, `date_invoice`, `date_delivery`, `create_date`, `update_date`. Since 2026-12-21 it gives the default: `"date", "title", Belegnummer` (the document number, which isn't an `ordering` field).
- **Live:** without `ordering`, results come by `date`, ascending. Bookings on the same `date` come by `title`, as documented, in neither `id` nor `document_number` order; a title starting with a lowercase letter came before one with a later uppercase letter, so case is ignored. The document number as the last key isn't checked (no two bookings with the same date and title). Pass `ordering` (e.g. `date,id`) wherever the order matters, such as across pages: only booked bookings (status `"1"`) have a document number, so others with the same date and title have no documented order.
- **Verified (`title`):** 2026-12-31, run by the maintainer via the REST Client (`http/bookings.http`), the first page of `/at/2026/`, three dates with two bookings each; order only.
- **Descending:** `basics.txt`, "Filter, Sortierung", documents a minus before the field (`?ordering=-date`); it did so before 2026-12-21 as well, and `inventories.txt` now uses one as its default (`"-date_purchase"`). Not verified live. The client and the MCP tools offer ascending fields only.
- **In `bookamate-mock`:** without `ordering`, by `date`, `title` and `document_number`, as upstream documents. Titles sort ignoring case, as live. Assumed: other text (e.g. a tag's name) does too, and umlauts come last. The number is compared as text (`1-10` before `1-9`), an assumption: upstream doesn't say how it sorts. `ordering=document_number` and a descending field answer `501` (not mocked).
- **Reported upstream:** #32, section 6; resolved on 2026-12-21.

### Invalid filter values: 400

- **Upstream:** `bookings.txt`, "Filter", gives each filter's format, but neither it nor `basics.txt` says what an invalid value answers.
- **Live:** `?date_from=abc` answers `400` with `{"date_from": ["Enter a valid date."]}`, in the shape `basics.txt`, "Fehlermeldungen", documents.
- **Verified:** 2026-12-31, run by the maintainer via the REST Client (`http/bookings.http`), on `/at/2026/`. Only for a date.
- **In `bookamate-mock`:** every date filter answers so, on inventories too, for anything that isn't an existing day as `YYYY-MM-DD`; beyond `date_from` with `abc`, that is an assumption.

### Field formats

As upstream documents them, unless noted:

- Key order differs from upstream's example; irrelevant for JSON.
- `create_date`, `update_date`: ISO 8601 with microseconds and without a time zone, `YYYY-MM-DDTHH:MM:SS.ffffff`. Upstream's examples had no fraction (`2015-01-01T11:00:00`); since 2026-12-21 `basics.txt`, "Felder", gives `YYYY-MM-DDThh:mm:ss.ffffff` and the examples carry microseconds. Neither says which time zone is meant, so the client keeps them naive (`LocalDateTime`), and the MCP tools' output schema describes them with a pattern instead of `format: "date-time"`, which RFC 3339 defines with a time zone (#80).
- `date`, `date_invoice`, `date_delivery`: `YYYY-MM-DD`; `date_invoice`, `date_delivery`, `date_order` and `costcentre` can be `null`.
- `vatin`, `country`, `description`, `country_dep`, `country_rec`: `""` when not set, not `null`. Either of `vatin` and `country` can be `""` while the other is set.
- `description`: line breaks are `\r\n`.
- Amounts (`amount`, `amount_after_tax`, `tax_value`, the `deductibility_*` fields): strings with two decimals; they can be negative (credit notes, refunds), with `tax_value` and the computed values negative as well.
- `amount_after_tax` equals `amount` with a non-zero `tax_value` for purchase tax accounts of the reverse-charge kind ("IG Erwerb von Leistungen", "Drittland Erwerb von Leistungen"): the tax is owed by the recipient and not contained in the gross amount.
- `bankaccount`, `costaccount`, `purchasetaxaccount`: `{id, name}`; `attachments`: `{id, name, size}` with `size` in bytes; `tags`: an empty list when none.
- **Reported upstream:** the timestamp examples, #32, section 6; resolved on 2026-12-21.

### Imported bookings: amounts without accounts (Deviation)

No longer a deviation: since 2026-12-21, "Liste der importierten Buchungen" documents that `costaccount` and `purchasetaxaccount` are `null` while an imported amount has no account, and that `group` can then be `""`. The heading keeps its name for the links to it.

- **Upstream before 2026-12-21:** "Felder (amounts)": `group` is `"1"` or `"2"`; `costaccount` and `purchasetaxaccount` are objects (`{id, name}`); none is marked optional.
- **Live:** in `/bookings/imported/`, an amount has `costaccount: null`, `purchasetaxaccount: null` and `group: ""`. An imported booking isn't assigned yet; `bankaccount` is set.
- **Verified:** 2026-12-04, run by the maintainer via `scripts/probe_api.py`, `GET /api/v1/at/2026/bookings/imported/` with valid credentials; shapes only (`live/2026-12-04T205614Z/bookings.json`).
- **In the client:** `Amount.costaccount` and `purchasetaxaccount` are `Reference | None`, `group` is `AmountGroup | ""` (#80).
- **In `bookamate-mock`:** the imported booking's amount answers the same.
- **Reported upstream:** #32, section 4; resolved on 2026-12-21.

### Imported bookings can't be changed

- **Upstream since 2026-11-30:** "Importierte Buchungen (Status "4") können nicht mehr geändert werden, es wird der Statuscode 405 zurückgegeben" (`changelog.txt`; `bookings.txt`, "Buchung ändern"). To book an import, add a new booking and optionally delete the import.
- **Until 2026-12-21**, `bookings.txt`, "Liste der importierten Buchungen", contradicted this: changing an imported booking turned it into a regular or open one. That remark is gone.
- **Not verified live:** no write has been sent. `OPTIONS` on `/bookings/{id}/` lists `PUT` for any id, so it can't tell an imported booking apart.
- **In the MCP server:** `list_bookings` and `get_booking` say of status `"4"` that it can't be changed, only booked by adding a new booking.

## Tag assignments (`/bookings/tags/`)

- **Upstream:** `tags_bookings.txt`: `ordering` by `id`, `booking`, `tag`, `name`; default `"id"` since 2026-12-21.
- **Live:** list and detail answer `id`, `booking`, `tag`, `name`, as upstream documents; a booking's own `tags` hold `id`, `tag`, `name`.
- **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py`, GET on `/bookings/tags/`, `/bookings/tags/{id}/` and `/bookings/`; shapes only (`live/2026-12-05T193050Z/tags_bookings/reads.json`, `bookings/reads.json`).
- **Order without `ordering`:** `id`, as upstream documents since 2026-12-21 and as `bookamate-mock` orders; not verified live, since the probe records shapes only.

## Write schema from OPTIONS

- **Verified:** 2026-12-04, run by the maintainer via VS Code REST Client, `OPTIONS /api/v1/at/2026/bookings/` with valid credentials; the response holds no booking data. It shows `POST` only; `PUT` and `PATCH` belong to the detail URL (`/bookings/{id}/`), not yet requested.
- **Matches upstream** ("Buchung hinzufügen"):
  - Required: `title`, `amounts`; per amount `bankaccount`, `costaccount`, `purchasetaxaccount`, `amount`, `tax_percent`, `deductibility_tax_percent`, `deductibility_amount_percent`. `date` is optional (an open booking).
  - Lengths: `title` 50, `vatin` 20, `description` 500.
  - Read-only: `id`, `status`, `document_number`, `create_date`, `update_date`; per amount `group` (set by the cost account), `amount_after_tax`, `tax_value`, `deductibility_tax_value`, `deductibility_amount_value`.
- **Beyond upstream:**

  | Field | Upstream | OPTIONS |
  | --- | --- | --- |
  | `amount` and the computed amounts | "Dezimalzahl" | `decimal`, `max_digits 9`, `decimal_places 2`: at most 9 999 999.99 |
  | `tax_percent`, `deductibility_tax_percent` | `"0.00"` ... `"100.00"` | `decimal`, `max_digits 5`, `decimal_places 2`; the range doesn't show (a validator) |
  | `deductibility_amount_percent` | `"0.00"` ... `"100.00"` | `decimal`, `max_digits 9`, `decimal_places 2`, unlike the other two percentages |
  | `country` | `basics.txt`, "Länder": the EU countries with `GB` "Vereinigtes Königreich (EU)", plus `IS`, `JP`, `CA`, `LI` for purchase tax refunds from third countries | `choice` with about 150 countries worldwide, including `AT`, `CH`, `US`, and both `GB` "Vereinigtes Königreich (EU)" and `XU` "Vereinigtes Königreich" |
  | `country_dep`, `country_rec` | EU countries and `AT` | the same worldwide list as `country`. Whether a `POST` rejects a non-EU value isn't visible here |
  | `tags` | set through their own endpoint (`tags_bookings.txt`) | `read_only` on the booking: a `POST` can't set tags |
  | `costcentre`, `bankaccount`, `costaccount`, `purchasetaxaccount`, `foreign_business_base` | an id, "Ganzzahl" | `"type": "field"`, DRF's generic type for related fields; the id itself isn't described |
  | Max. 10 amounts per booking | stated | not visible (a validator) |

- **Detail URL:** the probe of 2026-12-05 recorded `OPTIONS` on `/bookings/{id}/` and `/bookings/{id}/restore/`; both write schemas carry the same worldwide country lists (`live/2026-12-05T193050Z/bookings/writes.json`, unchanged on 2026-12-26).
- **Open:** whether a `POST` rejects values outside upstream's country lists; the choices in `OPTIONS` don't show it.
- **Reported upstream:** #32, section 6.

## Restore (`/bookings/{id}/restore/`)

- **Upstream:** "Buchung wiederherstellen": `POST`, named only by the HTML's method badge, which the mirrored text drops; no request body documented. The response is the restored booking.
- **Live:** `OPTIONS` answers `Allow: POST, OPTIONS`, `HEAD` `405`, `GET` `405`; the `POST` schema is the full booking write schema, as on `/bookings/` (the same country lists included).
- **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py` (`live/2026-12-05T193050Z/bookings/`), and 2026-12-09, run by the maintainer via VS Code REST Client, `OPTIONS` only.
- **Open:** whether a `POST` takes an empty body; the schema is likely the serializer's, not a required body.
- **Reported upstream:** #32, section 6.
