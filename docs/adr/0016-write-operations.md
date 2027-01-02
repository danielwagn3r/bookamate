---
status: accepted
date: 2027-01-02
decision-makers: Daniel Wagner
---

# Write Operations: a Faithful Client, Thin MCP Tools, Approval by the User

Extends [ADR 0009](0009-client-architecture.md), [ADR 0010](0010-resilience.md) and [ADR 0012](0012-mcp-read-tools.md).

## Context and Problem Statement

Client and MCP server only read so far. bookamat also lets bookings, inventories, their attachments and tags, and most Preferences be created, changed or deleted. This data is relevant for tax, the account is audited, and an agent can act on a wrong assumption. bookamat documents no idempotency key and no `ETag`, and for most resources deleting is permanent. Which rules apply to every write, and who provides the safeguards: the client, the MCP server, the agent or the user?

This ADR holds for every resource. What a single tool takes and checks is decided in its issue, within these rules.

## Decision Drivers

* The user approves each write and can tell what it does
* The same behaviour in every MCP client, whichever agent it belongs to
* The client stays a faithful image of the API
* One set of rules, so that each new write tool is a small step
* No more machinery than the risk justifies

## Considered Options

* Thin tools: the server checks little, its instructions tell the agent what to check, the MCP client asks for approval
* Safeguards in the server: duplicate checks with an override, warnings to be accepted, a preview
* Confirmation by the server through MCP elicitation

## Decision Outcome

Chosen option: "Thin tools", because approval belongs to the MCP client, and the other options cost more than they protect.

### Who does what

* **The client `bookamate`** offers what the API offers, without rules of its own. Its docstrings name the risks, such as a permanent deletion.
* **The MCP server** adds the few safeguards below, for work with agents.
* **The agent** looks for what might already exist before it creates something, and shows it, as the server instructions ask.
* **The user** decides.

### Every write tool

* **Opt-in:** one setting turns all write tools on. Without it they aren't listed, so an update never gives a reading server write access.
* **Standard MCP only:** nothing that works in one vendor's client alone. The tools carry the standard annotations, which are hints: the server can't enforce an approval.
* **One item per call**, no batch tools.
* **One effect per tool:** where one request of the API does things that differ in consequence, each gets its own tool.
* **Ids in, ids and names out.** The agent looks ids up and names the item and what it refers to in plain words before the call.
* **Nothing silent:** a missing required value is refused, not filled in. If bookamat offers a state with less effect, that is the default, and the other one must be named in the call.

### Creating, changing, deleting

* **Creating:** the server doesn't check for duplicates.
* **Changing:** the call carries the old and the new value of each field, and the item's `update_date` if it has one. The server reads the item first and refuses if they don't match.
* **Deleting:** the tool's description says whether the item can be restored. Permanent and restorable deletions never share a tool. The call carries the id and the item's title or name; the server reads the item first and refuses if they don't match.
* **Unique ids only:** no tool changes or deletes by a relative reference, such as a position, a filter or "the last one". A part without an id of its own, such as one of a booking's amounts, gets no delete tool.

### What differs by kind of data

The rules are the same for all data; what a write affects is not.

* **Bookings and inventories**, with their attachments and tag assignments: a write affects one item and is relevant for tax. The main risks are duplicates and permanent deletion.
* **Preferences** (bank accounts, cost and purchase tax accounts, cost centres, tags, foreign business bases): other items refer to them, so the tool's description says that a change can show wherever the item is used. bookamat deletes one only if no booking uses it, for cost centres and tags also no inventory, and removes it from booking templates. Cost and purchase tax accounts are activated from the Predefined accounts, not made up. A successful write invalidates the cache (ADR 0011).
* **Settings**, exemptions and Accounts: the API only reads them, so there is nothing to write.

Write tools for bookings and inventories come first; for Preferences only when needed, as they change rarely and the web UI covers them.

### Repeating a request, and an unknown outcome

In the client, for every caller, as ADR 0010 sets out:

* **Creating and changing** (`POST`, `PATCH`): repeated only if no connection was made, so bookamat got nothing. A request that may have arrived without a usable answer is never sent again and raises `client:unknown_outcome`; the caller checks by reading. `client:timeout` and `client:connection` then mean, for these two, that the request never arrived.
* **Deleting** (`DELETE`): may be repeated, because it names exactly one item by its unique id, so a second request can't hit another one. A later attempt can answer that the item is already gone; the MCP tool then reads it and reports what it finds.
* ADR 0010 describes waiting out a `429` without an exception, but `POST` and `PATCH` aren't repeated after one (`_retry.py`). That stays: the caller gets `api:429` with the wait.

### Consequences

* Good, because the tools stay small and behave the same in every MCP client.
* Good, because a script can use all of the API, while an agent gets guard rails.
* Good, because a riskier choice is visible in the call the user approves.
* Bad, because an agent that skips the search can create a duplicate. If that happens in practice, a check in the server can follow.
* Bad, because an approval prompt shows ids for what an item refers to, not names.
* Bad, because a user who allows a write tool permanently in their MCP client isn't asked any more.

### Confirmation

Tests against `bookamate-mock`, including a lost answer to a `POST` and a repeated `DELETE`. Behaviour upstream doesn't document is marked as an assumption in the mock until the maintainer has checked it live.

## Pros and Cons of the Options

### Safeguards in the server

* Good, because they work even if the agent ignores the instructions.
* Bad, because a check can't be sure: two real payments can share account, amount and date. So it needs an override, which an agent can set as easily as it skips a search.

### Confirmation by the server through MCP elicitation

* Good, because the server would show values it has read itself.
* Bad, because client support is unclear: Claude Code and GitHub Copilot in VS Code document it; for Claude Desktop we found no statement, and Cursor's and Codex's own docs weren't checked (read on 2027-01-01). A second way would be needed anyway.

## More Information

First uses, with their details in the issues: creating a booking (#163), which is open unless the call says booked, and deleting one (#164), with a tool for bookings that can be restored and another for Imported bookings, which can't. Changing a booking comes later, because its amounts have no id and are replaced as a whole list.

What upstream documents on deleting: inventories, attachments, tag assignments and Preferences are gone for good; of bookings, only the imported ones are (each page of the upstream docs, section "… löschen").
