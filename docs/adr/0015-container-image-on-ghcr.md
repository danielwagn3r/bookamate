---
status: accepted
date: 2026-12-07
decision-makers: Daniel Wagner
---

# Container Image of bookamate-mcp on ghcr.io

Extends [ADR 0001](0001-uv-workspace-with-two-packages.md) and [ADR 0003](0003-mcp-registry-namespace-and-server-name.md): `bookamate-mcp` gets a third published artifact, a container image, listed under the same server name.

## Context and Problem Statement

Some agents and tools start MCP servers only through Docker: no client has a special Docker field, but each takes `command: "docker"` plus `args`, so what they need is a published image that `docker run -i` can start ([research note](../research/dockerized-mcp-servers.md), "Per-client support"). `bookamate-mcp` shipped only as a PyPI package for `uvx`. Should it also ship as an image, and in what shape (#105)?

## Considered Options

* A stdio image of the local server, on ghcr.io, released in lockstep and listed in the MCP Registry
* The same, on docker.io
* A remote server over Streamable HTTP, hosted as a container
* No image: PyPI and `uvx` only

## Decision Outcome

Chosen option: "A stdio image on ghcr.io", because it reaches the agents that need Docker without changing what the server is: the same local stdio server, with the user's own credentials, as with `uvx`.

* The image is `ghcr.io/danielwagn3r/bookamate-mcp`, tagged `X.Y.Z` and `latest` for every release (ADR 0014). Docs and the MCP Registry name `X.Y.Z`.
* It holds exactly the release's own wheels, the bytes uploaded to PyPI, with the locked dependencies, on `python:3.14-slim` pinned by digest, as a non-root user with `ENTRYPOINT ["bookamate-mcp"]`. No secrets inside: configuration comes from `docker run -e` at runtime.
* It's built for linux/amd64 and linux/arm64, with Docker's SBOM and provenance attestations and a GitHub build provenance attestation. There's no separate signing key: as on PyPI, the build's identity is the release workflow.
* `release.yml` smoke-tests the image before anything is uploaded, and pushes it after the PyPI upload, before the MCP Registry step. The smoke test runs the image without a network (`--network none`): it starts over stdio and lists this workspace's tools. Calls against bookamat stay with the server's own tests against `bookamate-mock`; host networking, which a call from the container would need, is ruled out.
* `server.json` lists it as a second package (`registryType: "oci"`); the image's label `io.modelcontextprotocol.server.name` claims the server name. `scripts/check_server_json.py` checks both against each other.
* Out of scope: a remote server would change the project's delivery model (OAuth, holding users' bookamat API keys, ADR 0011's configuration cache per stdio session), and needs a decision of its own. A listing in Docker's MCP Catalog is Docker's to review, not part of this. docker.io may follow on request; ghcr.io needs no account or secret beyond the workflow's token.

### Consequences

* Good, because agents that start servers only through Docker can use `bookamate-mcp`, with the same tools and the same credentials model.
* Good, because the image and PyPI carry the same bytes, and a broken image stops the release before any upload.
* Bad, because a third artifact means a third place to keep up: the base image's digest (Dependabot), the image job, and the first release's one-time step of making the ghcr.io package public.
* Bad, because a version tag on ghcr.io, unlike a PyPI file, can be overwritten; only the release workflow and the tag rules keep it equal to what PyPI holds.
