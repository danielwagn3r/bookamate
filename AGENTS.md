# bookamate — agent guide

Python client (`bookamate`) and local MCP server (`bookamate-mcp`) for the bookamat API, in one uv workspace, with an unpublished mock bookamat server (`bookamate-mock`) for tests. User-facing docs are in `README.md`; review standards in `CODING_STANDARDS.md`. Research notes, each claim cited from a primary source, are in `docs/research/`: read the one on a topic before deciding it, and check its date.

Package names and commands use hyphens (`bookamate-mcp`, `bookamate-mock`); their import packages use underscores (`bookamate_mcp`, `bookamate_mock`). Use the underscore only where code imports it.

## Commands

Run from the repo root.

- Setup: `uv sync --all-packages && uv run pre-commit install`
- Tests: `uv run pytest` (one package: `uv run pytest packages/bookamate`)
- Lint and types: `uv run ruff check --fix && uv run ruff format && uv run pyright`
- Regenerate the sync client: `uv run python scripts/generate_sync.py`
- All hooks: `uv run pre-commit run --all-files` (tracked files only: `git add` new files first, or their hooks show "Skipped")

Developer commands beyond these: the table in `README.md`, "Commands". Give developers those commands as written there instead of working out flags.

## Architecture boundaries

- `bookamate` never imports from `bookamate_mcp`.
- The MCP server reaches bookamat only through `bookamate`'s client; no own HTTP client.
- `bookamate-mock` imports nothing from `bookamate` or `bookamate_mcp`; its responses follow the upstream docs, so it doesn't share the client's assumptions (ADR 0002).
- Every write operation (create, update, delete) is its own MCP tool, so the client can ask for approval.

## Generated files

- `packages/bookamate/src/bookamate/_sync/` is generated from `_async/` by unasync. Never edit it; change `_async/` and regenerate.

## bookamat API

Before building against an endpoint or mocking it in `bookamate-mock`:

1. Check the upstream docs for changes: `uv run python scripts/fetch_api_docs.py --dry-run`. It downloads and reports, writes nothing; run it yourself.
2. Read the resource's upstream page, `docs/bookamat-api/upstream/latest/<page>.txt`, and our notes on it, `docs/bookamat-api/<resource>.md` (not every resource has one yet).
3. Read how the live API answers the page's paths, in `docs/bookamat-api/live/latest/<page>/`: `reads.json` for what GET answers, `writes.json` before building a write (the write schemas from OPTIONS), `http.json` for statuses and headers. If it is missing, or an entry in `docs/bookamat-api/upstream-changes.md` newer than that folder names the page, ask the maintainer to probe it: `uv run --env-file .env python scripts/probe_api.py --dry-run --page <page>`. Never run `probe_api.py` yourself, `--dry-run` included: it calls the real account.
4. Draft a few requests in `http/<page>.http` for the maintainer to run against live, before the mock and the code. Record what the answers show in our notes on the resource, without real values, and update the expected answers.

The `.http` files are the maintainer's tool to check how the live API behaves, corner cases included, and what its data looks like: types, formats, value lists, empty values.

- Keep each file compact: the normal call, and only the corner cases that matter for the client or that the upstream docs leave open. One request per question; no `OPTIONS`, which the probe covers.
- Each request has a title, a `# @name` unique across the files, and a comment with the expected answer and its source, or "Not documented" and the question. Expected answers come from the upstream docs and our notes, never from the mock.
- Only the maintainer runs them against live. To get an answer, ask for a request by its name.
- Write requests go in a section headed "mock only".

The web UI pages of every resource are in `docs/bookamat-api/web-ui.md` (ADR 0013).

- Never edit the mirror, and ask the maintainer before refreshing it.
- Live API responses, in issues, PRs or notes: only the maintainer's (`docs/agents/issue-tracker.md`, "Responses from the live API").
- A change in the upstream docs, from the dry run to the PR: the steps in `docs/bookamat-api/refresh.md`. On a Deviation from the upstream docs, before committing: `docs/bookamat-api/impact.md`, "Rows come from".

## Credentials

Credentials live only in the root `.env`. Reference them by variable name (`uv run --env-file`, `{{$dotenv %keyVar}}` in `.http` files, `envFile` in `launch.json`) and leave `.env` unopened: its values would enter your context. Setup: `README.md`, "Credentials during development".

## Needs human approval

- Any call against a real bookamat account. No test, CI job or other automation calls the live bookamat API; tests of both packages run against `bookamate-mock` (ADR 0002). Developers call it by hand, through `bookamate-mcp`, `bookamate`, the REST Client `.http` files, or `scripts/probe_api.py`.
- Committing recorded API responses. They must contain no real booking data.
- Adding a runtime dependency.

## Definition of done

- Hooks pass, and `uv run pytest` passes for every package the change touches.
- If `_async/` changed: sync client regenerated and committed in the same commit.
- If a model in `bookamate.models` changed or a resource was added: `uv run python scripts/check_models.py` reports no difference against the live probe, or each difference is a recorded Deviation in the resource's notes. Without probe output, say so and suggest the maintainer record one.
- If the change departs from its issue while the PR is still open: amend the issue and say so in a comment. If it departs from a merged issue or an existing ADR: a new ADR in `docs/adr/` ("Departs from …"), linked from the PR.
- If the change builds against an endpoint: the requests that checked it are in its page's `.http` file, with expected answers that match what live showed.
- The work is committed on a feature branch, not on `main`.

## Branching: GitHub Flow

`main` is always releasable. Every change goes on a short-lived branch from `main` before writing code or committing and reaches it through a pull request. When a skill says "commit to the current branch", that means this feature branch, never `main`.

Commit on the feature branch and leave pushing to the maintainer: they review commits locally and often amend or rewrite them before pushing. Push only when asked, and check `git log` and `git status` first when adding commits to a branch they may have reviewed or changed locally.

Commit messages: `<type>: <Subject in sentence case>`, checked by a hook (`README.md`, "Commit convention").

A change beyond the issue's scope (e.g. to another tool or resource) goes in its own commit on the same branch, one per tool or resource, without the issue's number.

Name branches `<prefix>/<issue-number>-<short-kebab-description>` (omit the number when there's no issue), e.g. `feature/12-list-bookings`.

| Prefix | Use for |
| --- | --- |
| `feature/` | New functionality |
| `fix/` | Bug fixes |
| `refactor/` | Behaviour-preserving code changes |
| `docs/` | Documentation only |
| `chore/` | Tooling, dependencies, CI, config |
| `prototype/` | Throwaway prototypes; never merged |

## Agent skills

### Issue tracker

GitHub Issues on `danielwagn3r/bookamate`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
