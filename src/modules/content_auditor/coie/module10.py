"""Module 10 — Regression & Integrity Validation.

Compares the post-edit document with the page as Module 0 captured it:

  REG-002  every brief keyword still present; primary still in H1 + opening
  REG-003  every original CTA still present unless its removal was recommended
  REG-004  headings not dropped; important-information and reference blocks unchanged
           unless a recommendation asked for it
  CIT-005  citation markers still match reference entries
  FMT-005  edits made without Track Changes (original view differs from the page)
  REG-001  a comment answered "Done" whose anchored text did not change
  BASE-004 final core word count and delta, for the Content Tracker
"""
from __future__ import annotations

import re
from typing import Optional

from .rules.loader import build_prompt
from .docread import DocPara, DocView
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation
from .module0 import count_words
from .module2 import match

MODULE = "M10"
CITE_MARK = re.compile(r"\[(\d+)\]")
REF_LINE = re.compile(r"^\[(\d+)\]\s")
NONCORE_HEADS = re.compile(r"^(important information|references?|related|page-level notes)", re.I)


def _f(rule: dict, passed: bool, msg: str, evidence: Optional[str] = None, measured: Optional[dict] = None) -> Finding:
    return Finding(rule_id=rule["id"], passed=passed, severity=rule["severity"], module=MODULE, message=msg, evidence=evidence, measured=measured)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", CITE_MARK.sub("", s or "")).strip().lower()


def _core_paras(view: DocView) -> list[DocPara]:
    """Accepted-view body paragraphs in core sections (BASE-003 exclusions applied by heading)."""
    out, skip = [], False
    for p in view.body():
        if p.mark_deleted or not p.accepted.strip():
            continue
        if p.heading_level:
            skip = bool(NONCORE_HEADS.match(p.heading_text))
        if p.accepted.startswith(("Page-level notes", "Recommendations that apply", "Content recommendations —", "SEO working copy", "For L&C", "For Authoring")):
            skip = True
        if not skip and not p.is_placeholder:
            out.append(p)
    return out


def run(view: DocView, page: CanonicalPageModel, job: JobInput, resolved: Optional[list[Recommendation]] = None) -> ModuleResult:
    _, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=str(view.path))
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]
    recs = resolved or []
    core = _core_paras(view)
    core_text = "\n".join(p.accepted for p in core)
    recommended_removals = {_norm(r.anchor) for r in recs if r.context.get("action") == "remove" and r.anchor}
    recommended_anchors = {_norm(r.anchor) for r in recs if r.anchor}

    # --- REG-002 keywords --------------------------------------------------------------------------
    if (rule := rules.get("REG-002")):
        kws = ([job.primary_keyword] if job.primary_keyword else []) + list(job.secondary_keywords)
        if not kws:
            result.skipped.append("REG-002: no keywords supplied; nothing to protect")
        else:
            before_txt = page.core_text()
            lost, dropped = [], []
            for kw in kws:
                b, a = sum(match(kw, before_txt)), sum(match(kw, core_text))
                if b and not a:
                    lost.append(kw)
                elif b and a < b / 2:
                    dropped.append(f"{kw} ({b}→{a})")
            h1 = next((p.heading_text for p in core if p.heading_level == 1), "")
            opening = " ".join(core_text.split()[:100])
            primary_ok = not job.primary_keyword or (sum(match(job.primary_keyword, h1)) > 0 and sum(match(job.primary_keyword, opening)) > 0)
            problems = []
            if lost:
                problems.append("keyword(s) no longer on the page: " + ", ".join(lost))
            if dropped:
                problems.append("keyword use halved: " + ", ".join(dropped))
            if not primary_ok:
                problems.append("primary keyword no longer in both the H1 and the opening")
            result.findings.append(_f(rule, not (lost or not primary_ok), "All brief keywords still present; primary in H1 and opening." if not problems else "; ".join(problems),
                                      measured={"lost": lost, "halved": dropped, "primary_in_h1_and_opening": primary_ok}))
            if dropped and not lost and primary_ok:
                result.findings[-1].severity = "minor"

    # --- REG-003 CTAs ------------------------------------------------------------------------------
    if (rule := rules.get("REG-003")):
        present = {p.accepted.split(":", 1)[1].strip().lower() for p in view.body() if p.is_cta and not p.mark_deleted}
        missing = [c.label for c in page.ctas if c.label.strip().lower() not in present
                   and not any(c.label.lower() in a for a in recommended_removals)]
        result.findings.append(_f(rule, not missing, f"All {len(page.ctas)} original CTA(s) still present." if not missing else
                                  "CTA(s) removed without a recommendation: " + ", ".join(missing), measured={"missing": missing}))

    # --- REG-004 structure & protected blocks ------------------------------------------------------------
    if (rule := rules.get("REG-004")):
        acc_heads = [p for p in view.body() if p.heading_level and not p.mark_deleted]
        acc_norm = {_norm(p.heading_text) for p in acc_heads} | {_norm(p.original and re.sub(r"^<H\d>\s*", "", p.original)) for p in acc_heads}
        dropped_heads = [h.text for h in page.headers if _norm(h.text) not in acc_norm
                         and not any(_norm(p.original.replace(f"<H{h.level}> ", "")) == _norm(h.text) for p in acc_heads)]
        protected_changed = []
        for s in page.sections:
            if s.kind not in ("important_info", "references"):
                continue
            for para in s.paragraphs:
                if _norm(para) not in {_norm(p.accepted) for p in view.body()} and _norm(para) not in recommended_anchors \
                        and not any(_norm(para) in a or a in _norm(para) for a in recommended_anchors):
                    protected_changed.append(para[:60] + "…")
        problems = []
        if dropped_heads:
            problems.append("heading(s) dropped: " + "; ".join(dropped_heads))
        if protected_changed:
            problems.append("protected block text changed/removed without a recommendation: " + "; ".join(protected_changed))
        h1s = [p for p in acc_heads if p.heading_level == 1]
        if len(h1s) != 1:
            problems.append(f"{len(h1s)} H1(s) after editing")
        result.findings.append(_f(rule, not problems, "Structure preserved; protected blocks unchanged." if not problems else "; ".join(problems),
                                  measured={"dropped_headings": dropped_heads, "protected_changed": protected_changed}))

    # --- CIT-005 markers vs references ------------------------------------------------------------------
    if (rule := rules.get("CIT-005")):
        markers = {int(m) for m in CITE_MARK.findall(core_text)}
        refs = {int(m.group(1)) for p in view.body() for m in [REF_LINE.match(p.accepted)] if m and not p.mark_deleted}
        orphans, uncited = sorted(markers - refs), sorted(refs - markers)
        ok = not orphans and not uncited
        result.findings.append(_f(rule, ok, "Citation markers and reference entries still match." if ok else
                                  f"markers without entry: {orphans}; entries never cited: {uncited}", measured={"orphans": orphans, "uncited": uncited}))

    # --- FMT-005 untracked edits ----------------------------------------------------------------------------
    if (rule := rules.get("FMT-005")):
        expected = set()
        for s in page.sections:
            if s.kind in ("nav", "consent"):
                continue
            if s.heading:
                expected.add(_norm(f"<H{s.heading.level}> {s.heading.text}"))
            expected.update(_norm(t) for t in s.paragraphs)
            expected.update(_norm(f"CTA {'Button' if c.kind == 'button' else 'Link'}: {c.label}") for c in s.ctas)
        original_view = {_norm(p.original) for p in view.body()}
        untracked = sorted(t for t in expected if t and t not in original_view)
        result.findings.append(_f(rule, not untracked, "Every change to the original text is tracked." if not untracked else
                                  f"{len(untracked)} original passage(s) altered or removed without Track Changes: " + "; ".join(f"“{t[:50]}…”" for t in untracked[:5]),
                                  measured={"untracked": untracked}))

    # --- REG-001 "Done" without a change ----------------------------------------------------------------------
    if (rule := rules.get("REG-001")):
        done = [c for c in view.comments if re.match(r"^\s*done\b", c.text, re.I)]
        false_done = []
        for d in done:
            parent = next((c for c in view.comments if c.id == d.parent_id), None)
            if parent is None:                                   # no thread data: the comment sharing its paragraph(s)
                parent = next((c for c in view.comments if c.id != d.id and c.para_indexes & d.para_indexes), None)
            if parent is None:
                continue
            paras = [view.paras[i] for i in sorted(parent.para_indexes) if i < len(view.paras)]
            in_range = [r for p in paras for r in p.runs if parent.id in r.comment_ids]
            if in_range:                                         # judge the commented text itself, not the whole paragraph
                changed = any(r.inserted or r.deleted for r in in_range)
            else:
                changed = any(p.touched or _norm(p.accepted) != _norm(p.original) for p in paras)
            # a Done on a proposal that was rendered inline (green, untracked) counts as addressed
            inline_new = any(p.mark_inserted or all(r.is_green for r in p.runs if r.text.strip()) for p in paras)
            if not changed and not inline_new:
                false_done.append(parent.text.split("\n")[0][:60])
        result.findings.append(_f(rule, not false_done, f"{len(done)} “Done” reply/replies checked; each anchored passage shows a change." if not false_done else
                                  "“Done” with no change in the anchored text: " + "; ".join(false_done), measured={"false_done": false_done, "done_count": len(done)}))

    # --- BASE-004 word count ---------------------------------------------------------------------------------
    if (rule := rules.get("BASE-004")):
        final = sum(count_words(re.sub(r"^<H\d>\s*", "", p.accepted)) for p in core if not p.is_cta)
        delta = final - page.word_count_core
        result.findings.append(Finding(rule_id="BASE-004", passed=True, severity="info", module=MODULE,
                                       message=f"Final core word count {final} ({'+' if delta >= 0 else ''}{delta} vs baseline {page.word_count_core}) — record in the Content Tracker.",
                                       measured={"final": final, "baseline": page.word_count_core, "delta": delta}))
    return result
