# Web UI addresses

The API doesn't link to the web UI, and the upstream docs don't describe its addresses. These paths are what the maintainer saw in the web UI on 2026-12-04, for an Austrian Account; the client builds links from them (ADR 0013).

Every page lives under the user's Subdomain and one Account:

```text
https://<subdomain>.bookamat.com/<country>/<year>/<page>
```

`<month>` is the month's number without a leading zero (`6`, `11`); `{id}` is the item's id, the same as in the API.

## Pages of a resource

Where the items of a resource are maintained. The client's `web_url()` points at the list page, `item_web_url(id)` at the item page.

| Resource (upstream page) | Web UI | List page | Item page |
| --- | --- | --- | --- |
| Settings (`user`) | Grundeinstellungen | `einstellungen/grundeinstellungen/` | none |
| Cost centres (`cost_centres`) | Kostenstellen | `einstellungen/kostenstellen/` | not recorded |
| Tags (`tags`) | Tags | `einstellungen/tags/` | not recorded |
| Bank accounts (`bank_accounts`) | Zahlungsmittelkonten | `einstellungen/zahlungsmittelkonten/` | `einstellungen/zahlungsmittelkonto/{id}/` |
| Cost accounts (`cost_accounts`) | Steuerkonten | `einstellungen/steuerkonten/` | not recorded |
| Purchase tax accounts (`purchasetax_accounts`) | Umsatzsteuerkonten | `einstellungen/umsatzsteuerkonten/` | not recorded |
| Inventories (`inventories`) | Anlagen | `anlagen/aktuell/` | `anlage/{id}/editieren/` |
| Bookings (`bookings`) | Buchungen | `buchungen/alle-monate/`; one month: `buchungen/<month>/` | `buchung/{id}/editieren/` |
| Inventory attachments (`attachments_inventories`) | Anhänge (Anlagen) | `anlagen/anhaenge/` | not recorded |
| Booking attachments (`attachments_bookings`) | Anhänge (Buchungen) | `buchungen/anhaenge/alle-monate/`; one month: `buchungen/anhaenge/<month>/`; of deleted bookings: `buchungen/anhaenge/geloeschte-buchungen/` | not recorded |
| Open bookings (`bookings`) | Offene Buchungen | `buchungen/offene-buchungen/` | as bookings |
| Deleted bookings (`bookings`) | Gelöschte Buchungen | `buchungen/geloeschte-buchungen/` | as bookings |

Booked, open, deleted and imported bookings share one item page, `buchung/{id}/editieren/`: seen by the maintainer in the web UI on 2027-01-01, for an Austrian Account. An imported booking opens there too, although the API can't change it (`bookings.md`, "Imported bookings can't be changed"). The web UI lists the bookings of one import under `buchungsabfrage/ergebnis/?import=<import>&import_status=4`, seen the same day; no field of a booking gives the import's number (`bookings.txt`, "Felder"; `live/latest/bookings/reads.json`).

Accounts (`/user/accounts/`) have no page recorded outside `<country>/<year>/`.

## Pages of an Account

| Web UI | Path |
| --- | --- |
| Dashboard | `dashboard/` |
| Monate | `monate/` |
| Saldenliste | `saldenliste/` |

## Evaluations per month

Totals per item of a resource, for the whole year or one month. The client doesn't link to them yet.

| Web UI | Whole year | One month |
| --- | --- | --- |
| Zahlungsmittelkonten | `zahlungsmittelkonten/alle-monate/` | `zahlungsmittelkonten/<month>/` |
| Steuerkonten | `steuerkonten/alle-monate/` | `steuerkonten/<month>/` |
| Kostenstellen | `kostenstellen/alle-monate/` | `kostenstellen/<month>/` |
| Tags | `tags/alle-monate/` | `tags/<month>/` |

## Reports

The pages of the tax reports, as the maintainer saw them on 2026-12-27. A quarter is given as its first and last month (`1/3/`). The client doesn't link to them yet.

| Web UI | Whole year | Quarter or month | In the API |
| --- | --- | --- | --- |
| UVA (U30) | `report/umsatzsteuer/alle-monate/` | quarter: `report/umsatzsteuer/1/3/`; single month: not available | yes |
| U1 | `report/u1/` | none | yes |
| ZM (U13) | not available | quarter: `report/zusammenfassende-meldung/1/3/` | yes |
| E1a/E6a | `report/einkommensteuer/e1a/` | none | yes |
| EU-OSS | not recorded | quarter: `report/euoss/1/3/` | no |
| IOSS | not recorded | month: `report/ioss/5` | no |
| EU-KU | not recorded | quarter: `report/euku/7/9/` | no |
| Kammerumlage | `report/kammerumlage/alle-monate/` | quarter: `report/kammerumlage/1/3/` | no |
