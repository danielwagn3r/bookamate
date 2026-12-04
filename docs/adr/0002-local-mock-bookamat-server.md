---
status: accepted
date: 2026-11-29
decision-makers: Daniel Wagner
---

# Tests run against a local mock bookamat server

Refined by [ADR 0008](0008-test-doubles-for-the-client-in-unit-tests.md): test doubles for the client in unit tests of internal components.

## Context and Problem Statement

No test, CI job or other automation calls the live bookamat API: bookamat has no test environment and the account is audited.
Tests of both `bookamate` and `bookamate-mcp` still need something to stand in for bookamat, for the async client and the generated sync client alike, and developers have no safe way to try write operations in an agent.
What should stand in for bookamat?

## Decision Drivers

* We don't know how bookamat behaves internally beyond its documentation, so the stand-in should encode as few guesses as possible.
* Effort must stay controllable.
* The real client code (requests, authentication, parsing, error mapping) should run unchanged in tests.
* Developers should be able to try write operations, in an agent or with the `.http` files, without touching the real account.
* Recorded responses from the real account must not end up in the repo.

## Considered Options

* Local mock server that the client reaches by redirecting its base URL
* Per-call HTTP stubs registered in each test
* Fake or mocked `bookamate` client for the MCP server's tests
* Record and replay of real responses

## Decision Outcome

Chosen option: "Local mock server", because the client runs unchanged against it, the same server serves tests and manual trials of write operations, and effort is controlled by mocking only the resources and methods actually needed.

* The mock is its own unpublished workspace package, `bookamate-mock` (import package `bookamate_mock`), built with FastAPI and served by uvicorn; both stay dev dependencies.
* FastAPI rather than the standard library's `http.server`, because the mock will grow towards all resources, including writes such as creating open bookings, and routing, parsing and validation by hand would grow with it.
* It imports nothing from `bookamate` or `bookamate_mcp` and builds its responses from the upstream documentation's examples, adjusted for any deviation recorded in `docs/bookamat-api/<resource>.md`. Sharing the client's models would let the client check itself.
* It keeps in-memory state per mocked resource, starts with selected resources and methods, and answers everything else with `501 Not Implemented` and a "not mocked" message, so a test fails loudly instead of getting an invented answer.
* Errors follow bookamat's documented status codes and bodies: exception handlers replace FastAPI's default `422` and error responses.
* Responses are built from the documented examples as raw data, not filtered through `response_model`, so fields the client must tolerate still reach it.
* It checks that requests are authenticated in bookamat's format but accepts any credentials, and its data is synthetic.
* Tests start it on a free local port with a pytest fixture (uvicorn in a thread of the test process), reset its state before each test, and pass its address to the client as `base_url`. `bookamate-mcp` tests run the real client against it; nothing mocks the client.
* Developers start it by hand with `uv run bookamate-mock` and point `bookamate-mcp` or the `.http` files at it.

### Consequences

* Good, because the client is tested over real HTTP exactly as it will talk to bookamat, apart from the base URL.
* Good, because write operations can be tried in an agent without touching the audited account.
* Good, because one stand-in serves both packages and both client variants.
* Bad, because the mock's behaviour is still our reading of the docs; a wrong reading passes in both the mock and the client.
* Bad, because it is a third workspace package to maintain, and its state handling is code that needs its own tests.
* Bad, because the client needs a configurable base URL, which a careless configuration could point at the wrong server.

### Confirmation

Reviewers check that new tests run against `bookamate-mock` rather than adding stubs or a client mock, and that `bookamate-mock` imports nothing from the other packages.
The mock stays faithful through a manual loop: a developer checks the endpoint by hand with the resource's `.http` file, records any deviation in `docs/bookamat-api/<resource>.md` with the date and how it was verified, and updates the mock and its tests.

## Pros and Cons of the Options

### Local mock server

* Good, because the scope grows resource by resource, only as far as needed.
* Good, because it uses the same path as production, a real HTTP connection to a base URL.
* Good, because FastAPI validates requests strictly and lists the mocked endpoints at `/docs`.
* Bad, because FastAPI's defaults (its `422` error format, response filtering) must be overridden so the mock looks like bookamat, not like FastAPI.
* Bad, because tests start a server, which is slower than calling code in-process; httpx's `ASGITransport` can be added if that matters.

### Per-call HTTP stubs

* Good, because each test states exactly the requests and responses it relies on, and nothing more is assumed.
* Good, because it needs no extra package.
* Bad, because flows over several requests (pagination, create then read) need stub sequences spelled out per test.
* Bad, because it gives developers nothing to try write operations against.

### Fake or mocked `bookamate` client for the MCP server's tests

* Good, because MCP tests wouldn't need to know HTTP details.
* Bad, because it is a second stand-in that can drift from the real client.
* Bad, because the MCP tests would no longer exercise the real client underneath.

### Record and replay of real responses

* Good, because responses are real.
* Bad, because recordings come from the audited real account and must contain no real booking data.
* Bad, because they go stale and cannot be refreshed automatically.
