# bookamate — agent guide

Python client (`bookamate`) and local MCP server (`bookamate-mcp`) for the bookamat API, in one uv workspace. User-facing docs are in `README.md`; review standards in `CODING_STANDARDS.md`.

`bookamate-mcp` is the package name and command; `bookamate_mcp` is its import package. Use the underscore only where code imports it.

## Commands

Run from the repo root.

- Setup: `uv sync --all-packages`
- Tests: `uv run pytest` (one package: `uv run pytest packages/bookamate`)
- Lint and types: `uv run ruff check --fix && uv run ruff format && uv run pyright`
- Regenerate the sync client: `uv run python scripts/unasync.py`
- All hooks: `uv run pre-commit run --all-files`

## Architecture boundaries

- `bookamate` never imports from `bookamate_mcp`.
- The MCP server reaches bookamat only through `bookamate`'s client; no own HTTP client.
- Every write operation (create, update, delete) is its own MCP tool, so the client can ask for approval.

## Generated files

- `packages/bookamate/src/bookamate/_sync/` is generated from `_async/` by unasync. Never edit it; change `_async/` and regenerate.

## bookamat API

Before building against an endpoint or changing the fake bookamat, read the resource's page in `docs/bookamat-api/upstream/` and its notes in `docs/bookamat-api/<resource>.md`, if present. The upstream mirror is generated and gitignored; create it with `uv run python scripts/fetch_api_docs.py`. Never edit it. When the live API departs from the upstream docs, add the departure to the resource's notes file with the date and how you verified it.

## Needs human approval

- Any call against a real bookamat account. No test, CI job or other automation calls the live bookamat API; tests use the fake bookamat. Developers call it by hand, through `bookamate-mcp`, `bookamate`, or the REST Client `.http` files.
- Committing recorded API responses. They must contain no real booking data.
- Adding a runtime dependency.

## Definition of done

- Hooks pass, and `uv run pytest` passes for every package the change touches.
- If `_async/` changed: sync client regenerated and committed in the same commit.
- If the change departs from its issue or an existing ADR: a new ADR in `docs/adr/` ("Departs from …"), linked from the PR.

## Branching: GitHub Flow

`main` is always releasable. Every change goes on a short-lived branch from `main` and reaches it through a pull request. Name branches `<prefix>/<issue-number>-<short-kebab-description>` (omit the number when there's no issue), e.g. `feature/12-list-bookings`.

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
