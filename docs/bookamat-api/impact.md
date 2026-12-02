# Impact of upstream changes and deviations

The upstream docs changes and the live deviations from them that affect our code (`bookamate`, `bookamate-mcp`, `bookamate-mock`), one row each, and how far each is handled. It is the work list; the [change log](upstream-changes.md) and the notes files (`<resource>.md`) stay the record and the evidence. Upstream changes that touch nothing we have stay in the change log only.

Rows come from two sources:

- **A docs refresh.** For each item of the new change log entry that touches our code, add a row; then fill in the entry's `Affects:` line with the rows it added or changed, or "nothing in current code".
- **A verified deviation.** When the maintainer verifies that the live API deviates from the upstream docs, record it in the resource's notes file, update `bookamate-mock` and its tests to match (ADR 0002, "Confirmation"), and add a row.

Work that comes from upstream (a fix, a refactoring, an enhancement) starts from an `open` row: its issue links the row, and the row's status names the issue. The PR that handles a row sets its status to `done`.

Columns:

- **Change**: what changed upstream, or how the live API deviates, in one line.
- **Details**: the change log entry, the upstream page or the notes file with the evidence.
- **Impact**: what in our code it breaks or needs (client, MCP server, mock, ADRs), and how widely.
- **Status**: `open` (nobody has picked it up), `#<issue>` (an issue handles it), `done (#<PR>)`, `deferred (<until when>)`, or `not relevant yet (<when it becomes relevant>)`. Keep `not relevant yet` rows so they turn `open` when the code they wait for is built.

| Change | Details | Impact | Status |
| --- | --- | --- | --- |
| One request at a time per user; parallel requests get `429` with `Retry-After` | [Change log 2026-11-30](upstream-changes.md#2026-11-30t160515z); `basics.txt`, "Parallele Requests" | Client: concurrent calls on one `AsyncClient`, a `Client` shared between threads, or parallel MCP tool calls fail with `api:429`. Mock: doesn't enforce the rule | #38 |
| Hourly limit besides the daily one; `429` with `Retry-After` when reached | [Change log 2026-11-30](upstream-changes.md#2026-11-30t160515z); `general.txt`, "Limitierung der Zugriffe" | Client: every `429` is raised as `api:429`, without retrying or saying how long to wait. Mock: can't answer `429` with `Retry-After`. ADR 0005 names rate limits as a concern of caching | #39 |
| Field errors for `amounts` are an object keyed by the amount's index, listing only the failing amounts, instead of a list | [Change log 2026-11-30](upstream-changes.md#2026-11-30t160515z); `basics.txt`, "Fehlermeldungen" | Client: `BookamatError.errors` turns a nested value into one JSON string (`_messages`), so `amounts` errors arrive flattened. Only booking writes send `amounts` | deferred (until booking writes are built) |
| Bookings and inventories added or edited through the API get an entry in the change history | [Change log 2026-11-30](upstream-changes.md#2026-11-30t160515z) | None yet: no write operations on bookings or inventories. Then the MCP tools' descriptions should say the change is recorded | not relevant yet (until booking or inventory writes) |
| Depreciation types documented; their ids can differ per year package | [Change log 2026-11-30](upstream-changes.md#2026-11-30t160515z); `configuration.txt`, "Abschreibungsarten" | None yet: inventories aren't built. Then ids must not be hard-coded across years | not relevant yet (until inventories) |
| Rejected credentials answer `403` with a `detail` body, not the documented `401` | [`basics.md`, "Rejected credentials: 403, not 401"](basics.md#rejected-credentials-403-not-401) | Client: raises `api:403`. Mock: answers `403` with `{"detail": "Anmeldedaten fehlen."}`. Reported to bookamat in #32 | done (#40) |
