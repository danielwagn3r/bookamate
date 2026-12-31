# Configuration and preferences: our notes

Notes on the upstream pages for configuration: `user.txt` ("Freibeträge"), `configuration.txt` (predefined cost and purchase tax accounts, depreciation types) and the preference pages `bank_accounts.txt`, `cost_accounts.txt`, `purchasetax_accounts.txt`, `cost_centres.txt`, `tags.txt`, `foreign_business_bases.txt`. Upstream is the reference; this file records where the live API differs from it, and what it shows where upstream says nothing.

The client reads each of them with `list()` and `get(id)` on the Account (`client.account(...).exemptions`, `.predefined_cost_accounts`, `.cost_accounts`, …), without filters or ordering. The MCP server reads them with `lookup_configuration`, from the configuration cache (ADR 0011, ADR 0012).

- **Verified:** 2026-12-04, run by the maintainer via `scripts/probe_api.py`, GET, HEAD and OPTIONS on each page's list and detail URL with `?limit=100`; shapes only (`live/2026-12-04T205614Z/`).

## More than 100 predefined cost accounts

- **Upstream:** the example of "Vordefinierte Steuerkonten" has `count` 74.
- **Live:** `/configuration/costaccounts/?limit=100` answers with a `next` link, so the list holds more than 100 and takes more than one page. The other lists fit on one page.
- **In `bookamate-mock`:** the two upstream examples and 108 synthetic expense accounts, 110 in all.

## Nested purchase tax accounts of predefined cost accounts (Deviation)

No longer a deviation: since 2026-12-21, `configuration.txt` drops `group` from the example and from "Felder (purchasetaxaccounts)". The heading keeps its name for the links to it.

- **Upstream before 2026-12-21:** "Felder (purchasetaxaccounts)": each has `id`, `name` and `group` (the user group, "Vorsteuerabzugsberechtigt" or not).
- **Live:** `/configuration/costaccounts/` sends `id` and `name` only, as the user's cost accounts (`/preferences/costaccounts/`) do.
- **In the client:** `PredefinedCostAccount.purchasetaxaccounts` is a list of `Reference` (`id`, `name`).
- **In `bookamate-mock`:** `id` and `name` only.
- **Reported upstream:** #32, section 3; resolved on 2026-12-21.

## Field formats

As upstream documents them, unless noted:

- `tax_values` and `index_purchasetax` of purchase tax accounts: lists of strings, as upstream says; live, an item can also be `""`. The client keeps them as strings.
- `deductibility_tax_percent`, `deductibility_amount_percent` of cost accounts: decimal strings, or `null` where any value is allowed.
- `description`: can span several lines.

## Default ordering

Since 2026-12-21 upstream gives each list's order without `ordering`. The client and the MCP server don't pass `ordering` here; the configuration cache holds every page, so the order only shows in `lookup_configuration`'s output. Not verified live: the probe records shapes only.

| List | Upstream default |
| --- | --- |
| Predefined cost accounts, predefined purchase tax accounts (`configuration.txt`) | position of the section, then position within it |
| Cost accounts, purchase tax accounts (`cost_accounts.txt`, `purchasetax_accounts.txt`) | the order of the predefined accounts |
| Bank accounts, cost centres, foreign business bases | `"position"` |
| Tags | `"name"` |

## Activating a cost account or purchase tax account

- **Upstream:** `cost_accounts.txt`, "Steuerkonto hinzufügen", and `purchasetax_accounts.txt`, "Umsatzsteuerkonto hinzufügen": a `POST` on the detail URL (`/preferences/costaccounts/{id}/`, `/preferences/purchasetaxaccounts/{id}/`) with the predefined account's id in the body (`costaccount`, `purchasetaxaccount`); the response, `200`, is the activated account with its own id.
- **Live:** `OPTIONS` allows `POST` on the list URL (`Allow: GET, POST, HEAD, OPTIONS`), with one writable field, the predefined account's id. The detail URL allows `GET, PUT, PATCH, DELETE, HEAD, OPTIONS`, no `POST`.
- **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py`, OPTIONS on both URLs of both pages (`live/2026-12-05T193050Z/cost_accounts/`, `purchasetax_accounts/`; unchanged on 2026-12-26). No `POST` was sent.
- **Reading:** an activation is most likely a `POST` on the list URL with the predefined id in the body. The status (`200` as documented, or `201` as Django REST Framework answers a create) shows only with a real request.
- **In the client and `bookamate-mock`:** nothing yet; neither writes preferences.
- **Reported upstream:** #32, section 6.

## `PUT` and `PATCH` on activated accounts

- **Upstream:** the pages name GET, POST and DELETE only.
- **Live:** the detail URLs allow `PUT` and `PATCH`; the `PUT` schema has one writable field, the predefined account's id. Same probe as above. No `PUT` or `PATCH` was sent.
- **Open:** whether switching an activated account to another predefined one is supported, or the methods are a generic view's defaults.
- **Reported upstream:** #32, section 6.

## Method badges of "… hinzufügen" on cost centres and foreign business bases

- **Upstream:** the HTML shows each path's method as a badge (`<div class="method-get …">`), which the mirrored text source drops. On `cost_centres.html`, "Kostenstelle hinzufügen", and `foreign_business_bases.html`, "Betriebsstätte hinzufügen", the badge says `GET`; the prose says `POST` on the list URL.
- **Live:** `OPTIONS` on both list URLs allows `GET, POST, HEAD, OPTIONS`, as the prose says. Same probe as above.
- **Reported upstream:** #32, section 6. `probe_api.py` reports such differences on each run (#115).

## `vatin` length of foreign business bases

- **Upstream:** `foreign_business_bases.txt` gives max. 40 characters under "Felder" and max. 20 under the fields of "Betriebsstätte hinzufügen".
- **Live:** `OPTIONS` on the list URL says `max_length` 30. Same probe as above (`foreign_business_bases/writes.json`).
- **Reported upstream:** #32, section 6.

## Ids differ between packages

Ids can differ between packages (a country and year): the same entry can have another id in another year's package. How far that is known:

| Entries | Basis |
| --- | --- |
| Cost centres, bank accounts | Seen live: every entry that two packages both have, matched by name, has another id in each |
| Depreciation types | Upstream: `configuration.txt`, "Abschreibungsarten" |
| Tags, cost accounts, purchase tax accounts, foreign business bases | Assumed; not compared |

- **Verified:** 2026-12-31, run by the maintainer via the REST Client, with the lists of a newer and an older package (cost centres: `http/cost_centres.http`).
- **Open:** what a package answers when asked for another package's id.
- **In the MCP server:** the tools that filter by id say to look it up with the same `year` and `country` (#153).

## Upstream examples disagree on ids

The examples across pages don't line up: the user's purchase tax account 3475 activates `purchasetaxaccount` 210, while the predefined "Umsatzsteuer Inland" is 211; the predefined cost account 120 names its purchase tax account 212 "Umsatzsteuerfrei Inland (ohne Vorsteuerabzug)", while predefined 212 is "Vorsteuer Inland". `bookamate-mock` copies each example as it is, so its lists don't join by id either.

Reported upstream: #32, section 6.

## Not compared

- Foreign business bases: the probed account has none, so the probe shows no GET body for them; `scripts/check_models.py` compares their model with the write schema from OPTIONS only.
- Tags are compared with their GET answers since the account has some: list and detail match `Tag`.
  - **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py`, GET on `/preferences/tags/` and `/preferences/tags/{id}/`; shapes only (`live/2026-12-05T193050Z/tags/reads.json`).
