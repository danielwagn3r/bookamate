---
status: proposed
date: 2026-11-30
---

# bookamat errors reach MCP clients as tool error results

Departs from [ADR 0004](0004-error-code-structure.md), "MCP mapping".

## Context and Problem Statement

ADR 0004 says a `BookamatError` maps to an MCP error: `code` to the MCP error code, `message` to its message, `errors` to its data.
Issue #31 builds the first tool, `list_user_accounts`, and has to decide how a `BookamatError` reaches the MCP client.
Two facts make ADR 0004's mapping impossible as written:

* An MCP error is a JSON-RPC error, and its code is an integer, so `"api:429"` can't be one.
* The MCP spec ([Tools, "Error Handling"](https://modelcontextprotocol.io/specification/latest/server/tools)) keeps protocol errors for unknown tools and invalid arguments. Errors in running a tool go in the tool result with `isError: true`, so the model sees them and can react, for example by asking the user to wait after a `429`.

How should a `BookamatError` reach the MCP client?

## Considered Options

* Tool error result through the SDK's `ToolError`, with `code`, `message` and `errors` as JSON in its text
* JSON-RPC error (`MCPError`) with a generic integer code and `code`, `message` and `errors` in its `data`
* Tool error result built by hand (`CallToolResult` with `isError` and `structuredContent`)

## Decision Outcome

Chosen option: "Tool error result through the SDK's `ToolError`", because it follows the MCP spec, it shows the model the whole error, and it uses the SDK's own error path rather than rebuilding it (CODING_STANDARDS.md, MCP Python SDK).

* The MCP server catches `BookamatError` where it uses the client and raises `ToolError` with `{"code": …, "message": …, "errors": …}` as JSON.
* The SDK sends it as a tool result with `isError: true` and one text block: "Error executing tool `<name>`:", a space, then that JSON.
* `BookamatError` itself and its `code` scheme stay as ADR 0004 defines them; only the MCP mapping changes.

### Consequences

* Good, because the model sees the code, message and field errors, and can act on them.
* Good, because each tool needs no error handling of its own beyond using the shared client context.
* Bad, because the error isn't machine-readable as structured content. A client has to parse the JSON after the SDK's prefix, and that prefix belongs to the SDK and may change.
* Neutral, because a hand-built `CallToolResult` can add `structuredContent` later without changing the text the model sees.
