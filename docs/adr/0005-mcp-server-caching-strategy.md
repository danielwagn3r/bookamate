---
status: superseded by ADR 0011
date: 2026-11-30
decision-makers: Daniel Wagner
---

# MCP Server Caching Strategy: Session-Scoped Configuration Cache

## Context and Problem Statement

The MCP server needs the user's default year and country (from /user/accounts/) for every tool call. Without caching, each call would trigger an extra API request. We need to balance freshness with performance.

## Decision Drivers

* Minimize API calls to bookamat
* Provide predictable behavior for clients
* Allow users to refresh stale data when needed
* Keep implementation simple
* Avoid automatic cache invalidation complexity

## Considered Options

* Session-scoped caching with explicit refresh tool
* Time-based automatic cache invalidation (TTL)
* No caching (fetch on every call)
* Per-tool caching with individual TTLs

## Decision Outcome

Chosen option: Session-scoped caching of user configuration (accounts and settings) in the MCP server, with an explicit refresh_configuration tool.

### Consequences

* Good, because performance: Avoids repeated calls to discover year/country
* Good, because explicit control: User can refresh when they suspect stale data
* Good, because simplicity: No TTL, no automatic invalidation logic
* Good, because predictability: Same session always sees consistent configuration

## Pros and Cons of the Options

### Session-scoped caching with explicit refresh tool

* Good, because minimal API calls after first fetch
* Good, because user has explicit control over cache freshness
* Good, because simple to implement and understand
* Good, because consistent view of configuration within a session
* Bad, because stale data persists until explicit refresh

### Time-based automatic cache invalidation (TTL)

* Good, because data automatically refreshes
* Bad, because adds complexity with TTL configuration
* Bad, because unpredictable: cache may refresh mid-session
* Bad, because still needs initial fetch, TTL just delays subsequent ones

### No caching (fetch on every call)

* Good, because always fresh data
* Bad, because performance: extra API call for every tool invocation
* Bad, because rate limiting concerns with bookamat API

### Per-tool caching with individual TTLs

* Bad, because unnecessarily complex for this use case
* Bad, because inconsistent caching behavior across tools

## More Information

Cache scope: Per MCP server session (stdio connection lifecycle).

Cached data: Results of list_user_accounts and list_user_settings calls.

Not cached: booking data. Caching it is neither necessary nor reasonable.

Cache behavior:

* First call: fetch from API, cache the result
* Subsequent calls: return cached result
* refresh_configuration tool: clears cache, next call re-fetches

Cache invalidation: Manual only (via refresh_configuration).

[ADR 0007](0007-configuration-cache-ttl-and-single-flight.md) departs from this decision: entries expire after 15 minutes, and fetches are single-flight.
