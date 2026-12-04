---
status: accepted
date: 2026-12-04
decision-makers: Daniel Wagner
---

# Client Architecture: a Full Library on a Generic Resource Base

## Context and Problem Statement

`bookamate` grew from the first two MCP tools: one method per endpoint on one client class (accounts, settings), first page only, credentials read by hand. Upstream documents about 15 resources. Building them on that base repeats per-resource code and leaves pagination and settings ad hoc. A review of architecture and stack (#59) settled how the client is built before more resources are added.

The live API answers as upstream documents: every documented path, fields, required flags and lengths match, apart from recorded Deviations ([`docs/bookamat-api/`](../bookamat-api/)). `OPTIONS` publishes each resource's write schema, and `scripts/probe_api.py` records the live answers' shapes.

## Decision Drivers

* `bookamate` is a public client library for every resource, not only what the MCP server uses
* Adding a resource should be mostly data, quick to review
* The mock must not share the client's assumptions (ADR 0002)
* Sync and async callers
* Stack stays: httpx, pydantic v2, the official `mcp` SDK

## Considered Options

* Hand-written resources as declarations on a generic base, with a check against the live probe
* An OpenAPI spec written by us, with a generator for models and client
* Hand-written code per resource, as before

## Decision Outcome

Chosen option: "declarations on a generic base", because bookamat publishes no spec, its quirks (Deviations, page-number pagination, `ApiKey` auth, error format, the `<country>/<year>/` prefix) would bend any generator, a spec would be a third artifact with no upstream source of truth, and a mock derived from it would share the client's assumptions.

* **Resources:** each is a declaration (path, models, operations, filters, orderings) on generic list and get operations; writes follow the same base later.
* **Namespaces:** `client.<resource>`; everything under `/<country>/<year>/` through an Account view, `client.account(country, year)`; user-level resources (Accounts) on the client itself.
* **Models:** pydantic, tolerant of new fields, public in `bookamate.models`, shared by both clients.
* **Pagination:** a list call returns a page; the page iterates over all items, fetching further pages lazily.
* **Sync and async:** `AsyncClient` is the source, `Client` is generated with unasync.
* **Modules:** one per cross-cutting concern (settings, errors, web addresses, transport, pagination, resource base) and one per resource.
* **Settings:** `pydantic-settings`, prefix `BOOKAMATE_`; arguments win; the code reads no `.env` (tools such as `uv run --env-file` load it). The web address name is the **Subdomain** (`subdomain`, `BOOKAMATE_SUBDOMAIN`).
* **Model check:** a developer script compares `bookamate.models` with the latest probe output; each resource's definition of done requires a match or a recorded Deviation.

### Consequences

* Good, because a new resource is a declaration plus its models and mock data
* Good, because drift between models and the live API is caught locally, without calling it
* Good, because the mock stays independent of the client (ADR 0002)
* Bad, because models are written by hand, about 40 of them
* Bad, because `pydantic-settings` is one more runtime dependency
