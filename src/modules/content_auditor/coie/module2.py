"""Module 2 — Keyword & Search Intent Intelligence.

Deterministic (no model needed):
  KW-001  coverage: where each supplied keyword appears — exact match or close variant —
          across title, meta description, headers and body
  KW-004  density: a phrase used so often it reads as forced (proxy for locked KW-002)
  KW-005  placement: primary keyword (or variant) in the H1 and the opening paragraph

LLM judgment:
  KW-001/002/003 as written (natural use, not forced, matches intent), SEC-005 overlap
  risk, search-intent classification, and a suggested sentence for each missing keyword.

"Close variant" here means every content word of the keyword (after light stemming and
stopword removal) occurs in the same sentence, in any order. "term life insurance quote"
matches "get a quote for term life insurance". It does not match "life insurance" alone.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .rules.loader import build_prompt
from .llm import RuleVerdict, judge
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation, Section

MODULE = "M2"
STOP = {"a", "an", "the", "and", "or", "of", "for", "to", "in", "on", "at", "by", "with", "is", "are", "be", "your",
        "you", "my", "our", "it", "its", "this", "that", "from", "as", "vs", "what", "how", "why", "when", "do", "does",
        "i", "can", "could", "should", "would", "will", "may", "me", "we", "they", "there", "which", "who", "get"}
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
CITE_MARK = re.compile(r"\[\d+\]")


def stem(w: str) -> str:
    w = w.lower().rstrip("'’s") if w.lower().endswith(("'s", "’s")) else w.lower()
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 5 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 4 and w.endswith("ed"):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokens(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def match(keyword: str, text: str) -> tuple[int, int]:
    """(exact phrase hits, close-variant sentence hits not already counted as exact)."""
    if not text:
        return 0, 0
    exact = len(re.findall(r"\b" + re.escape(keyword) + r"\b", text, re.I))
    kw_toks = set(tokens(keyword))
    if not kw_toks:
        return exact, 0
    variant = 0
    for sent in SENTENCE_SPLIT.split(text):
        if re.search(r"\b" + re.escape(keyword) + r"\b", sent, re.I):
            continue
        if kw_toks <= set(tokens(sent)):
            variant += 1
    return exact, variant


def coverage(page: CanonicalPageModel, keyword: str) -> dict:
    body = CITE_MARK.sub("", page.core_text())
    heads = " . ".join(h.text for h in page.headers)
    cov = {
        "title": match(keyword, page.meta_title or ""),
        "meta_description": match(keyword, page.meta_description or ""),
        "headers": match(keyword, heads),
        "body": match(keyword, body),
    }
    total = sum(e + v for e, v in cov.values())
    return {"keyword": keyword, "locations": cov, "total": total,
            "exact_total": sum(e for e, _ in cov.values()), "variant_total": sum(v for _, v in cov.values())}


def best_section(page: CanonicalPageModel, keyword: str) -> Optional[Section]:
    kw = set(tokens(keyword))
    scored = [(len(kw & set(tokens(" ".join(([s.heading.text] if s.heading else []) + s.paragraphs)))), s)
              for s in page.sections if s.is_core and s.paragraphs]
    scored.sort(key=lambda t: t[0], reverse=True)
    return scored[0][1] if scored and scored[0][0] > 0 else None


def same_topic(a: str, b: str) -> bool:
    """Two keywords name one topic when most content words of the shorter one are in the other
    ("why is saving for retirement important" / "importance of saving early for retirement")."""
    ta, tb = set(tokens(a)), set(tokens(b))
    return bool(ta and tb) and len(ta & tb) / min(len(ta), len(tb)) >= 0.6


def placement_recommendations(page: CanonicalPageModel, job: JobInput, missing: list[str], kw005_active: bool) -> list[Recommendation]:
    """One comment per place, never one per keyword variant (§2 one change per comment):

    - the primary keyword and the secondary keywords that are variants of it make ONE ask, anchored
      on the H1 — the top of the page is where the page's own topic belongs;
    - the remaining secondary keywords are grouped by the existing section they relate to;
    - a keyword with no related section is NOT forced into one (KW-002): it stays a topic gap for
      Module 5 to raise as a candidate, so the two modules never contradict each other."""
    out: list[Recommendation] = []
    if not missing:
        return out
    primary = job.primary_keyword
    h1 = next((h.text for h in page.headers if h.level == 1), None)
    first_para = next((p for s in page.sections if s.is_core for p in s.paragraphs), None)
    group = [k for k in missing if k == primary or (primary and same_topic(k, primary))]
    rest = [k for k in missing if k not in group]
    if group and primary in group:
        variants = [k for k in group if k != primary]
        also = (" It also covers the variants " + ", ".join(f"“{v}”" for v in variants) + ".") if variants else ""
        out.append(Recommendation(
            module=MODULE,
            change_required=f"Work the primary keyword “{primary}”, or a close variant, into the H1 and the opening paragraph where it reads naturally.{also}",
            format="Edit the existing H1 and first paragraph; do not add a sentence just for the keyword",
            rationale="The page's main keyword appears nowhere on the page. Close variants are fine; skip it where it cannot be used without hurting readability or accuracy.",
            anchor=h1 or first_para, audience="content", rule_ids=["KW-001", "KW-002"] + (["KW-005"] if kw005_active else []),
            context={"action": "modify", "target": "header" if h1 else "text", "keyword": primary, "variants": variants, "placement": "h1_and_opening"}))
    elif group:                                              # variants of the primary, but the primary itself is present
        rest = group + rest
    by_section: dict[str, tuple[Section, list[str]]] = {}
    unplaced: list[str] = []
    for k in rest:
        sec = best_section(page, k)
        if sec and sec.heading:
            by_section.setdefault(sec.heading.text, (sec, []))[1].append(k)
        else:
            unplaced.append(k)
    for heading, (sec, kws) in by_section.items():
        kw_list = ", ".join(f"“{k}”" for k in kws)
        out.append(Recommendation(
            module=MODULE,
            change_required=f"Work the keyword{'s' if len(kws) > 1 else ''} {kw_list} (or close variants) into the “{heading}” section, only where it reads naturally.",
            format="Sentence within the existing copy of that section; do not add a section just for the keyword",
            rationale="These keywords are in the brief but appear nowhere on the page, and this section already covers their subject. Close variants are fine; skip any that cannot be used without hurting readability or accuracy.",
            anchor=heading, audience="content", rule_ids=["KW-001", "KW-002"],
            context={"action": "add", "target": "keyword", "keywords": kws}))
    if unplaced:
        out.append(Recommendation(                          # no related section: a topic question, not a placement
            module=MODULE,
            change_required="No existing section relates to the keyword" + ("s " if len(unplaced) > 1 else " ") + ", ".join(f"“{k}”" for k in unplaced)
                            + ". Do not force them into the copy; see the Module 5 topic candidate(s) on whether the page should cover the subject.",
            format="No text change from this comment", rationale="Keywords are used only where they read naturally; a subject the page does not cover is a gap question first.",
            anchor=h1 or first_para, audience="seo", rule_ids=["KW-001", "KW-002"],
            context={"action": "review", "target": "topic", "keywords": unplaced, "note_only": True}))
    return out


def _fmt(cov: dict) -> str:
    parts = []
    for loc, (e, v) in cov["locations"].items():
        if e or v:
            parts.append(f"{loc} {e}×exact" + (f" +{v} variant" if v else ""))
    return ", ".join(parts) or "not found anywhere"


# ---------------------------------------------------------------- LLM pass

Intent = Literal["informational", "commercial", "transactional", "navigational"]


class Placement(BaseModel):
    keyword: str
    section_heading: str = Field(description="Exact heading text of the existing section where the keyword fits best.")
    suggested_sentence: str = Field(description="A sentence that uses the keyword or a close variant naturally and is supported by what the page already says.")
    rationale: str


class KeywordJudgment(BaseModel):
    verdicts: list[RuleVerdict]
    intent: Intent
    intent_matches_page: bool
    intent_reasoning: str
    placements: list[Placement] = Field(description="One per keyword that is missing or only weakly covered. Empty if none.")
    overlap_risks: list[str] = Field(default_factory=list, description="Topics on this page that look like they belong on a different page (SEC-005). Empty if none.")


def _brief(page: CanonicalPageModel, job: JobInput, covs: list[dict], det: list[Finding]) -> str:
    core = CITE_MARK.sub("", page.core_text()).split()
    excerpt = " ".join(core[:1500]) + (" …" if len(core) > 1500 else "")
    cov_lines = "\n".join(f"- {c['keyword']!r}: {_fmt(c)}" for c in covs)
    det_lines = "\n".join(f"- {f.rule_id}: {'pass' if f.passed else 'FAIL'} — {f.message}" for f in det)
    heads = "\n".join(f"  <H{h.level}> {h.text}" for h in page.headers)
    return f"""Page URL: {page.url}
Page type: {page.page_type}
Primary keyword: {job.primary_keyword or '(not supplied)'}
Secondary keywords: {', '.join(job.secondary_keywords) or '(none)'}

Meta title: {page.meta_title or '(none)'}
Meta description: {page.meta_description or '(none)'}

Headers:
{heads}

Keyword coverage already measured (exact = phrase as written; variant = all content words in one sentence):
{cov_lines}

Deterministic results:
{det_lines or '- none'}

Core content ({min(len(core), 1500)} of {len(core)} words):
{excerpt}

Tasks:
1. Return one verdict per active rule whose enforcement is llm_judgment (KW-001, KW-002, KW-003, SEC-005). Judge the page as it stands.
2. Classify the dominant search intent the page serves and say whether the primary keyword's likely intent matches it.
3. For each keyword that is missing or only weakly covered, propose one sentence that works it in naturally inside an existing section. The sentence must be supported by what the page already says; do not add facts, figures or product claims.
4. List topics on this page that would be better served by a different page, if any.
"""


# ---------------------------------------------------------------- entry point

def run(page: CanonicalPageModel, job: JobInput, llm: bool = True) -> ModuleResult:
    prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=page.url)
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]

    keywords = ([job.primary_keyword] if job.primary_keyword else []) + list(job.secondary_keywords)
    if not keywords:
        result.skipped.append("no keywords supplied (-k / -s); nothing to evaluate")
        return result
    covs = [coverage(page, k) for k in keywords]
    det: list[Finding] = []

    # --- KW-001 coverage -----------------------------------------------------------------
    if (rule := rules.get("KW-001")):
        missing: list[str] = []
        for c in covs:
            is_primary = c["keyword"] == job.primary_keyword
            found = c["total"] > 0
            det.append(Finding(rule_id="KW-001", passed=found, severity=rule["severity"] if is_primary else "minor", module=MODULE,
                               message=f"{'Primary' if is_primary else 'Secondary'} keyword {c['keyword']!r}: {_fmt(c)}.",
                               measured=c))
            if not found:
                missing.append(c["keyword"])
        result.recommendations += placement_recommendations(page, job, missing, "KW-005" in rules)

    # --- KW-005 placement of the primary keyword -----------------------------------------
    if (rule := rules.get("KW-005")) and job.primary_keyword:
        n = rule["params"].get("opening_words", 100)
        h1 = next((h.text for h in page.headers if h.level == 1), "")
        opening = " ".join(CITE_MARK.sub("", page.core_text()).split()[:n])
        in_h1 = sum(match(job.primary_keyword, h1)) > 0
        in_open = sum(match(job.primary_keyword, opening)) > 0
        missing = [x for x, ok in (("H1", in_h1), (f"first {n} words", in_open)) if not ok]
        det.append(Finding(rule_id="KW-005", passed=not missing, severity=rule["severity"], module=MODULE,
                           message=f"Primary keyword {job.primary_keyword!r} " + ("appears in the H1 and the opening paragraph." if not missing
                                   else "missing from: " + ", ".join(missing) + "."),
                           evidence=h1 or None, measured={"in_h1": in_h1, "in_opening": in_open}))

    # --- KW-004 density -----------------------------------------------------------------
    if (rule := rules.get("KW-004")) and page.word_count_core < rule["params"].get("min_body_words", 300):
        result.skipped.append(f"KW-004: body is {page.word_count_core} words, under the {rule['params'].get('min_body_words', 300)}-word floor; density not meaningful")
    elif (rule := rules.get("KW-004")):
        maxd = rule["params"].get("max_density_pct", 2.5)
        total_words = max(page.word_count_core, 1)
        for c in covs:
            e, v = c["locations"]["body"]
            words_in_phrase = len(c["keyword"].split())
            density = (e + v) * words_in_phrase / total_words * 100
            if density > maxd:
                det.append(Finding(rule_id="KW-004", passed=False, severity=rule["severity"], module=MODULE,
                                   message=f"{c['keyword']!r} density {density:.1f}% of body words exceeds {maxd}% — review for forced use.",
                                   measured={"density_pct": round(density, 2), "max": maxd, "body_hits": e + v}))
        if not any(f.rule_id == "KW-004" for f in det):
            det.append(Finding(rule_id="KW-004", passed=True, severity=rule["severity"], module=MODULE,
                               message=f"No keyword exceeds {maxd}% density.", measured={"max": maxd}))
    result.findings += det

    # --- LLM pass -----------------------------------------------------------------------
    if not llm:
        result.skipped.append("llm_judgment: disabled by caller")
        return result
    j = judge(prompt, _brief(page, job, covs, det), KeywordJudgment, result)
    if j is None:
        return result
    for v in j.verdicts:
        rule = rules.get(v.rule_id)
        if not rule:
            result.rule_conflicts.append(f"model cited unknown rule {v.rule_id}")
            continue
        result.findings.append(Finding(rule_id=v.rule_id, passed=v.passed, severity=rule["severity"], module=MODULE,
                                       message=v.reasoning, evidence=v.evidence, source="llm_judgment"))
    result.findings.append(Finding(rule_id="KW-003", passed=j.intent_matches_page, severity=rules.get("KW-003", {}).get("severity", "major"),
                                   module=MODULE, message=f"Search intent: {j.intent}. {j.intent_reasoning}", source="llm_judgment"))
    by_kw = {p.keyword.lower(): p for p in j.placements}
    for rec in result.recommendations:
        m = re.search(r"“(.+?)”", rec.change_required)
        p = by_kw.get(m.group(1).lower()) if m else None
        if p:
            rec.proposed_text = p.suggested_sentence
            rec.anchor = p.section_heading
            rec.rationale += " " + p.rationale
    for risk in j.overlap_risks:
        result.recommendations.append(Recommendation(
            module=MODULE, change_required=f"Review for overlap with another page: {risk}",
            format="Decision: keep, trim, or move to the better-suited page",
            rationale="Topic may compete with or belong on another page (SEC-005). Check the site before adding more depth here.",
            audience="seo", rule_ids=["SEC-005"], context={"action": "review", "target": "topic"}))
    return result
