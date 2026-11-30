# Basics: our notes

Notes on the upstream page `upstream/latest/basics.txt` (authentication, status codes, errors). Upstream is the reference; this file records only where the live API differs from it.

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
