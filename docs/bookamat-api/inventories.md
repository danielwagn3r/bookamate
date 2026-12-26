# Inventories: our notes

Notes on the upstream pages `upstream/latest/inventories.txt` (Anlagen) and `tags_inventories.txt` (Tags zu Anlagen). Upstream is the reference; this file records what the live API shows where upstream is unclear or says nothing. The client reads them with `client.account(...).inventories` and `.inventory_tags`; the MCP server with `list_inventories` and `get_inventory`.

Behaviour that applies to every resource (trailing slash, `OPTIONS`, pagination) is in [`basics.md`](basics.md) and [`bookings.md`](bookings.md), "Pagination".

## Field formats

- **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py`, GET on `/inventories/`, `/inventories/{id}/`, `/inventories/tags/` and `/inventories/tags/{id}/`; shapes only (`live/2026-12-05T193050Z/inventories/reads.json`, `tags_inventories/reads.json`).
- `create_date`, `update_date`: with microseconds and without a time zone, as on bookings (`bookings.md`, "Field formats"). Upstream's examples had none; since 2026-12-21 they carry microseconds, except two that still read `2015-01-1617:00:00` and `2015-05-1617:00:00` (no `T`, no fraction).
- `description`, `seller`: `""` when not set, not `null`; `seller` can span several lines.
- `deductibility_type`, `costaccount`, `costcentre`: `{id, name}`; `costcentre` `null` when not set.
- `tags`: `{id, tag, name}`, `id` the tag assignment's; `attachments`: `{id, name, size}`, as on bookings.
- `amounts`: one entry per year, `{year, depreciation_percent, depreciation_amount, cumulated_depreciation, residual_value}`, decimals as strings with two places.
- **Open:** `date_disposal`, `deductibility_declining_percent` and `deductibility_switch_year` were `null` in every probed inventory, so their set form isn't seen live; the client takes upstream's (a date, a decimal, an integer).
- **Reported upstream:** the timestamp examples, #32, section 6; resolved on 2026-12-21 except the two named above.

## Default ordering

- **Upstream:** "Sortierung": `ordering` with `id`, `title`, `date_purchase`, `date_commissioning`, `date_disposal`. Since 2026-12-21 the default is `"-date_purchase"`, newest purchase first, and the example reads `ordering=title,date_purchase` (before: `ordering=group,date`, fields inventories don't have).
- **Not verified live:** the probe records shapes only.
- **In `bookamate-mock`:** orders by `id`, an assumption from before the default was documented; it differs from upstream now. `list_inventories` still says "bookamat documents no order without it". Tag assignments: upstream's default is `"id"`, as the mock orders.
- **Reported upstream:** the example `ordering=group,date`, #32, section 6; resolved on 2026-12-21.

## Write schema from OPTIONS

- **Matches upstream** ("Anlage hinzufügen"): required `title`, `date_purchase`, `date_commissioning`, `amount_after_tax`, `deductibility_years`, `deductibility_type`, `costaccount`; lengths `title` 50, `description` 500, `seller` 500; read-only `id`, `deductibility_amount`, `amounts`, `tags`, `attachments`, `create_date`, `update_date`.
- Not yet needed: the client doesn't write inventories.
