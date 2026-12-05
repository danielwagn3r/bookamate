# Bookings: our notes

Notes on the upstream page `upstream/latest/bookings.txt` (Buchungen). Upstream is the reference; this file records where the live API differs from it, and what it shows where upstream says nothing. The client covers the four lists, the detail and the tag assignments (`client.account(...).bookings`, `.booking_tags`); the MCP server reads them with `list_bookings` and `get_booking`.

Behaviour that applies to every resource (trailing slash, `OPTIONS`, `Content-Type`) is in [`basics.md`](basics.md).

## List

- **Verified:** 2026-12-04, run by the maintainer via VS Code REST Client, `GET /api/v1/at/2026/bookings/` with valid credentials and no query parameters; a package with more bookings than one page holds. Only the structure is recorded here, no values from the response.

### Pagination: page numbers, 10 per page

- **Upstream:** `basics.txt`, "Pagination": lists answer `count`, `next`, `previous`, `results`; the `limit` query parameter sets the page size, at most 100. No default page size, no parameter for the page itself.
- **Live:** without parameters a page holds 10 results. `next` is an absolute URL with a page number, `https://www.bookamat.com/api/v1/at/2026/bookings/?page=2`; `previous` is `null` on the first page. On page 2, `previous` is the list URL without `page` (`https://www.bookamat.com/api/v1/at/2026/bookings/`); on later pages it carries `page=<n-1>`. On the last page (`?page=9` of 81 bookings), `next` is `null`. This is Django REST Framework's `PageNumberPagination`: a link to page 1 leaves `page` out.
- **Verified (pages 2 and 9):** 2026-12-05, run by the maintainer via VS Code REST Client, `GET /api/v1/at/2026/bookings/?page=2` and `?page=9`, valid credentials, no other query parameters; `count`, `next` and `previous` only.
- **Reading:** a client can follow `next` and `previous` as they come; the page number of a link is its `page` parameter, or 1 without one.
- **Open:** whether `limit` and `page` combine (`?limit=100&page=2`) and whether `limit` is carried into `next` and `previous`, and what a page past the end answers.

### Default ordering

- **Upstream:** "Sortierung": `ordering` with `id`, `title`, `date`, `date_invoice`, `date_delivery`, `create_date`, `update_date`; no default.
- **Live:** without `ordering`, results come by `date`, ascending. Bookings on the same `date` are in neither `id` nor `document_number` order, so the order among them is unspecified. Pass `ordering` (e.g. `date,id`) wherever the order matters, such as across pages.
- **Open:** whether `ordering` takes a descending field (`-date`), as Django REST Framework's `OrderingFilter` does. Upstream doesn't document it, so the client and the MCP tool offer ascending fields only.

### Field formats

As upstream documents them, unless noted:

- Key order differs from upstream's example; irrelevant for JSON.
- `create_date`, `update_date`: ISO 8601 with microseconds and without a time zone, `YYYY-MM-DDTHH:MM:SS.ffffff`. Upstream's examples have no fraction (`2015-01-01T11:00:00`). Neither says which time zone is meant, so the client keeps them naive (`LocalDateTime`), and the MCP tools' output schema describes them with a pattern instead of `format: "date-time"`, which RFC 3339 defines with a time zone (#80).
- `date`, `date_invoice`, `date_delivery`: `YYYY-MM-DD`; `date_order` and `costcentre` can be `null`.
- `vatin`, `country`, `description`, `country_dep`, `country_rec`: `""` when not set, not `null`. `country` can be `""` while `vatin` is set.
- `description`: line breaks are `\r\n`.
- Amounts (`amount`, `amount_after_tax`, `tax_value`, the `deductibility_*` fields): strings with two decimals; they can be negative (credit notes, refunds), with `tax_value` and the computed values negative as well.
- `amount_after_tax` equals `amount` with a non-zero `tax_value` for purchase tax accounts of the reverse-charge kind ("IG Erwerb von Leistungen", "Drittland Erwerb von Leistungen"): the tax is owed by the recipient and not contained in the gross amount.
- `bankaccount`, `costaccount`, `purchasetaxaccount`: `{id, name}`; `attachments`: `{id, name, size}` with `size` in bytes; `tags`: an empty list when none.

### Imported bookings: amounts without accounts (Deviation)

- **Upstream:** "Felder (amounts)": `group` is `"1"` or `"2"`; `costaccount` and `purchasetaxaccount` are objects (`{id, name}`); none is marked optional.
- **Live:** in `/bookings/imported/`, an amount has `costaccount: null`, `purchasetaxaccount: null` and `group: ""`. An imported booking isn't assigned yet; `bankaccount` is set.
- **Verified:** 2026-12-04, run by the maintainer via `scripts/probe_api.py`, `GET /api/v1/at/2026/bookings/imported/` with valid credentials; shapes only (`live/2026-12-04T205614Z/bookings.json`).
- **In the client:** `Amount.costaccount` and `purchasetaxaccount` are `Reference | None`, `group` is `AmountGroup | ""` (#80).
- **In `bookamate-mock`:** the imported booking's amount answers the same.

## Tag assignments (`/bookings/tags/`)

- **Upstream:** `tags_bookings.txt`: `ordering` by `id`, `booking`, `tag`, `name`; no default.
- **Live:** list and detail answer `id`, `booking`, `tag`, `name`, as upstream documents; a booking's own `tags` hold `id`, `tag`, `name`.
- **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py`, GET on `/bookings/tags/`, `/bookings/tags/{id}/` and `/bookings/`; shapes only (`live/2026-12-05T193050Z/tags_bookings/reads.json`, `bookings/reads.json`).
- **Open:** the order without `ordering`. The probe records shapes only, so it doesn't show. `bookamate-mock` orders by `id`, an assumption.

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

- **Open:** whether bookamat enforces the upstream country lists on `POST` beyond the choices; what the detail URL's `OPTIONS` shows for `PUT` and `PATCH`.
