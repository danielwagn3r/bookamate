# Decisions

Architectural Decision Records (ADRs) in [MADR 4](https://adr.github.io/madr/) format, one file per decision, named `NNNN-title-with-dashes.md`. Why MADR: [ADR 0000](0000-use-markdown-architectural-decision-records.md), MADR's own record, copied unchanged from its release 4.0.0.

Start a new ADR from one of these templates:

* [adr-template-minimal.md](adr-template-minimal.md), the default: mandatory sections, with explanations.
* [adr-template.md](adr-template.md), when the decision needs more: status and decision-makers, decision drivers, confirmation, or pros and cons per option.
* [adr-template-bare-minimal.md](adr-template-bare-minimal.md) and [adr-template-bare.md](adr-template-bare.md): the same two without explanations.

The templates are copied unchanged from [adr/madr](https://github.com/adr/madr/tree/ba75bb1b20d42af5746b246ad348c202419ae681/template) at commit `ba75bb1` (after 4.0.0, which has a broken `status` line), as is [`.markdownlint.yml`](.markdownlint.yml), MADR's lint configuration for ADRs, with one added `extends` line that pulls in the repo-wide `.markdownlint.yml`.
