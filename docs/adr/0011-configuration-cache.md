---
status: accepted
date: 2026-12-04
decision-makers: Daniel Wagner
---

# Configuration Cache by Path Prefix, with Invalidation and Stale-if-Error

Supersedes [ADR 0005](0005-mcp-server-caching-strategy.md) and [ADR 0007](0007-configuration-cache-ttl-and-single-flight.md).

## Context and Problem Statement

ADRs 0005 and 0007 cache Accounts and Settings in the MCP server. With read tools for all resources (ADR 0012), agents resolve names to ids through many more configuration resources (cost accounts, tags, …), the global cost-account list exceeds 100 entries, and the server will write data itself later. bookamat sends no caching headers, so an HTTP cache has nothing to work with.

## Decision Drivers

* Few requests against unpublished limits
* An agent never misses its own change, and sees web-UI changes within minutes
* Keep working when a limit is reached
* The client stays a faithful image of the API

## Considered Options

* A generic, hand-built cache in the MCP server, by path prefix
* `aiocache` or `async-lru` underneath
* A cache in the client

## Decision Outcome

Chosen option: "a generic, hand-built cache in the MCP server", because `aiocache` coordinates neither a clear with running fetches nor stale serving, and a cache in a public client would change its semantics for every caller.

* **What:** reads under `/configuration/`, `/user/accounts/`, `/user/settings/`, `/user/exemptions/`, `/preferences/`. Booking data, inventories, attachments and tag assignments never.
* **Lists in full:** every page is fetched; a detail read is answered from the cached list, or fetched when the id isn't in it.
* **Lifetime:** per session, nothing on disk; 15 minutes on a monotonic clock.
* **Invalidation:** `refresh_configuration` clears everything; a successful write tool invalidates its resource kind.
* **Stale-if-error:** on `429` or `5xx` an expired entry is served, marked with `cached_at` and `stale` (ADR 0012).
* **Concurrency:** single-flight per key; a generation counter keeps a fetch that started before a clear or invalidation from writing back.

### Consequences

* Good, because lookups cost one request per resource kind and quarter of an hour at most
* Good, because a reached limit degrades to slightly old configuration instead of failing
* Bad, because the cache is about 100 lines of our own concurrency code

### Confirmation

Tool tests against `bookamate-mock` with its request log; TTL, single-flight and generations with a Protocol double and a test clock (ADR 0008).
