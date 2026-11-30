# bookamate

A Python client and local MCP server for the API of bookamat, an online bookkeeping service.

Each bookamat term is named in English after the API's resource name, in the singular, with the German word from the upstream docs in parentheses.

## Language

**Upstream docs**:
bookamat's published API documentation (in German), the reference for how the API is meant to behave.
_Avoid_: API docs, official docs, the spec

**Deviation**:
A recorded difference between the live bookamat API's behaviour and the upstream docs.
_Avoid_: departure, discrepancy, quirk

**Account**:
A user's active annual package for a specific country and year (Paket).
_Avoid_: YearPackage, UserPackage

**Country Code**:
The two-letter identifier for a country in bookamat API URLs (e.g. at for Austria, de for Germany).

**Default Year**:
The year to use when none is explicitly provided by the caller.

**Setting**:
A user's default configuration for a package, including tax and deductibility defaults (Grundeinstellung).

**User Account**:
The list of packages a user has access to, returned by /user/accounts/.

### Publishing

**MCP Registry**:
The official listing of MCP servers, run by the Model Context Protocol project, from which most directories take their entries.
_Avoid_: the registry, official registry

**Directory**:
Any site that lists MCP servers for people to find and install, whether it syncs from the MCP Registry or not.
_Avoid_: marketplace, catalog, listing site

**Namespace**:
The part of a server name before the `/`, which the publisher proves they own; ours is `name.wagners`.
_Avoid_: prefix, scope

**Server name**:
The permanent identity of `bookamate-mcp` in the MCP Registry, a namespace and a name joined by `/`: `name.wagners/bookamate-mcp`.
_Avoid_: server ID, registry name, package name
