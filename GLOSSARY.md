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
The two-letter identifier for a country in bookamat API URLs (e.g. at for Austria, de for Germany). An Account's `country` field holds the country's name (e.g. Österreich), not its code; the code is taken from the Account's `url` (`/at/2026/`).
_Avoid_: country (on its own, when the code is meant)

**Default Year**:
The year to use when none is explicitly provided by the caller: the highest year among the user's Accounts.

**Default Country**:
The Country Code to use when none is explicitly provided by the caller: the one Account in the Default Year. If that year has Accounts in more than one country, there is no Default Country and the caller must pass one.

**Setting**:
A user's default configuration for a package, including tax and deductibility defaults (Grundeinstellung).

**Preference**:
An item of the user's own configuration in a package, under `/preferences/`: a bank account, an activated cost or purchase tax account, a cost centre, a tag or a foreign business base. Bookings refer to preferences by id.
_Avoid_: setting (that is the Grundeinstellung)

**Predefined account**:
A cost or purchase tax account bookamat offers in a package, under `/configuration/`, whether the user activated it or not (vordefiniertes Steuerkonto, Umsatzsteuerkonto). Activating one makes a Preference with its own id.

**Imported booking**:
A booking bookamat made from one line of an import, such as a bank statement, and nobody has booked yet (importierte Buchung, status `"4"`). One bank statement gives many, each with its own id.
_Avoid_: import (that is the whole bank statement), import row

**Report**:
A tax return bookamat calculates from an Account's bookings: UVA (Umsatzsteuervoranmeldung), U1 (Umsatzsteuererklärung), ZM (Zusammenfassende Meldung) or E1a (Einkommensteuererklärung).

**User Account**:
The list of packages a user has access to, returned by /user/accounts/.

**Subdomain**:
The user's own name in bookamat's web address, `<subdomain>.bookamat.com`, under which the web UI shows their Accounts. The API doesn't use it.
_Avoid_: account, account name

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

**Image**:
The container image of `bookamate-mcp`, `ghcr.io/danielwagn3r/bookamate-mcp`, released with every version: the same local stdio server, which an agent starts with `docker run -i` (ADR 0015).
_Avoid_: Docker image, container (that's a running instance), remote server
