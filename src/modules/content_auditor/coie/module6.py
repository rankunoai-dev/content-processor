"""Module 6 — Statistics & Evidence Intelligence.

Finds every sentence that states a statistic (percentages, "1 in 3", market-size figures)
and works out how old its data is from the year in the sentence or in the reference it
cites. Then:

  STAT-002  research statistics older than `max_age_years` are flagged for refresh
  STAT-006  statistics with neither a date nor a citation are flagged as unverifiable
  STAT-003  if the page is marked thought leadership, nothing is proposed

Module 7 fills `Reference.http_status` when it runs first; a stale statistic whose source
is also dead says so in the recommendation.

The LLM pass classifies each statistic as event-specific (keep, add recent data alongside —
STAT-001) or research-based (replace), and suggests a search query for the content team.
Finding the replacement figure itself (web search) is not done here yet.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from .rules.loader import build_prompt
from .llm import RuleVerdict, judge
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation

MODULE = "M6"
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
CITE_MARK = re.compile(r"\[(\d+)\]")
YEAR = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
# Percentages, ratios, and large aggregate figures. Plain prices ("HK$120 a month") are
# deliberately not matched: they are offers, not statistics.
STAT_PAT = re.compile(
    r"\d+(?:[.,]\d+)?\s?(?:%|percent|per cent)"
    r"|\b\d+\s+in\s+(?:every\s+)?\d+\b"
    r"|\b\d[\d,.]*\s?(?:million|billion|trillion|bn)\b"
    r"|\b(?:HK\$|US\$|S\$|\$|USD|HKD|£|€)\s?\d[\d,.]*\s?(?:million|billion|bn|m)\b",
    re.I)


class Stat(BaseModel):
    index: int
    sentence: str
    section: Optional[str]
    figures: list[str]
    year_in_text: Optional[int]
    citations: list[int]
    ref_year: Optional[int]
    ref_status: Optional[int]
    basis_year: Optional[int]        # what we age the statistic from
    age_years: Optional[int]
    source_link: Optional[str] = None   # an external hyperlink in the same sentence (counts as a source)


# "let's say you invest $250 … at 8%": an assumption in a worked example, not a statistic
ASSUMPTION = re.compile(r"\b(let'?s say|let us say|say you|suppose|assum(e|es|ing|ption)|hypothetical|for (example|instance)|"
                        r"illustrat(ive|ion)|imagine|if you (invest|save|put)|example:)\b", re.I)


def _page_host(page: CanonicalPageModel) -> str:
    for u in (page.existing_url, page.url):
        if u and u.startswith("http"):
            return urlparse(u).netloc.lower().removeprefix("www.")
    return ""


def _external_link_in(sentence: str, page: CanonicalPageModel) -> Optional[str]:
    """The target of a hyperlink whose anchor text sits in this sentence and whose host is not
    the page's own site (internal links are navigation, not sources)."""
    host = _page_host(page)
    low = sentence.lower()
    for ln in page.links:
        if ln.text and ln.text.lower() in low and ln.href.startswith("http"):
            h = urlparse(ln.href).netloc.lower().removeprefix("www.")
            if h and h != host:
                return ln.href
    return None


def extract_stats(page: CanonicalPageModel) -> list[Stat]:
    refs = {r.index: r for r in page.references if r.index is not None}
    this_year = date.today().year
    stats: list[Stat] = []
    for s in page.sections:
        if not s.is_core:
            continue
        for para in s.paragraphs:
            para_is_example = bool(ASSUMPTION.search(para))
            for sent in SENTENCE_SPLIT.split(para):
                figs = STAT_PAT.findall(sent)
                if not figs:
                    continue
                if ASSUMPTION.search(sent) or (para_is_example and not CITE_MARK.search(sent)):
                    continue                       # a worked example's assumptions are not statistics (F22)
                clean = CITE_MARK.sub("", sent).strip()
                years = [int(y) for y in YEAR.findall(clean)]
                cites = [int(c) for c in CITE_MARK.findall(sent)]
                ref_years = [int(y) for c in cites if c in refs for y in YEAR.findall(refs[c].text + " " + (refs[c].url or ""))]
                statuses = [refs[c].http_status for c in cites if c in refs and refs[c].http_status is not None]
                basis = max(years) if years else (max(ref_years) if ref_years else None)
                stats.append(Stat(
                    index=len(stats) + 1, sentence=clean, section=s.heading.text if s.heading else None,
                    figures=[f.strip() for f in figs], year_in_text=max(years) if years else None,
                    citations=cites, ref_year=max(ref_years) if ref_years else None,
                    ref_status=statuses[0] if statuses else None,
                    basis_year=basis, age_years=(this_year - basis) if basis else None,
                    source_link=_external_link_in(clean, page)))
    return stats


# ---------------------------------------------------------------- LLM pass

class StatAssessment(BaseModel):
    index: int
    kind: Literal["event_specific", "research", "other"] = Field(
        description="event_specific = tied to a dated event and meaningful as history (STAT-001); research = a survey/market figure that should be current; other = not really a statistic.")
    action: Literal["keep", "keep_and_add_recent", "replace", "remove"]
    reasoning: str
    suggested_search_query: Optional[str] = Field(default=None, description="A query the content team can run to find a current figure from a credible source.")


class StatJudgment(BaseModel):
    assessments: list[StatAssessment]
    verdicts: list[RuleVerdict] = Field(description="One per llm_judgment rule in the active set (STAT-001, STAT-003, STAT-005).")


def _brief(page: CanonicalPageModel, stats: list[Stat], max_age: int) -> str:
    lines = []
    for st in stats:
        src = f"cites [{', '.join(map(str, st.citations))}]" if st.citations else "no citation"
        if st.ref_status is not None:
            src += f" (source HTTP {st.ref_status})"
        age = f"{st.age_years} years old (basis {st.basis_year})" if st.age_years is not None else "undated"
        lines.append(f"{st.index}. [{st.section or 'no heading'}] {st.sentence}\n   figures: {', '.join(st.figures)}; {age}; {src}")
    return f"""Page URL: {page.url}
Page type: {page.page_type}
Thought leadership flag: {page.thought_leadership}
Freshness threshold (STAT-002): statistics older than {max_age} years need review. Today is {date.today().isoformat()}.

Statistics found on the page:
{chr(10).join(lines)}

Tasks:
1. For each statistic, classify it (event_specific / research / other) and say what to do: keep, keep_and_add_recent, replace, or remove. Event-specific figures that give useful historical context stay (STAT-001). Research or market figures past the threshold should be replaced with a current credible source (STAT-002). Do not invent a replacement figure.
2. Where a current figure is needed, suggest one search query that would find it from a credible source.
3. Return one verdict per active rule whose enforcement is llm_judgment.
"""


# ---------------------------------------------------------------- entry point

def run(page: CanonicalPageModel, job: JobInput, llm: bool = True) -> ModuleResult:
    prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=page.url)
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]

    if page.thought_leadership is True:
        result.skipped.append("STAT-003: page is marked thought leadership; statistics left unchanged unless the job asks otherwise")
        return result
    if page.thought_leadership is None:
        result.skipped.append("STAT-003: thought_leadership flag not set on the page; treated as regular content (a person should set it — rules README issue 9)")

    stats = extract_stats(page)
    if not stats:
        result.skipped.append("no statistics detected in core content")
        return result

    max_age = rules.get("STAT-002", {}).get("params", {}).get("max_age_years", 2)

    # --- STAT-006 dated or cited -------------------------------------------------------------
    if (rule := rules.get("STAT-006")):
        undated = [st for st in stats if st.basis_year is None and not st.citations and not st.source_link]
        result.findings.append(Finding(rule_id="STAT-006", passed=not undated, severity=rule["severity"], module=MODULE,
                                       message=("All statistics carry a date or a citation." if not undated
                                                else f"{len(undated)} statistic(s) have neither a date nor a citation, e.g. "
                                                     + "; ".join(f"“{st.sentence[:120]}{'…' if len(st.sentence) > 120 else ''}”" for st in undated[:3])
                                                     + (f" — and {len(undated) - 3} more (each has its own suggestion)." if len(undated) > 3 else ".")),
                                       measured={"undated_indices": [st.index for st in undated]}))
        for st in undated:
            result.recommendations.append(Recommendation(
                module=MODULE,
                change_required=f"Add a source and date for this figure ({', '.join(st.figures)}), or remove it.",
                format="Citation marker in the sentence plus a reference entry; state the data year in the sentence",
                rationale="The statistic cannot be verified or aged as written: it has no date and no citation, so a reader cannot check it.",
                anchor=st.sentence, audience="content", rule_ids=["STAT-006"],
                context={"action": "source", "target": "statistic", "stat_index": st.index, "citations": st.citations}))

    # --- STAT-002 freshness -----------------------------------------------------------------
    if (rule := rules.get("STAT-002")):
        for st in stats:
            if st.basis_year is None:
                continue
            stale = st.age_years > max_age
            src = ""
            if st.ref_status is not None and st.ref_status >= 400:
                src = f"; its source link returns HTTP {st.ref_status}"
            result.findings.append(Finding(rule_id="STAT-002", passed=not stale, severity=rule["severity"], module=MODULE,
                                           message=f"Statistic {st.index} ({', '.join(st.figures)}) is based on {st.basis_year} data, {st.age_years} years old"
                                                   + (f" — over the {max_age}-year threshold{src}." if stale else "."),
                                           evidence=st.sentence,
                                           measured={"basis_year": st.basis_year, "age_years": st.age_years, "max_age_years": max_age,
                                                     "citations": st.citations, "source_status": st.ref_status}))
            if stale:
                result.recommendations.append(Recommendation(
                    module=MODULE,
                    change_required=f"Update this statistic ({', '.join(st.figures)}, {st.basis_year}) with a figure from the last {max_age} years, with its source.",
                    format="Revised sentence stating the new figure and year; updated reference entry" + ("; fix the broken source link" if src else ""),
                    rationale=f"The figure is {st.age_years} years old{src}. If it is event-specific context rather than a current-state claim, keep it and add a recent figure alongside it (STAT-001). Any new figure needs a credible source (STAT-004).",
                    anchor=st.sentence, audience="content", rule_ids=["STAT-002", "STAT-004"] + (["CIT-003"] if src else []),
                    context={"action": "update", "target": "statistic", "stat_index": st.index, "citations": st.citations,
                             "source_broken": bool(src)}))

    # --- LLM pass -----------------------------------------------------------------------------
    if not llm:
        result.skipped.append("llm_judgment: disabled by caller")
        return result
    j = judge(prompt, _brief(page, stats, max_age), StatJudgment, result)
    if j is None:
        return result
    for v in j.verdicts:
        rule = rules.get(v.rule_id)
        if not rule:
            result.rule_conflicts.append(f"model cited unknown rule {v.rule_id}")
            continue
        result.findings.append(Finding(rule_id=v.rule_id, passed=v.passed, severity=rule["severity"], module=MODULE,
                                       message=v.reasoning, evidence=v.evidence, source="llm_judgment"))
    by_sentence = {st.index: st.sentence for st in stats}
    for a in j.assessments:
        sent = by_sentence.get(a.index)
        if not sent:
            continue
        for rec in result.recommendations:
            if rec.anchor == sent:
                rec.rationale += f" Model assessment: {a.kind}, {a.action.replace('_', ' ')} — {a.reasoning}"
                if a.suggested_search_query:
                    rec.inspiration = f"search: {a.suggested_search_query}"
                if a.action == "keep_and_add_recent":
                    rec.change_required = rec.change_required.replace("Update this statistic", "Keep this statistic as historical context and add a recent figure alongside it", 1)
                    rec.context["action"] = "add"
                elif a.action == "keep":
                    rec.change_required = "No change needed (event-specific context). " + rec.change_required.replace("Update", "Optionally update", 1)
                    rec.context["action"] = "keep"
                elif a.action == "remove":
                    rec.change_required = "Remove this statistic rather than refresh it. (Original ask: " + rec.change_required + ")"
                    rec.context["action"] = "remove"
    return result
