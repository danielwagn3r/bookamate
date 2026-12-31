# User: our notes

Notes on the upstream page `upstream/latest/user.txt`: packages (Accounts) and Settings. Its "Freibeträge" are in [`configuration.md`](configuration.md). Upstream is the reference; this file records what the live API shows where upstream says nothing.

## Packages (`/user/accounts/`)

- **Upstream:** `user.txt`, "Accounts", names no order, and neither does `basics.txt`, "Filter, Sortierung"; its example has the newer year first.
- **Live:** the newest year comes first. The ids fall in the same order, so the list could be sorted by either. Fields as documented, none empty.
- **Verified:** 2026-12-31, run by the maintainer via the REST Client (`http/user.http`), four packages in one country.
- **In our code:** nothing relies on the order; the MCP server picks the newest year itself. `bookamate-mock` answers the newest year first.

## Settings (`/user/settings/`)

- **Live:** as documented: one result, every value in its documented list, no field empty.
- **Verified:** 2026-12-31, run by the maintainer via the REST Client (`http/user.http`), one package; values not recorded.
- **Open:** whether `purchasetax` can differ from what `group` says. Neither `user.txt` nor `basics.txt` relates the two.
