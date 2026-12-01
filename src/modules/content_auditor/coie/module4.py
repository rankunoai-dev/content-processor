"""Module 4 — FAQ Intelligence.

Deterministic:
  FAQ-001  existing FAQ count against the 4–5 target
  FAQ-002  existing FAQs that restate a body passage (overlap proxy; the model confirms)
  FAQ-003  each research prompt mapped to "already covered" or "unmapped"; unmapped prompts
           become FAQ candidates
  FAQ-004  every candidate says what its answer should cover
  GAP-001  a candidate whose answer needs client-only information is raised as a
           CLIENT_INTERNAL_GAP with the client tag, never drafted

LLM judgment: FAQ-002 / FAQ-005 on the existing set, plus the final proposed set of 4–5 with
rationale and journey stage. Without a model the deterministic candidates stand, marked as
such.

A proposed FAQ is a Recommendation with context.target = "faq" and context.topic = the
question, so the Conflict Engine can catch an FAQ and a new section on the same topic.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .rules.loader import build_prompt
from .llm import RuleVerdict, judge
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation
from .module2 import tokens

MODULE = "M4"
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
CITE_MARK = re.compile(r"\[\d+\]")
NEGATION = {"not", "no", "never", "without", "non"}
# Prompts that want a comparison or a guide are section material (Module 5), not an FAQ.
BROAD_PROMPT = re.compile(r"\b(guide|compare|comparison|types of|kinds of|options|vs\.?|versus|everything|complete|explained|checklist)\b", re.I)


def existing_faqs(page: CanonicalPageModel) -> list[tuple[str, str]]:
    """(question, answer) pairs from sections tagged faq. An H2 'FAQs' with H3 questions
    beneath is the usual shape; a single faq section with Q/A paragraphs is handled too."""
    out = []
    faq_secs = [s for s in page.sections if s.kind == "faq"]
    for s in faq_secs:
        if s.heading and s.heading.text.endswith("?") and s.paragraphs:
            out.append((s.heading.text, " ".join(s.paragraphs)))
    return out


def _overlap(a: str, b: str) -> float:
    ta, tb = set(tokens(a)), set(tokens(b))
    return len(ta & tb) / len(ta) if ta else 0.0


def _topic_tokens(page: CanonicalPageModel, primary_keyword: Optional[str]) -> set[str]:
    h1 = next((h.text for h in page.headers if h.level == 1), "")
    return set(tokens(h1 + " " + (primary_keyword or "")))


def coverage_of(question: str, page: CanonicalPageModel, primary_keyword: Optional[str] = None,
                threshold: float = 0.75) -> Optional[str]:
    """The body sentence that already answers `question`, if any.

    The page's own topic words (H1 + primary keyword) are present in most sentences, so they
    cannot count as evidence. Coverage is judged on the question's *distinctive* tokens: a
    sentence covers the question when at least `threshold` of them appear in it. A question
    with no distinctive tokens ("what is term life insurance?") needs every token present."""
    q = set(tokens(question))
    # Negations are structure, not topic, and a single leftover word ("cover") is too weak
    # to carry a verdict: fall back to requiring the whole question in one sentence.
    distinctive = q - _topic_tokens(page, primary_keyword) - NEGATION
    need, floor = (distinctive, threshold) if len(distinctive) >= 2 else (q, 1.0)
    if not need:
        return None
    for s in page.sections:
        if not s.is_core or s.kind == "faq":
            continue
        for para in s.paragraphs:
            for sent in SENTENCE_SPLIT.split(CITE_MARK.sub("", para)):
                st = set(tokens(sent))
                if len(need & st) / len(need) >= floor:
                    return sent.strip()
    return None


def _needs_client(text: str, topics: list[str]) -> Optional[str]:
    low = text.lower()
    return next((t for t in topics if t in low), None)


def _faq_anchor(page: CanonicalPageModel) -> Optional[str]:
    faq_head = next((s.heading.text for s in page.sections if s.kind == "faq" and s.heading and not s.heading.text.endswith("?")), None)
    if faq_head:
        return faq_head
    core = [s for s in page.sections if s.is_core and s.heading]
    return core[-1].heading.text if core else None


# ---------------------------------------------------------------- LLM pass

class ProposedFAQ(BaseModel):
    question: str
    answer_should_cover: str = Field(description="2–3 plain sentences on what the answer must contain, grounded in the page or general knowledge; no invented product facts.")
    source_prompt: Optional[str] = Field(default=None, description="The research prompt this FAQ serves, verbatim, if any.")
    journey_stage: Literal["research", "consideration", "decision"]
    needs_client_input: bool = Field(description="True if a correct answer depends on client-only information (exclusions, pricing, claims process).")
    rationale: str


class FAQJudgment(BaseModel):
    verdicts: list[RuleVerdict] = Field(description="One per llm_judgment rule in the active set, judged on the EXISTING FAQs.")
    duplicate_existing: list[str] = Field(default_factory=list, description="Existing FAQ questions that only restate body content (FAQ-002).")
    proposed: list[ProposedFAQ] = Field(description="4–5 FAQs total that the page should carry, excluding ones that already exist and are fine.")
    prompt_mapping: dict[str, Literal["mapped_existing", "mapped_new", "not_mapped"]] = Field(default_factory=dict)


def _brief(page: CanonicalPageModel, job: JobInput, existing: list[tuple[str, str]], candidates: list[dict], det: list[Finding]) -> str:
    core = CITE_MARK.sub("", page.core_text()).split()
    excerpt = " ".join(core[:1500]) + (" …" if len(core) > 1500 else "")
    ex = "\n".join(f"- Q: {q}\n  A: {a}" for q, a in existing) or "- none"
    cand = "\n".join(f"- {c['question']}  [{'already covered by: ' + c['covered_by'][:80] if c['covered_by'] else 'unmapped'}]" for c in candidates) or "- none"
    det_lines = "\n".join(f"- {f.rule_id}: {'pass' if f.passed else 'FAIL'} — {f.message}" for f in det)
    return f"""Page URL: {page.url}
Page type: {page.page_type}
Primary keyword: {job.primary_keyword or '(not supplied)'}

Existing FAQs on the page:
{ex}

Research prompts (from the Prompt Research file) with the deterministic coverage check:
{cand}

Deterministic results:
{det_lines or '- none'}

Page headers:
{chr(10).join(f'  <H{h.level}> {h.text}' for h in page.headers)}

Core content ({min(len(core), 1500)} of {len(core)} words):
{excerpt}

Tasks:
1. Judge the EXISTING FAQs against each active llm_judgment rule (FAQ-002, FAQ-005). Name any that merely restate body content.
2. Propose the FAQs this page should carry so the final set is 4–5 highly relevant questions. Prefer unmapped research prompts. Do not propose a question the body already answers, and never add a question only to carry a keyword.
3. For each proposal, say what the answer should cover. If a correct answer depends on information only the client has, set needs_client_input and do not draft the facts.
4. Map every research prompt: mapped_existing, mapped_new, or not_mapped.
"""


# ---------------------------------------------------------------- entry point

def run(page: CanonicalPageModel, job: JobInput, llm: bool = True) -> ModuleResult:
    prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=page.url)
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]

    existing = existing_faqs(page)
    client_topics = rules.get("GAP-001", {}).get("params", {}).get("client_internal_topics", [])
    actions = rules.get("GAP-001", {}).get("params", {}).get("resolution_actions", [])
    det: list[Finding] = []

    # --- FAQ-001 count -----------------------------------------------------------------------
    lo, hi = 4, 5
    if (rule := rules.get("FAQ-001")):
        lo, hi = rule["params"].get("min_count", 4), rule["params"].get("max_count", 5)
        n = len(existing)
        det.append(Finding(rule_id="FAQ-001", passed=lo <= n <= hi, severity=rule["severity"], module=MODULE,
                           message=f"Page has {n} FAQ(s); target is {lo}–{hi}." + ("" if lo <= n <= hi else f" Need {max(lo - n, 0)} more." if n < lo else " Trim to the most valuable."),
                           measured={"existing": n, "min": lo, "max": hi}))

    # --- FAQ-002 existing FAQs that restate the body (proxy) ------------------------------------------
    if (rule := rules.get("FAQ-002")) and existing:
        dupes = [(q, cov) for q, _ in existing if (cov := coverage_of(q, page, job.primary_keyword))]
        det.append(Finding(rule_id="FAQ-002", passed=not dupes, severity=rule["severity"], module=MODULE,
                           message="No existing FAQ restates a body passage." if not dupes
                                   else f"{len(dupes)} existing FAQ(s) look like restatements of body content: " + "; ".join(f"“{q}”" for q, _ in dupes),
                           evidence="; ".join(c for _, c in dupes) or None, measured={"duplicates": [q for q, _ in dupes]}))
        for q, cov in dupes:
            result.recommendations.append(Recommendation(
                module=MODULE, change_required=f"Review FAQ “{q}”: the body already says this. Merge it into the body or reword it to add something new.",
                format="FAQ entry", rationale=f"Duplicates: “{cov}” (FAQ-002).", anchor=q, audience="content",
                rule_ids=["FAQ-002"], context={"action": "modify", "target": "faq", "topic": q}))

    # --- FAQ-003 prompt mapping → candidates ----------------------------------------------------------
    candidates: list[dict] = []
    existing_qs = [q for q, _ in existing]
    broad = [p for p in job.prompts if BROAD_PROMPT.search(p)]
    for p in job.prompts:
        if p in broad:
            continue                                     # section material: Module 5 takes it
        covered = coverage_of(p, page, job.primary_keyword)
        by_existing = next((q for q in existing_qs if _overlap(p, q) >= 0.6), None)
        candidates.append({"question": p, "covered_by": covered or by_existing, "via_existing_faq": bool(by_existing)})
    if (rule := rules.get("FAQ-003")):
        if not job.prompts:
            result.skipped.append("FAQ-003: no research prompts supplied (--prompt / --prompts-file); nothing to map")
        else:
            mapped = [c for c in candidates if c["covered_by"]]
            det.append(Finding(rule_id="FAQ-003", passed=True, severity=rule["severity"], module=MODULE,
                               message=f"{len(mapped)} of {len(candidates)} FAQ-type prompts already covered; {len(candidates) - len(mapped)} unmapped and proposed below"
                                       + (f"; {len(broad)} broad prompt(s) passed to Module 5." if broad else "."),
                               measured={"mapped": [c["question"] for c in mapped], "unmapped": [c["question"] for c in candidates if not c["covered_by"]],
                                         "passed_to_m5": broad}))

    anchor = _faq_anchor(page)
    room = max(hi - len(existing), 0)
    for c in [c for c in candidates if not c["covered_by"]][:room if room else 0]:
        q = c["question"].strip().rstrip("?") + "?"
        q = q[0].upper() + q[1:]
        client_topic = _needs_client(q, client_topics)
        cover = "State the direct answer first, then the one or two conditions that change it. Keep it concise."
        if client_topic:
            cover = (f"Depends on client-held information ({client_topic}). CLIENT_INTERNAL_GAP — client to choose: "
                     + " / ".join(actions) + ". Do not draft the facts.")
        result.recommendations.append(Recommendation(
            module=MODULE, change_required=f"Add FAQ: <H3> {q}",
            format="FAQ entry: <H3> question in sentence case, bold; 40–80 word answer",
            rationale=f"Research prompt “{c['question']}” is not answered anywhere on the page. Answer should cover: {cover}",
            anchor=anchor, audience="content", rule_ids=["FAQ-003", "FAQ-004"] + (["GAP-001"] if client_topic else []),
            proposed_text=f"<H3> {q}", needs_client_input=bool(client_topic),
            context={"action": "add", "target": "faq", "topic": q, "prompt": c["question"], "answer_should_cover": cover,
                     "gap_type": "CLIENT_INTERNAL_GAP" if client_topic else "CONTENT_GAP", "position_after": anchor}))
    result.findings += det

    # --- LLM pass ----------------------------------------------------------------------------------
    if not llm:
        result.skipped.append("llm_judgment: disabled by caller")
        return result
    j = judge(prompt, _brief(page, job, existing, candidates, det), FAQJudgment, result)
    if j is None:
        return result
    for v in j.verdicts:
        rule = rules.get(v.rule_id)
        if not rule:
            result.rule_conflicts.append(f"model cited unknown rule {v.rule_id}")
            continue
        result.findings.append(Finding(rule_id=v.rule_id, passed=v.passed, severity=rule["severity"], module=MODULE,
                                       message=v.reasoning, evidence=v.evidence, source="llm_judgment"))
    # replace the deterministic candidate set with the model's proposed set (same shape, more judgment)
    result.recommendations = [r for r in result.recommendations if r.context.get("action") != "add"]
    for pf in j.proposed:
        if any(_overlap(pf.question, q) >= 0.6 for q in existing_qs):
            continue
        client_topic = _needs_client(pf.question + " " + pf.answer_should_cover, client_topics)
        needs_client = pf.needs_client_input or bool(client_topic)
        cover = pf.answer_should_cover if not needs_client else (
            f"CLIENT_INTERNAL_GAP — client to choose: {' / '.join(actions)}. Model note: {pf.answer_should_cover}")
        result.recommendations.append(Recommendation(
            module=MODULE, change_required=f"Add FAQ: <H3> {pf.question}",
            format="FAQ entry: <H3> question in sentence case, bold; 40–80 word answer",
            rationale=f"{pf.rationale} Journey stage: {pf.journey_stage}. Answer should cover: {cover}",
            anchor=anchor, audience="content",
            rule_ids=["FAQ-001", "FAQ-004"] + (["FAQ-003"] if pf.source_prompt else []) + (["GAP-001"] if needs_client else []),
            proposed_text=f"<H3> {pf.question}", needs_client_input=needs_client,
            context={"action": "add", "target": "faq", "topic": pf.question, "prompt": pf.source_prompt, "answer_should_cover": cover,
                     "journey_stage": pf.journey_stage, "gap_type": "CLIENT_INTERNAL_GAP" if needs_client else "CONTENT_GAP",
                     "position_after": anchor}))
    return result
