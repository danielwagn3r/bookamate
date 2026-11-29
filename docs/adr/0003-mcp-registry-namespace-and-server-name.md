---
status: accepted
date: 2026-11-29
decision-makers: Daniel Wagner
---

# MCP Registry server name `name.wagners/bookamate-mcp`, proven by DNS

## Context and Problem Statement

`bookamate-mcp` is to be listed in the [MCP Registry](https://modelcontextprotocol.io/registry/about), from which most directories take their entries.
A listing is identified by its server name, `<namespace>/<name>`, and the namespace follows how the publisher logs in: GitHub login gives `io.github.<user>`, DNS or HTTP login gives the reverse of a domain the publisher owns ([authentication](https://modelcontextprotocol.io/registry/authentication)).
A server name can't be renamed or moved; changing it means a new listing.
Nothing is published yet, and this ADR settles only the name, because it is the part that can't be changed once the first version is listed. How releases are built and published is left to its own issue.
Which namespace, and which name within it?

## Decision Drivers

* The server name is permanent, so it should outlive a renamed account or a move to another forge.
* Publishing should need as few long-lived secrets as possible; the repo is public, and its CI has no secrets today.
* Whatever proves the namespace should be something kept alive anyway, not upkeep for this project alone.
* The listing should be easy to match to the PyPI package and to the `uvx bookamate-mcp` command, and not be confused with the `bookamate` client package.

## Considered Options

* Namespace `name.wagners`, proven by DNS on `wagners.name`
* Namespace `io.github.danielwagn3r`, proven by GitHub login
* Namespace from another personal domain, proven by DNS
* Namespace from a company domain, proven by DNS

## Decision Outcome

Chosen option: "Namespace `name.wagners`, proven by DNS on `wagners.name`", because it is the identity the repo already carries (every commit is authored and signed as `daniel@wagners.name`), the domain is kept for email regardless, and the name doesn't depend on the GitHub handle.

* The server name is `name.wagners/bookamate-mcp`: the PyPI identifier and the command name, kept apart from `bookamate`, which is a client, not a server.
* Only `bookamate-mcp` is listed. `bookamate` is installed as its dependency and carries no ownership marker.
* The domain owner alone controls DNS for `wagners.name`.
* Publishing from CI logs in with `mcp-publisher login dns --domain wagners.name`, with the private key as a secret of a GitHub environment that needs the maintainer's approval and accepts only `bookamate-mcp` release tags.

### Consequences

* Good, because the listing survives a renamed GitHub account or a move of the repo to another forge.
* Good, because the namespace matches the author identity that the history already shows publicly.
* Good, because the DNS record adds no domain upkeep: the domain is kept for email anyway.
* Bad, because publishing needs a long-lived private key as a CI secret, the first secret in the repo's CI, and that key has to be rotated by hand.
* Bad, because a TXT record on the apex of `wagners.name` must stay in place for as long as new versions are published; if the domain lapses, no new version can be listed.
* Neutral, because the name reads unusually (`name.wagners/…`); clients show it, nobody has to type it.

### Confirmation

When publishing is built, the package README carries `mcp-name: name.wagners/bookamate-mcp`, `server.json` uses the same name, and the release workflow logs in with `login dns`. Reviewers check that no other server name or namespace appears.

## Pros and Cons of the Options

### Namespace `name.wagners`, proven by DNS on `wagners.name`

* Good, because it is independent of GitHub.
* Good, because the domain is already kept for email and is the commit email's domain.
* Bad, because it needs a private key as a CI secret and a TXT record kept on the domain's apex.

### Namespace `io.github.danielwagn3r`, proven by GitHub login

* Good, because publishing from GitHub Actions uses OIDC and needs no secret.
* Good, because nothing outside GitHub has to be kept up.
* Neutral, because the repo URL and the PyPI project links depend on the handle anyway.
* Bad, because renaming the GitHub account, or moving the repo off GitHub, loses the namespace, and the name can only be replaced by a new listing.

### Namespace from another personal domain, proven by DNS

* Good, because it is independent of GitHub, like `name.wagners`.
* Bad, because the domain would be kept up for this listing alone, and it doesn't match the identity in the history.
* Bad, because it has the same CI secret as `name.wagners`.

### Namespace from a company domain, proven by DNS

* Bad, because it would present a personal project as a company product, and raise who the licensor is.
* Bad, because it has the same CI secret as `name.wagners`.

## More Information

* Ownership of a PyPI package is proven by `mcp-name: <server name>` in its README, which may be an HTML comment ([package types](https://modelcontextprotocol.io/registry/package-types)).
* A published version can't be changed or reused ([versioning](https://modelcontextprotocol.io/registry/versioning)).
* Revisit only if `wagners.name` is given up; changing the server name means a new listing and deprecating the old one.
