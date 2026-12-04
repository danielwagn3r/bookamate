---
status: accepted
date: 2026-12-04
decision-makers: Daniel Wagner
---

# Test Doubles for the Client in Unit Tests of Internal Components

Refines [ADR 0002](0002-local-mock-bookamat-server.md), which has tests run against `bookamate-mock` and rejects a fake or mocked client.

## Context and Problem Statement

ADR 0002 answers "What should stand in for bookamat?" and rejects a fake or mocked `bookamate` client because it "is a second stand-in that can drift from the real client" and because "the MCP tests would no longer exercise the real client underneath". Its outcome goes further than those reasons: "`bookamate-mcp` tests run the real client against it; nothing mocks the client".

The unit tests of `ConfigurationCache` (ADR 0007) need a fetch that waits until the test lets it go, to make calls overlap, and a clock the test moves. The mock answers at once, so they use a fake client. There the cache, not bookamat, is under test, and the tool tests still run the real client over the same path.

Does ADR 0002's rule cover unit tests of internal components whose collaborator is the client?

## Decision Drivers

* The reasons behind ADR 0002 stay intact: no stand-in for bookamat that drifts from the real client, and the real client is exercised where behaviour goes through it
* Timing, overlapping calls and a clock must be testable
* A test double must not encode guesses about bookamat beyond the upstream docs
* Effort stays small

## Considered Options

* Test doubles for the client in unit tests of internal components, under conditions
* `bookamate-mock` in-process through `httpx.ASGITransport`, with test middleware that holds requests
* No exception: such behaviour stays untested at the unit level

## Decision Outcome

Chosen option: "Test doubles for the client in unit tests of internal components, under conditions", because ADR 0002's reasons apply to tests that go through the client, and the conditions keep them intact for the rest.

ADR 0002's rule holds for tests that check behaviour through the client: the client's own tests and the MCP tool tests run the real client against `bookamate-mock`, and nothing replaces the client there. A unit test of an internal component whose behaviour the mock can't drive (timing, overlapping calls, a clock) may replace the client with a test double, when:

* the double is typed against a Protocol that `AsyncClient` satisfies, so pyright catches drift in names and signatures where the real client is passed;
* it answers with the upstream examples and fails with `BookamatError` codes as the client raises them (ADR 0004);
* the tool tests still cover the same path with the real client against the mock.

### Consequences

* Good, because concurrency and expiry are tested precisely, without timing tricks in the HTTP layer
* Good, because ADR 0002's rule stays as it was for every test that goes through the client
* Bad, because a Protocol checks signatures, not behaviour: which errors the client raises or how it pages can still drift in a double
* Bad, because "the mock can't drive it" is a judgement, and exceptions tend to be reached for because they are quicker

### Confirmation

Reviewers check that a test double for the client appears only in a unit test of an internal component, meets the three conditions, and that a tool test covers the same path with the real client. ADR 0002's Confirmation applies to every other test.

## Pros and Cons of the Options

### Test doubles for the client in unit tests of internal components, under conditions

* Good, because the test controls exactly when a fetch answers or fails
* Good, because it needs no change to `bookamate-mock` and no HTTP details in the test
* Bad, because the double repeats the upstream examples the mock already holds
* Bad, because it is a second stand-in, kept from drifting only by the conditions

### `bookamate-mock` in-process through `httpx.ASGITransport`

* Good, because the real client and the real mock answer, so ADR 0002 needs no exception
* Good, because ADR 0002 already names `ASGITransport` as an option
* Bad, because holding and counting requests needs ASGI middleware in the tests, and a cancelled call's behaviour depends on how the transport runs the request
* Bad, because a unit test of the cache then depends on the client, httpx and the mock

### No exception

* Good, because ADR 0002 stays as strict as it is worded
* Bad, because overlapping calls, a refresh during a fetch and expiry go untested, or are tested through timing that can be flaky
