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
uv run pre-commit install         # once: run the hooks on every commit
uv run pytest
uv run pre-commit run --all-files # ruff, pyright, markdownlint, gitleaks, zizmor, sync-client check
```

CI runs these on every pull request and on every push to `main`. Tests run against `bookamate-mock`, a local mock of the bookamat API, and never call a real account.

`uv run python scripts/fetch_api_docs.py` mirrors the upstream docs into `docs/bookamat-api/upstream/` (gitignored, German, one `.txt` per page). Each version it finds goes into a new folder named after the fetch time (`2026-11-30T160515Z`), `upstream/latest` points at the newest, and older folders stay untouched, so `diff -r` shows what changed between any two. A fetch without changes writes nothing. For each new version it finds compared with the previous one, the script adds an entry to the tracked [`docs/bookamat-api/upstream-changes.md`](docs/bookamat-api/upstream-changes.md): the new upstream changelog entries and the pages added, removed and changed; fill in its `Affects:` line before committing. Rerun it before working on a resource and after a new upstream changelog entry; it lists the changed pages and prints the newest changelog date. `--dry-run` downloads and reports the changes without writing; `--base-url` mirrors from another docs root. The first run after updating moves an older flat mirror into a dated folder.

SonarQube analysis runs locally against your own server: set `SONAR_HOST_URL` and `SONAR_TOKEN` in `.env`, then `uv run pytest --cov --cov-report=xml && uv run --env-file .env pysonar`. The settings (project key, sources, exclusions) are in `[tool.sonar]` in `pyproject.toml`.

### Keeping secrets and real data out of the repo

The repo is public and must never contain credentials or data from a real bookamat account. [gitleaks](https://github.com/gitleaks/gitleaks) checks this in the pre-commit hook and again in CI, since a local hook can be skipped. GitHub push protection is enabled as a further check.

### Credentials during development

Credentials live in one `.env` file in the repo root, which is gitignored; start it from the committed template with `cp .env.example .env`. It holds one set of variables per environment: the plain names for your real account, the same names with `MOCK` for the mock server, which accepts any value.

```dotenv
BOOKAMATE_USERNAME=your-username
BOOKAMATE_API_KEY=your-api-key
# Optional: your web UI subdomain, as in https://your-account.bookamat.com/, for links
# into the web UI. The API doesn't expose it.
BOOKAMATE_ACCOUNT=your-account

# Optional; defaults to https://www.bookamat.com/api/v1/
# BOOKAMATE_BASE_URL=

BOOKAMATE_MOCK_USERNAME=dev
BOOKAMATE_MOCK_API_KEY=dummy
```

Tools load the file; the code only reads environment variables and never opens `.env` itself:

- `uv run --env-file /path/to/bookamate/.env …` for the client and the MCP server (used in the agent setups below). Variables already set in the environment win over the file.
- `{{$dotenv %keyVar}}` in the `.http` files. VS Code's [REST Client](https://marketplace.visualstudio.com/items?itemName=humao.rest-client) finds the root `.env` by searching upwards from the `.http` file, and the selected REST Client environment names which set to read.
- `"envFile": "${workspaceFolder}/.env"` in a `launch.json` debug configuration.

Define the REST Client environments in your VS Code user settings (or `.vscode/settings.json`, which is gitignored). They hold no secrets, only the base URL and the names of the variables to read:

```jsonc
"rest-client.environmentVariables": {
  "live": { "baseUrl": "https://www.bookamat.com/api/v1", "userVar": "BOOKAMATE_USERNAME", "keyVar": "BOOKAMATE_API_KEY" },
  "mock": { "baseUrl": "http://127.0.0.1:8000/api/v1", "userVar": "BOOKAMATE_MOCK_USERNAME", "keyVar": "BOOKAMATE_MOCK_API_KEY" }
}
```

Keep credentials out of every other file, including `.vscode/`, `launch.json`, `*.code-workspace` files and `.http` files.

### Trying your working copy in an agent

To try local changes in a real client, point it at `uv run` in your checkout. `uv run` runs the source as it is on disk, so every server restart picks up your edits.

The server then talks to your real bookamat account. bookamat has no test environment and the account is audited, so try only reading this way. To try writing, use the mock server instead (see below).

Use a name of its own (here `bookamate-dev`) so it can sit next to an installed version.

#### Claude Code

```sh
claude mcp add bookamate-dev -- uv run --env-file /path/to/bookamate/.env --directory /path/to/bookamate bookamate-mcp
```

Check that it is connected with `/mcp`. After changing code, reconnect it in `/mcp` (or restart Claude Code). Remove it with `claude mcp remove bookamate-dev`.

#### Mistral Vibe

Add to `~/.vibe/config.toml`, then restart Vibe:

```toml
[[mcp_servers]]
name = "bookamate-dev"
transport = "stdio"
command = "uv"
args = ["run", "--env-file", "/path/to/bookamate/.env", "--directory", "/path/to/bookamate", "bookamate-mcp"]
```

#### Without an agent

The MCP Inspector lists the tools and shows their raw results:

```sh
npx @modelcontextprotocol/inspector uv run --env-file /path/to/bookamate/.env --directory /path/to/bookamate bookamate-mcp
```

### Trying writes against the mock server

Start the mock with `uv run bookamate-mock` and register a second server that points at the base URL it prints, with dummy credentials instead of the `.env` file. It accepts any credentials, and its data is synthetic. Only the resources and methods it mocks are available; everything else answers `501 Not Implemented`.

```sh
claude mcp add bookamate-mock-dev \
  -e BOOKAMATE_BASE_URL=http://127.0.0.1:8000/api/v1/ -e BOOKAMATE_USERNAME=dev -e BOOKAMATE_API_KEY=dummy \
  -- uv run --directory /path/to/bookamate bookamate-mcp
```

## License

[Apache License 2.0](LICENSE)
