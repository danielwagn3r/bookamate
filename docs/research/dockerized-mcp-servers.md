# Dockerized MCP servers: what state of the art means (December 2026)

Research note, 2026-12-07. Primary sources only, cited inline. Recommendations for bookamate-mcp come last and are marked as such. Nothing in them is a decision.

## Summary

- A dockerized MCP server comes in one of two shapes. **(a)** A local **stdio** server that the client starts as `docker run -i --rm …`. Claude Code, Claude Desktop, VS Code/Copilot, Copilot CLI, the Copilot coding agent, Gemini CLI and Mistral Vibe all run it unchanged. **(b)** A **remote Streamable HTTP** server hosted somewhere. claude.ai and ChatGPT accept *only* this shape, and only on a public HTTPS URL (ChatGPT can also reach a private server through OpenAI's Secure MCP Tunnel).
- The current spec revision is **2026-07-28**. It makes MCP stateless: no `initialize` handshake, no `Mcp-Session-Id`, no GET stream. This matters for anyone building a new HTTP deployment now.
- A state-of-the-art image has these properties: multi-stage build, slim or hardened Python base pinned by digest, non-root, logs only on stderr, secrets only from env at runtime, OCI labels, multi-arch (amd64/arm64), SBOM and max provenance attestations, a signature or GitHub attestation, and image tags that match the package version.
- Discovery: the official MCP Registry takes an `oci` package next to the existing `pypi` one. Ownership is proven by the image label `io.modelcontextprotocol.server.name`, and the image must be pullable anonymously. Docker's own catalog (docker/mcp-registry) can build, sign and host the image as `mcp/<name>`.
- For bookamate-mcp, the cheap step with the most value is a **stdio image on ghcr.io**, released in lockstep and listed in `server.json`. A remote server is a separate, much larger decision, mainly because of authentication and the per-session client design.

## 1. The two deployment shapes

### 1a. Local stdio server in a container

On the stdio transport, the client starts the server as a subprocess. "The server **MUST NOT** write anything to its `stdout` that is not a valid MCP message", and it "**MAY** write UTF-8 strings to `stderr` for any logging purposes". Shutdown works by closing stdin first, then escalating to SIGTERM and SIGKILL. Servers "**SHOULD** exit promptly when their standard input is closed" ([stdio, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio.md)). A container changes none of this. "Stdio transport works unchanged: the client talks to the container's stdin and stdout exactly as it would to a bare process". The MCP project's own guidance names running third-party servers in a container as the "Baseline" of isolation ([Local Server Security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security.md)).

The `docker run` flags that matter ([docker run reference](https://docs.docker.com/reference/cli/docker/container/run/)):

- `-i` keeps STDIN open. Without it the protocol has no input channel.
- `--rm` removes the container on exit.
- `-e VAR` with no `=` copies the value from the host environment, so the secret never appears in the client's config file. `--env-file` reads a file.
- `--init` runs an init "that forwards signals and reaps processes" (tini).
- VS Code warns: "When using Docker with stdio servers, don't use the detach option (`-d`)" ([VS Code MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)).

Authorization: "Implementations using an STDIO transport **SHOULD NOT** follow this specification, and instead retrieve credentials from the environment" ([Authorization, 2026-07-28](https://modelcontextprotocol.io/specification/latest/basic/authorization)).

### 1b. Remote server over Streamable HTTP

The server exposes one MCP endpoint that accepts POST. Each JSON-RPC message is its own POST, and the reply is JSON or an SSE stream scoped to that request. Servers "**MUST** validate the `Origin` header", "**SHOULD** bind only to localhost" when running locally, and "**SHOULD** implement proper authentication" ([Streamable HTTP, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md)).

**Changed recently (revision 2026-07-28):**

- Protocol-level sessions and `Mcp-Session-Id` are removed.
- The `initialize` handshake is removed. Every request carries its version and capabilities in `_meta`.
- `server/discover` is new and is a MUST.
- The GET stream is replaced by `subscriptions/listen`.
- SSE resumability is removed.
- `Mcp-Method` and `Mcp-Name` headers are now required.
- HTTP+SSE stays Deprecated.

Sources: [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog) and [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md). A server can still serve 2025-xx clients by also implementing that revision's behaviour (same page, "Backward Compatibility"). Statelessness makes horizontal scaling behind a load balancer simpler. It also removes the natural place for per-connection state (see section 5).

**Authorization** is OPTIONAL, but when an HTTP server supports it, the server SHOULD conform:

- The server is an OAuth 2.1 resource server and MUST publish Protected Resource Metadata (RFC 9728).
- Clients MUST send RFC 8707 `resource` indicators.
- Servers MUST validate that tokens were issued for them and "**MUST NOT** accept or transit any other tokens".
- Client registration uses Client ID Metadata Documents (SHOULD), pre-registration, or Dynamic Client Registration. DCR is **deprecated as of 2026-07-28**.

Sources: [Authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization), [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog).

### Per-client support

| Client | Transports | Docker stdio config shape | Secrets/env |
| --- | --- | --- | --- |
| **Claude Code** | stdio, HTTP (recommended for remote), SSE (deprecated), WebSocket via `add-json` | `claude mcp add --transport stdio -e BOOKAMATE_API_KEY=… name -- docker run -i --rm -e BOOKAMATE_API_KEY img` | `--env/-e`. `.mcp.json` expands `${VAR}`/`${VAR:-default}`. OAuth for HTTP via `/mcp` or `claude mcp login` ([docs](https://code.claude.com/docs/en/mcp)) |
| **Claude Desktop** (local) | stdio via `claude_desktop_config.json` | `{"mcpServers":{"x":{"command":"docker","args":["run","-i","--rm","-e","VAR","img"],"env":{"VAR":"…"}}}}` | `env` object ([connect local servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers)) |
| **claude.ai / Desktop / Cowork custom connectors** | remote only. "must be reachable over the public internet from Anthropic's IP ranges", port 443 | n/a. Local config servers "aren't available in claude.ai" | Sign-in "OAuth", "API key" or "No sign-in". OAuth via Claude's CIMD client, DCR, or your own client. Redirect `https://claude.ai/api/mcp/auth_callback` ([support article](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp)) |
| **VS Code (Copilot Chat)** | stdio, HTTP/SSE | Editor format: `{"servers":{"x":{"type":"stdio","command":"docker","args":[…]}}}`. New native Copilot format: `mcpServers` in `~/.copilot/mcp-config.json` or `.mcp.json` | `inputs` with `"password": true` → `${input:id}`, `envFile`, OAuth `clientId`. Editor-only fields aren't portable. **"The Local harness is deprecated and will be removed in February 2027"** ([reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)) |
| **Copilot CLI** | stdio (`local`), HTTP, SSE | `~/.copilot/mcp-config.json`: `{"mcpServers":{"x":{"type":"local","command":"docker","args":[…],"env":{…},"tools":["*"]}}}` | `env`, `${VAR}` references, headers for remote. OAuth not stated on the page ([docs](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers)) |
| **Copilot coding (cloud) agent** | `local`/`stdio`, `http`, `sse` | `mcpServers` JSON in repo settings. GitHub's own example runs `docker run --rm -i ghcr.io/github/github-mcp-server` | Only secrets prefixed `COPILOT_MCP_`. **No OAuth remote servers.** Tools only, no resources or prompts ([docs](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/extend-coding-agent-with-mcp)) |
| **Gemini CLI** | stdio (`command`), SSE (`url`), Streamable HTTP (`httpUrl`) | Documented Docker example: `"command":"docker","args":["run","-i","--rm","-e","API_KEY",…,"my-mcp-server:latest"],"env":{"API_KEY":"$EXTERNAL_SERVICE_TOKEN"}` | `$VAR`/`${VAR}` expansion. Sensitive inherited env vars are redacted unless listed in `env`. OAuth for remote ([docs](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md)) |
| **Mistral Vibe** | `stdio`, `http`, `streamable-http` | TOML `[[mcp_servers]]` with `transport="stdio"`, `command="docker"`, `args=[…]`, `env={…}`. The docs' example uses `uvx`, not Docker | `env` table. `api_key_env` names an env var for HTTP. OAuth tokens go in the OS keyring ([docs](https://docs.mistral.ai/vibe/code/cli/mcp-servers)). Config in `~/.vibe/config.toml` or `.vibe/config.toml` ([configuration](https://docs.mistral.ai/vibe/code/cli/configuration)) |
| **ChatGPT** (developer mode / custom MCP apps) | remote only: "SSE and streaming HTTP" on a "public HTTPS MCP endpoint". Local servers: "Not directly" | n/a. Private or local servers go through **Secure MCP Tunnel**: a `tunnel-client` runs a stdio command (`--mcp-command`) or URL and needs only outbound HTTPS ([tunnel docs](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels.md)) | OAuth (static client, CIMD, or DCR) or no auth. Full MCP (writes) for Business/Enterprise/Edu. Pro: read/fetch only ([dev mode guide](https://developers.openai.com/api/docs/guides/developer-mode), [help article](https://help.openai.com/en/articles/12584461-developer-mode-apps-and-full-mcp-connectors-in-chatgpt-beta)) |
| **OpenAI Responses API** | remote: "Streamable HTTP or the HTTP/SSE"; `tunnel_id` for local | n/a | `authorization` field, `require_approval`, `allowed_tools` ([guide](https://developers.openai.com/api/docs/guides/tools-connectors-mcp)) |
| **Docker MCP Gateway** (as client of your image) | runs stdio images. Itself serves stdio or `--transport streaming --port 8080` | `docker mcp gateway run`. Clients connect with `docker mcp client connect <client> --profile <id>` ([gateway README](https://github.com/docker/mcp-gateway/blob/main/README.md)) | Docker Desktop secret store and OAuth flows |

How "Docker runtime option" works in practice: no client above has a special Docker field. Every one of them takes `command: "docker"` plus `args`. The real requirement is a published image that the user can `docker run -i`. The Gemini CLI page and GitHub's Copilot agent page are the two that show it verbatim.

## 2. The image itself

| Property | Practice and source |
| --- | --- |
| Base image | Use a trusted, minimal base, and pin it by digest ("pin the image version to a specific digest"). Keep it fresh with Dependabot or Docker Scout ([Docker build best practices](https://docs.docker.com/build/building/best-practices/)). For uv projects, Astral publishes `ghcr.io/astral-sh/uv:python3.14-trixie-slim`, `…-alpine` and `python3.14-dhi` (Docker Hardened Images base) ([uv Docker guide](https://github.com/astral-sh/uv/blob/main/docs/guides/integration/docker.md)). Docker Hardened Images are free under Apache 2.0 in the Community tier. They are non-root by default, have distroless variants, and ship SLSA L3 provenance and signed SBOMs ([DHI](https://docs.docker.com/dhi/)) |
| Build | Multi-stage. `uv sync --locked --no-editable` in a builder, then copy only `/app/.venv`. Set `UV_COMPILE_BYTECODE=1`, `UV_LINK_MODE=copy`, `UV_NO_DEV=1`, and pin uv's own version or digest ([uv Docker guide](https://docs.astral.sh/uv/guides/integration/docker/)) |
| Non-root | "If a service can run without privileges, use `USER` to change to a non-root user" ([best practices](https://docs.docker.com/build/building/best-practices/)). The uv guide's examples run as root, so this has to be added |
| PID 1 / signals | Use exec-form `CMD`/`ENTRYPOINT` so the app is PID 1 ([best practices](https://docs.docker.com/build/building/best-practices/)). The primary MCP shutdown signal is stdin EOF ([stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio.md)). `docker run --init` adds signal forwarding and reaping ([run ref](https://docs.docker.com/reference/cli/docker/container/run/)) |
| stdio hygiene | Nothing but MCP messages on stdout, logs to stderr ([stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio.md)). No entrypoint script that echoes, and no tooling banners |
| Configuration | Env vars only. The stdio spec says credentials come "from the environment" ([authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization)) |
| No baked secrets | Provenance attestations can reveal build-arg values, so use secret mounts ([Docker attestations in GHA](https://docs.docker.com/build/ci/github-actions/attestations/)) |
| OCI labels | `org.opencontainers.image.{source,version,revision,licenses,title,description,created,…}` ([OCI annotations](https://github.com/opencontainers/image-spec/blob/main/annotations.md)). ghcr.io displays `source`, `description` and `licenses`. A multi-arch image needs `description` as an *index annotation* (`annotation-index.…`) ([ghcr docs](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)). Plus the MCP Registry label (section 3) |
| Multi-arch | `platforms: linux/amd64,linux/arm64` with QEMU and Buildx, or Docker's reusable `docker/github-builder` on native runners ([multi-platform](https://docs.docker.com/build/ci/github-actions/multi-platform/)) |
| SBOM + provenance | `docker/build-push-action` v4+: `sbom: true`, `provenance: mode=max`. Public repos get max provenance by default. These need a push, not `load: true` ([attestations](https://docs.docker.com/build/ci/github-actions/attestations/)) |
| Signing | GitHub artifact attestations: `actions/attest` with `subject-name`, `subject-digest`, `push-to-registry: true`. Permissions `packages: write`, `attestations: write`, `id-token: write`. Verify with `gh attestation verify oci://ghcr.io/…:tag -R owner/repo` ([publish images](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images), [artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)). Alternative: Sigstore keyless `cosign sign` via OIDC ([cosign](https://docs.sigstore.dev/cosign/signing/signing_with_containers/)) |
| Registry | ghcr.io: logging in from a workflow with `GITHUB_TOKEN` links the repo automatically. **New packages are private by default** ([ghcr docs](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)). Docker Hub, Quay and others are also accepted by the MCP Registry |
| Versioning | Image tag = package version (the MCP Registry example uses `…:1.0.0`). Users should pin by digest: "Pinning a container image by digest (`image@sha256:...`) freezes the entire dependency tree", unlike `uvx`, which pins only the top-level package ([Local Server Security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security.md)) |

## 3. Distribution and discovery

### Official MCP Registry (`server.json`)

An OCI package uses `"registryType": "oci"`, and its `identifier` is `registry/namespace/repository:tag` (a digest is allowed). Supported hosts are docker.io, ghcr.io, quay.io, `*.pkg.dev`, `*.azurecr.io` and mcr.microsoft.com. "The value of the `io.modelcontextprotocol.server.name` annotation **MUST** match the server name from `server.json`", set as `LABEL io.modelcontextprotocol.server.name="…"` ([package types](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/package-types.mdx)).

The validator source ([`internal/validators/registries/oci.go`](https://github.com/modelcontextprotocol/registry/blob/main/internal/validators/registries/oci.go)) adds details the docs leave out:

- It reads the label from the **image config labels**, so a Dockerfile `LABEL` works.
- It pulls **anonymously** ("Only public images are supported").
- It rejects a package-level `version`, `registryBaseUrl` or `fileSha256` on OCI packages. The version lives in the tag.
- It fails closed on 429 errors.

An OCI package can carry `environmentVariables` (with `isSecret`), `runtimeArguments` (e.g. `-e`, `--mount`, `--network`) and `packageArguments`. A `server.json` may list several packages and also `remotes` (`streamable-http` with `headers` and URL `variables`) ([generic server.json examples](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/generic-server-json.md), [remote servers](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/remote-servers.mdx)). For remotes, the registry does **not** check that the URL is on a domain you control (same page).

### Docker MCP Catalog (docker/mcp-registry)

Contribution rules ([CONTRIBUTING](https://github.com/docker/mcp-registry/blob/main/CONTRIBUTING.md)):

- The license must allow use ("MIT or Apache 2 are great, GPL is not").
- Local servers need a Dockerfile in the source repo, unless you pass `--image`.
- `task wizard` / `task create` builds the image, checks that it can list tools, and writes `servers/<name>/server.yaml`. A `tools.json` lets the check skip a server that needs config before it can list tools.
- `server.yaml` has `name`, `image`, `type` (`server`/`remote`), `meta`, `about`, `source.project` + `commit`, and `config` with `secrets` (name → env), `env` (templated) and `parameters` (JSON schema).
- If Docker builds the image, it lands in Docker Hub's `mcp/` namespace "with cryptographic signatures, provenance tracking, SBOMs, and automatic security updates". Self-built images don't get these.
- You must share test credentials with Docker's reviewers through a form.
- Entries appear within 24 h of approval.

Remote entries need `type: remote`, `streamable-http` or `sse`, and optional `oauth`.

The FAQ says Docker-built servers carry build attestations and signed SBOMs, which can be verified with `docker mcp gateway run --verify-signatures`. Docker itself calls its measures "a best-effort approach" ([FAQ](https://docs.docker.com/ai/mcp-catalog-and-toolkit/faqs/)).

### MCP Toolkit / Gateway

The Toolkit is Docker Desktop's UI. The Gateway is the `docker mcp` CLI plugin that runs catalog servers in containers and gives clients one endpoint ([overview](https://docs.docker.com/ai/mcp-catalog-and-toolkit/)). A client registers the gateway as a single stdio server, for example in VS Code: `"command":"docker","args":["mcp","gateway","run","--profile","my_profile"]` ([Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/toolkit/)). The gateway can import an entry from the official registry: `docker mcp catalog import … --mcp-registry https://registry.modelcontextprotocol.io/v0/servers/{id}` ([catalog docs](https://github.com/docker/mcp-gateway/blob/main/docs/catalog.md)). Preview flags: Dynamic MCP is experimental, and the gateway "as part of Docker AI Governance" is invite-only ([overview](https://docs.docker.com/ai/mcp-catalog-and-toolkit/)).

## 4. Security considerations for containerized MCP servers

- **Isolation is the main lever.** "Process isolation is the single highest-leverage mitigation". Mount nothing beyond what the server needs. Use `--network=none` where no network is needed, or an egress allowlist. Harden with seccomp/AppArmor. A container "is not an impenetrable boundary" ([Local Server Security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security.md)).
- **Runtime flags** ([run ref](https://docs.docker.com/reference/cli/docker/container/run/)): `--read-only` (plus `--tmpfs` where writes are needed), `--cap-drop`, `--security-opt no-new-privileges`, `--memory`, `--cpus`, `--pids-limit`, `--user`.
- **Docker's gateway defaults** ([security model](https://github.com/docker/mcp-gateway/blob/main/docs/security.md)):
  - Containers get no host env.
  - `no-new-privileges` and CPU/memory limits are on.
  - Bind mounts are read-only by default.
  - Secrets are scoped per server.
  - `--block-secrets` scans tool traffic and is on by default.
  - HTTP transports require a Bearer token by default.
  - `mcp/` images need a digest and a signature.
  - Network egress is **not** denied by default (`--block-network`, `disableNetwork`, `allowHosts`).
  - OCI labels are treated as metadata only.

  The Toolkit page names 1 CPU and 2 GB as its limits ([Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/toolkit/)).
- **Secrets.** Pass them per server, scope tokens narrowly, and keep them out of plaintext config ([Local Server Security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security.md)). `-e VAR` without a value keeps the secret out of the client config ([run ref](https://docs.docker.com/reference/cli/docker/container/run/)).
- **Remote servers.** Validate `Origin`, require authentication, and bind to localhost when local ([Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md)). Validate token audience and forbid token passthrough ([Authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization)).
- **Provenance is not proof of behaviour.** "no check proves what a server will do". Verify signatures and attestations, don't just note that they exist ([Local Server Security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security.md)).

## 5. What this would mean for bookamate-mcp

**Current state** (from the repo):

- `server.json` lists one `pypi` package (`runtimeHint: uvx`, stdio, three env vars).
- `release.yml` builds wheels, publishes to PyPI with trusted publishing and PEP 740 attestations, then to the MCP Registry under `name.wagners/bookamate-mcp` with DNS auth.
- There is no Dockerfile and no image.
- The server is stdio-only (`mcp.run("stdio")`), logs to stderr, and keeps **one bookamat client per stdio session** to serialize requests and cache configuration (ADR 0011, `server.py` docstring).
- It requires Python ≥3.14 and `mcp>=2.3,<3`.

**Gaps against the above:**

1. No image, so clients that want a Docker runtime can't use it.
2. `server.json` has no `oci` package.
3. There is no image signing or provenance (PyPI already has attestations).
4. There is no remote transport, so claude.ai and ChatGPT can't use it at all (ChatGPT only via Secure MCP Tunnel, whose plan availability is unverified).

**Recommendation A (low cost, high value): publish a stdio image.**

- A multi-stage Dockerfile under `packages/bookamate-mcp/`:
  - Builder `ghcr.io/astral-sh/uv:python3.14-trixie-slim@sha256:…`.
  - Install exactly the release's wheels from the `dist` artifact (or `bookamate-mcp==X.Y.Z`).
  - Runtime on a digest-pinned slim or DHI Python 3.14 base, as a non-root `USER`.
  - Exec-form `ENTRYPOINT ["bookamate-mcp"]`.
  - `LABEL io.modelcontextprotocol.server.name="name.wagners/bookamate-mcp"` plus the OCI labels.
- Users would run:

  ```sh
  docker run -i --rm --init --read-only --cap-drop ALL --security-opt no-new-privileges \
    -e BOOKAMATE_USERNAME -e BOOKAMATE_API_KEY -e BOOKAMATE_SUBDOMAIN \
    ghcr.io/danielwagn3r/bookamate-mcp:X.Y.Z
  ```

  The server needs egress only to `www.bookamat.com`, so it is a good candidate for an egress allowlist. `--env-file /abs/.env` matches the current README pattern.

**Recommendation B: extend `server.json`** with a second package:

```json
{ "registryType": "oci", "identifier": "ghcr.io/danielwagn3r/bookamate-mcp:0.1.3",
  "transport": { "type": "stdio" }, "environmentVariables": [ …same three… ] }
```

- No `version` field: the validator rejects one.
- `scripts/check_server_json.py` would need to check the OCI tag against the release version too.
- The ghcr package must be made **public** once (it is private by default), or registry validation fails.

**Recommendation C: add an image job to `release.yml`.**

- Place it after `verify`/`build` and before `registry`, so `registry` `needs: [pypi, image]`.
- Permissions: `packages: write`, `id-token: write`, `attestations: write`.
- Steps: QEMU + Buildx for `linux/amd64,linux/arm64`, `docker/metadata-action` with tags `X.Y.Z` (and possibly `X.Y`/`latest`), `docker/build-push-action` with `sbom: true` and `provenance: mode=max`, then `actions/attest` with `push-to-registry: true`.
- Pin every action by SHA, as the workflow already does.
- An image smoke test (send `server/discover` or `tools/list` over stdin against `bookamate-mock`) would mirror the existing "check the built files" step.
- Optionally add a Dependabot rule for the base digest.
- Pushing an image tag is irreversible in practice, like the PyPI upload, so it belongs behind `ci`/`verify`.

**Recommendation D (optional): Docker MCP Catalog submission.**

- It brings Toolkit/Gateway users, plus a Docker-built, signed `mcp/bookamate` image.
- Costs:
  - A `tools.json`, since listing tools needs no bookamat call. Check whether startup touches the API.
  - Handing Docker **test credentials** for a real bookamat account. Under AGENTS.md this needs the maintainer's approval and probably a dedicated test account.
  - A second publish channel to keep in sync.
- `server.yaml` would map `secrets: bookamate.api_key → BOOKAMATE_API_KEY` and `env` for the username and subdomain.

**Recommendation E (a separate decision, not a step-up): a remote Streamable HTTP mode.** Only this reaches claude.ai and ChatGPT. Obstacles:

- **Auth.** Per the spec, a public server needs OAuth 2.1 with Protected Resource Metadata, and bookamat is called with a username and API key. A multi-user server would need its own authorization server that maps users to stored bookamat keys, which means holding third-party financial credentials. A single-user self-hosted container with a static bearer header is simpler. Claude Code, VS Code, Gemini CLI, Vibe and Copilot CLI accept such headers. claude.ai lists an "API key" sign-in option. ChatGPT accepts only OAuth or no auth.
- **State.** 2026-07-28 removes sessions, but bookamate-mcp's request serialization and configuration cache are per session. They would have to be keyed by credential instead.
- **Scope.** The package describes itself as a "local MCP server". A remote mode departs from ADR-level choices and would need a new ADR, per AGENTS.md.

## Unverified or ambiguous

- How registry-aware clients turn an `oci` package's `environmentVariables` into `docker run -e` flags is not specified on any page I read. The registry docs say nothing about `runtimeHint` for OCI.
- Which platform the registry validator resolves from a multi-arch index: the source only says "Multi-arch manifest resolution". It is probably linux/amd64 by go-containerregistry's default, but I did not verify that.
- Whether claude.ai's "API key" sign-in sends a static header, and in what form: the support page names the option but I didn't confirm the mechanism.
- Secure MCP Tunnel availability by plan, and whether it is preview or GA: not stated ([tunnel docs](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels.md)).
- Whether Copilot CLI supports OAuth for remote MCP: not stated on its page.
- Whether `mcp` (Python SDK) 2.3 implements revision 2026-07-28. The SDK README lists Streamable HTTP but I didn't check the protocol version.
- Docker Hardened Images: I confirmed a `python3.14-dhi` tag only through Astral's uv image list, not in Docker's DHI catalog.

## Sources

- MCP spec 2026-07-28: [transports](https://modelcontextprotocol.io/specification/latest/basic/transports), [stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio.md), [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md), [authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization), [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- MCP docs: [Local Server Security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security.md), [Connect local servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers)
- MCP Registry: [package types](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/package-types.mdx), [remote servers](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/remote-servers.mdx), [server.json examples](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/generic-server-json.md), [OCI validator source](https://github.com/modelcontextprotocol/registry/blob/main/internal/validators/registries/oci.go)
- Docker: [MCP Catalog and Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/), [Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/toolkit/), [Gateway](https://docs.docker.com/ai/mcp-catalog-and-toolkit/mcp-gateway/), [FAQ](https://docs.docker.com/ai/mcp-catalog-and-toolkit/faqs/), [mcp-gateway README](https://github.com/docker/mcp-gateway/blob/main/README.md), [gateway security model](https://github.com/docker/mcp-gateway/blob/main/docs/security.md), [gateway catalog](https://github.com/docker/mcp-gateway/blob/main/docs/catalog.md), [docker/mcp-registry CONTRIBUTING](https://github.com/docker/mcp-registry/blob/main/CONTRIBUTING.md), [build best practices](https://docs.docker.com/build/building/best-practices/), [GHA attestations](https://docs.docker.com/build/ci/github-actions/attestations/), [GHA multi-platform](https://docs.docker.com/build/ci/github-actions/multi-platform/), [docker run](https://docs.docker.com/reference/cli/docker/container/run/), [Hardened Images](https://docs.docker.com/dhi/)
- Anthropic: [Claude Code MCP](https://code.claude.com/docs/en/mcp), [custom connectors](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp)
- GitHub/Microsoft: [VS Code MCP configuration](https://code.visualstudio.com/docs/agents/reference/mcp-configuration), [VS Code MCP servers](https://code.visualstudio.com/docs/copilot/customization/mcp-servers), [Copilot CLI MCP](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers), [Copilot coding agent MCP](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/extend-coding-agent-with-mcp), [publish Docker images](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images), [artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations), [container registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- OpenAI: [developer mode / custom MCP](https://developers.openai.com/api/docs/guides/developer-mode), [help: developer mode and full MCP](https://help.openai.com/en/articles/12584461-developer-mode-apps-and-full-mcp-connectors-in-chatgpt-beta), [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels.md), [Responses API MCP](https://developers.openai.com/api/docs/guides/tools-connectors-mcp), [Apps SDK deploy](https://developers.openai.com/apps-sdk/deploy)
- Google: [Gemini CLI MCP servers](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md)
- Mistral: [Vibe MCP servers](https://docs.mistral.ai/vibe/code/cli/mcp-servers), [Vibe configuration](https://docs.mistral.ai/vibe/code/cli/configuration)
- Supply chain: [OCI annotations](https://github.com/opencontainers/image-spec/blob/main/annotations.md), [Sigstore cosign containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/), [uv Docker guide](https://docs.astral.sh/uv/guides/integration/docker/) ([source](https://github.com/astral-sh/uv/blob/main/docs/guides/integration/docker.md))
