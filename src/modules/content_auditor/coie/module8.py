"""Module 8 — Content Flow, Readability & Quality Audit (post-edit document).

Reads the accepted view of the redlined document and checks the whole page (FLOW-001),
not only the edited passages:

  FLOW-002  repetition (near-duplicate sentences), empty sections left by restructuring,
            abrupt transitions and tone shifts around edited paragraphs (proxies)
  FLOW-004  over-long sentences and paragraphs
  FLOW-003  anything beyond the SEO recommendations is raised as its own comment

The LLM pass reviews each edited paragraph with its neighbours and proposes rewrites; a
proposal is a Recommendation with context.target = "paragraph", which the Track Changes
engine can apply.
"""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field

from .rules.loader import build_prompt
from .docread import DocPara, DocView
from .llm import RuleVerdict, judge
from .models import Finding, JobInput, ModuleResult, Recommendation
from .module2 import tokens

MODULE = "M8"
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
CITE_MARK = re.compile(r"\[\d+\]")
BACKREF = re.compile(r"^(this|these|that|those|it|they|such|however|therefore|also|in addition|as a result)\b", re.I)
SECOND_PERSON = re.compile(r"\b(you|your|yours)\b", re.I)


def _prose(view: DocView) -> list[DocPara]:
    """Body paragraphs that carry copy: not headings, CTAs, placeholders, references, notes."""
    out = []
    for p in view.body():
        t = p.accepted.strip()
        if not t or p.heading_level or p.is_cta or p.is_placeholder or re.match(r"^\[\d+\]", t):
            continue
        if t.startswith(("Page-level notes", "Recommendations that apply", "Content recommendations —", "SEO working copy", "For L&C", "For Authoring")):
            continue
        out.append(p)
    return out


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_SPLIT.split(CITE_MARK.sub("", text)) if s.strip()]


def _jaccard(a: str, b: str) -> float:
    ta, tb = set(tokens(a)), set(tokens(b))
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


# ---------------------------------------------------------------- LLM pass

class ParagraphReview(BaseModel):
    paragraph_index: int
    issue: Optional[str] = Field(default=None, description="Abrupt transition / tone shift / missing context / redundancy, in one sentence; null if the paragraph reads fine.")
    proposed_text: Optional[str] = Field(default=None, description="Full replacement paragraph if a rewrite is needed; keep every fact, figure and citation marker unchanged.")


class FlowJudgment(BaseModel):
    verdicts: list[RuleVerdict]
    reviews: list[ParagraphReview]


def _brief(view: DocView, touched: list[DocPara], det: list[Finding]) -> str:
    by_idx = {p.index: p for p in view.paras}
    blocks = []
    for p in touched:
        prev = by_idx.get(p.index - 1)
        nxt = by_idx.get(p.index + 1)
        blocks.append(f"### Paragraph {p.index} (edited)\n"
                      f"Before it: {prev.accepted if prev else '(start)'}\n"
                      f"ORIGINAL: {p.original}\nNOW: {p.accepted}\n"
                      f"After it: {nxt.accepted if nxt else '(end)'}\n")
    det_lines = "\n".join(f"- {f.rule_id}: {'pass' if f.passed else 'FAIL'} — {f.message}" for f in det)
    whole = "\n".join(f"[{p.index}] {p.accepted}" for p in view.body() if p.accepted.strip())
    return f"""Post-edit document: {view.path.name}

Edited paragraphs with context:
{chr(10).join(blocks) or '(no tracked edits)'}

Deterministic results:
{det_lines or '- none'}

Whole page (accepted view, paragraph index in brackets):
{whole}

Tasks:
1. Return one verdict per active llm_judgment rule (FLOW-001, FLOW-002) on the page as it now reads.
2. For each edited paragraph, say whether the edit created an abrupt transition, a tone shift, missing context or redundancy with another passage. Propose a full rewrite only where needed; keep every fact, figure and citation marker exactly as they are.
"""


# ---------------------------------------------------------------- entry point

def run(view: DocView, job: JobInput, llm: bool = True) -> ModuleResult:
    prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=str(view.path))
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]
    prose = _prose(view)
    touched = [p for p in prose if p.touched]
    det: list[Finding] = []

    # --- FLOW-002 repetition across the whole page ----------------------------------------------
    sents = [(p, s) for p in prose for s in _sentences(p.accepted) if len(tokens(s)) >= 6]
    dupes = []
    for i, (pa, sa) in enumerate(sents):
        for pb, sb in sents[i + 1:]:
            if _jaccard(sa, sb) >= 0.75:
                dupes.append((pa, sa, pb, sb))
    if (rule := rules.get("FLOW-002")):
        det.append(Finding(rule_id="FLOW-002", passed=not dupes, severity=rule["severity"], module=MODULE,
                           message="No near-duplicate sentences." if not dupes
                                   else f"{len(dupes)} near-duplicate sentence pair(s): " + "; ".join(f"“{a[:50]}…” ≈ “{b[:50]}…”" for _, a, _, b in dupes),
                           measured={"pairs": [(a, b) for _, a, _, b in dupes]}))
        for pa, sa, pb, sb in dupes:
            later = pb if pb.index >= pa.index else pa
            dup_sentence = sb if later is pb else sa
            result.recommendations.append(Recommendation(
                module=MODULE, change_required="Remove or merge this sentence; it repeats an earlier passage.",
                format="Delete the sentence, or fold any new detail into the earlier one",
                rationale=f"Near-duplicate of “{sa if later is pb else sb}” (FLOW-002).", anchor=dup_sentence, audience="content",
                rule_ids=["FLOW-002"], context={"action": "remove", "target": "sentence", "paragraph_index": later.index}))

    # --- FLOW-002 empty sections (heading followed by heading of same/higher level or end) ------
    body = [p for p in view.body() if p.accepted.strip() and not p.mark_deleted]
    empties = []
    for i, p in enumerate(body):
        lvl = p.heading_level
        if not lvl:
            continue
        nxt = body[i + 1] if i + 1 < len(body) else None
        if nxt is None or (nxt.heading_level and nxt.heading_level <= lvl):
            # an untracked all-green heading is an SEO proposal awaiting copy, not an editing gap
            proposal = all(r.is_green for r in p.runs if r.text.strip())
            if not p.touched and not proposal and p.heading_text.lower() not in ("references", "faqs"):
                empties.append(p.heading_text)
    if empties and (rule := rules.get("FLOW-002")):
        det.append(Finding(rule_id="FLOW-002", passed=False, severity=rule["severity"], module=MODULE,
                           message="Heading(s) with no body text beneath them: " + "; ".join(empties), measured={"empty_sections": empties}))

    # --- FLOW-004 readability -----------------------------------------------------------------------
    if (rule := rules.get("FLOW-004")):
        max_s, max_p = rule["params"].get("max_sentence_words", 35), rule["params"].get("max_paragraph_words", 150)
        long_s = [(p, s) for p in prose for s in _sentences(p.accepted) if len(s.split()) > max_s]
        long_p = [p for p in prose if len(p.accepted.split()) > max_p]
        ok = not long_s and not long_p
        det.append(Finding(rule_id="FLOW-004", passed=ok, severity=rule["severity"], module=MODULE,
                           message="Sentence and paragraph lengths are within limits." if ok else
                                   f"{len(long_s)} sentence(s) over {max_s} words; {len(long_p)} paragraph(s) over {max_p} words.",
                           evidence="; ".join(s[:80] + "…" for _, s in long_s[:3]) or None,
                           measured={"long_sentences": [s for _, s in long_s], "long_paragraphs": [p.index for p in long_p]}))
        for p, s in long_s:
            result.recommendations.append(Recommendation(
                module=MODULE, change_required=f"Split this {len(s.split())}-word sentence into two or three.",
                format="Two or three sentences; keep all facts and citation markers", rationale=f"Over the {max_s}-word readability limit (FLOW-004).",
                anchor=s, audience="content", rule_ids=["FLOW-004"], context={"action": "modify", "target": "sentence", "paragraph_index": p.index}))

    # --- transition / tone proxies on edited paragraphs ----------------------------------------------
    issues = []
    existing_text = " ".join(p.original for p in prose if not p.mark_inserted)
    base_2p = len(SECOND_PERSON.findall(existing_text)) / max(len(existing_text.split()), 1)
    by_idx = {p.index: p for p in view.paras}
    for p in touched:
        prev = by_idx.get(p.index - 1)
        if BACKREF.match(p.accepted) and prev is not None and (prev.heading_level or prev.is_placeholder or not prev.accepted.strip()):
            issues.append(f"paragraph {p.index} opens with “{p.accepted.split()[0]}” but nothing precedes it to refer to")
        new_text = " ".join(r.text for r in p.runs if r.inserted)
        if len(new_text.split()) >= 12:
            new_2p = len(SECOND_PERSON.findall(new_text)) / len(new_text.split())
            if (base_2p < 0.01 and new_2p > 0.05) or (base_2p > 0.04 and new_2p == 0):
                issues.append(f"paragraph {p.index}: inserted text {'switches to' if new_2p > base_2p else 'drops'} second person (“you/your”) unlike the rest of the page")
            if "!" in new_text and "!" not in existing_text:
                issues.append(f"paragraph {p.index}: inserted text uses exclamation marks; the page does not")
    if (rule := rules.get("FLOW-002")) and touched:
        det.append(Finding(rule_id="FLOW-002", passed=not issues, severity="minor", module=MODULE,
                           message=f"{len(touched)} edited paragraph(s) checked for transitions and tone; " + ("no proxies fired." if not issues else "; ".join(issues)),
                           measured={"edited_paragraphs": [p.index for p in touched], "issues": issues}))
    result.findings += det

    if not llm:
        result.skipped.append("llm_judgment: disabled by caller")
        return result
    if not touched:
        result.skipped.append("llm_judgment: no edited paragraphs to review")
        return result
    j = judge(prompt, _brief(view, touched, det), FlowJudgment, result)
    if j is None:
        return result
    for v in j.verdicts:
        rule = rules.get(v.rule_id)
        if not rule:
            result.rule_conflicts.append(f"model cited unknown rule {v.rule_id}")
            continue
        result.findings.append(Finding(rule_id=v.rule_id, passed=v.passed, severity=rule["severity"], module=MODULE,
                                       message=v.reasoning, evidence=v.evidence, source="llm_judgment"))
    for rv in j.reviews:
        p = by_idx.get(rv.paragraph_index)
        if not p or not rv.issue:
            continue
        result.recommendations.append(Recommendation(
            module=MODULE, change_required=f"Revise this paragraph: {rv.issue}", format="Rewritten paragraph; all facts and citation markers unchanged",
            rationale=rv.issue + " (FLOW-002, raised beyond the SEO recommendations per FLOW-003).", anchor=p.accepted, audience="content",
            rule_ids=["FLOW-002", "FLOW-003"], proposed_text=rv.proposed_text,
            context={"action": "modify", "target": "paragraph", "paragraph_index": p.index}))
    return result
