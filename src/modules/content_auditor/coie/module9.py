"""Module 9 — Final Compliance & Document QA (the Word file itself).

  FMT-001  every run Calibri 11 (explicit or inherited)
  FMT-002  inserted text green; nothing in any other colour
  FMT-004  no doubled / leading / trailing spaces, no stacked empty paragraphs
  HDR-001  headers added or changed in the document are in sentence case
  HDR-002  <Hn> headers bold; HDR-003 level marker present on every heading
  CMT-005  client tag first in any comment that carries it; CMT-006 plain comments
  DLV-002/003  for --stage lc/authoring: only the right comments and meta rows remain
"""
from __future__ import annotations

import re
from typing import Optional

from .rules.loader import build_prompt
from .deliverable import DocConfig, META_ROWS
from .docread import DocView
from .models import Finding, JobInput, ModuleResult
from .module1 import sentence_case

MODULE = "M9"
UNFILLED = re.compile(r"\{\{\w+\}\}")


def _f(rule: dict, passed: bool, msg: str, evidence: Optional[str] = None, measured: Optional[dict] = None) -> Finding:
    return Finding(rule_id=rule["id"], passed=passed, severity=rule["severity"], module=MODULE, message=msg, evidence=evidence, measured=measured)


def run(view: DocView, job: JobInput, stage: Optional[str] = None) -> ModuleResult:
    _, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    cfg = DocConfig(job)
    result = ModuleResult(module=MODULE, page_url=str(view.path))
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]
    live = [(p, r) for p in view.paras for r in p.runs if r.text.strip() and not r.deleted]

    # --- FMT-001 font & size ------------------------------------------------------------------
    if (rule := rules.get("FMT-001")):
        bad = [(p, r) for p, r in live if (r.font or "").lower() != cfg.font.lower() or (r.size_pt is not None and r.size_pt != cfg.size)]
        result.findings.append(_f(rule, not bad,
                                  f"All text is {cfg.font} {cfg.size}." if not bad else
                                  f"{len(bad)} run(s) not {cfg.font} {cfg.size}: " + "; ".join(f"“{r.text[:40]}” ({r.font} {r.size_pt})" for _, r in bad[:5]),
                                  measured={"offending": [(p.index, r.text[:60], r.font, r.size_pt) for p, r in bad]}))

    # --- FMT-002 colours ------------------------------------------------------------------------
    if (rule := rules.get("FMT-002")):
        wrong_new = [(p, r) for p, r in live if (r.inserted or p.mark_inserted) and not r.is_green]
        other = [(p, r) for p, r in live if not r.is_black and not r.is_green]
        problems = []
        if wrong_new:
            problems.append(f"{len(wrong_new)} inserted run(s) not in the new-content green: " + "; ".join(f"“{r.text[:40]}”" for _, r in wrong_new[:4]))
        if other:
            problems.append(f"{len(other)} run(s) in a colour that is neither Text 1 nor Accent 6: " + "; ".join(f"“{r.text[:40]}” ({r.color_val or r.color_theme})" for _, r in other[:4]))
        result.findings.append(_f(rule, not problems, "Existing text Text 1, new text Accent 6 Lighter 40%." if not problems else " ".join(problems),
                                  measured={"wrong_new": [(p.index, r.text[:60]) for p, r in wrong_new], "other_colour": [(p.index, r.text[:60], r.color_val) for p, r in other]}))

    # --- FMT-004 spacing ------------------------------------------------------------------------
    if (rule := rules.get("FMT-004")):
        spacing = [p for p in view.body() if "  " in p.accepted or p.accepted != p.accepted.strip() and p.accepted.strip()]
        empties, run_len = 0, 0
        for p in view.body():
            run_len = run_len + 1 if not p.accepted.strip() else 0
            if run_len >= 2:
                empties += 1
        ok = not spacing and not empties
        result.findings.append(_f(rule, ok, "Spacing is clean." if ok else
                                  f"{len(spacing)} paragraph(s) with doubled/leading/trailing spaces; {empties} stacked empty paragraph(s).",
                                  measured={"spacing_paras": [p.index for p in spacing], "stacked_empty": empties}))

    # --- headers: HDR-002 bold, HDR-003 marker, HDR-001 sentence case on new/changed ------------------
    heads = [p for p in view.body() if p.heading_level and not p.mark_deleted]
    if (rule := rules.get("HDR-002")):
        not_bold = [p for p in heads if not all(r.bold for r in p.runs if r.text.strip() and not r.deleted and not re.match(r"^<H\d>\s*$", r.text))]
        result.findings.append(_f(rule, not not_bold, "All headers bold." if not not_bold else "Headers not bold: " + "; ".join(p.heading_text for p in not_bold)))
    if (rule := rules.get("HDR-003")):
        # a bold, short, non-heading paragraph with no marker is probably a heading missing its <Hn>
        suspects = [p for p in view.body() if not p.heading_level and p.accepted.strip() and len(p.accepted.split()) <= 10
                    and p.runs and all(r.bold for r in p.runs if r.text.strip() and not r.deleted)
                    and not p.accepted.startswith(("Page-level notes", "Content recommendations"))]
        result.findings.append(_f(rule, not suspects, "Every heading carries its <Hn> marker." if not suspects else
                                  "Bold lines that look like headings without a level marker: " + "; ".join(p.accepted for p in suspects)))
    if (rule := rules.get("HDR-001")) and rule["params"].get("case", "sentence") == "sentence":
        nouns = [n for n in rule["params"].get("proper_nouns", []) if isinstance(n, str) and not UNFILLED.search(n)]
        changed = [p for p in heads if p.touched or p.mark_inserted]
        bad = [(p, prop) for p in changed if not (res := sentence_case(p.heading_text, nouns))[0] for prop in [res[1]]]
        result.findings.append(_f(rule, not bad, f"{len(changed)} new/changed header(s) in sentence case." if not bad else
                                  "New/changed headers in title case: " + "; ".join(f"“{p.heading_text}” → “{prop}”" for p, prop in bad)))

    # --- comments: CMT-005 tag first, CMT-006 plain ---------------------------------------------------
    if (rule := rules.get("CMT-005")) and cfg.client_tag:
        tag = cfg.client_tag
        misplaced = [c for c in view.comments if tag.lower() in c.text.lower() and not c.text.lstrip().lower().startswith(tag.lower())]
        result.findings.append(_f(rule, not misplaced, f"Every comment that mentions {tag} starts with it." if not misplaced else
                                  f"{len(misplaced)} comment(s) mention {tag} but do not start with it: " + "; ".join(c.text[:50] for c in misplaced)))
    if (rule := rules.get("CMT-006")):
        fancy = [c for c in view.comments if c.uses_bold or c.uses_color]
        result.findings.append(_f(rule, not fancy, "Comments use plain formatting." if not fancy else
                                  f"{len(fancy)} comment(s) use bold or colour: " + "; ".join(c.text[:50] for c in fancy)))

    # --- stage cleanup -------------------------------------------------------------------------------
    if stage in ("lc", "authoring"):
        if (rule := rules.get("DLV-002")) and stage == "lc":
            tag = (cfg.client_tag or "").lower()
            internal = [c for c in view.comments if not c.parent_id and not (tag and c.text.lower().startswith(tag))
                        and not re.search(r"reference|source|http", c.text, re.I)]
            result.findings.append(_f(rule, not internal, "Only client-actionable and source comments remain." if not internal else
                                      f"{len(internal)} internal comment(s) still present: " + "; ".join(c.text[:50] for c in internal)))
        if (rule := rules.get("DLV-003")):
            labels = {l for k, l in META_ROWS if k in cfg.keep_columns}
            table_labels = [p.accepted.strip() for p in view.paras if p.in_table and p.accepted.strip() in dict(META_ROWS).values()]
            extra = [l for l in table_labels if l not in labels]
            result.findings.append(_f(rule, not extra, "Meta table reduced to the required rows." if not extra else
                                      "Meta table still has: " + ", ".join(extra)))
        if (rule := rules.get("DLV-005")):
            result.findings.append(Finding(rule_id="DLV-005", passed=view.revision_count == 0, severity=rule["severity"], module=MODULE,
                                           message="No outstanding tracked changes." if view.revision_count == 0 else
                                                   f"{view.revision_count} tracked change(s) still outstanding — accept or reject before hand-off.",
                                           measured={"revisions": view.revision_count}))
    elif stage is None:
        result.skipped.append("DLV-002/003/005: no --stage given; hand-off cleanup not checked")
    return result
