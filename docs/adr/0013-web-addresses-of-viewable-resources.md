---
status: accepted
date: 2026-12-04
decision-makers: Daniel Wagner
---

# Web Addresses: a Capability of the Things the Web UI Shows

Extends [ADR 0009](0009-client-architecture.md).

## Context and Problem Statement

The client could link into the web UI with `client.web_url(country, year, path)`: any path the caller made up, under the user's Subdomain. The caller had to know the web UI's paths, which neither the API nor the upstream docs describe, and the call repeated the Account's country and year that the Account view already holds. How should the client offer links into the web UI?

## Considered Options

* A free path on the client, as before
* A capability of the Account view and of each resource with a page in the web UI, from recorded paths
* A method on each model (`booking.web_url()`)

## Decision Outcome

Chosen option: "a capability of the Account view and of each resource with a page in the web UI", because the paths become the client's knowledge instead of the caller's, and only what has a page offers a link.

* The Account view links to its dashboard: `client.account(country, year).web_url()`.
* A resource with a list page in the web UI declares its path and offers `web_url()`; one with item pages will also offer `item_web_url(id)`, added with the first such resource. A resource without a page offers neither, so a type checker catches the call.
* The paths are the ones recorded in `docs/bookamat-api/web-ui.md`, which the maintainer takes from the web UI.
* Without a Subdomain, a link raises an error naming `BOOKAMATE_SUBDOMAIN`.

### Consequences

* Good, because a caller gets a link without knowing the web UI, and a typo in a path can't produce a link that looks right.
* Good, because models stay plain data shared by both clients; they need no Subdomain.
* Bad, because a link to a page nobody has recorded isn't available until its path is added to the notes and the resource.
* Bad, because the web UI can move a page without notice; nothing checks the paths, so a moved page only shows up as a broken link.
