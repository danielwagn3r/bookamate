# Configuration and preferences: our notes

Notes on the upstream pages for configuration: `user.txt` ("Freibeträge"), `configuration.txt` (predefined cost and purchase tax accounts, depreciation types) and the preference pages `bank_accounts.txt`, `cost_accounts.txt`, `purchasetax_accounts.txt`, `cost_centres.txt`, `tags.txt`, `foreign_business_bases.txt`. Upstream is the reference; this file records where the live API differs from it, and what it shows where upstream says nothing.

The client reads each of them with `list()` and `get(id)` on the Account (`client.account(...).exemptions`, `.predefined_cost_accounts`, `.cost_accounts`, …), without filters or ordering. The MCP server reads them with `lookup_configuration`, from the configuration cache (ADR 0011, ADR 0012).

- **Verified:** 2026-12-04, run by the maintainer via `scripts/probe_api.py`, GET, HEAD and OPTIONS on each page's list and detail URL with `?limit=100`; shapes only (`live/2026-12-04T205614Z/`).

## More than 100 predefined cost accounts

- **Upstream:** the example of "Vordefinierte Steuerkonten" has `count` 74.
- **Live:** `/configuration/costaccounts/?limit=100` answers with a `next` link, so the list holds more than 100 and takes more than one page. The other lists fit on one page.
- **In `bookamate-mock`:** the two upstream examples and 108 synthetic expense accounts, 110 in all.

## Nested purchase tax accounts of predefined cost accounts (Deviation)

- **Upstream:** "Felder (purchasetaxaccounts)": each has `id`, `name` and `group` (the user group, "Vorsteuerabzugsberechtigt" or not).
- **Live:** `/configuration/costaccounts/` sends `id` and `name` only, as the user's cost accounts (`/preferences/costaccounts/`) do.
- **In the client:** `PredefinedCostAccount.purchasetaxaccounts` is a list of `Reference` (`id`, `name`).
- **In `bookamate-mock`:** `id` and `name` only.

## Field formats

As upstream documents them, unless noted:

- `tax_values` and `index_purchasetax` of purchase tax accounts: lists of strings, as upstream says; live, an item can also be `""`. The client keeps them as strings.
- `deductibility_tax_percent`, `deductibility_amount_percent` of cost accounts: decimal strings, or `null` where any value is allowed.
- `description`: can span several lines.

## Upstream examples disagree on ids

The examples across pages don't line up: the user's purchase tax account 3475 activates `purchasetaxaccount` 210, while the predefined "Umsatzsteuer Inland" is 211; the predefined cost account 120 names its purchase tax account 212 "Umsatzsteuerfrei Inland (ohne Vorsteuerabzug)", while predefined 212 is "Vorsteuer Inland". `bookamate-mock` copies each example as it is, so its lists don't join by id either.

## Not compared

- Foreign business bases: the probed account has none, so the probe shows no GET body for them; `scripts/check_models.py` compares their model with the write schema from OPTIONS only.
- Tags are compared with their GET answers since the account has some: list and detail match `Tag`.
  - **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py`, GET on `/preferences/tags/` and `/preferences/tags/{id}/`; shapes only (`live/2026-12-05T193050Z/tags/reads.json`).
