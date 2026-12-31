# bookamate

[![CI on main](https://github.com/danielwagn3r/bookamate/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/danielwagn3r/bookamate/actions/workflows/ci.yml?query=branch%3Amain)
[![bookamate version on PyPI](https://img.shields.io/pypi/v/bookamate?label=bookamate)](https://pypi.org/project/bookamate/)
[![bookamate-mcp version on PyPI](https://img.shields.io/pypi/v/bookamate-mcp?label=bookamate-mcp)](https://pypi.org/project/bookamate-mcp/)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/bookamate)](https://pypi.org/project/bookamate/)
[![bookamate-mcp MCP server – quality and maintenance score on Glama](https://glama.ai/mcp/servers/danielwagn3r/bookamate/badges/score.svg)](https://glama.ai/mcp/servers/danielwagn3r/bookamate)
[![bookamate-mcp on mcprush – security score](https://mcprush.com/badge/bookamate-mcp/score.svg)](https://mcprush.com/to/bookamate-mcp?ref=badge)

Python client (`bookamate`) and local MCP server (`bookamate-mcp`) for the [bookamat API](https://www.bookamat.com/dokumentation/api/v1/index.html), in one uv workspace. Unofficial; not affiliated with or endorsed by bookamat.

> **Status:** read-only: bookings, inventories, attachments, reports and configuration; no writes yet. Interfaces may change before 1.0.

## Packages

| Package | What it is |
| --- | --- |
| `bookamate` | Typed client for the bookamat API, async with a generated sync variant |
| `bookamate-mcp` | Local MCP server for AI agents such as Claude Code and Mistral Vibe, built on `bookamate` |
| `bookamate-mock` | Local mock of the bookamat API for tests and for trying things out; not published |

The MCP server runs only locally, over stdio, with your own bookamat username and personal API key. It talks to bookamat directly; there is no hosted version. Note that your agent's MCP client passes tool results, including booking data, to the AI provider behind it.

## Settings

The client and the MCP server take their settings from environment variables. With the client, an argument to `Client(...)` or `AsyncClient(...)` wins over its variable.

| Variable | Argument | Default | What it is |
| --- | --- | --- | --- |
| `BOOKAMATE_USERNAME` | `username` | required | Your bookamat username |
| `BOOKAMATE_API_KEY` | `api_key` | required | Your personal API key, under "Mein Account" in bookamat |
| `BOOKAMATE_BASE_URL` | `base_url` | `https://www.bookamat.com/api/v1/` | The API root; point it at `bookamate-mock` for tests |
| `BOOKAMATE_SUBDOMAIN` | `subdomain` | none | Your Subdomain, as in `https://<subdomain>.bookamat.com/`, for links into the web UI |
| `BOOKAMATE_RETRY_ATTEMPTS` | `retry_attempts` | `3` | Attempts per request, the first included |
| `BOOKAMATE_RETRY_TIMEOUT` | `retry_timeout` | `30` | Seconds all attempts of one request may take |
| `BOOKAMATE_CONNECT_TIMEOUT` | `connect_timeout` | `5` | Seconds to wait for a connection |
| `BOOKAMATE_READ_TIMEOUT` | `read_timeout` | `30` | Seconds to wait for an answer |

A client sends one request at a time, since bookamat rejects parallel requests of one user. It retries connection errors, and for reading requests also timeouts and `502`, `503` and `504`; it never resends a `POST` or `PATCH` that reached bookamat. A `429` is retried after its `Retry-After` when that fits the time left; a longer wait, e.g. a reached hourly limit, is raised at once as `api:429`, with the wait at the end of its message. A `429` without `Retry-After` is retried like a `503`.

Neither reads a `.env` file itself. To keep the values in one, let the tool that starts the program load it, e.g. `uv run --env-file` or `uvx --env-file`.

### Registering the MCP server from PyPI

Point your agent at `uvx` with the absolute path of your `.env` file, e.g. in Claude Code:

```sh
claude mcp add bookamate -- uvx --env-file /absolute/path/to/.env bookamate-mcp
```

The path must be absolute: the agent starts the server from a working directory of its own.

### Running the MCP server in Docker

Each release is also a container image, `ghcr.io/danielwagn3r/bookamate-mcp`, for agents that start MCP servers through Docker (ADR 0015). It's the same local stdio server, not a hosted one: the agent runs `docker run -i`, and your credentials go in as environment variables when it starts. Name the release's version, `X.Y.Z`, rather than `latest`, so an update stays your choice. `--read-only` and `--cap-drop ALL` are optional, and recommended: the server writes nothing and needs no privileges.

In Claude Code, `-e` before `--` hands the variables to `docker`, and `-e NAME` without a value passes them on into the container:

```sh
claude mcp add bookamate -e BOOKAMATE_USERNAME=<username> -e BOOKAMATE_API_KEY=<api key> -- \
  docker run -i --rm --read-only --cap-drop ALL \
  -e BOOKAMATE_USERNAME -e BOOKAMATE_API_KEY ghcr.io/danielwagn3r/bookamate-mcp:X.Y.Z
```

Claude Desktop (`claude_desktop_config.json`) and Gemini CLI (`settings.json`) take this shape. Others take the same `command`, `args` and `env` with fields of their own: VS Code's `mcp.json` under `servers`, with `"type": "stdio"`; Copilot CLI with `"type": "local"` and `"tools": ["*"]`; Mistral Vibe as `[[mcp_servers]]` in TOML, with `transport = "stdio"`. See `docs/research/dockerized-mcp-servers.md` for each.

```json
{
  "mcpServers": {
    "bookamate": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm", "--read-only", "--cap-drop", "ALL",
        "-e", "BOOKAMATE_USERNAME", "-e", "BOOKAMATE_API_KEY",
        "ghcr.io/danielwagn3r/bookamate-mcp:X.Y.Z"
      ],
      "env": { "BOOKAMATE_USERNAME": "<username>", "BOOKAMATE_API_KEY": "<api key>" }
    }
  }
}
```

Add `-e BOOKAMATE_SUBDOMAIN` the same way for links into the web UI. claude.ai and ChatGPT accept only remote servers, so they can't use the image; see `docs/research/dockerized-mcp-servers.md`.

## Development

### Commands

Run from the repo root. Where a command needs an absolute path, replace `/path/to/bookamate` with your checkout. The sections below explain them and link back here.

| Task | Command | Note |
| --- | --- | --- |
| Set up | `uv sync --all-packages` | |
| Install the hooks | `uv run pre-commit install` | Once; the hooks then check every commit and its message. Run it again when `default_install_hook_types` in `.pre-commit-config.yaml` changes |
| Tests | `uv run pytest` | One package: `uv run pytest packages/bookamate` |
| Lint and types | `uv run ruff check --fix && uv run ruff format && uv run pyright` | |
| All hooks | `uv run pre-commit run --all-files` | ruff, pyright, markdownlint, gitleaks, zizmor, actionlint, sync-client check, basic file checks. Tracked files only: `git add` new files first |
| Regenerate the sync client | `uv run python scripts/generate_sync.py` | After changing `_async/`; commit both together |
| SonarQube analysis | `uv run pytest --cov --cov-report=xml && uv run --env-file .env pysonar` | Needs `SONAR_HOST_URL` and `SONAR_TOKEN` in `.env` |
| Check the upstream docs for changes | `uv run python scripts/fetch_api_docs.py --dry-run` | Downloads and reports, writes nothing |
| Refresh the upstream docs mirror | `uv run python scripts/fetch_api_docs.py` | Maintainer only; then the steps in `docs/bookamat-api/refresh.md` |
| Probe the live API, report only | `uv run --env-file .env python scripts/probe_api.py --dry-run` | Maintainer only, real account: GET, HEAD and OPTIONS on every documented path (about 130 requests), one at a time. Keeps status, headers, OPTIONS and error bodies, and only the shape of GET bodies; names each path whose documented methods differ from its `Allow` header. `--page bookings` for one upstream page, `--package at/2025` for another year |
| Record the live probe | `uv run --env-file .env python scripts/probe_api.py` | Maintainer only; writes `docs/bookamat-api/live/<time>/`, one folder per upstream page with `reads.json` (GET), `writes.json` (write schemas from OPTIONS) and `http.json` (statuses, headers), and points `latest` at it when something changed |
| Compare the models with the live probe | `uv run python scripts/check_models.py` | Local files only: reads `docs/bookamat-api/live/latest/`; lists each difference: fields, types and required from GET bodies; fields, types, read-only and max. length from OPTIONS where the resource takes writes; names write-only fields (writable, sent by no GET answer) without counting them |
| Check the versions and `bookamate-mcp`'s MCP Registry listing | `uv run python scripts/check_server_json.py` | Local files only; also a pre-commit hook. Fails when the two packages' versions differ, `bookamate-mcp` doesn't pin `bookamate==<version>`, `server.json`'s versions differ from it, its name from the README's one `mcp-name` marker or the Dockerfile's one `io.modelcontextprotocol.server.name` label, its packages aren't exactly PyPI's `bookamate-mcp` and the image `ghcr.io/danielwagn3r/bookamate-mcp:<version>` with the same variables, or the client's README carries a marker |
| Smoke-test a server command | `uv run python scripts/smoke_mcp.py -- <command>` | Runs the command over stdio and checks that it initializes and lists this workspace's tools; calls no tool, so needs no credentials or network. `release.yml` runs it on the image: `-- docker run -i --rm --network none bookamate-mcp:test` |
| Check a release tag | `uv run python scripts/check_release.py vX.Y.Z` | What `release.yml` checks first: the tag is `vX.Y.Z` and both packages' version, and neither PyPI nor the MCP Registry has that version yet (needs the network); see [Releasing](#releasing) |
| Start the mock server | `uv run bookamate-mock` | Prints its base URL; `--host` and `--port` change it (default `127.0.0.1:8000`) |
| MCP Inspector against the mock | `npx @modelcontextprotocol/inspector -e BOOKAMATE_BASE_URL=http://127.0.0.1:8000/api/v1/ -e BOOKAMATE_USERNAME=dev -e BOOKAMATE_API_KEY=dummy -- uv run --directory /path/to/bookamate bookamate-mcp` | Mock running. `-e` variables go before `--`. Optional: `--protocol-era auto` before `--` (web UI only; the Inspector defaults to `legacy`) |
| MCP Inspector against your account | `npx @modelcontextprotocol/inspector -- uv run --env-file /path/to/bookamate/.env --directory /path/to/bookamate bookamate-mcp` | Real account: read only. Optional: `--protocol-era auto` before `--` (web UI only) |
| One MCP call without a browser | `npx @modelcontextprotocol/inspector --cli -e BOOKAMATE_BASE_URL=http://127.0.0.1:8000/api/v1/ -e BOOKAMATE_USERNAME=dev -e BOOKAMATE_API_KEY=dummy --method tools/list -- uv run --directory /path/to/bookamate bookamate-mcp` | Mock running. `--cli` comes first; call a tool with `--method tools/call --tool-name list_user_accounts` |
| Register in Claude Code against the mock | `claude mcp add bookamate-mock-dev -e BOOKAMATE_BASE_URL=http://127.0.0.1:8000/api/v1/ -e BOOKAMATE_USERNAME=dev -e BOOKAMATE_API_KEY=dummy -- uv run --directory /path/to/bookamate bookamate-mcp` | Mock running |
| Register in Claude Code against your account | `claude mcp add bookamate-dev -- uv run --env-file /path/to/bookamate/.env --directory /path/to/bookamate bookamate-mcp` | Real account: read only |
| Remove a Claude Code registration | `claude mcp remove bookamate-dev` | Or `bookamate-mock-dev` |

### Checks, upstream docs and SonarQube

CI runs the tests and all hooks on every pull request and on every push to `main`. The job `lowest dependencies` runs the packages' tests again, on each supported Python, with the lowest versions their requirements allow, once for all packages and once for `bookamate` on its own; if it fails, raise the lower bound that is too low. On pull requests, `lint` also checks the [commit messages](#commit-convention), except on Dependabot's, whose subjects start in lowercase. Tests run against `bookamate-mock`, a local mock of the bookamat API, and never call a real account.

The [upstream docs commands](#commands) mirror the upstream docs into `docs/bookamat-api/upstream/` (gitignored, German, one `.txt` per page). Each version the script finds goes into a new folder named after the fetch time (`2026-11-30T160515Z`), `upstream/latest` points at the newest, and older folders stay untouched, so `diff -r` shows what changed between any two. A fetch without changes writes nothing. For each new version it finds compared with the previous one, the script adds an entry to the tracked [`docs/bookamat-api/upstream-changes.md`](docs/bookamat-api/upstream-changes.md): the new upstream changelog entries and the pages added, removed and changed; before committing, update the [impact table](docs/bookamat-api/impact.md) and the entry's `Affects:` line as the table describes. Rerun it before working on a resource and after a new upstream changelog entry; it lists the changed pages and prints the newest changelog date. `--base-url` mirrors from another docs root. The first run after updating moves an older flat mirror into a dated folder.

SonarQube analysis runs locally against your own server, with the [command above](#commands). The settings (project key, sources, exclusions) are in `[tool.sonar]` in `pyproject.toml`.

### Commit convention

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `<type>: <Subject>`, with the types of [commitlint's conventional preset](https://github.com/conventional-changelog/commitlint/tree/master/%40commitlint/config-conventional) (`feat`, `fix`, `docs`, `chore`, …) and the subject in sentence case, e.g. `docs: Record what the probe found`. A name written in lowercase can't come first, so reword the subject: `fix: Answer errors in bookamate-mock`, not `fix: bookamate-mock answers errors`. The first line and each line of the body have at most 100 characters.

[commitlint](https://commitlint.js.org/) checks this in the commit-msg hook and again in CI. Older commits don't all follow it; only new ones are checked.

### Keeping secrets and real data out of the repo

The repo is public and must never contain credentials or data from a real bookamat account. [gitleaks](https://github.com/gitleaks/gitleaks) checks this in the pre-commit hook and again in CI, since a local hook can be skipped. Besides secrets, it rejects a real Subdomain, in a web UI address or in `BOOKAMATE_SUBDOMAIN`: docs and examples use `example`, `your-subdomain` or `<subdomain>` (`.gitleaks.toml`). GitHub push protection is enabled as a further check.

### Credentials during development

Credentials live in one `.env` file in the repo root, which is gitignored; start it from the committed template with `cp .env.example .env`. It holds one set of variables per environment: the plain names for your real account, the same names with `MOCK` for the mock server, which accepts any value.

```dotenv
BOOKAMATE_USERNAME=your-username
BOOKAMATE_API_KEY=your-api-key
# Optional: your Subdomain, as in https://your-subdomain.bookamat.com/, for links
# into the web UI. The API doesn't expose it.
BOOKAMATE_SUBDOMAIN=your-subdomain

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
  "$shared": {
    "country": "at",
    "year": "2026"
  },
  "live": {
    "base_url": "https://www.bookamat.com/api/v1",
    "username_key": "BOOKAMATE_USERNAME",
    "api_key_key": "BOOKAMATE_API_KEY"
  },
  "mock": {
    "base_url": "http://127.0.0.1:8000/api/v1",
    "username_key": "BOOKAMATE_MOCK_USERNAME",
    "api_key_key": "BOOKAMATE_MOCK_API_KEY"
  }
}
```

`country` and `year` choose the annual package the requests read. Keep `base_url` in each environment, not in `$shared`, so that `mock` never reaches the real API. Select an environment with Ctrl+Alt+E; with none selected, every `{{$dotenv %…_key}}` stays empty.

Keep credentials out of every other file, including `.vscode/`, `launch.json`, `*.code-workspace` files and `.http` files.

### Trying your working copy in an agent

To try local changes in a real client, point it at `uv run` in your checkout. `uv run` runs the source as it is on disk, so every server restart picks up your edits.

The server then talks to your real bookamat account. bookamat has no test environment and the account is audited, so try only reading this way. To try writing, use the mock server instead (see below).

Use a name of its own (here `bookamate-dev`) so it can sit next to an installed version.

#### Claude Code

Register it with the [Claude Code command for your account](#commands). Check that it is connected with `/mcp`. After changing code, reconnect it in `/mcp` (or restart Claude Code).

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

The MCP Inspector lists the tools and shows their raw results, in a web UI or, with `--cli`, for one call in the terminal. See the [Inspector commands](#commands).

### Releasing

Both packages are released together, under one version and one tag `vX.Y.Z`, pushed from `main` (ADR 0014); `.github/workflows/release.yml` does the rest, except for the registry approval (step 6) and a draft release (steps 3 and 7):

1. Set the version, a final `X.Y.Z` ([SemVer](https://semver.org/), see `CODING_STANDARDS.md`), in both packages' `pyproject.toml`, in `bookamate-mcp`'s pin `bookamate==X.Y.Z`, and in its `server.json`: the version, the PyPI package's version and the image's tag. The `server-json` hook checks that they agree.
2. Merge that through a pull request.
3. Optional, for release notes with an introduction: create a draft release for the merged commit, before the tag exists, and edit it on GitHub as you like. Don't publish it yet: that would create the tag and start the workflow.

   ```bash
   gh release create vX.Y.Z --draft --target <full commit SHA> --title "bookamate X.Y.Z" \
     --generate-notes --notes-start-tag <previous tag> --notes-file <introduction.md>
   ```

4. Tag the merged commit and push the tag: `git tag vX.Y.Z <commit>` and `git push origin vX.Y.Z`. Only the repository admin can create these tags ("Protect release tags").
5. The workflow runs CI on the tagged commit, without `gitleaks` and `lowest dependencies`, which ran on `main`, and checks the tag (`vX.Y.Z`, both packages' version, not yet on PyPI or in the MCP Registry), `server.json` and the pin, and `mcp-publisher validate`. Then it builds both packages and checks that each carries the license. `image-test` builds the container image from those wheels and runs `scripts/smoke_mcp.py` against it without a network: it must start over stdio and list this workspace's tools. Only then does it upload all four files to PyPI, with attestations.
6. After the upload, three jobs run side by side:
   - `github-release` creates and publishes the GitHub Release "bookamate X.Y.Z", with the files and GitHub's generated notes since the previous `v` tag. If there is a draft, it only adds the files and keeps the draft's notes. PyPI's "Changelog" links to the releases;
   - `image` pushes the container image for amd64 and arm64 to `ghcr.io/danielwagn3r/bookamate-mcp`, tagged `X.Y.Z` and `latest`, with an SBOM, provenance and a GitHub attestation;
   - `registry` waits for the image and for your approval in the `registry` environment, then publishes `server.json` to the MCP Registry as `name.wagners/bookamate-mcp`. The MCP Registry pulls the image to check its label.
7. With a draft: once `github-release` has added the four files, publish the draft as the latest release. The workflow doesn't do that.

The first release with an image needs one step by hand: a new ghcr.io package is private, and the MCP Registry only accepts images it can pull anonymously. While `registry` waits for approval, open the package (repository → Packages → `bookamate-mcp` → Package settings), change its visibility to Public, then approve.

A failed run can be re-run with "Re-run failed jobs", which reuses the first build: the PyPI upload skips files already there, the GitHub Release only gets its files again, and the image is pushed again under the same tags. It doesn't repeat `verify`, which passed before the upload. "Re-run all jobs" does, so once anything is on PyPI, `verify` refuses the version: a new build's files could differ from PyPI's. Two ways to re-run get past `verify`, so avoid them once the version is on PyPI: re-running the `build` job on its own, and re-running failed jobs of an older run whose tag was moved since. A version on PyPI or in the MCP Registry can't be replaced, so a fix needs a new version.

Up to 0.1.1, each package had its own tags (`bookamate-v…`, `bookamate-mcp-v…`); they stay as history. 0.1.2 is the first release under one tag.

### Trying writes against the mock server

Start the mock and register a second server that points at the base URL it prints, with dummy credentials instead of the `.env` file; both commands are in the [table](#commands). The mock accepts any credentials, and its data is synthetic. Only the resources and methods it mocks are available; everything else answers `501 Not Implemented`.

## License

[Apache License 2.0](LICENSE)
