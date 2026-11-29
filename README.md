# bookamate

Python client (`bookamate`) and local MCP server (`bookamate-mcp`) for the [bookamat API](https://www.bookamat.com/dokumentation/api/v1/index.html), in one uv workspace. Unofficial; not affiliated with or endorsed by bookamat.

> **Status:** early development, not yet released.

## Packages

| Package | What it is |
| --- | --- |
| `bookamate` | Typed client for the bookamat API, async with a generated sync variant |
| `bookamate-mcp` | Local MCP server for AI agents such as Claude Code and Mistral Vibe, built on `bookamate` |
| `bookamate-mock` | Local mock of the bookamat API for tests and for trying things out; not published |

The MCP server runs only locally, over stdio, with your own bookamat username and personal API key. It talks to bookamat directly; there is no hosted version. Note that your agent's MCP client passes tool results, including booking data, to the AI provider behind it.

## Development

```sh
uv sync --all-packages
uv run pytest
uv run pyright
uv run ruff check
uv run ruff format --check
```

CI runs these on every pull request and on every push to `main`. Tests run against `bookamate-mock`, a local mock of the bookamat API, and never call a real account.

### Keeping secrets and real data out of the repo

The repo is public and must never contain credentials or data from a real bookamat account. [gitleaks](https://github.com/gitleaks/gitleaks) checks this in the pre-commit hook and again in CI, since a local hook can be skipped. GitHub push protection is enabled as a further check.

### Trying your working copy in an agent

To try local changes in a real client, point it at `uv run` in your checkout. `uv run` runs the source as it is on disk, so every server restart picks up your edits.

The server then talks to your real bookamat account. bookamat has no test environment and the account is audited, so try only reading this way. To try writing, use the mock server instead (see below).

Use a name of its own (here `bookamate-dev`) so it can sit next to an installed version.

#### Claude Code

```sh
claude mcp add bookamate-dev -- uv run --directory /path/to/bookamate bookamate-mcp
```

Check that it is connected with `/mcp`. After changing code, reconnect it in `/mcp` (or restart Claude Code). Remove it with `claude mcp remove bookamate-dev`.

#### Mistral Vibe

Add to `~/.vibe/config.toml`, then restart Vibe:

```toml
[[mcp_servers]]
name = "bookamate-dev"
transport = "stdio"
command = "uv"
args = ["run", "--directory", "/path/to/bookamate", "bookamate-mcp"]
```

#### Without an agent

The MCP Inspector lists the tools and shows their raw results:

```sh
npx @modelcontextprotocol/inspector uv run --directory /path/to/bookamate bookamate-mcp
```

### Trying writes against the mock server

Start the mock with `uv run bookamate-mock` and point `bookamate-dev` at the address it prints instead of bookamat. It accepts any credentials, and its data is synthetic. Only the resources and methods it mocks are available; everything else answers `501 Not Implemented`.

## License

[Apache License 2.0](LICENSE)
