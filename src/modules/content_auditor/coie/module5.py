"""Module 5 — Content Gap & New Section Intelligence.

Deterministic — produces *candidates*, never final recommendations on its own:
  SEC-006  sections a reader expects for the page type that the page lacks
  KW-001   secondary keywords with no coverage whose intent the page does not serve
  FAQ-003  research prompts too broad for an FAQ and not covered anywhere
  GAP-001  any candidate whose topic needs client-held information becomes a
           CLIENT_INTERNAL_GAP brief with the four resolution actions and the client tag

LLM judgment: every candidate is tested against SEC-001..005 (genuine need, not a repeat,
on-topic, journey fit, belongs on another page?) and the survivors get a proposed <H2>
header and outline. Without a model, candidates are emitted as "candidate — needs SEO
review" so nothing is silently invented.

A proposed section is a Recommendation with context.target = "section", context.topic and
context.position_after (the heading it should follow); the deliverable renders it inline in
green (rulebook §1), and the Conflict Engine catches an FAQ on the same topic.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .rules.loader import build_prompt
from .llm import RuleVerdict, judge
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation
from .module2 import coverage, tokens
from .module4 import BROAD_PROMPT, coverage_of

MODULE = "M5"
CITE_MARK = re.compile(r"\[\d+\]")


def _heading_covers(expected: str, page: CanonicalPageModel) -> Optional[str]:
    """A heading whose text carries every content word of an expected-section label (or of
    one of its 'or' alternatives). Headings only: body text matches far too loosely
    ("...conditions apply" is not a how-to-apply section)."""
    alts = [a.strip() for a in re.split(r"\bor\b", expected)]
    for s in page.sections:
        if not s.heading:
            continue
        toks = set(tokens(s.heading.text))
        for alt in alts:
            need = set(tokens(alt))
            if need and need <= toks:
                return s.heading.text
    return None


def _needs_client(text: str, topics: list[str]) -> Optional[str]:
    low = text.lower()
    return next((t for t in topics if t in low), None)


def _lead_in_before_first_h3(page: CanonicalPageModel) -> Optional[str]:
    """If the H1 is followed directly by H3s, the last paragraph of the H1 section — when it is a
    short lead-in ending in ':' — is a natural <H2> candidate."""
    levels = [h.level for h in page.headers]
    if not levels or levels[0] != 1 or 2 in levels or 3 not in levels:
        return None
    h1_sec = next((s for s in page.sections if s.heading and s.heading.level == 1), None)
    if not h1_sec or not h1_sec.paragraphs:
        return None
    last = h1_sec.paragraphs[-1].strip()
    return last if last.endswith(":") and len(last.split()) <= 14 else None


def _as_heading(keyword: str) -> str:
    """'why is saving for retirement important' → 'Why is saving for retirement important?'"""
    k = keyword.strip().rstrip("?.")
    k = k[0].upper() + k[1:]
    return k + ("?" if re.match(r"^(why|how|what|when|where|which|who|is|are|can|should|do|does)\b", k, re.I) else "")


def _last_core_heading(page: CanonicalPageModel) -> Optional[str]:
    core = [s for s in page.sections if s.kind == "core" and s.heading]
    return core[-1].heading.text if core else None


# ---------------------------------------------------------------- LLM pass

class ProposedSection(BaseModel):
    candidate: str = Field(description="The candidate topic exactly as listed.")
    verdict: Literal["add", "reject", "belongs_elsewhere", "client_internal_gap"]
    header: Optional[str] = Field(default=None, description="Proposed H2 in sentence case, if verdict is add.")
    outline: list[str] = Field(default_factory=list, description="3–5 bullets of what the section covers, grounded in the page or general knowledge; no invented product facts.")
    position_after: Optional[str] = Field(default=None, description="Exact text of the existing heading this section should follow.")
    journey_stage: Optional[Literal["research", "consideration", "decision"]] = None
    better_page: Optional[str] = Field(default=None, description="If belongs_elsewhere: which existing or new page should carry it.")
    rationale: str


class GapJudgment(BaseModel):
    verdicts: list[RuleVerdict] = Field(description="One per llm_judgment rule in the active set (SEC-001..SEC-005), judged on the page as it stands.")
    sections: list[ProposedSection]


def _brief(page: CanonicalPageModel, job: JobInput, candidates: list[dict], det: list[Finding]) -> str:
    core = CITE_MARK.sub("", page.core_text()).split()
    excerpt = " ".join(core[:1500]) + (" …" if len(core) > 1500 else "")
    cand = "\n".join(f"- {c['topic']}  (source: {c['source']}{'; CLIENT_INTERNAL_GAP topic: ' + c['client_topic'] if c['client_topic'] else ''})" for c in candidates) or "- none"
    det_lines = "\n".join(f"- {f.rule_id}: {'pass' if f.passed else 'FAIL'} — {f.message}" for f in det)
    return f"""Page URL: {page.url}
Page type: {page.page_type}
Primary keyword: {job.primary_keyword or '(not supplied)'}
Secondary keywords: {', '.join(job.secondary_keywords) or '(none)'}

Page headers:
{chr(10).join(f'  <H{h.level}> {h.text}' for h in page.headers)}

Gap candidates from the deterministic pass:
{cand}

Deterministic results:
{det_lines or '- none'}

Core content ({min(len(core), 1500)} of {len(core)} words):
{excerpt}

Tasks:
1. Return one verdict per active llm_judgment rule on the page as it stands.
2. For each candidate decide: add (a genuine gap on this page's topic and journey), reject (already covered, tangential, or keyword-driven), belongs_elsewhere (name the better page), or client_internal_gap (needs client-held facts; do not draft them).
3. For every "add", give a sentence-case H2, a 3–5 bullet outline grounded in what the page or general knowledge supports, the existing heading it should follow, and the journey stage.
"""


# ---------------------------------------------------------------- entry point

def run(page: CanonicalPageModel, job: JobInput, llm: bool = True) -> ModuleResult:
    prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=page.url)
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]

    gap = rules.get("GAP-001", {}).get("params", {})
    client_topics, actions = gap.get("client_internal_topics", []), gap.get("resolution_actions", [])
    det: list[Finding] = []
    candidates: list[dict] = []

    def add_candidate(topic: str, source: str):
        if any(_overlap(topic, c["topic"]) for c in candidates):
            return
        candidates.append({"topic": topic, "source": source, "client_topic": _needs_client(topic, client_topics)})

    def _overlap(a: str, b: str) -> bool:
        ta, tb = set(tokens(a)), set(tokens(b))
        return bool(ta and tb) and len(ta & tb) / min(len(ta), len(tb)) >= 0.6

    # --- SEC-006 expected sections for the page type ---------------------------------------------------
    if (rule := rules.get("SEC-006")):
        template = rule["params"].get("templates", {}).get(page.page_type, [])
        if not template:
            result.skipped.append(f"SEC-006: no section template for page type '{page.page_type}'")
        else:
            missing = [e for e in template if not _heading_covers(e, page)]
            labels = [re.split(r"\bor\b", e)[0].strip() for e in missing]       # first alternative is the label
            det.append(Finding(rule_id="SEC-006", passed=not missing, severity=rule["severity"], module=MODULE,
                               message=("All expected sections present." if not missing
                                        else f"Expected for a {page.page_type} page but not found: " + ", ".join(labels) + "."),
                               measured={"template": template, "missing": labels}))
            for label in labels:
                add_candidate(label, f"SEC-006 {page.page_type} template")

    # --- uncovered keywords: a topic signal, never a section each (§5.4) --------------------------------
    # The primary keyword and its secondary variants usually name ONE topic. If none of them is
    # covered, that is one candidate topic for §5 judgement — not one section per keyword.
    uncovered = [kw for kw in ([job.primary_keyword] if job.primary_keyword else []) + list(job.secondary_keywords)
                 if coverage(page, kw)["total"] == 0]
    if uncovered:
        add_candidate(uncovered[0], "keyword topic with no coverage: " + "; ".join(uncovered[:5]) + (" …" if len(uncovered) > 5 else ""))
        from .module2 import best_section
        for kw in uncovered[1:]:
            # distinct topics (little token overlap with the first) are separate candidates — unless an
            # existing section already relates to the keyword: then Module 2 asks for placement there and
            # a "consider covering it" candidate would contradict that ask
            if not _overlap(kw, uncovered[0]) and best_section(page, kw) is None:
                add_candidate(kw, "keyword topic with no coverage (KW-001)")

    # --- broad, uncovered research prompts ----------------------------------------------------------------
    for p in job.prompts:
        if BROAD_PROMPT.search(p) and not coverage_of(p, page, job.primary_keyword):
            add_candidate(p, "broad research prompt not covered (FAQ-003)")

    result.findings += det
    if not candidates:
        result.skipped.append("no gap candidates from template, keywords or prompts")
        return result

    after = _last_core_heading(page)

    def emit(topic: str, source: str, client_topic: Optional[str], header: Optional[str] = None, outline: Optional[list[str]] = None,
             position_after: Optional[str] = None, rationale: Optional[str] = None, stage: Optional[str] = None, judged: bool = False):
        hdr = header or (topic[0].upper() + topic[1:])
        gap_type = "CLIENT_INTERNAL_GAP" if client_topic else "CONTENT_GAP"
        if client_topic:
            change = (f"CLIENT_INTERNAL_GAP — a section on “{topic}” needs information only you hold ({client_topic}). "
                      f"Please choose: {' / '.join(actions)}.")
            fmt = "Decision from the client; then a brief or an approved research scope"
            why = rationale or f"Identified from: {source}. Facts must come from the client, not research (GAP-001, STAT-005)."
        else:
            change = f"Add new section: <H2> {hdr}" + ("" if judged else " (candidate — needs SEO review before drafting)")
            fmt = "New section: <H2> in sentence case, bold; " + (f"{len(outline)} bullets → short paragraphs" if outline else "3–5 short paragraphs or a list")
            why = rationale or (f"Identified from: {source}. Candidate only — the model pass did not run, so SEC-001..005 "
                                "(genuine need, not a repeat, on-topic, journey fit, right page) are unjudged.")
        result.recommendations.append(Recommendation(
            module=MODULE, change_required=change, format=fmt, rationale=why + (f" Journey stage: {stage}." if stage else ""),
            anchor=position_after or after, audience="client" if client_topic else ("content" if judged else "seo"),
            rule_ids=(["GAP-001"] if client_topic else ["SEC-001", "SEC-003"]) + (["SEC-006"] if "SEC-006" in source else []),
            proposed_text=None if client_topic else f"<H2> {hdr}", needs_client_input=bool(client_topic),
            context={"action": "add", "target": "section", "topic": topic, "gap_type": gap_type, "source": source,
                     "outline": outline or [], "position_after": position_after or after, "judged": judged,
                     "resolution_actions": actions if client_topic else []}))

    if not llm:
        # F21: without the §5 judgement step, candidates are comments for SEO review, never inserts.
        # Where the page's own structure offers a fix — an H1 followed straight by H3s with a lead-in
        # line before them — propose promoting that line to an <H2> on the uncovered primary topic.
        lead_in = _lead_in_before_first_h3(page)
        primary_uncovered = job.primary_keyword and coverage(page, job.primary_keyword)["total"] == 0
        for c in candidates:
            if c["client_topic"]:
                emit(c["topic"], c["source"], c["client_topic"])
            elif lead_in and primary_uncovered and c["source"].startswith("keyword topic") and job.primary_keyword in c["source"]:
                h2 = _as_heading(job.primary_keyword)
                result.recommendations.append(Recommendation(
                    module=MODULE,
                    change_required=f"Turn the lead-in line “{lead_in}” into a heading: <H2> {h2}",
                    format="Comment on the existing line; it becomes an <H2> in sentence case, bold, above the H3s",
                    rationale=(f"The main keyword topic (“{job.primary_keyword}”) is not covered on the page, and the page jumps from the H1 "
                               f"straight to H3s. Promoting this existing lead-in line to an <H2> on that topic covers it without adding repeated "
                               "content and restores the heading order. For SEO review before it is applied."),
                    anchor=lead_in, audience="seo", rule_ids=["SEC-001", "SEC-004", "HDR-004"], proposed_text=f"<H2> {h2}",
                    context={"action": "modify", "target": "header", "header_level": 2, "topic": c["topic"], "candidate": True,
                             "resolves": ["HDR-006"]}))      # the new H2 closes the H1→H3 gap: one comment, not two
            else:
                result.recommendations.append(Recommendation(
                    module=MODULE,
                    change_required=f"Consider whether the page should cover “{c['topic']}” — a candidate for the SEO team to judge, not yet a section to write.",
                    format="SEO decision first; if it is a genuine gap, a new <H2> section (sentence case, bold) in the reader's journey order",
                    rationale=f"Identified from: {c['source']}. Whether it is a genuine reader need, not a repeat, on-topic and on the right page has not been judged yet.",
                    anchor=after, audience="seo", rule_ids=["SEC-001", "SEC-003"] + (["SEC-006"] if "SEC-006" in c["source"] else []),
                    context={"action": "review", "target": "topic", "topic": c["topic"], "gap_type": "CONTENT_GAP", "candidate": True}))
        result.skipped.append("llm_judgment: disabled by caller; gap candidates raised as comments for SEO review (no sections inserted)")
        return result

    j = judge(prompt, _brief(page, job, candidates, det), GapJudgment, result)
    if j is None:
        for c in candidates:
            emit(c["topic"], c["source"], c["client_topic"])
        return result
    for v in j.verdicts:
        rule = rules.get(v.rule_id)
        if not rule:
            result.rule_conflicts.append(f"model cited unknown rule {v.rule_id}")
            continue
        result.findings.append(Finding(rule_id=v.rule_id, passed=v.passed, severity=rule["severity"], module=MODULE,
                                       message=v.reasoning, evidence=v.evidence, source="llm_judgment"))
    by_topic = {c["topic"].lower(): c for c in candidates}
    for ps in j.sections:
        c = by_topic.get(ps.candidate.lower()) or next((c for c in candidates if _overlap(c["topic"], ps.candidate)), None)
        if not c:
            result.rule_conflicts.append(f"model returned a section for an unknown candidate: {ps.candidate}")
            continue
        if ps.verdict == "reject":
            result.findings.append(Finding(rule_id="SEC-001", passed=True, severity="info", module=MODULE,
                                           message=f"Candidate “{c['topic']}” rejected: {ps.rationale}", source="llm_judgment"))
        elif ps.verdict == "belongs_elsewhere":
            result.recommendations.append(Recommendation(
                module=MODULE, change_required=f"Do not add “{c['topic']}” here; it belongs on {ps.better_page or 'another page'}.",
                format="Note for the SEO team / page plan", rationale=ps.rationale + " (SEC-005)", anchor=after, audience="seo",
                rule_ids=["SEC-005"], context={"action": "review", "target": "topic", "topic": c["topic"], "better_page": ps.better_page}))
        elif ps.verdict == "client_internal_gap" or c["client_topic"]:
            emit(c["topic"], c["source"], c["client_topic"] or "client-held facts", rationale=ps.rationale, judged=True)
        else:
            emit(c["topic"], c["source"], None, header=ps.header, outline=ps.outline, position_after=ps.position_after,
                 rationale=ps.rationale, stage=ps.journey_stage, judged=True)
    return result
