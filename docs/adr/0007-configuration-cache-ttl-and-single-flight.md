---
status: superseded by ADR 0011
date: 2026-12-03
decision-makers: Daniel Wagner
---

# Configuration Cache: 15-Minute TTL and Single-Flight

Departs from [ADR 0005](0005-mcp-server-caching-strategy.md), which caches the configuration until `refresh_configuration` and rejects a TTL.

## Context and Problem Statement

ADR 0005 caches the user's Accounts and Settings for the session. Two problems showed in its implementation (#30):

* A session can last days: an MCP client may keep a stdio server running as long as the client itself. A stale Accounts list then picks the wrong Default Year after the user buys a new package, and only someone who knows the cache is stale calls `refresh_configuration`.
* Tool calls of one session run concurrently. Two calls on an empty cache both fetch, which under bookamat's one-request-per-user rule can end in a `429`; a `refresh_configuration` during a fetch is undone when that fetch stores its pre-refresh result.

bookamat gives no lifetime to follow and no validators for conditional requests ([`basics.md`, "Caching: no validators, no lifetime, no rate-limit headers"](../bookamat-api/basics.md#caching-no-validators-no-lifetime-no-rate-limit-headers)), and the responses are a few hundred bytes.

## Decision Drivers

* No wrong Default Year for long, even after the user changes their packages
* Few requests against bookamat's hourly and daily limits, whose numbers are unpublished
* One request at a time per user (bookamat's parallel-request rule)
* Keep the cache simple: no stale serving, no background refresh

## Considered Options

* 15-minute TTL with single-flight
* Session cache without TTL, as in ADR 0005
* No cache

## Decision Outcome

Chosen option: "15-minute TTL with single-flight", because it bounds staleness without the user's help, sends one request per entry and quarter of an hour at most, and keeps overlapping calls from fetching twice or undoing a refresh.

* **TTL:** an entry older than 15 minutes counts as missing and is fetched again, on a monotonic clock. No stale serving, no background refresh.
* **Single-flight:** one `asyncio.Lock` per cache, held across check, fetch and store, and taken by `clear()`. Fetches run one after the other, as bookamat processes them anyway.
* **Unchanged from ADR 0005:** session scope, the cached data (Accounts, Settings per package; never booking data), `refresh_configuration` for an immediate refresh, errors are not cached.

### Consequences

* Good, because a stale configuration lasts 15 minutes at most
* Good, because overlapping calls send one request per entry and can't undo a refresh
* Bad, because a long session sends a few more requests, one per entry and 15 minutes
* Bad, because a caller waits while another caller's fetch runs, also for a different entry

### Confirmation

Unit tests of `ConfigurationCache` with a fake client and an injectable clock: overlapping calls, `clear()` during a fetch, a cancelled caller, a failed fetch, and expiry.

## Pros and Cons of the Options

### 15-minute TTL with single-flight

* Good, because staleness is bounded without the user
* Good, because requests stay few: configuration changes rarely, a new package about once a year
* Bad, because a few lines more than ADR 0005's cache, and tests need a controllable clock

### Session cache without TTL, as in ADR 0005

* Good, because the fewest requests
* Bad, because stale data lasts as long as the session, possibly days
* Bad, because overlapping calls fetch twice and can undo a refresh

### No cache

* Good, because always fresh and no cache code
* Bad, because every per-package tool call sends an extra Accounts request, doubling the requests against the limits
