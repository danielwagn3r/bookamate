---
status: accepted
date: 2026-11-30
decision-makers: Daniel Wagner
---

# Error Code Structure: Flat BookamatError with Prefixed Codes

## Context and Problem Statement

The client needs a consistent error model that maps bookamat API errors to client exceptions to MCP tool errors. We considered a class hierarchy vs. a flattened single class with prefixed codes.

## Decision Drivers

* Simple to implement and use
* Easy to extend with new error types
* Consistent structure across all errors
* Filterable by error source (API vs client)
* Mappable to MCP error format

## Considered Options

* Class hierarchy (BookamatError base, ApiError, ClientError subclasses)
* Flat single BookamatError class with prefixed string codes

## Decision Outcome

Chosen option: Flat single BookamatError class with prefixed string codes.

### Consequences

* Good, because one class to catch, easy to extend
* Good, because filterability: error.code.startswith("api:") distinguishes API vs client errors
* Good, because consistency: Same structure for all errors, regardless of source

## Pros and Cons of the Options

### Class hierarchy

* Bad, because requires catching multiple exception types
* Bad, because harder to extend with new error categories
* Neutral, because matches traditional OOP patterns

### Flat single BookamatError class with prefixed string codes

* Good, because one class to catch for all errors
* Good, because easy to add new error types by adding new prefixes
* Good, because prefix-based filtering works without isinstance checks
* Good, because simple and consistent structure

## More Information

The BookamatError class has the following structure:

* code: str (e.g. api:400, client:missing_credentials)
* message: str (human-readable summary)
* errors: dict[str, list[str]] (field errors from upstream, always present)

Prefixes:

* API errors: api:{status_code} - e.g. api:400, api:401, api:404
* Client errors: client:{reason} - e.g. client:missing_credentials, client:invalid_country

MCP mapping:

* A BookamatError is a tool execution error ([MCP spec, Tools, "Error Handling"](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#error-handling)): the tool result has `isError: true` and one text block.
* The text is `<code>: <message>`, followed by one line `<field>: <error>` per field error, e.g. `api:429: Parallel requests are not allowed. Please wait for the response of your previous request.`
* Protocol errors (JSON-RPC errors) stay with the MCP SDK, for unknown tools and malformed requests.

Amended on 2026-11-30 while building the first tool (#31): the mapping first read "code maps to MCP error code, message to MCP error message, errors to MCP error data". That names a JSON-RPC protocol error, whose code is an integer and which the spec reserves for problems with the request itself. The error model above is unchanged.
