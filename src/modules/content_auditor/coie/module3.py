"""Module 3 — Meta Intelligence.

Checks the existing meta title and description against the active META-* rules and
proposes replacements. Two passes:

1. Deterministic: lengths, brand suffix, repetition, CTA count. Runs with no model and
   no network. A rule whose params still contain an unfilled {{placeholder}} is skipped
   and reported, never guessed (META-001 / META-003 for Manulife until the client confirms).
2. LLM judgment: the rules tagged `llm_judgment` (keyword fit, intent accuracy, unsupported
   claims) plus proposed new meta tags. The proposal is then re-checked by pass 1, so the
   model cannot hand back a title that breaks the length rule.

The system prompt is exactly what rules/loader.py renders, so what the model is told and
what the deterministic code enforces come from the same rule set.
"""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field

from .rules.loader import build_prompt
from .llm import RuleVerdict, judge
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation

MODULE = "M3"

CTA_VERBS = re.compile(
    r"\b(get|learn|discover|find out|compare|start|apply|book|call|contact|download|explore|"
    r"read|see|try|sign up|request|speak|talk|enquire|inquire|buy|shop|visit)\b", re.I)
STOPWORDS = {"a", "an", "the", "and", "or", "in", "of", "for", "to", "with", "on", "at", "by", "your", "you", "is", "&"}
UNFILLED = re.compile(r"\{\{\w+\}\}")


# ---------------------------------------------------------------- deterministic checks

def _unfilled(params: dict) -> list[str]:
    return [k for k, v in params.items() if isinstance(v, str) and UNFILLED.search(v)]


def _char_check(rule: dict, text: Optional[str], label: str, brand_suffix: Optional[str]) -> Finding:
    p = rule.get("params", {})
    if text is None:
        return Finding(rule_id=rule["id"], passed=False, severity=rule["severity"], module=MODULE,
                       message=f"Page has no {label}.", measured={"chars": 0})
    counted = text
    if brand_suffix and p.get("brand_counts_toward_limit") is False and text.rstrip().endswith(brand_suffix):
        counted = text[: -len(brand_suffix)].rstrip()
    n = len(counted)
    lo, hi = p.get("min_chars", 0), p.get("max_chars", 10**6)
    ok = lo <= n <= hi
    if ok:
        msg = f"{label} is {n} characters, within {lo}–{hi}."
    elif n > hi:
        msg = f"{label} is {n} characters, {n - hi} over the {hi} limit."
    else:
        msg = f"{label} is {n} characters, {lo - n} under the {lo} minimum."
    sev = rule["severity"] if n > hi else ("minor" if not ok else rule["severity"])   # under-min is softer (rules README issue 3)
    return Finding(rule_id=rule["id"], passed=ok, severity=sev, module=MODULE, message=msg,
                   evidence=text, measured={"chars": n, "min": lo, "max": hi})


def _repetition(rule: dict, title: Optional[str], brand_suffix: Optional[str]) -> Finding:
    if not title:
        return Finding(rule_id=rule["id"], passed=True, severity=rule["severity"], module=MODULE, message="No title to check.")
    words = [w.lower() for w in re.findall(r"[\w'’-]+", title) if w.lower() not in STOPWORDS]
    dupes = sorted({w for w in words if words.count(w) >= 2 and len(w) > 2})
    brand_hits = 0
    if brand_suffix:
        brand = re.sub(r"^\W+", "", brand_suffix).strip()
        brand_hits = len(re.findall(re.escape(brand), title, re.I))
    problems = []
    if dupes:
        problems.append(f"repeated words: {', '.join(dupes)}")
    if brand_hits > 1:
        problems.append(f"brand appears {brand_hits} times")
    return Finding(rule_id=rule["id"], passed=not problems, severity=rule["severity"], module=MODULE,
                   message="No needless repetition in the title." if not problems else "Title has " + "; ".join(problems) + ".",
                   evidence=title, measured={"repeated": dupes, "brand_hits": brand_hits})


def _brand_suffix(rule: dict, title: Optional[str]) -> Finding:
    suffix = rule.get("params", {}).get("brand_suffix")
    if not title:
        return Finding(rule_id=rule["id"], passed=False, severity=rule["severity"], module=MODULE, message="No title to check.")
    norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()
    ok = norm(title).endswith(norm(suffix))
    return Finding(rule_id=rule["id"], passed=ok, severity=rule["severity"], module=MODULE,
                   message=f"Title ends with the approved brand suffix “{suffix}”." if ok
                   else f"Title does not end with the approved brand suffix “{suffix}”.",
                   evidence=title, measured={"expected_suffix": suffix})


def _cta_count(rule: dict, desc: Optional[str]) -> Finding:
    maxc = rule.get("params", {}).get("max_ctas", 1)
    if not desc:
        return Finding(rule_id=rule["id"], passed=True, severity=rule["severity"], module=MODULE, message="No description to check.")
    # count sentences that open with an imperative CTA verb
    sentences = [s.strip() for s in re.split(r"[.!?]\s+|[.!?]$", desc) if s.strip()]
    ctas = [s for s in sentences if CTA_VERBS.match(s)]
    ok = len(ctas) <= maxc
    return Finding(rule_id=rule["id"], passed=ok, severity=rule["severity"], module=MODULE,
                   message=f"Description has {len(ctas)} CTA(s); limit is {maxc}.", evidence=desc,
                   measured={"ctas": ctas, "max": maxc})


def _suggested_field(rule: dict, page: CanonicalPageModel, which: str) -> Finding:
    """META-010 / META-011: the template's Suggested title / meta description field must be filled."""
    key = "suggested_title" if which == "title" else "suggested_description"
    label = "Suggested meta title" if which == "title" else "Suggested meta description"
    value = (getattr(page, key) or "").strip()
    present = key in page.template_fields_found
    if value:
        msg, ok = f"{label} field is filled ({len(value)} characters).", True
    elif present:
        msg, ok = f"{label} field is empty.", False
    else:
        msg, ok = f"{label} field is not in the document.", False
    return Finding(rule_id=rule["id"], passed=ok, severity=rule["severity"], module=MODULE, message=msg,
                   evidence=value or None, measured={"field": key, "present": present, "filled": bool(value), "chars": len(value)})


def deterministic_checks(page: CanonicalPageModel, rules: dict[str, dict], result: ModuleResult,
                         title: Optional[str] = None, desc: Optional[str] = None) -> list[Finding]:
    """Run every deterministic META rule. title/desc default to the page's current tags;
    pass proposals to validate them."""
    validating_proposal = title is not None or desc is not None
    title = title if title is not None else page.meta_title
    desc = desc if desc is not None else page.meta_description
    brand_rule = rules.get("META-003")
    brand_suffix = None
    if brand_rule and not _unfilled(brand_rule.get("params", {})):
        brand_suffix = brand_rule["params"].get("brand_suffix")

    out: list[Finding] = []
    asked_client = False
    for rid, rule in rules.items():
        if rule.get("enforcement") != "deterministic" or not rid.startswith("META"):
            continue
        missing = _unfilled(rule.get("params", {}))
        if missing:
            result.skipped.append(f"{rid}: unfilled placeholder(s) {', '.join(missing)} — confirm with client")
            if not asked_client and title is not None:          # F15: the rulebook says "confirm with the client" — ask them
                asked_client = True
                current_suffix = title.split("|")[-1].strip() if "|" in title else None
                p1 = rules.get("META-001", {}).get("params", {})
                lo, hi = p1.get("min_chars", 60), p1.get("max_chars", 65)
                result.recommendations.append(Recommendation(
                    module=MODULE,
                    change_required=(f"Please confirm the brand name and format to use after the pipe in meta titles"
                                     + (f" (the current title ends “| {current_suffix}”)" if current_suffix else "")
                                     + f", and whether the brand suffix counts within the {lo}–{hi} character limit."),
                    format="A one-line answer: the exact suffix (e.g. “| John Hancock”) and yes/no on counting it in the limit",
                    rationale="Meta titles must end with the agreed brand format and stay within the character range; both the format and whether it counts toward the limit are client decisions, so the title checks are on hold until they are confirmed.",
                    anchor=title, audience="client", rule_ids=["META-003", "META-001"], needs_client_input=True,
                    context={"action": "confirm", "target": "meta_title", "placeholders": ["brand_suffix", "brand_in_title_limit"]}))
            continue
        if rid == "META-001":
            out.append(_char_check(rule, title, "Meta title", brand_suffix))
        elif rid == "META-006":
            out.append(_char_check(rule, desc, "Meta description", None))
        elif rid == "META-003":
            out.append(_brand_suffix(rule, title))
        elif rid == "META-004":
            out.append(_repetition(rule, title, brand_suffix))
        elif rid == "META-009":
            out.append(_cta_count(rule, desc))
        elif rid in ("META-010", "META-011"):
            if not validating_proposal:                  # a property of the input document, not of a proposal
                out.append(_suggested_field(rule, page, "title" if rid == "META-010" else "description"))
        else:
            result.skipped.append(f"{rid}: deterministic rule with no checker implemented yet")
    return out


# ---------------------------------------------------------------- LLM judgment

class MetaJudgment(BaseModel):
    verdicts: list[RuleVerdict]
    proposed_meta_title: str = Field(description="Option 1: the title you recommend, within the character range.")
    alternative_meta_title: Optional[str] = Field(default=None, description="Option 2: a different angle or wording — e.g. with the brand suffix when option 1 has none, or keyword-first vs benefit-first. Within the range.")
    title_rationale: str
    proposed_meta_description: str = Field(description="Option 1: the description you recommend, within the character range.")
    alternative_meta_description: Optional[str] = Field(default=None, description="Option 2: a different angle, within the range.")
    description_rationale: str
    needs_client_input: bool = Field(description="True if the proposal depends on something only the client knows.")
    rule_conflicts: list[str] = Field(default_factory=list)


def _page_brief(page: CanonicalPageModel, job: JobInput, det: list[Finding], limit_words: int = 1200) -> str:
    core = page.core_text().split()
    excerpt = " ".join(core[:limit_words]) + (" …" if len(core) > limit_words else "")
    det_lines = "\n".join(f"- {f.rule_id}: {'pass' if f.passed else 'FAIL'} — {f.message}" for f in det) or "- none run"
    heads = "\n".join(f"  <H{h.level}> {h.text}" for h in page.headers) or "  (none)"
    return f"""Page URL: {page.url}
Page type: {page.page_type}
Primary keyword: {job.primary_keyword or '(not supplied)'}
Secondary keywords: {', '.join(job.secondary_keywords) or '(not supplied)'}

Existing meta title ({len(page.meta_title or '')} chars):
{page.meta_title or '(none)'}

Existing meta description ({len(page.meta_description or '')} chars):
{page.meta_description or '(none)'}

Deterministic check results already computed (do not re-measure lengths; fix them in your proposal):
{det_lines}

Page headers:
{heads}

Core page content (excerpt, {min(len(core), limit_words)} of {len(core)} words):
{excerpt}
"""


LLM_TASK = """Evaluate the existing meta title and meta description against every rule in your active rule set whose enforcement is llm_judgment, and return one verdict per such rule. Cite rule IDs exactly as given.

Then propose TWO options each for the meta title and the meta description (option 1 = recommended, option 2 = a different angle) that satisfy every active rule, including the numeric params of the deterministic rules listed above — count characters including spaces. Use the primary keyword in the title and secondary keywords in the description only where they read naturally. Do not invent product features, figures or claims that the page content does not support. If a good proposal depends on something only the client can confirm (for example the brand suffix after the pipe), say so in needs_client_input, write option 1 with the safest assumption and let option 2 show the other reading.
"""


def llm_judgment(page: CanonicalPageModel, job: JobInput, system_prompt: str, det: list[Finding],
                 result: ModuleResult) -> Optional[MetaJudgment]:
    return judge(system_prompt, _page_brief(page, job, det) + "\n" + LLM_TASK, MetaJudgment, result)


# ---------------------------------------------------------------- entry point

def run(page: CanonicalPageModel, job: JobInput, llm: bool = True) -> ModuleResult:
    prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=page.url)
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]

    # Fail loudly (F18): a document with a table whose labels we did not recognise is an unknown
    # template — do not score "(none)" against the meta rules.
    if page.source == "file" and page.tables_seen > 0 and not page.template_fields_found and not (page.meta_title or page.meta_description):
        result.skipped.append("META-001/003/004/006/009: the document has a table but none of its labels were recognised as the "
                              "content-recommendation template (expected rows such as 'Existing Title Tag', 'Existing Meta Description', "
                              "'Approved Keywords'). Check the template labels; meta checks were not run.")
        result.rule_conflicts.append("input: unrecognised template table — meta fields not read")
        if not llm:
            result.skipped.append("llm_judgment: disabled by caller")
        return result

    det = deterministic_checks(page, rules, result)
    result.findings += det

    if not llm:
        result.skipped.append("llm_judgment: disabled by caller")
        return result

    judgment = llm_judgment(page, job, prompt, det, result)
    if judgment is None:
        return result

    for v in judgment.verdicts:
        rule = rules.get(v.rule_id)
        if not rule:
            result.rule_conflicts.append(f"model cited unknown rule {v.rule_id}")
            continue
        result.findings.append(Finding(rule_id=v.rule_id, passed=v.passed, severity=rule["severity"], module=MODULE,
                                       message=v.reasoning, evidence=v.evidence, source="llm_judgment"))
    result.rule_conflicts += judgment.rule_conflicts

    # Re-check the proposal with the same deterministic code. Anything it fails is reported
    # on the recommendation so a reviewer sees it; the proposal is kept, not silently fixed.
    scratch = ModuleResult(module=MODULE, page_url=page.url)
    recheck = deterministic_checks(page, rules, scratch, title=judgment.proposed_meta_title,
                                   desc=judgment.proposed_meta_description)
    failed = [f for f in recheck if not f.passed]
    caveat = "" if not failed else " NOTE — proposal still fails: " + "; ".join(f"{f.rule_id} ({f.message})" for f in failed)

    title_rules = [f.rule_id for f in det if not f.passed and f.rule_id in ("META-001", "META-003", "META-004")] + ["META-002", "META-005"]
    desc_rules = [f.rule_id for f in det if not f.passed and f.rule_id in ("META-006", "META-009")] + ["META-007", "META-008"]
    title_opts = [o for o in (judgment.proposed_meta_title, judgment.alternative_meta_title) if o]
    desc_opts = [o for o in (judgment.proposed_meta_description, judgment.alternative_meta_description) if o]
    result.recommendations.append(Recommendation(
        module=MODULE, change_required="Replace the meta title (two options; option 1 recommended).", format="Meta title (single line); character counts include spaces",
        rationale=judgment.title_rationale + caveat, anchor=page.meta_title, audience="seo",
        rule_ids=sorted(set(title_rules)), proposed_text=judgment.proposed_meta_title,
        needs_client_input=judgment.needs_client_input, context={"target": "meta_title", "action": "replace", "options": title_opts}))
    result.recommendations.append(Recommendation(
        module=MODULE, change_required="Replace the meta description (two options; option 1 recommended).", format="Meta description (single line); character counts include spaces",
        rationale=judgment.description_rationale + caveat, anchor=page.meta_description, audience="seo",
        rule_ids=sorted(set(desc_rules)), proposed_text=judgment.proposed_meta_description,
        needs_client_input=judgment.needs_client_input, context={"target": "meta_description", "action": "replace", "options": desc_opts}))
    return result
