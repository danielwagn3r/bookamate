# Two packages in one uv workspace

Partly superseded by [ADR 0014](0014-one-version-and-tag-for-both-packages.md): the packages are released together, under one version and tag, not each on its own.

## Context and Problem Statement

The repo ships a client for the bookamat API and a local MCP server built on it.
Should they be one Python distribution or two, and how should the repo be laid out?

## Considered Options

* Two distributions, `bookamate` and `bookamate-mcp`, in one uv workspace under `packages/<name>/`
* One distribution `bookamate` with an `[mcp]` extra, in a single root `src/` and `tests/`

## Decision Outcome

Chosen option: "Two distributions in one uv workspace", because agent users install the server as `uvx bookamate-mcp`, client users don't get the MCP SDK and its dependencies, and each package can be released on its own.
Each package has its own `src/`, `tests/` and `pyproject.toml`; `docs/` and `scripts/` stay at the root.
A third workspace package, the mock server `bookamate-mock`, is not published (ADR 0002).

### Consequences

* Good, because the server's install command is short, which matters in `claude mcp add` and other agent configs.
* Good, because a change to the MCP tools doesn't force a client release, and vice versa.
* Bad, because there are two `pyproject.toml` files and two releases to maintain.
* Bad, because the workspace installs both packages into one dev environment, so "`bookamate` never imports `bookamate_mcp`" isn't enforced by packaging and needs a lint rule.
