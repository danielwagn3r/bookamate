# Impact of upstream changes and deviations

The upstream docs changes and the live deviations from them that affect our code (`bookamate`, `bookamate-mcp`, `bookamate-mock`), one row each, and how far each is handled. It is the work list; the [upstream-changes log](upstream-changes.md) and the notes files (`<resource>.md`) stay the record and the evidence.

A change gets a row when it touches current code, or when it will touch code we are about to build in a way that is easy to miss then (a `not relevant yet` row). Changes to resources we don't cover yet otherwise stay in the log only: whoever builds the resource reads its upstream page anyway.

Rows come from two sources:

- **A docs refresh.** For each item of the new change log entry that touches our code, add a row; then fill in the entry's `Affects:` line with a link to this table, or "nothing in current code".
- **A verified deviation.** When the maintainer verifies that the live API deviates from the upstream docs, record it in the resource's notes file with its date and how the maintainer verified it (a `**Verified:**` line, `docs/agents/issue-tracker.md`), update `bookamate-mock` and its tests to match (ADR 0002, "Confirmation"), and add a row.

Work that comes from upstream (a fix, a refactoring, an enhancement) starts from an `open` row: its issue links the row, and the row's status names the issue. The PR that handles a row sets its status to `done (#<issue>)`, so the row is final in that PR's own commits; the issue links the PR.

Columns:

- **Change**: what changed upstream, or how the live API deviates, in one line.
- **Details**: the change log entry, the upstream page or the notes file with the evidence.
- **Impact**: what in our code it breaks or needs (client, MCP server, mock, ADRs), and how widely.
- **Status**: `open` (nobody has picked it up), `#<issue>` (an issue handles it), `done (#<issue>)` (the issue's PR is merged), `deferred (<until when>)`, or `not relevant yet (<when it becomes relevant>)`. Keep `not relevant yet` rows so they turn `open` when the code they wait for is built.

| Change | Details | Impact | Status |
| --- | --- | --- | --- |
| One request at a time per user; parallel requests get `429` with `Retry-After` | [upstream-changes, 2026-11-30](upstream-changes.md#2026-11-30t160515z); `basics.txt`, "Parallele Requests" | Client: concurrent calls on one `AsyncClient`, a `Client` shared between threads, or parallel MCP tool calls fail with `api:429`. Mock: doesn't enforce the rule | #38 |
| Hourly limit besides the daily one; `429` with `Retry-After` when reached | [upstream-changes, 2026-11-30](upstream-changes.md#2026-11-30t160515z); `general.txt`, "Limitierung der Zugriffe" | Client: every `429` is raised as `api:429`, without retrying or saying how long to wait. Mock: answers a `429` with `Retry-After` only when a test sets it up (`fail_next`); it doesn't count requests. ADR 0005 names rate limits as a concern of caching | #39 |
| Field errors for `amounts` are an object keyed by the amount's index, listing only the failing amounts, instead of a list | [upstream-changes, 2026-11-30](upstream-changes.md#2026-11-30t160515z); `basics.txt`, "Fehlermeldungen" | Client: `BookamatError.errors` turns a nested value into one JSON string (`_messages`), so `amounts` errors arrive flattened. Only booking writes send `amounts` | deferred (until booking writes are built) |
| Bookings and inventories added or edited through the API get an entry in the change history | [upstream-changes, 2026-11-30](upstream-changes.md#2026-11-30t160515z) | None yet: no write operations on bookings or inventories. Then the MCP tools' descriptions should say the change is recorded | not relevant yet (until booking or inventory writes) |
| Depreciation types documented; their ids can differ per year package | [upstream-changes, 2026-11-30](upstream-changes.md#2026-11-30t160515z); `configuration.txt`, "Abschreibungsarten" | None yet: inventories aren't built. Then ids must not be hard-coded across years | not relevant yet (until inventories) |
| Rejected credentials answer `403` with a `detail` body, not the documented `401` | [`basics.md`, "Rejected credentials: 403, not 401"](basics.md#rejected-credentials-403-not-401) | Client: raises `api:403`. Mock: answers `403` with `{"detail": "Anmeldedaten fehlen."}`. To be reported to bookamat in #32 | done (#31) |
| A package the user has no access to answers `403` "Inactive user." (an offered year) or an HTML `404` (any other), not the documented `401` | [`basics.md`, "Packages without access"](basics.md#packages-without-access-403-or-an-html-404-not-401) | Client: raises `api:403` or `api:404`; the 404's HTML body gives the generic message. MCP: `list_user_settings` checks the Accounts first. Mock: answers both. To be reported to bookamat in #32 | done (#28) |
| A URL without the trailing slash answers `301` to the slashed URL, `Location` a path | [`basics.md`, "URLs without the trailing slash"](basics.md#urls-without-the-trailing-slash-301-to-the-slashed-url) | Client: none; every path ends with `/` and httpx doesn't follow redirects. Booking writes must keep both, or a `POST` turns into a `GET`. Mock: answers `307` with an absolute `Location` | open |
| `OPTIONS` answers `200` with Django REST Framework metadata (the write schema under `actions`); undocumented | [`basics.md`, "OPTIONS"](basics.md#options-django-rest-framework-metadata-with-the-write-schema) | None in client or MCP server: nothing sends `OPTIONS`. Mock: answers `405`. Source for the fields of future write operations | not relevant yet (until something sends `OPTIONS`) |
| Lists hold 10 results per page by default, `next` carries `?page=<n>`; upstream names neither | [`bookings.md`, "Pagination"](bookings.md#pagination-page-numbers-10-per-page) | Client: `list_accounts` and `list_settings` return the first page only. If `user/accounts/` also pages at 10 (verified only on bookings), a user with more than 10 packages loses the rest, and `list_user_settings`'s Accounts check misses them. Mock: `_page` returns everything on one page | open |
| Bookings: `create_date`/`update_date` with microseconds; `country` choices worldwide (plus `XU`) instead of the documented EU list; decimal limits (`max_digits 9`, percentages `5`, `deductibility_amount_percent` `9`); `tags` read-only on the booking | [`bookings.md`](bookings.md) | None yet: no bookings in client, MCP server or mock. Then the models, the write tools' input schema and the mock's validation follow `bookings.md` | not relevant yet (until bookings) |
