# Basics: our notes

Notes on the upstream page `upstream/latest/basics.txt` (authentication, status codes, errors). Upstream is the reference; this file records where the live API differs from it, and what it shows where upstream says nothing.

## Deviations

### Rejected credentials: 403, not 401

- **Upstream:** "401: UNAUTHORIZED Wird zurückgegeben, wenn kein Zugriff auf die Ressource erlaubt ist." No response body documented.
- **Live:** bookamat answers `403 Forbidden` with a `detail` body. The message is German when no `ApiKey` credentials are sent and English for a wrong key:

  | Request | Status | Body |
  | --- | --- | --- |
  | No `Authorization` header | `403` | `{"detail": "Anmeldedaten fehlen."}` |
  | `Authorization` with another scheme, e.g. `Bearer ...` | `403` | `{"detail": "Anmeldedaten fehlen."}` |
  | `Authorization: ApiKey <username>:<apikey>` with a wrong API key | `403` | `{"detail": "Invalid username or apikey."}` |

- **Verified:** 2026-11-30, by the maintainer, by hand: the wrong key through `bookamate-mcp` (`list_user_accounts`) in the MCP Inspector, which returned `api:403: Invalid username or apikey.`; the missing header (also with `Accept-Language: en`) and the `Bearer` header with plain HTTP requests to `GET /api/v1/user/accounts/`.
- **Language:** fixed, not negotiated. With `Accept-Language: en` and no credentials, the body is still `"Anmeldedaten fehlen."`, and `Vary` lists only `Cookie`. The English message for a wrong key is English regardless. Don't match on `detail`; use the status (`api:403`).
- **No `WWW-Authenticate` header** on these `403` responses.
- **In `bookamate-mock`:** a missing header, or one without the `ApiKey` scheme, answers `403` with `{"detail": "Anmeldedaten fehlen."}`. A wrong key can't be mocked, since the mock accepts any credentials.
- **Reported upstream:** #32.

### Packages without access: 403 or an HTML 404, not 401

- **Upstream:** "Authentifizierung": only data of "eines aktiven, bezahlten Jahrespakete ab 2015" can be accessed. "Statuscodes": "401: UNAUTHORIZED Wird zurückgegeben, wenn kein Zugriff auf die Ressource erlaubt ist." and "404: NOT FOUND Wird zurückgegeben, wenn die Ressource nicht existiert." No body documented for either.
- **Live:** a `/<country>/<year>/` URL for a package the user doesn't have answers depending on the year:

  | Request | Status | Body |
  | --- | --- | --- |
  | `GET /api/v1/at/2019/user/settings/` (a year bookamat offers; the user never had a 2019 package) | `403` | `{"detail": "Inactive user."}`, `Content-Type: application/json` |
  | `GET /api/v1/at/1980/user/settings/` | `404` | bookamat's HTML error page "Seite nicht gefunden", `Content-Type: text/html; charset=utf-8` |
  | `GET /api/v1/at/2028/user/settings/` | `404` | the same HTML page |

- **Verified:** 2026-12-03, run by the maintainer via VS Code REST Client, with valid credentials (username replaced). Only on `user/settings/`; other resources under the prefix probably answer the same.
- **Reading:** a year bookamat offers but the user has no active package for is `403` "Inactive user."; a year it doesn't offer has no URL at all, so Django's HTML `404` answers. Where the offered years end is unknown.
- **In the client:** `api:403` with `Inactive user.`, and `api:404` with the generic message, since the HTML body isn't JSON. `list_user_settings` never asks for such a package: it checks the Accounts first.
- **In `bookamate-mock`:** a package without an Account answers `403` "Inactive user." for the years 2015 to the newest Account's, and an HTML `404` for any other. The upper bound is an assumption.
- **Reported upstream:** to be added to #32.

## Undocumented behaviour

### Caching: no validators, no lifetime, no rate-limit headers

- **Upstream:** says nothing about caching, conditional requests or lifetimes. On limits, only that a reached one answers `429` with `Retry-After` (`general.txt`, "Limitierung der Zugriffe").
- **Live:** a successful `GET /api/v1/user/accounts/` carries none of the headers a cache could use:

  | Header | Value |
  | --- | --- |
  | `Cache-Control` | `no-transform` only: no `max-age`, `no-store` or `private` |
  | `ETag`, `Last-Modified`, `Expires` | missing |
  | `Vary` | `Cookie, Accept-Encoding` |
  | `Allow` | `GET, HEAD, OPTIONS` |
  | Rate-limit headers (remaining requests, reset) | missing |

- **Verified:** 2026-12-03, run by the maintainer via VS Code REST Client, with valid credentials; response headers only. Only on `user/accounts/`; other resources probably answer the same.
- **Reading:** without validators there are no conditional requests (`If-None-Match`, `If-Modified-Since`, `304`), and a `HEAD` can't tell whether data changed. bookamat neither sets a lifetime nor forbids keeping a response, so how long the MCP server caches is our decision (ADR 0005). The remaining request budget isn't visible before a `429`.
- **In the client and `bookamate-mock`:** nothing to change; neither reads or sends these headers.
