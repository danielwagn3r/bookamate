# MCP server features beyond tools: what bookamate-mcp could use (December 2026)

Research note, 2026-12-18. Primary sources only, cited inline. Facts come first (sections 1 to 4); the fit with bookamate (section 5) is our assessment. Recommendations come last and are marked as such. Nothing in them is a decision.

Looked at: `bookamate-mcp` at commit `c9bf636`, MCP revision 2026-07-28, and the Python SDK `mcp` 2.3.0, which is both the locked and the [latest released](https://pypi.org/project/mcp/) version.

"MCP resource" below means the protocol feature. "Resource" alone already means a bookamat API resource in this repo.

## Summary

- **Resources fit configuration, but only as a supplement to the tools.** Claude Code and Gemini CLI let the user attach MCP resources and the model read them. Copilot sessions in VS Code, the Copilot cloud agent and Mistral Vibe don't offer them. Configuration that existed only as resources would disappear for those clients.
- **The SDK makes the obvious design awkward.** In 2.3.0 a resource with a fixed URI can't receive the `Context`, which is how our tools reach the session's client and configuration cache. Templates can. Gemini CLI only reads resources with fixed URIs, so both are needed.
- **Prompts are documented for Claude Code and Gemini CLI.** For Copilot, VS Code's docs point to skills instead. Skills over MCP is now an official extension, but Python SDK support is merged and not released.
- **Protocol logging is deprecated** since 2026-07-28, and new implementations should not adopt it. Our logs on stderr are already the recommended replacement.
- **Protocol caching is a hint to the client, not a server cache.** It can't replace the configuration cache (ADR 0011). A positive lifetime on resource reads would let clients keep configuration after `refresh_configuration`.
- **Protocol pagination covers only the four list methods**, not tool results or resource reads. It can't replace `limit` and `page`.
- **Two findings outside the question are cheap to act on.** The server sends no `instructions`, which Claude Code and Gemini CLI give to the model. It also already advertises change notifications that it never sends.

| Feature | Status in 2026-07-28 | Python SDK 2.3.0 | Clients that surface it | Fit with bookamate | Recommendation |
| --- | --- | --- | --- | --- | --- |
| Resources, fixed URI | Active | Yes, but no `Context` | Claude Code, Gemini CLI | Good: Accounts, Settings, Preferences of the default package | **Adopt**, small, beside the tools |
| Resource templates | Active | Yes, with `Context` | Claude Code (partly documented); VS Code's deprecated Local harness | Good: any country and year | **Adopt** with the above |
| Subscriptions, list changed | Active, redesigned | Yes, on by default | Claude Code (list changed); Gemini CLI (older mechanism) | Poor: bookamat sends no change events | **Reject**, and stop advertising |
| Resource links | Active | Type available | Varies; Vibe shows only the URI | Poor: the model may not be able to follow them | **Reject** as replacement for the embedded file |
| Prompts | Active | Yes | Claude Code, Gemini CLI | Fair: recurring bookkeeping reviews | **Defer** |
| Completion | Active | Yes, but no `Context` | VS Code's deprecated Local harness | Poor without prompts | **Defer** |
| Caching hints | New | Yes, per method only | Not documented for any named client | Small: fixed lists only | **Adopt** for lists, with resources; **reject** for reads |
| Pagination | Active | Low-level server only | Claude Code, Gemini CLI follow pages | None: a handful of entries | **Reject** |
| Logging | **Deprecated** | Yes, deprecated | VS Code's deprecated Local harness | None: stderr does it | **Reject** |
| Server `instructions` (not asked) | Active | Yes | Claude Code, Gemini CLI | Good: defaults, which tool when | **Adopt** first |

## 1. What bookamate-mcp does today

Read from [`server.py`](../../packages/bookamate-mcp/src/bookamate_mcp/server.py) and [`_cache.py`](../../packages/bookamate-mcp/src/bookamate_mcp/_cache.py), and checked by connecting the SDK's own client:

- Eleven tools: ten read bookamat, and `refresh_configuration` clears the configuration cache. No resource, template, prompt, completion handler or `instructions`.
- `download_attachment` returns the file as an embedded resource with the URI `bookamat://<country>/<year>/<bookings|inventories>/attachments/<id>/<name>`. Nothing is registered for that URI, so `resources/read` can't resolve it.
- Over stdio the server already negotiates 2026-07-28. It then declares `prompts` and `resources` with `listChanged: true`, and `resources.subscribe: true`, although both lists are empty and it sends no notification. That is the SDK's default: the flags follow from whether `subscriptions/listen` is served ([`get_capabilities`](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/lowlevel/server.py#L596-L614)).
- Configuration answers come from a cache per stdio connection, for 15 minutes, with `cached_at` and `stale` in the result (ADR 0011, ADR 0012).

## 2. The spec, revision 2026-07-28

The spec separates the features by who decides on their use: prompts are user-controlled, resources application-controlled, tools model-controlled ([server overview](https://modelcontextprotocol.io/specification/2026-07-28/server)). The preceding revision is 2025-11-25.

### 2.1 Resources

- **Fixed URIs and templates.** `resources/list` returns resources with a URI, `resources/templates/list` returns RFC 6570 templates, and `resources/read` reads one URI. Template arguments can be completed through the completion API ([Resources](https://modelcontextprotocol.io/specification/2026-07-28/server/resources)).
- **Stable lists.** The list may change over time but "MUST NOT vary per-connection or as a side effect of other requests on the connection" ([Capabilities](https://modelcontextprotocol.io/specification/2026-07-28/server/resources#capabilities)). This is new in this revision.
- **Subscriptions redesigned.** `resources/subscribe` is gone. A client opens one `subscriptions/listen` stream and names the list changes and URIs it wants ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog), major change 4; [Subscriptions](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/subscriptions)).
- **Annotations.** `audience`, `priority` and `lastModified` are optional hints ([Annotations](https://modelcontextprotocol.io/specification/2026-07-28/server/resources#annotations)).
- **Links and embedded resources.** A tool result can hold a `resource_link`, which the client fetches itself, or an embedded resource with the content. Servers that embed resources "SHOULD implement the `resources` capability" ([Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#resource-links)).
- **Errors.** A missing resource is a JSON-RPC error, now `-32602`, before `-32002` (changelog, minor change 6). The page defines no counterpart to a tool result's `isError`.
- **URI scheme.** `https://` should be used only when the client can fetch the resource from the web itself. Otherwise another or a custom scheme is preferred ([Common URI Schemes](https://modelcontextprotocol.io/specification/2026-07-28/server/resources#common-uri-schemes)), as our `bookamat://` is.

### 2.2 Prompts

Templates of messages that the user picks, typically as slash commands, with named arguments ([Prompts](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts)). Not deprecated.

### 2.3 Utilities

- **Caching is new.** Results of `server/discover`, the four list methods and `resources/read` must carry `ttlMs` and `cacheScope` (changelog, minor change 5). `ttlMs` says how long the client may treat a result as fresh. `cacheScope` says whether it may be shared between users (`public`) or not (`private`). **`tools/call` is not covered** ([Caching](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/caching)).
- **Logging is deprecated** ([SEP-2577](https://modelcontextprotocol.io/seps/2577-deprecate-roots-sampling-and-logging)). New implementations "SHOULD NOT adopt it"; on stdio, log to `stderr` ([Logging](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/logging)). The earliest removal is the first revision released on or after 2027-07-28 ([deprecated features](https://modelcontextprotocol.io/specification/2026-07-28/deprecated)). `logging/setLevel` is already removed: a client now asks for log messages per request.
- **Pagination** uses opaque cursors, with the page size chosen by the server. It applies to `tools/list`, `prompts/list`, `resources/list` and `resources/templates/list` only ([Pagination](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/pagination)).
- **Completion** suggests values for arguments of prompts and resource templates, at most 100 per answer. Tool arguments are not covered ([Completion](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/completion)).

## 3. The Python SDK at 2.3.0

From source at tag `v2.3.0`. Points marked (run) were also confirmed with a small script against 2.3.0.

| Feature | API | Limits |
| --- | --- | --- |
| Resources | [`@mcp.resource(uri)`](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/mcpserver/server.py), `add_resource()` | A fixed URI whose function takes a `Context` raises `ValueError`: "Context injection for static resources is not supported" (run) |
| Templates | The same decorator, with `{name}` or `{?name}` in the URI | `Context` works. Arguments are validated against type hints, but a bad value gives only "Error creating resource from template …" (run) |
| Change notifications | [`ctx.notify_resource_updated(uri)`](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/mcpserver/context.py#L148) and siblings | Reach `subscriptions/listen` streams only, matched by exact URI. `MCPServer(subscriptions=False)` turns them off ([docs](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/handlers/subscriptions.md#turning-it-off)) |
| Prompts | `@mcp.prompt()` | An exception reaches a 2026-07-28 client as "Internal server error", without our error code (run) |
| Completion | `@mcp.completion()`, one handler per server | The handler gets `ref`, `argument` and `context` (earlier arguments), [not the request `Context`](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/mcpserver/server.py#L739-L763) |
| Caching hints | [`MCPServer(cache_hints={method: CacheHint(...)})`](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/caching.py) | Default `0` and `private`. One value per method: `@mcp.resource()` takes no hint of its own, while the [TypeScript SDK](https://ts.sdk.modelcontextprotocol.io/v2/clients/caching.md) has one per resource |
| Pagination | Low-level `Server` only | `MCPServer` returns every entry in one page ([docs](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/advanced/pagination.md)) |
| Logging | `ctx.log()`, `ctx.info()`, … | [Deprecated](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/mcpserver/context.py#L264); the docs say "Don't build on it" ([docs](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/handlers/logging.md)) |

Consequences for our code:

- **Reaching the session from a fixed URI.** Registering the resource inside `session_scope` with a function that closes over the `Session` works (run). But a second run of the same server object keeps the first run's function, because `add_resource` [keeps the existing entry](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/mcpserver/resources/resource_manager.py) (run). One stdio process has one run, so this would affect tests, not users. The alternative is to hold the current session outside the `Context`.
- **Errors.** A `BookamatError` must be turned into the SDK's `ResourceError`, whose text reaches the client. Other exceptions become a generic message (run).
- **Logs.** When a resource read fails, the SDK logs the full URI ([`_handle_read_resource`](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/src/mcp/server/mcpserver/server.py#L463-L476)). A file name or search text in a URI would end up on stderr.

## 4. Client support

The clients are those the README names, plus the Copilot cloud agent. "Not documented" means that we found nothing in the client's own docs or, where it is open, its source.

| Client | Resources | Templates | Prompts | Completion | List changed | Caching hints, log messages |
| --- | --- | --- | --- | --- | --- | --- |
| **Claude Code** | User attaches with `@server:uri`; the model has tools to list and read them ([docs](https://code.claude.com/docs/en/mcp#use-mcp-resources)) | Fetched at the first `@` ([changelog 2.1.116](https://code.claude.com/docs/en/changelog)); how they are shown isn't documented | `/server:prompt`, arguments separated by spaces ([docs](https://code.claude.com/docs/en/mcp#use-mcp-prompts-as-commands)) | Not documented | Yes, for all three lists; tools only in `-p` runs ([docs](https://code.claude.com/docs/en/mcp#dynamic-tool-updates)) | Not documented |
| **Claude Desktop** | "Your server can expose" them to Claude; how the app offers them isn't documented. Resource subscriptions are not supported ([docs](https://claude.com/docs/connectors/building/index.md), written for remote connectors) | Not documented | As resources | Not documented | Not documented | Not documented |
| **VS Code, Copilot sessions** | Read for MCP Apps; otherwise "return content in a tool result" ([docs](https://code.visualstudio.com/api/extension-guides/ai/mcp)) | Not documented | Not exposed; "use skills" (same page) | Not documented | Varies by client, for tools (same page) | Not documented |
| **VS Code, Local harness (deprecated)** | Resource picker, add as context (same page) | Yes, asks for each argument | `/mcp.<server>.<prompt>` | Yes, for both | Yes ([source](https://github.com/microsoft/vscode/blob/9842236b86387b28ea0aef9d13bddeecc2154f07/src/vs/workbench/contrib/mcp/common/mcpServerRequestHandler.ts#L361-L385)) | Speaks 2025-11-25, so no hints; handles log messages (same source) |
| **Copilot CLI** | API for programs built on it ([changelog 1.0.70](https://github.com/github/copilot-cli/blob/main/changelog.md)); nothing documented for users | As resources | Not documented | Not documented | Not documented | Not documented |
| **Copilot cloud agent** | [Not supported](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/extend-coding-agent-with-mcp) | Not supported | Not supported | Not documented | Not documented | Not documented |
| **Gemini CLI** | User attaches with `@server://…`; the model has [list and read tools](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-resources.md) | No: it reads only [URIs it found in the list](https://github.com/google-gemini/gemini-cli/blob/d2cc59adf56107c77deb2bf633a1d4e4886e954a/packages/core/src/tools/mcp-client-manager.ts#L175-L188) | [Slash commands](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md#mcp-prompts-as-slash-commands); only the [first message](https://github.com/google-gemini/gemini-cli/blob/d2cc59adf56107c77deb2bf633a1d4e4886e954a/packages/cli/src/services/McpPromptLoader.ts#L130) is used | Argument names only, computed locally (same source) | Yes ([source](https://github.com/google-gemini/gemini-cli/blob/d2cc59adf56107c77deb2bf633a1d4e4886e954a/packages/core/src/tools/mcp-client.ts#L500-L563)) | Not documented |
| **Mistral Vibe** | Not for the user or model: the source reads resources [for MCP Apps](https://github.com/mistralai/mistral-vibe/blob/c4b1c91aad74874eee7e2d8f19b75ad73b7d9f60/vibe/app_server/_mcp_app_requests.py#L82) | No call found | No call found | No call found | Not documented | Opens with the older `initialize` handshake, so no hints ([source](https://github.com/mistralai/mistral-vibe/blob/c4b1c91aad74874eee7e2d8f19b75ad73b7d9f60/harness/runtimes/python/python/mistralai_vibe_local_harness/vibe/_mcp_transport.py#L353)) |

Further facts that bear on the decision:

- Claude Code negotiates 2026-07-28 with stdio servers by default on every install since [2.1.292](https://code.claude.com/docs/en/changelog). It is built on the [TypeScript SDK 2.0](https://code.claude.com/docs/en/mcp#mcp-client-runtimes), whose client [honours caching hints by default](https://ts.sdk.modelcontextprotocol.io/v2/clients/caching.md). That Claude Code therefore honours them is our inference.
- Server `instructions`: Claude Code loads them at session start, cut after 4,096 characters, and they help it decide when to search for a server's tools ([docs](https://code.claude.com/docs/en/mcp#tool-search-for-mcp-server-authors)). Gemini CLI appends them to its system instructions ([docs](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md#instructions)).
- Files from tools such as `download_attachment`: Claude Code saves PDFs and similar to disk (changelog 2.1.69). Gemini CLI [passes the bytes on](https://github.com/google-gemini/gemini-cli/blob/d2cc59adf56107c77deb2bf633a1d4e4886e954a/packages/core/src/tools/mcp-tool.ts#L606-L630). Vibe gives the model [only the URI](https://github.com/mistralai/mistral-vibe/blob/c4b1c91aad74874eee7e2d8f19b75ad73b7d9f60/harness/runtimes/python/python/mistralai_vibe_local_harness/vibe/adapters/generic/_execute.py#L732-L737) of binary files, in the path we read.

## 5. Fit with bookamate

This section is our assessment, based on the facts above.

### 5.1 Resources

What suits an MCP resource is small, read without arguments beyond the Account, and changes rarely. That is what the configuration cache holds.

| Data | As an MCP resource? | Why |
| --- | --- | --- |
| Accounts (User Account) | Yes | Tiny, no arguments |
| Settings | Yes | Tiny, per package |
| Preferences (bank accounts, activated cost and purchase tax accounts, cost centres, tags, foreign business bases) and exemptions | Yes | Small lists; attaching them gives the model names and ids before it filters bookings |
| Predefined cost accounts | Template only | Large: the mock's 110 entries are 57,451 characters, where `lookup_configuration` can filter with `search` |
| Other predefined lists (purchase tax accounts, depreciation types) | Template only | Rarely worth attaching |
| Bookings, inventories | No | Need filters, sorting and paging, must be fresh, and hold the most sensitive data |
| Attachments | Not now | See below |

**Candidate URIs**, extending the scheme `download_attachment` already uses:

| URI | Kind | Content |
| --- | --- | --- |
| `bookamat://accounts` | Fixed | All Accounts |
| `bookamat://default/settings` | Fixed | Settings of the default package |
| `bookamat://default/configuration/tags` (and the other Preferences, exemptions) | Fixed, one per kind | That kind, for the default package |
| `bookamat://{country}/{year}/settings` | Template | Settings of a named package |
| `bookamat://{country}/{year}/configuration/{kind}` | Template | Any kind of `lookup_configuration` |

- **Country and year** go into the path, as in bookamat's own API URLs. `default` stands for Default Year and Default Country, resolved at reading time; `context` in the answer names the package used. Where there is no Default Country, the read fails as the tools do, and the template is the way in.
- **Why `default` instead of one entry per Account:** the list is the same for everyone, needs no request to bookamat and works without credentials. It also meets the spec's rule on stable lists, and serves Gemini CLI, which can't use templates.
- **Content:** the same `context` and `data` JSON as the tools (ADR 0006), from the same cache. A prototype of the configuration template against `bookamate-mock`, reusing `resolved_package` and the cache, needed about ten lines.

**Pros:** the user can hand the model the configuration in one step, without waiting for it to choose a tool; nothing is added to the tool list; the templates are little code.

**Cons:**

- The same data on two surfaces means two descriptions to maintain, and a model that has both may read twice.
- A permission rule for one tool, such as `lookup_configuration`, presumably doesn't cover Claude Code's separate `ReadMcpResourceTool` ([docs](https://code.claude.com/docs/en/tools-reference)). Someone who blocks the tool could still expose the data. This is our inference.
- The content goes to the AI provider just like tool results do. That is no new kind of exposure, but an attached resource is always sent whole, including bank account names.
- A failed read is a protocol error, so the model may not see our error code as it does with a tool.
- URIs become public API. The SemVer row in `CODING_STANDARDS.md` names only tools.

**Supplement, not replace.** Resources can't search, three of the clients above don't offer them to user or model, and the model's path from a name to an id should not depend on the user attaching something.

**Attachments.** A template for the attachment URI would make the URI in `download_attachment` readable. It would not help Vibe, where we found no way for the model to read resources. The URI contains the file name, which the SDK would log on a failed read; `CODING_STANDARDS.md` forbids booking data in logs. Replacing the embedded file with a `resource_link` would keep the bytes out of the result, but lose the file in clients that can't follow the link.

### 5.2 Subscriptions and list changes

bookamat offers no change events that we know of, and polling would cost requests against unpublished limits. The one change the server knows of is `refresh_configuration`, after which it could announce the cached URIs as updated. No named client documents using that for a model's context. Meanwhile the server advertises notifications it never sends, so a client may hold a stream open for nothing. `subscriptions=False` corrects that in one argument, and only affects 2026-07-28 connections.

### 5.3 Prompts

Candidates that today's read tools can serve:

| Prompt | Arguments | What it asks for |
| --- | --- | --- |
| `review_open_bookings` | year, country | Open bookings, oldest first, with what is missing |
| `review_imported_bookings` | year, country | Imported bookings with suggested cost account and tags from the user's Preferences |
| `find_missing_attachments` | from, until | Booked expenses without an attachment |
| `prepare_vat_period` | period, year | Bookings of one VAT period, following `purchasetax_range` in the Settings |
| `check_inventories` | year | Inventories with depreciation for the year, and disposals |

**Pros:** they show what the server can do, encode a careful procedure, and cost little code. **Cons:** they are documented for two of the clients; their wording needs upkeep and is hard to test; `prepare_vat_period` comes close to tax advice; and skills may become the more widely usable form.

**Skills as the alternative.** [Skills over MCP](https://modelcontextprotocol.io/extensions/skills/overview) serves workflow instructions that the model or the user can pick. Claude Code supports it in [public beta](https://code.claude.com/docs/en/mcp#use-skills-from-mcp-servers), and the community-maintained [support matrix](https://modelcontextprotocol.io/extensions/client-matrix) lists VS Code too. Python SDK support is "Merged, not yet released" ([implementations](https://github.com/modelcontextprotocol/ext-skills/blob/main/docs/implementations.md)).

### 5.4 Completion

Useful values exist: countries and years from Accounts, kinds, perhaps tag names. But completion needs prompts or templates first, the only documented use is in VS Code's deprecated harness, and the handler can't reach the session's cache through the `Context`. Completing on live data could also send requests while the user types, so it would have to use the cache only. The tools lose nothing: allowed kinds are already in their schemas.

### 5.5 Caching

The two caches sit in different places:

| | Configuration cache (ADR 0011) | Protocol hints |
| --- | --- | --- |
| Where | In the server, in front of bookamat | In the client, in front of the server |
| Saves | Requests against bookamat's limits | A round trip over a local pipe |
| Ends with | `refresh_configuration`, 15 minutes, later each write | `ttlMs`, or a notification |
| Covers tool results | Yes | No |

- **Lists:** they are fixed per release and the same for every user, so `public` with an hour is correct. The gain is small on stdio.
- **Reads:** the two lifetimes add up. With 15 minutes on each side, configuration could be almost 30 minutes old, and a client could keep serving it after `refresh_configuration`. A hint with the remaining lifetime would avoid the first problem, but `MCPServer` offers no hint per read. The default, `0` and `private`, is right.

### 5.6 Pagination

Our lists have eleven tools and, with section 5.1, about nine resources and two templates. Paging of bookings stays as it is: `page`, `limit` and `count` are visible to the model, which an opaque cursor would hide. bookamat's own paging is already handled by the client and the cache.

One related observation: `lookup_configuration` for predefined cost accounts without `search` returned 57,451 characters against the mock. Claude Code writes successful text results over 50,000 characters to a file instead of the conversation, unless the tool declares a higher limit in `_meta` ([docs](https://code.claude.com/docs/en/mcp#raise-the-limit-for-a-specific-tool)). The live list also has more than 100 entries ([notes](../bookamat-api/configuration.md#more-than-100-predefined-cost-accounts)). Protocol cursors wouldn't solve this; it may deserve an issue of its own.

### 5.7 Logging

Nothing to gain. It is deprecated, a client must now ask for messages per request, and every message would be one more place where booking data could leak. `CODING_STANDARDS.md` already requires stderr only, which is what the spec recommends as the replacement.

### 5.8 Server instructions

Not asked for, but the cheapest improvement found. A few sentences could say what the server covers, that year and country default to the newest package, that names are resolved to ids with `lookup_configuration`, and when to call `refresh_configuration`. They can't replace parts of the tool descriptions: those must be complete on their own (`CODING_STANDARDS.md`), and not every client documents passing instructions on.

## 6. Relation to existing decisions

No ADR discusses or rejects MCP resources, prompts, completion or protocol logging.

| ADR | Says | Effect |
| --- | --- | --- |
| [0006](../adr/0006-mcp-response-format.md) | `context` and `data` for tools | Resources would extend it to a second surface |
| [0011](../adr/0011-configuration-cache.md) | 15 minutes; `refresh_configuration` clears everything; an agent never misses its own change | **Conflict** if reads got a positive `ttlMs`. None with the default |
| [0012](../adr/0012-mcp-read-tools.md) | One lookup tool for configuration, few tools | Resources beside it **extend** this; replacing the tool would **depart** from it |
| [0015](../adr/0015-container-image-on-ghcr.md) | The smoke test lists the workspace's tools | Should cover resources too, if adopted |

Adopting resources needs a new ADR extending 0006 and 0012, a glossary entry for "MCP resource", and URIs in the SemVer row of `CODING_STANDARDS.md`.

## 7. Recommendations (not decisions)

**Recommendation A: send `instructions` and set `subscriptions=False`.** Two constructor arguments and a test. The first reaches the model in at least two clients. The second makes the advertised capabilities true. Effort: small, mostly wording.

**Recommendation B: adopt a small set of resources beside the tools.** `bookamat://accounts`, Settings, Preferences and exemptions of the default package, and the two templates for any package. Same content and cache as the tools. No bookings, inventories or attachments. Set list hints (`public`, one hour) in the same change and leave reads at the default. Effort: moderate; the code is short, but it needs an ADR, tests, docs, and a decision on how fixed URIs reach the session. Deferring B loses no capability, since the tools already cover the data; its value is convenience in Claude Code and Gemini CLI.

**Recommendation C: defer prompts and completion.** Look again when the Python SDK releases skills support, or when the write tools arrive and workflows become longer. To try one earlier, start with `review_imported_bookings`.

**Recommendation D: reject protocol logging, protocol pagination, change notifications, resource links instead of the embedded file, and caching hints on reads.** Reasons in sections 5.1, 5.2 and 5.5 to 5.7.

### Open decisions for the maintainer

1. Are resources worth a second surface, given that they reach Claude Code and Gemini CLI but not Copilot sessions or Vibe?
2. `default` in the URI, or one fixed entry per Account?
3. Which Preferences should be attachable, in particular bank accounts?
4. Prompts, skills, or neither, once the SDK supports skills?
5. Should the large predefined cost account list get its own issue?

## Not verified

- How Claude Desktop offers resources and prompts of local servers.
- How Claude Code shows templates in the `@` menu, and whether it honours `ttlMs`.
- Anything inside a running client. Client behaviour comes from docs and source; only the SDK and our server were run, with data from `bookamate-mock`.
- Copilot CLI: we read its docs and changelog only, so "not documented" may hide support. For Vibe, the absence of calls was checked by searching the source at one commit.
- The size in characters of the live predefined cost account list; the mock's entries are mostly synthetic.

## Sources

- MCP spec 2026-07-28: [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog), [deprecated features](https://modelcontextprotocol.io/specification/2026-07-28/deprecated), [resources](https://modelcontextprotocol.io/specification/2026-07-28/server/resources), [prompts](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts), [tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [subscriptions](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/subscriptions), [caching](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/caching), [logging](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/logging), [pagination](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/pagination), [completion](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/completion)
- MCP extensions: [Skills](https://modelcontextprotocol.io/extensions/skills/overview), [support matrix](https://modelcontextprotocol.io/extensions/client-matrix)
- SDKs: [python-sdk v2.3.0](https://github.com/modelcontextprotocol/python-sdk/tree/v2.3.0), [TypeScript SDK v2, caching](https://ts.sdk.modelcontextprotocol.io/v2/clients/caching.md)
- Anthropic: [Claude Code MCP](https://code.claude.com/docs/en/mcp), [Claude Code tools](https://code.claude.com/docs/en/tools-reference), [Claude Code changelog](https://code.claude.com/docs/en/changelog), [Build an MCP server for Claude](https://claude.com/docs/connectors/building/index.md)
- Microsoft and GitHub: [VS Code MCP developer guide](https://code.visualstudio.com/api/extension-guides/ai/mcp), [Copilot CLI changelog](https://github.com/github/copilot-cli/blob/main/changelog.md), [Copilot cloud agent MCP](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/extend-coding-agent-with-mcp)
- Google: [Gemini CLI MCP servers](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md), [MCP resource tools](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-resources.md)
- Mistral: [Vibe source](https://github.com/mistralai/mistral-vibe/tree/c4b1c91aad74874eee7e2d8f19b75ad73b7d9f60)
