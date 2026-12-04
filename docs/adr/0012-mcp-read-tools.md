---
status: accepted
date: 2026-12-04
decision-makers: Daniel Wagner
---

# MCP Read Tools: Per Resource for Bookings, One Lookup for Configuration

Extends [ADR 0006](0006-mcp-response-format.md).

## Context and Problem Statement

The MCP server reads Accounts and Settings. It is to read every resource; writes of bookings come later, each its own tool (AGENTS.md). About 15 resources could become 25 tools, and lists can be long.

## Decision Drivers

* Precise input schemas where filters matter
* Few tools where they only resolve names to ids
* An agent fetches a manageable amount and knows where it is

## Considered Options

* One tool per resource for bookings, inventories and attachments; one lookup tool for configuration
* One tool per resource for everything
* Generic tools with a resource parameter

## Decision Outcome

Chosen option: "per resource for bookings, inventories and attachments; one lookup for configuration".

* **Lookup tool:** a resource-kind parameter over the configuration and preference resources, answered from the cache (ADR 0011).
* **Paging:** list tools take `limit` (default 25, max. 100) and `page`.
* **Filters:** upstream filters and `ordering` as typed parameters.
* **Response (extends ADR 0006):** `context` gains `count`, `page`, `next_page`, `previous_page`, and, for cached answers, `cached_at` and `stale`.
* **`context.account` becomes `context.subdomain`** (ADR 0006's field, renamed with the glossary term **Subdomain**; "Account" means only the annual package). It follows `BOOKAMATE_SUBDOMAIN`.

### Consequences

* Good, because agents fill booking filters from a precise schema
* Good, because configuration lookups don't crowd the tool list
* Bad, because the lookup tool's schema is less precise than one tool per kind
