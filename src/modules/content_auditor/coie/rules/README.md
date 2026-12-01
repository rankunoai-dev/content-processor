# COIE Rule System

How COIE builds the instructions each module runs with, and how users add their own rules to a module.

## Layout

```
rules/
  global/
    preamble.md        # Generic preamble: principles, rule handling, output format. Every module gets it.
    rulebook.yaml      # Default rules: atomic, ID'd, tagged by module.
  clients/
    manulife.yaml      # Client layer: placeholder values, overrides, client-only rules.
  examples/
    upload-m3-sample.yaml   # what a confirmed per-module upload looks like
  loader.py            # merges the layers and renders a module's instruction block
```

## Try it

```
python rules/loader.py M3 --client manulife                    # prompt for Module 3
python rules/loader.py M3 --client manulife --json             # merged rule objects + report
python rules/loader.py M3 --client manulife --upload rules/examples/upload-m3-sample.yaml
```

Exit code 2 means the report has something a person must look at: an upload tried to change a
locked rule, an override points at a rule that doesn't exist, or a `{{placeholder}}` has no
value in any layer. The Manulife file currently leaves `brand_suffix` and `brand_in_title_limit`
blank on purpose, so Module 3 fails this check until the client confirms them.

## What a module receives at runtime

```
┌───────────────────────────────────────────┐
│ 1. Global preamble (placeholders filled)  │  same for every module, cacheable
├───────────────────────────────────────────┤
│ 2. Module instructions (M1, M3, …)        │  owned by the module
├───────────────────────────────────────────┤
│ 3. Active rule set for this module        │  merged: Project > Client > Module upload > Global
├───────────────────────────────────────────┤
│ 4. Job data (page model, keywords, …)     │  treated as data, never as instructions
└───────────────────────────────────────────┘
```

Blocks 1–2 rarely change, so they sit at the top of the prompt for prompt caching. The rule set is filtered to `modules: [<this module>]` plus `"*"`, so each module only sees the rules it enforces.

## Per-module rule upload

Each module screen has an **Upload rules** option. Users will mostly upload Word, PDF or pasted text, not YAML, so an upload goes through four steps:

1. **Extract.** An LLM turns the document into candidate rules using the same schema as `rulebook.yaml`. Each candidate keeps a quote of the source sentence it came from.
2. **Diff.** Each candidate is compared with the active rules for that module and labelled:
   - `NEW`: no matching rule exists
   - `OVERRIDE`: changes the params or text of an existing rule (for example, meta title max 60 instead of 65)
   - `DISABLE`: switches off an existing overridable rule
   - `CONFLICT_LOCKED`: tries to change a `locked` rule. It is rejected and the user sees why.
   - `OUT_OF_SCOPE`: belongs to a different module. The user is offered a move.
3. **Confirm.** The user accepts or edits each item. Nothing goes live unless a person approves it.
4. **Version.** The accepted set is saved as a new version scoped to a module plus a project, client or job. Each job records the exact rule versions it ran with, which gives an audit trail.

An upload can also be **ad hoc** (this job only) instead of saved. Ad hoc rules get the same diff and confirm steps.

### Merge semantics

- Rules match by `id`. An uploaded rule with no ID is given a new one, such as `UPL-M3-001`.
- `override` replaces only the fields it names. Unnamed fields are inherited.
- Rules with `overridable: false` cannot be changed by any layer. These cover accuracy and safety: no invented statistics, no unvalidated sources, no keyword stuffing, and nothing marked resolved before it is checked.
- If a module receives rules from the same priority level that still contradict each other, it follows the more specific scope and reports the conflict in `rule_conflicts`.

## Issues found in the source rulebook (need a decision)

| # | Issue | Proposed handling |
|---|---|---|
| 1 | The rulebook is written for Manulife (`@ManulifeTeam`, POC names), not as a generic standard. | Done here. The generic text uses `{{client_team_tag}}` and `{{client_name}}`. Manulife values are in `clients/manulife.yaml`. |
| 2 | The short "Content Team RuleBook" at the end repeats Part 2 and contradicts it. It says "cover **all** the given keywords", while Part 2 says "do not force". | Part 2 wins (KW-001 / KW-002). Remove the short version from the source doc. |
| 3 | Meta ranges (60–65 and 160–165) are written as targets. It is unclear whether going below the minimum is a violation or only going above the maximum. | Proposed: above max = `major`, below min = `minor`. Needs confirmation. |
| 4 | Brand suffix format, and whether the brand counts toward the title limit, are left to "confirm with client". | These are open placeholders in `manulife.yaml` and must be filled before Module 3 can run its deterministic checks. |
| 5 | Statistics freshness is "older than two years" here, but the architecture README says "<1.5–2 years". | Rulebook value (2 years) used as the default, as a param, so clients can tighten it. |
| 6 | "Green, Accent 6, Lighter 40%" is a theme colour name, not a fixed value. | Mapped to `#A8D08D` (Office default theme). Confirm against the client's Word template. |
| 7 | Some steps are tool or process instructions, not rules: the SEO Meta in 1 Click extension, folder creation, use of ChatGPT or Grammarly. | Recorded as `human_process` or absorbed into automation (Module 0 replaces the extension; the deliverable generator creates the folders). Not sent to the LLM. |
| 8 | Section numbering in Part 1 skips 4 (FAQs are unnumbered). | Cosmetic. Fix in the source doc. |
| 9 | "Thought leadership" isn't defined, so the system can't detect it reliably. | Proposed: a flag on the page or section, set during Module 0 or by the user. Do not let the system guess it. |
| 10 | The source rulebook has no rules for heading hierarchy or for citation markers that don't match a reference entry, but the architecture gives Module 1 and Module 7 that scope. | Added HDR-005/006/007 and CIT-005, each with a `note:` saying it is not in rulebook v1. SEO team to confirm or remove. |
| 11 | Sentence-case checking needs to know which words legitimately keep capitals (brand names, places, scheme acronyms). | HDR-001 has a `proper_nouns` param; the Manulife layer seeds it (Manulife, Hong Kong, MPF, VHIS, …). Extend per client. |
| 12 | KW-001/002 and STAT-002 are written as judgments with nothing measurable behind them. | Added KW-004 (density, with a 300-word floor), KW-005 (primary keyword in H1 + opening) and STAT-006 (every statistic dated or cited), each noted as not in rulebook v1. The locked judgment rules stay with the model. |
| 13 | Module 6 can tell a statistic is old but cannot tell event-specific context (keep, STAT-001) from a stale research figure (replace, STAT-002). | Deterministic pass flags both and says so in the rationale; the LLM pass classifies. Finding the replacement figure (web search) is not built yet. |
| 14 | The rulebook's FAQ and new-section rules are all judgments; nothing says what a page *should* contain. | Added SEC-006 with a per-page-type section template (synonyms via "or"), client-overridable. Clients should replace the generic labels with their own template. |
| 16 | "Readability" is in Module 8's scope but the rulebook has no measurable rule for it. | Added FLOW-004 (sentence/paragraph length limits as params). |
| 17 | The rulebook's only regression rule is REG-001 ("Done" means done); the architecture's safety net (keywords, CTAs, structure not accidentally removed) had no rules. | Added REG-002/003/004. FMT-005 (Track Changes) is now checked by M10 by diffing the document's original view against the captured page, which catches overwrites made with tracking off. |
| 15 | `CLIENT_INTERNAL_GAP` exists in the architecture but not in the rulebook. | Added GAP-001 (locked): a gap needing client-held facts is raised for the client to resolve (PROVIDE_CONTENT_BRIEF / APPROVE_EXTERNAL_RESEARCH / DEFER / MARK_AS_INTENTIONAL_GAP), never researched or guessed. The topic list that triggers it is a client-overridable param. |


## Strict rulebook-only mode

Rules tagged `origin: extension` were added by COIE beyond the source rulebook v1 (HDR-005/006/007, SEC-006, KW-004/005, STAT-006, CIT-005, FLOW-004, plus the safety/process rules GAP-001, REG-002..004, BASE-004, HITL-001). By default (`settings.strict_rulebook_only: true` in the global file) the content-check extensions are **not loaded**; the safety/process ones are `strict_exempt` and always load. A client or project layer can turn the extensions on with `settings: {strict_rulebook_only: false}` or pick some with `enables: [HDR-006, KW-005]`; `COIE_STRICT_RULEBOOK=0` in the environment does the same for a whole machine. The loader report lists what was suppressed (`report.suppressed`).
