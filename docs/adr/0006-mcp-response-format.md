---
status: accepted
date: 2026-11-30
decision-makers: Daniel Wagner
---

# MCP Response Format: Context and Data Separation

Extended by [ADR 0012](0012-mcp-read-tools.md), which also renames `context.account` to `context.subdomain`.

## Context and Problem Statement

All bookamate MCP tools that operate on year/country-specific resources need to expose which parameters they used, while keeping the payload clean and consistent. This allows clients to inspect the context (for web UI links, debugging) without parsing the data.

## Decision Drivers

* Consistent structure across all MCP tools
* Easy extraction of metadata by clients
* Web UI integration (need all values for bookamat web UI links)
* Separation of concerns: metadata vs payload
* Predictable structure for all year/country-specific tools

## Considered Options

* context/data separation with fixed schema
* Include year/country in data payload
* Return flat response with all fields at top level
* Custom format per tool

## Decision Outcome

Chosen option: **All MCP tools that use a specific year and country** return:

```json
{
  "context": {
    "account": "<str | null>",
    "country": "<str>",
    "year": <int>
  },
  "data": {...}
}
```

Tools that are year/country-agnostic (e.g., list_user_accounts, which discovers the packages) return only `data` with no `context`.

### Consequences

* Good, because web UI integration: context contains all three values needed for bookamat web UI links
* Good, because separation of concerns: Metadata (context) is separate from payload (data)
* Good, because consistency: Uniform structure across all year/country-specific tools
* Good, because predictability: Clients can reliably extract context without knowing payload shape
* Good, because extensibility: context can grow in the future without breaking data consumers

## Pros and Cons of the Options

### context/data separation with fixed schema

* Good, because clear separation of metadata and payload
* Good, because easy to validate and parse
* Good, because context fields are always present and typed
* Good, because backward compatible: data can evolve independently

### Include year/country in data payload

* Bad, because mixes metadata with business data
* Bad, because clients need to know payload structure to extract context
* Bad, because inconsistent across different tool payloads

### Return flat response with all fields at top level

* Bad, because no separation between metadata and data
* Bad, because can clash with data field names
* Bad, because harder to extend

### Custom format per tool

* Bad, because inconsistent across tools
* Bad, because clients need per-tool knowledge

## More Information

Context fields:

* **context.account**: The bookamat web UI subdomain (e.g., "mycompany"), or null if not configured. Matches BOOKAMATE_ACCOUNT environment variable.
* **context.country**: Two-letter country code from the API (e.g., "at", "de").
* **context.year**: The year used for the request (e.g., 2026).
* **data**: The actual response payload, structure varies by tool.
