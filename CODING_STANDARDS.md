# Coding standards

## Foundations

| Standard | Governs | Checked by | Enforced in |
| --- | --- | --- | --- |
| [PEP 8](https://peps.python.org/pep-0008/) via [Ruff](https://docs.astral.sh/ruff/rules/) | Layout, naming, imports | ruff | pre-commit, CI |
| [PEP 484](https://peps.python.org/pep-0484/), [Typing Best Practices](https://typing.python.org/en/latest/reference/best_practices.html) | Type annotations | pyright strict; reviewer for `Any`/`cast` where a precise type is possible | CI, review |
| [PEP 257](https://peps.python.org/pep-0257/), [Google docstrings](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings) via [ruff `D`](https://docs.astral.sh/ruff/rules/#pydocstyle-d) | Docstrings: their form (a one-line summary, sections) and that every public name has one. Tests are exempt from the presence rules: their names are the specification. ruff skips modules named `_*`, where `bookamate`'s public API lives, so `test_docstrings.py` covers presence there | ruff; tests | pre-commit, CI |
| [PEP 257](https://peps.python.org/pep-0257/) | Docstrings: what they say (why and what, true for both variants) | Reviewer | review |
| [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html) | Design questions beyond PEP 8 (exceptions, defaults, comprehensions) | Reviewer | review |
| [CommonMark](https://spec.commonmark.org/), [GitHub Flavored Markdown](https://github.github.com/gfm/) via [markdownlint](https://github.com/DavidAnson/markdownlint/blob/main/doc/Rules.md) | README, AGENTS.md, ADRs and all documents under `docs/` | markdownlint-cli2 | pre-commit, CI |
| [MADR 4](https://adr.github.io/madr/) | ADRs in `docs/adr/`: the minimal template by default, the full template when the decision needs status, drivers, confirmation or pros and cons per option | Reviewer | review |
| [MADR markdownlint configuration](https://github.com/adr/madr/blob/develop/.github/workflows/lint.yaml) | ADRs are linted with MADR's configuration (`docs/adr/.markdownlint.yml`: line length and duplicate headings allowed); the bare templates are excluded, as in MADR's own workflow | markdownlint-cli2 | pre-commit, CI |
| [Semantic Versioning 2.0.0](https://semver.org/), within [PEP 440](https://peps.python.org/pep-0440/) | One version for both packages, released together under one tag `vX.Y.Z` (ADR 0014); a breaking change in either is breaking for both. Breaking for `bookamate`: its public API. Breaking for `bookamate-mcp`: tool names, parameters, result shapes and annotations | Reviewer | review, release |
| [Pydantic](https://docs.pydantic.dev/) | Requests validated strictly, responses parsed tolerantly (unknown fields allowed), amounts as `Decimal` | Tests | CI |
| [pytest Good Practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html) | Test layout, arrange-act-assert, one behaviour per test | Reviewer | review |
| [unasync](https://github.com/python-trio/unasync) | Async core as the single source, sync variant generated | Regeneration check (diff = failure); ruff `TID251` against asyncio-specific APIs in the core | pre-commit, CI |
| [MCP Spec: Tools](https://modelcontextprotocol.io/specification/latest/server/tools), [Security Best Practices](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices) | Tool design, annotations, human in the loop: every write operation is its own tool | Reviewer | review |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | Use SDK features instead of rebuilding them | Reviewer | review |
| [MCP stdio Transport](https://modelcontextprotocol.io/specification/latest/basic/transports/stdio), [12-Factor: Logs](https://12factor.net/logs) | Logs to stderr only; stdout belongs to the protocol | ruff `T20`; reviewer for new logging setup | pre-commit, CI, review |
| [12-Factor: Config](https://12factor.net/config) | The client takes values as arguments, else from `BOOKAMATE_*` variables (`pydantic-settings`); the library never reads `.env` | Reviewer | review |
| [12-Factor: Backing Services](https://12factor.net/backing-services) | bookamat is reached only through the client seam, with a configurable base URL, so tests of both packages can point it at `bookamate-mock`, for both async and sync variants | Reviewer | review |
| [OWASP API Security Top 10](https://owasp.org/API-Security/), [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | Credentials only from the environment or configuration, never in the repo; no real Subdomain either, only placeholders (`.gitleaks.toml`) | gitleaks; GitHub push protection | pre-commit, CI, push |
| [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [CWE-532](https://cwe.mitre.org/data/definitions/532.html) | No API key and no booking data in logs, errors or tool results | Tests; reviewer for new log and error paths | CI, review |
| [Conventional Commits](https://www.conventionalcommits.org/) via [commitlint](https://commitlint.js.org/) | Commit messages: type, subject in sentence case (`README.md`, "Commit convention") | commitlint | commit-msg hook, CI (pull requests, except Dependabot's) |
| [Google: What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html) | Design, complexity, naming, comments | Reviewer | review |

Where a repo decision (ADR) departs from a standard, the ADR wins.

## Repo rules

A rule is added when a review finds something no tool can check, with a link to what prompted it.

- Environment variables the packages read start with `BOOKAMATE_`, so they are clearly this project's and can't clash with variables of other tools. Prompted by [#3](https://github.com/danielwagn3r/bookamate/pull/3).
- The minimum Python is the oldest release still receiving bugfixes. When that release moves to security-only fixes, raise the minimum in every `pyproject.toml` (`requires-python`), in the root `pyproject.toml`'s pyright `pythonVersion`, ruff `target-version` and Sonar `python.version`, in both packages' `Programming Language :: Python :: 3.N` classifiers (a new Python goes into both CI matrices and gets its classifier there too), in the matrices of the jobs `test` and `lowest dependencies` in `.github/workflows/ci.yml`, and in the required status checks on the "Protect main" ruleset, whose names include the matrices' Python versions; then run `uv lock`. Prompted by [#6](https://github.com/danielwagn3r/bookamate/issues/6) and [#19](https://github.com/danielwagn3r/bookamate/issues/19).
- Tool descriptions and the descriptions in their input and output schemas are written for the model: complete without another tool's description, every code named with its meaning, no references meant for maintainers (ADR numbers, design reasons). Their form (every parameter described, no doubled backticks) is checked by `test_descriptions.py`. Prompted by [#82](https://github.com/danielwagn3r/bookamate/pull/82).
- A note in `docs/bookamat-api/` that says upstream documents nothing on a topic, or answers "no default" or "not documented", names the pages it searched, `basics.txt` included for what applies to every list (pagination, ordering, filters, errors). Prompted by [#112](https://github.com/danielwagn3r/bookamate/pull/112): `bookings.md` called descending `ordering` undocumented, while `basics.txt` gives `?ordering=-date`.
