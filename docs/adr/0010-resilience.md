---
status: accepted
date: 2026-12-04
decision-makers: Daniel Wagner
---

# Resilience: One Request at a Time, Safe Retries, Timeouts

## Context and Problem Statement

bookamat processes one request per user at a time and answers an overlapping one with `429`; it also has hourly and daily limits, answered with `429` and `Retry-After` (upstream `basics.txt`, "Parallele Requests"; `general.txt`, "Limitierung der Zugriffe"). The client had no lock, no retries and httpx's default 5 s timeout. #38 and #39 sketched separate fixes.

## Decision Drivers

* Never break the one-request-per-user rule, even with concurrent calls on one client
* Survive transient failures without duplicating writes
* Honour `Retry-After`, but don't block a caller for long
* A community-standard library over hand-built backoff

## Considered Options

* `stamina` (on tenacity, opinionated defaults, typed, sync and async, a testing mode)
* `tenacity` directly
* `httpx-retries` (a transport)
* Hand-built retries

## Decision Outcome

Chosen option: "`stamina`", version 25.2 or later, whose retry predicate can return the wait, which is how `Retry-After` is honoured.

* **Lock:** one per client instance around the whole request, retries included (a thread lock in the sync client).
* **Retried for every method:** connection errors (the request never arrived).
* **Retried for GET, HEAD, OPTIONS, PUT, DELETE only:** read timeouts, `502`, `503`, `504`. POST and PATCH are never retried once sent.
* **`429`:** waited out while `Retry-After` fits the remaining budget, else raised at once as `api:429` with the wait.
* **Budget:** 3 attempts, 30 s total, exponential backoff with jitter.
* **Timeouts:** connect 5 s, read 30 s.
* Budget and timeouts are settings (ADR 0009).

### Consequences

* Good, because concurrent callers can't trigger bookamat's parallel-request `429`
* Good, because a retry can't create a booking twice
* Bad, because one client serializes all its callers, also unrelated ones
* Bad, because `stamina` is one more runtime dependency

### Confirmation

Tests against `bookamate-mock`, which enforces the parallel-request rule and can queue errors and delay answers.
