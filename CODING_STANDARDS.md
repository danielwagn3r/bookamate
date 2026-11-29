# Coding standards

## Foundations

| Standard | Governs | Checked by | Enforced in |
| --- | --- | --- | --- |
| [PEP 8](https://peps.python.org/pep-0008/) via [Ruff](https://docs.astral.sh/ruff/rules/) | Layout, naming, imports | ruff | pre-commit, CI |
| [PEP 484](https://peps.python.org/pep-0484/), [Typing Best Practices](https://typing.python.org/en/latest/reference/best_practices.html) | Type annotations | pyright strict; reviewer for `Any`/`cast` where a precise type is possible | CI, review |
| [PEP 257](https://peps.python.org/pep-0257/) | Docstrings: why and what | Reviewer | review |
| [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html) | Design questions beyond PEP 8 (exceptions, defaults, comprehensions) | Reviewer | review |
| [CommonMark](https://spec.commonmark.org/), [GitHub Flavored Markdown](https://github.github.com/gfm/) via [markdownlint](https://github.com/DavidAnson/markdownlint/blob/main/doc/Rules.md) | README, AGENTS.md, ADRs and all documents under `docs/` | markdownlint-cli2 | pre-commit, CI |
| [Pydantic](https://docs.pydantic.dev/) | Requests validated strictly, responses parsed tolerantly (unknown fields allowed), amounts as `Decimal` | Tests | CI |
| [pytest Good Practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html) | Test layout, arrange-act-assert, one behaviour per test | Reviewer | review |
| [unasync](https://github.com/python-trio/unasync) | Async core as the single source, sync variant generated | Regeneration check (diff = failure); ruff `TID251` against asyncio-specific APIs in the core | pre-commit, CI |
| [MCP Spec: Tools](https://modelcontextprotocol.io/specification/latest/server/tools), [Security Best Practices](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices) | Tool design, annotations, human in the loop: every write operation is its own tool | Reviewer | review |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | Use SDK features instead of rebuilding them | Reviewer | review |
| [MCP stdio Transport](https://modelcontextprotocol.io/specification/latest/basic/transports/stdio), [12-Factor: Logs](https://12factor.net/logs) | Logs to stderr only; stdout belongs to the protocol | ruff `T20`; reviewer for new logging setup | pre-commit, CI, review |
| [12-Factor: Config](https://12factor.net/config) | The client takes values explicitly, `from_env()` as a convenience; the library never reads `.env` | Reviewer | review |
| [12-Factor: Backing Services](https://12factor.net/backing-services) | Bookamat is reached only through the client seam so the fake can stand in, in both async and sync variants | Reviewer | review |
| [OWASP API Security Top 10](https://owasp.org/API-Security/), [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | Credentials only from the environment or configuration, never in the repo | gitleaks; GitHub push protection | pre-commit, CI, push |
| [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [CWE-532](https://cwe.mitre.org/data/definitions/532.html) | No API key and no booking data in logs, errors or tool results | Tests; reviewer for new log and error paths | CI, review |
| [Google: What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html) | Design, complexity, naming, comments | Reviewer | review |

Where a repo decision (ADR) departs from a standard, the ADR wins.

## Repo rules

None yet. A rule is added when a review finds something no tool can check, with a link to what prompted it.
