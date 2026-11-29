# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root.
- **`docs/adr/`**: read ADRs that touch the area you're about to work in.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

## Writing an ADR

ADRs follow [MADR 4](https://adr.github.io/madr/), not the `/domain-modeling` skill's own format. Copy `docs/adr/adr-template-minimal.md` by default; use `docs/adr/adr-template.md` when the decision needs status and decision-makers, decision drivers, confirmation, or pros and cons per option. Keep the skill's rules on when an ADR is worth writing, and its numbering. See `docs/adr/README.md`.

## File structure

Single-context: one glossary and one ADR folder for the whole workspace, shared by both packages.

```text
/
├── GLOSSARY.md
├── docs/adr/
│   ├── README.md, adr-template*.md, .markdownlint.yml
│   ├── 0001-….md
│   └── 0002-….md
└── packages/
    ├── bookamate/
    ├── bookamate-mcp/
    └── bookamate-mock/
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-0007 (event-sourced orders), but worth reopening because…_
