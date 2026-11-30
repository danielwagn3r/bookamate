# Basics: our notes

Notes on the upstream page `upstream/latest/basics.txt` (authentication, status codes, errors). Upstream is the reference; this file records only where the live API differs from it.

## Deviations

### Rejected credentials: 403, not 401

- **Upstream:** "401: UNAUTHORIZED Wird zurückgegeben, wenn kein Zugriff auf die Ressource erlaubt ist." No response body documented.
- **Live:** bookamat answers `403 Forbidden` with a `detail` body. The message is German for a missing header and English for a wrong key:

  | Request | Status | Body |
  | --- | --- | --- |
  | No `Authorization` header | `403` | `{"detail": "Anmeldedaten fehlen."}` |
  | `Authorization: ApiKey <username>:<apikey>` with a wrong API key | `403` | `{"detail": "Invalid username or apikey."}` |

- **Verified:** 2026-11-30, by the maintainer, by hand: the wrong key through `bookamate-mcp` (`list_user_accounts`) in the MCP Inspector, which returned `api:403: Invalid username or apikey.`; the missing header with a plain HTTP request to `GET /api/v1/user/accounts/`.
- **Not verified:** a malformed header (e.g. another scheme than `ApiKey`). `bookamate-mock` assumes it is answered like a missing one.
- **In `bookamate-mock`:** missing or malformed credentials answer `403` with `{"detail": "Anmeldedaten fehlen."}`. A wrong key can't be mocked, since the mock accepts any credentials.
- **Reported upstream:** #32.
