# Basics: our notes

Notes on the upstream page `upstream/latest/basics.txt` (authentication, status codes, errors). Upstream is the reference; this file records only where the live API differs from it.

## Deviations

### Invalid credentials: 403, not 401

- **Upstream:** "401: UNAUTHORIZED Wird zurückgegeben, wenn kein Zugriff auf die Ressource erlaubt ist." No response body documented.
- **Live:** an `Authorization: ApiKey <username>:<apikey>` header with a wrong API key answers `403` with the body `{"detail": "Invalid username or apikey."}`.
- **Verified:** 2026-11-30, by the maintainer, by hand: `bookamate-mcp` in the MCP Inspector, tool `list_user_accounts`, with a deliberately wrong API key in `.env`. The tool returned `api:403: Invalid username or apikey.`
- **Not yet verified:** the answer to a request with no `Authorization` header at all. `bookamate-mock` answers that with `401` and `{"detail": "Authentication credentials were not provided."}`, which is still a guess.
