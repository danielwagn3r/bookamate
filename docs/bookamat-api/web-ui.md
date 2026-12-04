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
| Open bookings (`bookings`) | Offene Buchungen | `buchungen/offene-buchungen/` | not recorded |
| Deleted bookings (`bookings`) | Gelöschte Buchungen | `buchungen/geloeschte-buchungen/` | not recorded |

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
