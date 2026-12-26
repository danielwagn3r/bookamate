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
- **Upstream since 2026-12-21:** "Statuscodes" documents `403` instead of `401`, "z.B. bei fehlenden oder falschen Zugangsdaten oder wenn kein aktives Jahrespaket vorhanden ist", with the message in the body. The status is no longer a deviation. The changelog adds: "Fehlermeldungen bei User Accounts werden jetzt ebenfalls in Englisch zurückgegeben (z.B. bei fehlenden Zugangsdaten)". Neither page gives the English text.
- **Open:** the live body for missing credentials since that change; the table above is from 2026-11-30. `bookamate-mock` keeps the German message until the maintainer has run the request (ADR 0002).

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
- **Reported upstream:** #32, section 2.
- **Upstream since 2026-12-21:** "Statuscodes" documents `403` for a missing active year package. The changelog says a missing package now answers "No active package." (`403` unchanged), and an invalid year or unknown URL a `404` "mit einer Fehlermeldung im Format JSON (bisher HTML)". Neither page gives the JSON body. "Authentifizierung" no longer says "ab 2015".
- **Open:** the live answers since that change, for an offered year without a package and for a year outside the offered range; the table above is from 2026-12-03. Client and `bookamate-mock` keep the old behaviour until the maintainer has run the requests (ADR 0002).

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
- **Reported upstream:** #32, section 6, "Rate limits".

### URLs without the trailing slash: 301 to the slashed URL

- **Upstream:** writes every path with a trailing slash ("Liste/Detail": `/preferences/bankaccounts/`, `/preferences/bankaccounts/{id}/`) and says nothing about a path without one.
- **Live:** a path without the trailing slash is not served; bookamat redirects to the same path with it:

  | Request | Status | Headers | Body |
  | --- | --- | --- | --- |
  | `OPTIONS /api/v1/at/2026/bookings` | `301 Moved Permanently` | `Location: /api/v1/at/2026/bookings/` (a path, no host), `Content-Type: text/html; charset=utf-8` | empty |

- **Verified:** 2026-12-04, run by the maintainer via VS Code REST Client with `# @no-redirect`, with valid credentials. Only on the bookings list; an earlier `GET` of the same slashless URL showed `200` because REST Client follows redirects by default. Other resources probably answer the same (Django's `APPEND_SLASH`).
- **Reading:** the redirect costs a request, and a client that follows a `301` for a `POST` usually repeats it as a `GET`, without the body. A write to a slashless URL would then turn into a read of the list.
- **In the client:** every path ends with `/`, and httpx doesn't follow redirects, so a slashless path would surface as an error instead of a silent `GET`. Keep both for the write operations.
- **In `bookamate-mock`:** FastAPI redirects too, but with `307 Temporary Redirect` and an absolute `Location` (`http://<host>/api/v1/...`).

### OPTIONS: Django REST Framework metadata with the write schema

- **Upstream:** mentions neither `OPTIONS` nor `HEAD`; `general.txt` names GET, POST, PUT, PATCH and DELETE.
- **Live:** `OPTIONS` answers `200` with Django REST Framework's standard metadata, and `Allow` lists `OPTIONS` and `HEAD` besides the documented methods:

  | Request | `Allow` | Body |
  | --- | --- | --- |
  | `OPTIONS /api/v1/user/accounts/` | `GET, HEAD, OPTIONS` | `name` ("User Account"), `description`, `renders`, `parses`; no `actions`, since the URL allows no write method |
  | `OPTIONS /api/v1/at/2026/user/settings/` | `GET, HEAD, OPTIONS` | the same keys, `name` "User Settings List"; no `actions` |
  | `OPTIONS /api/v1/at/2026/bookings/` | `GET, POST, HEAD, OPTIONS` | the same keys, plus `actions` with the `POST` schema |

  The shape:

  ```text
  {
    "name": "<view name>",          e.g. "Booking List"
    "description": "",
    "renders": ["application/json"],
    "parses": ["application/json"],
    "actions": {
      "POST": {
        "<field>": {
          "type": ...,               integer, string, date, datetime, decimal, choice,
                                     "field" (related objects, lists), "nested object"
          "required": bool,
          "read_only": bool,
          "label": "...",            German or English, mixed
          optional: "max_length", "max_digits", "decimal_places", "help_text",
                    "choices": [{"value", "display_name"}],
                    "child" (list items), "children" (fields of a nested object)
        }
      }
    }
  }
  ```

  `actions` lists only the write methods the URL allows (a list URL: `POST`; a read-only one has no `actions` key at all); validators beyond length and digits (value ranges, list sizes, cross-field rules) don't appear.
- **Verified:** 2026-12-04, run by the maintainer via VS Code REST Client, `OPTIONS` on all three URLs with valid credentials. The bookings fields it lists are in [`bookings.md`](bookings.md#write-schema-from-options).
- **Reading:** a resource's `OPTIONS` answer is the most precise source for its write fields; request it before building a resource's write operations, and record what it shows in the resource's notes.
- **In the client and `bookamate-mcp`:** nothing sends `OPTIONS`.
- **In `bookamate-mock`:** no `OPTIONS` routes; it answers `405`.

### Content-Type without charset

- **Upstream:** every response example showed `Content-Type: application/json; charset=utf-8`. Since 2026-12-21 they show `application/json`, as live.
- **Live:** JSON responses carry `Content-Type: application/json`, without `charset`.
- **Verified:** 2026-12-04, run by the maintainer via VS Code REST Client: `GET` and `OPTIONS` on the bookings list, `OPTIONS` on `user/accounts/` and `user/settings/`.
- **In the client and `bookamate-mock`:** nothing to change. JSON is UTF-8 by definition and httpx decodes it so; the mock already sends `application/json`.
- **Reported upstream:** #32, section 6; resolved on 2026-12-21.
