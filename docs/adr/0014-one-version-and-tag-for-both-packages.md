---
status: accepted
date: 2026-12-07
decision-makers: Daniel Wagner
---

# One Version and One Release Tag for Both Packages

Departs from [ADR 0001](0001-uv-workspace-with-two-packages.md) in one point: the packages are no longer released on their own. The workspace with two distributions stands.

## Context and Problem Statement

ADR 0001 chose two distributions partly so "each package can be released on its own", and the release workflow (#24) followed it with one tag per package, `bookamate-vX.Y.Z` and `bookamate-mcp-vX.Y.Z`. After the first release (0.1.0) this proved confusing: two tag families, two GitHub Releases per change whose generated notes list every merged pull request anyway, a "Latest" badge that alternates between the packages, and a changelog that mixes both. The project has one maintainer and one repository, and `bookamate-mcp` is the client's main consumer. Should the packages keep separate versions and tags (#100)?

## Considered Options

* Lockstep: one version for both packages, one tag `vX.Y.Z` that releases both
* Separate versions and tags per package, as in #24, with the notes sorted per package by labels
* One tag, releasing only the packages that changed since the previous one

## Decision Outcome

Chosen option: "Lockstep", because it makes a release one decision with one tag, one GitHub Release and one changelog, and it removes the confusion without new machinery. Releasing only changed packages would bring back per-package versions; sorting notes by labels would keep two tag families.

* The version stands in both `pyproject.toml` files and in `server.json`; `scripts/check_server_json.py`, a pre-commit hook, checks that they agree.
* `bookamate-mcp` requires exactly its own version of the client, `bookamate==X.Y.Z`: the combination released together is the one tested together. The same hook checks the pin.
* Every tag `vX.Y.Z` releases both packages to PyPI, `bookamate-mcp` to the MCP Registry, and one GitHub Release (`.github/workflows/release.yml`).
* SemVer applies to the pair: a breaking change in either package raises the major version of both (`CODING_STANDARDS.md`).
* The earlier per-package tags, `bookamate-v…` and `bookamate-mcp-v…` up to 0.1.1, and their GitHub Releases stay as history; `v0.1.2` is the first shared release. (0.1.1 was released through the per-package tags before this change was merged; a later `v0.1.1` tag published nothing new, and it and its release were removed, #102.)

### Consequences

* Good, because a release is one tag, one run and one GitHub Release, and the "Changelog" link on PyPI lists both packages' history in one place.
* Good, because users get a server and client that were released, and tested, together.
* Bad, because a change to one package also releases the other, under a version with no change of its own.
* Bad, because the exact pin keeps someone who uses both packages in one environment on the matching client version.
