"""Generic, parameter-driven checkers — so a new rulebook's measurable rules bind to
configuration instead of new Python.

A rule in YAML may carry a `check:` block:

    - id: CL-ACME-003
      text: Never use exclamation marks in body copy.
      check: { type: pattern_absent, pattern: "!", scope: body }

Module MG (`module_generic.py`) runs every active rule that has one. Each checker declares
its parameters (name → {type, required, description}) so the importer can wire a rule to it
and validate the values before anything is saved. Each returns a CheckResult: pass/fail, a
plain-language message, evidence, measured numbers, and ready-made recommendations.

Every checker is deterministic and runs on the CanonicalPageModel the modules already use.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional
from urllib.parse import urlparse

from .models import CanonicalPageModel
from .module0 import count_words

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
CITE_MARK = re.compile(r"\[\d+\]")


@dataclass
class CheckResult:
    passed: bool
    message: str
    evidence: Optional[str] = None
    measured: dict = field(default_factory=dict)
    # each: {"change_required", "format", "anchor", "proposed_text"(opt), "audience"(opt)}
    recommendations: list[dict] = field(default_factory=list)


@dataclass
class Checker:
    name: str
    description: str
    params: dict[str, dict]          # name → {"type": str, "required": bool, "description": str, "choices": [...]?}
    fn: Callable[[CanonicalPageModel, dict], CheckResult]

    def validate(self, params: dict) -> list[str]:
        errors = []
        for k, spec in self.params.items():
            # required and absent, or present but empty (the importer writes `key: null` when the guide names the
            # condition but not its value) → "missing value", never a type error
            if (spec.get("required") and params.get(k) in (None, "", [])) or (k in params and params[k] in (None, "", [])):
                errors.append(f"missing value for '{k}' ({spec['description']})")
            if params.get(k) in (None, "", []):
                continue
            if spec.get("choices") and params[k] not in spec["choices"]:
                errors.append(f"'{k}' must be one of {spec['choices']}")
            if spec["type"] == "int" and not isinstance(params[k], int):
                errors.append(f"'{k}' must be a whole number")
            if spec["type"] == "list" and not isinstance(params[k], list):
                errors.append(f"'{k}' must be a list")
        for k in params:
            if k not in self.params and k != "type":
                errors.append(f"unknown parameter '{k}'")
        return errors


REGISTRY: dict[str, Checker] = {}


def register(name: str, description: str, params: dict[str, dict]):
    def deco(fn):
        REGISTRY[name] = Checker(name, description, params, fn)
        return fn
    return deco


# ---------------------------------------------------------------- scopes

def _scope_texts(page: CanonicalPageModel, scope: str) -> list[tuple[str, str]]:
    """(label, text) pairs for a scope: body | headers | meta | all | faq | first_paragraph."""
    out: list[tuple[str, str]] = []
    if scope in ("body", "all"):
        out += [("body", CITE_MARK.sub("", p)) for s in page.sections if s.is_core for p in s.paragraphs]
    if scope in ("headers", "all"):
        out += [(f"H{h.level}", h.text) for h in page.headers]
    if scope in ("meta", "all"):
        out += [("meta title", page.meta_title or ""), ("meta description", page.meta_description or "")]
    if scope == "meta_title":
        out += [("meta title", page.meta_title or "")]
    if scope == "meta_description":
        out += [("meta description", page.meta_description or "")]
    if scope == "h1":
        out += [("H1", h.text) for h in page.headers if h.level == 1]
    if scope == "faq":
        out += [("faq", p) for s in page.sections if s.kind == "faq" for p in ([s.heading.text] if s.heading else []) + s.paragraphs]
    if scope == "first_paragraph":
        first = next((p for s in page.sections if s.is_core for p in s.paragraphs), "")
        out += [("first paragraph", first)]
    return [(l, t) for l, t in out if t]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_SPLIT.split(text) if s.strip()]


def _range_words(lo, hi, unit: str = "") -> str:
    """'60–65 chars' | 'at most 60 chars' | 'at least 4' — never '0–60'."""
    u = f" {unit}" if unit else ""
    if lo is not None and hi is not None:
        return f"{lo}{u}" if lo == hi else f"{lo}–{hi}{u}"
    if hi is not None:
        return f"at most {hi}{u}"
    return f"at least {lo}{u}"


SCOPE = {"type": "str", "required": False, "description": "where to look: body, headers, h1, meta, meta_title, meta_description, faq, first_paragraph or all",
         "choices": ["body", "headers", "h1", "meta", "meta_title", "meta_description", "faq", "first_paragraph", "all"]}
CASE = {"type": "bool", "required": False, "description": "true = capitals matter (default: ignore case)"}


def _rx(p: dict) -> re.Pattern:
    return re.compile(p["pattern"], 0 if p.get("case_sensitive") else re.I)


# ---------------------------------------------------------------- term / pattern checks

@register("forbidden_terms", "Words or phrases that must not appear (case-insensitive, whole words).",
          {"terms": {"type": "list", "required": True, "description": "the words or phrases to forbid"}, "scope": SCOPE,
           "replacement_hint": {"type": "str", "required": False, "description": "what to use instead, if the guide says"}})
def forbidden_terms(page, p):
    terms = [t for t in p["terms"] if t]
    hits = []
    for label, text in _scope_texts(page, p.get("scope", "body")):
        for sent in _sentences(text):
            for t in terms:
                if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", sent, re.I):
                    hits.append((label, t, sent))
    recs = [{"change_required": f"Remove or replace “{t}”" + (f" (use {p['replacement_hint']})" if p.get("replacement_hint") else "") + ".",
             "format": "Edit the sentence in place", "anchor": sent} for _, t, sent in hits]
    return CheckResult(not hits, "None of the forbidden terms appear." if not hits else
                       f"{len(hits)} use(s) of forbidden terms: " + "; ".join(f"“{t}” in {l}" for l, t, _ in hits[:6]),
                       evidence="; ".join(s[:80] for _, _, s in hits[:3]) or None, measured={"hits": [(l, t) for l, t, _ in hits]}, recommendations=recs)


@register("required_terms", "Words or phrases that must appear somewhere in the scope.",
          {"terms": {"type": "list", "required": True, "description": "the words or phrases that must be present"}, "scope": SCOPE,
           "any": {"type": "bool", "required": False, "description": "true = at least one of them is enough (default: all required)"}})
def required_terms(page, p):
    text = " ".join(t for _, t in _scope_texts(page, p.get("scope", "all")))
    present = {t for t in p["terms"] if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", text, re.I)}
    missing = [t for t in p["terms"] if t not in present]
    ok = bool(present) if p.get("any") else not missing
    return CheckResult(ok, "Required terms present." if ok else "Missing: " + ", ".join(f"“{t}”" for t in missing),
                       measured={"missing": missing},
                       recommendations=[] if ok else [{"change_required": "Add " + ", ".join(f"“{t}”" for t in missing) + " where it belongs on the page.",
                                                      "format": "Natural use in the relevant passage", "anchor": None}])


@register("pattern_absent", "A character or pattern that must not appear (regular expression).",
          {"pattern": {"type": "str", "required": True, "description": "regular expression, e.g. '!' or '\\\\bvery\\\\b'"}, "scope": SCOPE, "case_sensitive": CASE,
           "label": {"type": "str", "required": False, "description": "how to name the pattern in comments, e.g. 'exclamation marks'"}})
def pattern_absent(page, p):
    rx = _rx(p)
    name = p.get("label") or f"“{p['pattern']}”"
    hits = [(l, s) for l, t in _scope_texts(page, p.get("scope", "body")) for s in _sentences(t) if rx.search(s)]
    return CheckResult(not hits, f"No {name}." if not hits else f"{len(hits)} sentence(s) contain {name}.",
                       evidence="; ".join(s[:80] for _, s in hits[:3]) or None, measured={"count": len(hits)},
                       recommendations=[{"change_required": f"Rewrite without {name}.", "format": "Edit the sentence in place", "anchor": s} for _, s in hits])


@register("pattern_present", "A pattern that must appear at least once (regular expression).",
          {"pattern": {"type": "str", "required": True, "description": "regular expression"}, "scope": SCOPE, "case_sensitive": CASE,
           "label": {"type": "str", "required": False, "description": "how to name it in comments"}})
def pattern_present(page, p):
    rx = _rx(p)
    ok = any(rx.search(t) for _, t in _scope_texts(page, p.get("scope", "all")))
    name = p.get("label") or f"“{p['pattern']}”"
    return CheckResult(ok, f"{name} present." if ok else f"{name} not found.",
                       recommendations=[] if ok else [{"change_required": f"Add {name}.", "format": "Where it belongs on the page", "anchor": None}])


# ---------------------------------------------------------------- length / count checks

TARGETS = ["meta_title", "meta_description", "h1", "headers", "sentence", "paragraph", "page_words", "faq_answer"]


@register("length_range", "A length that must stay within a range: meta tags, headings, sentences, paragraphs or the whole page.",
          {"target": {"type": "str", "required": True, "description": "what is measured", "choices": TARGETS},
           "unit": {"type": "str", "required": False, "description": "chars, words or sentences (default chars for meta/headers, words otherwise)", "choices": ["chars", "words", "sentences"]},
           "min": {"type": "int", "required": False, "description": "minimum (inclusive)"},
           "max": {"type": "int", "required": False, "description": "maximum (inclusive)"},
           "exclude_suffix": {"type": "str", "required": False, "description": "text not counted, e.g. a brand suffix on the title"}})
def length_range(page, p):
    target, lo, hi = p["target"], p.get("min"), p.get("max")
    unit = p.get("unit") or ("chars" if target in ("meta_title", "meta_description", "h1", "headers") else "words")

    def measure(text: str) -> int:
        if p.get("exclude_suffix") and text.rstrip().endswith(p["exclude_suffix"]):
            text = text[: -len(p["exclude_suffix"])].rstrip()
        return len(text) if unit == "chars" else count_words(text) if unit == "words" else len(_sentences(text))

    items: list[tuple[str, str]] = []
    if target == "meta_title":
        items = [("meta title", page.meta_title or "")]
    elif target == "meta_description":
        items = [("meta description", page.meta_description or "")]
    elif target == "h1":
        items = [("H1", h.text) for h in page.headers if h.level == 1]
    elif target == "headers":
        items = [(f"H{h.level}", h.text) for h in page.headers]
    elif target == "sentence":
        items = [("sentence", s) for _, t in _scope_texts(page, "body") for s in _sentences(t)]
    elif target == "paragraph":
        items = [("paragraph", t) for _, t in _scope_texts(page, "body")]
    elif target == "faq_answer":
        items = [("FAQ answer", p_) for s in page.sections if s.kind == "faq" and s.heading and s.heading.text.endswith("?") for p_ in s.paragraphs]
    elif target == "page_words":
        items = [("page", page.core_text())]
    if not items or all(not t for _, t in items):
        return CheckResult(False, f"No {target.replace('_', ' ')} to measure.", measured={"count": 0})
    bad = []
    for label, text in items:
        n = measure(text)
        if (lo is not None and n < lo) or (hi is not None and n > hi):
            bad.append((label, text, n))
    rng = _range_words(lo, hi, unit)
    recs = [{"change_required": f"Bring this {l} within {rng} (it is {n}).", "format": "Edit in place; keep every fact and citation marker",
             "anchor": t if l in ("sentence", "paragraph", "H1", "meta title", "meta description") or l.startswith("H") else None} for l, t, n in bad]
    return CheckResult(not bad, f"All {target.replace('_', ' ')}s within {rng}." if not bad else
                       f"{len(bad)} {target.replace('_', ' ')}(s) outside {rng}: " + "; ".join(f"{l} is {n}" for l, _, n in bad[:5]),
                       evidence="; ".join(t[:80] for _, t, _ in bad[:3]) or None,
                       measured={"target": target, "outside": [(l, n) for l, _, n in bad], "min": lo, "max": hi, "unit": unit}, recommendations=recs)


COUNTABLES = ["faqs", "h1", "h2", "h3", "headings", "ctas", "links", "external_links", "images", "statistics", "citations", "paragraphs", "words"]


@register("count_range", "How many of something the page must have: FAQs, H1s, CTAs, links, statistics, citations…",
          {"what": {"type": "str", "required": True, "description": "what is counted", "choices": COUNTABLES},
           "min": {"type": "int", "required": False, "description": "minimum"}, "max": {"type": "int", "required": False, "description": "maximum"}})
def count_range(page, p):
    what, lo, hi = p["what"], p.get("min"), p.get("max")
    host = ""
    for u in (page.existing_url, page.url):
        if u and u.startswith("http"):
            host = urlparse(u).netloc.lower().removeprefix("www."); break
    if what == "faqs":
        n = sum(1 for s in page.sections if s.kind == "faq" and s.heading and s.heading.text.endswith("?") and s.paragraphs)
    elif what in ("h1", "h2", "h3"):
        n = sum(1 for h in page.headers if h.level == int(what[1]))
    elif what == "headings":
        n = len(page.headers)
    elif what == "ctas":
        n = len(page.ctas)
    elif what == "links":
        n = len(page.links)
    elif what == "external_links":
        n = sum(1 for l in page.links if l.href.startswith("http") and urlparse(l.href).netloc.lower().removeprefix("www.") != host)
    elif what == "images":
        n = 0                                   # the page model does not carry images yet
    elif what == "statistics":
        from .module6 import extract_stats
        n = len(extract_stats(page))
    elif what == "citations":
        n = len(page.references)
    elif what == "paragraphs":
        n = sum(len(s.paragraphs) for s in page.sections if s.is_core)
    else:
        n = page.word_count_core
    ok = (lo is None or n >= lo) and (hi is None or n <= hi)
    rng = _range_words(lo, hi)
    need = f"add {lo - n}" if lo is not None and n < lo else f"remove {n - hi}" if hi is not None and n > hi else ""
    return CheckResult(ok, f"{n} {what.replace('_', ' ')} (target {rng}).", measured={"what": what, "count": n, "min": lo, "max": hi},
                       recommendations=[] if ok else [{"change_required": f"The page has {n} {what.replace('_', ' ')}; target is {rng} — {need}.",
                                                      "format": "Per the rule", "anchor": None}])


# ---------------------------------------------------------------- headings / keywords

@register("heading_case", "Headings must be in sentence case (or title case).",
          {"case": {"type": "str", "required": False, "description": "sentence (default) or title", "choices": ["sentence", "title"]},
           "proper_nouns": {"type": "list", "required": False, "description": "words that keep their capitals"}})
def heading_case(page, p):
    from .module1 import sentence_case
    nouns = p.get("proper_nouns") or []
    evidence_text = " ".join([page.core_text(), page.meta_title or "", page.document_title or ""])
    lowercase_seen = {w for w in re.findall(r"\b[a-z][a-z'’-]+\b", evidence_text)}
    bad = []
    for h in page.headers:
        ok, proposed, offenders = sentence_case(h.text, nouns, lowercase_seen)
        if p.get("case", "sentence") == "sentence" and not ok:
            bad.append((h, proposed, offenders))
        elif p.get("case") == "title":
            words = [w for w in h.text.split() if w[:1].isalpha() and w.lower() not in ("a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "at", "by")]
            if any(w[:1].islower() for w in words):
                bad.append((h, " ".join(w.capitalize() if w[:1].isalpha() else w for w in h.text.split()), [w for w in words if w[:1].islower()]))
    return CheckResult(not bad, "All headings follow the required case." if not bad else f"{len(bad)} heading(s) in the wrong case.",
                       evidence="; ".join(h.text for h, _, _ in bad) or None, measured={"count": len(bad)},
                       recommendations=[{"change_required": f"Change this header to: <H{h.level}> {prop}", "format": "Change the header in place",
                                         "anchor": h.text, "proposed_text": f"<H{h.level}> {prop}"} for h, prop, _ in bad])


@register("keyword_position", "The primary keyword (or a given term) must appear in a given place: H1, meta title, first N words…",
          {"term": {"type": "str", "required": False, "description": "a literal term; default: the job's primary keyword"},
           "where": {"type": "str", "required": True, "description": "h1, meta_title, meta_description, first_words or body",
                     "choices": ["h1", "meta_title", "meta_description", "first_words", "body"]},
           "first_n_words": {"type": "int", "required": False, "description": "for first_words: how many words from the top (default 100)"}})
def keyword_position(page, p):
    from .module2 import match
    term = p.get("term") or page.primary_keyword or ""
    if not term:
        return CheckResult(True, "No keyword to check (none in the brief or the document).", measured={"skipped": True})
    where = p["where"]
    text = {"h1": next((h.text for h in page.headers if h.level == 1), ""), "meta_title": page.meta_title or "",
            "meta_description": page.meta_description or "", "body": page.core_text(),
            "first_words": " ".join(page.core_text().split()[: p.get("first_n_words", 100)])}[where]
    e, v = match(term, text)
    ok = (e + v) > 0
    place = where.replace("_", " ")
    return CheckResult(ok, f"“{term}” {'appears' if ok else 'does not appear'} in the {place}.", measured={"exact": e, "variant": v},
                       recommendations=[] if ok else [{"change_required": f"Work “{term}” (or a close variant) into the {place}, only where it reads naturally.",
                                                      "format": "Edit in place", "anchor": text if where in ("h1", "meta_title", "meta_description") else None}])


# ---------------------------------------------------------------- spelling variant

# british/canadian form : american form (the pair is checked in both directions)
SPELLING_PAIRS = {
    "colour": "color", "colours": "colors", "honour": "honor", "favour": "favor", "favourite": "favorite", "behaviour": "behavior", "labour": "labor",
    "neighbour": "neighbor", "flavour": "flavor", "humour": "humor", "harbour": "harbor", "centre": "center", "centres": "centers", "metre": "meter",
    "litre": "liter", "theatre": "theater", "fibre": "fiber", "defence": "defense", "offence": "offense", "licence": "license", "pretence": "pretense",
    "travelling": "traveling", "travelled": "traveled", "cancelled": "canceled", "modelling": "modeling", "labelled": "labeled", "counselling": "counseling",
    "catalogue": "catalog", "dialogue": "dialog", "programme": "program", "cheque": "check", "grey": "gray", "jewellery": "jewelry", "mould": "mold",
    "enrol": "enroll", "enrolment": "enrollment", "fulfil": "fulfill", "skilful": "skillful", "instalment": "installment", "aluminium": "aluminum",
    "organise": "organize", "organisation": "organization", "realise": "realize", "recognise": "recognize", "analyse": "analyze", "maximise": "maximize",
    "minimise": "minimize", "optimise": "optimize", "prioritise": "prioritize", "summarise": "summarize", "utilise": "utilize", "capitalise": "capitalize",
    "categorise": "categorize", "emphasise": "emphasize", "standardise": "standardize", "specialise": "specialize", "authorise": "authorize", "apologise": "apologize",
}
IZE_PAIRS = {k for k in SPELLING_PAIRS if k.endswith(("ise", "isation"))}


@register("spelling_variant", "Spelling must follow one variant: british, canadian or american.",
          {"variant": {"type": "str", "required": True, "description": "british, canadian or american", "choices": ["british", "canadian", "american"]},
           "scope": SCOPE})
def spelling_variant(page, p):
    variant = p["variant"]
    wrong: dict[str, str] = {}
    if variant == "american":
        wrong = {k: v for k, v in SPELLING_PAIRS.items()}                             # british forms are wrong
    else:
        wrong = {v: k for k, v in SPELLING_PAIRS.items() if not (variant == "canadian" and k in IZE_PAIRS)}   # Canadian accepts -ize
    hits = []
    for label, text in _scope_texts(page, p.get("scope", "all")):
        for sent in _sentences(text):
            for w in re.findall(r"\b[a-z]+\b", sent.lower()):
                if w in wrong:
                    hits.append((w, wrong[w], sent))
    seen = set(); uniq = [h for h in hits if not (h[0] in seen or seen.add(h[0]))]
    return CheckResult(not hits, f"Spelling follows the {variant} variant." if not hits else
                       f"{len(hits)} {variant}-variant issue(s): " + ", ".join(f"“{w}” → “{r}”" for w, r, _ in uniq[:8]),
                       evidence="; ".join(s[:80] for _, _, s in hits[:3]) or None, measured={"words": [(w, r) for w, r, _ in uniq]},
                       recommendations=[{"change_required": f"Change “{w}” to “{r}” ({variant} spelling).", "format": "Edit in place", "anchor": s} for w, r, s in hits])


# ---------------------------------------------------------------- statistics / blocks / links / readability

@register("statistic_age", "Statistics older than N years must be refreshed.",
          {"max_years": {"type": "int", "required": True, "description": "age in years above which a statistic is stale"}})
def statistic_age(page, p):
    from .module6 import extract_stats
    stale = [st for st in extract_stats(page) if st.age_years is not None and st.age_years > p["max_years"]]
    return CheckResult(not stale, "No statistic older than the limit." if not stale else
                       f"{len(stale)} statistic(s) older than {p['max_years']} years: " + "; ".join(f"{', '.join(st.figures)} ({st.basis_year})" for st in stale[:5]),
                       evidence="; ".join(st.sentence[:80] for st in stale[:3]) or None,
                       measured={"stale": [(st.figures, st.basis_year, st.age_years) for st in stale]},
                       recommendations=[{"change_required": f"Update this statistic ({', '.join(st.figures)}, {st.basis_year}) with a figure from the last {p['max_years']} years, with its source.",
                                         "format": "Revised sentence with the new figure and year; updated reference", "anchor": st.sentence} for st in stale])


@register("required_block", "A block (identified by its heading or an opening phrase) must be present on the page.",
          {"heading": {"type": "str", "required": False, "description": "heading text of the block, e.g. 'Important information'"},
           "phrase": {"type": "str", "required": False, "description": "an opening phrase the block must contain"},
           "position": {"type": "str", "required": False, "description": "end (default: anywhere)", "choices": ["anywhere", "end"]}})
def required_block(page, p):
    if not (p.get("heading") or p.get("phrase")):
        return CheckResult(False, "The rule names no heading or phrase to look for.", measured={"invalid": True})
    found = None
    for i, s in enumerate(page.sections):
        text = " ".join(([s.heading.text] if s.heading else []) + s.paragraphs)
        if (p.get("heading") and s.heading and p["heading"].lower() in s.heading.text.lower()) or (p.get("phrase") and p["phrase"].lower() in text.lower()):
            found = i
    ok = found is not None and (p.get("position") != "end" or found >= len(page.sections) - 2)
    name = p.get("heading") or p.get("phrase")
    return CheckResult(ok, f"The “{name}” block is present." if ok else f"The “{name}” block is missing" + (" from the end of the page." if found is not None else "."),
                       measured={"found_at": found},
                       recommendations=[] if ok else [{"change_required": f"Add the required “{name}” block" + (" at the end of the page." if p.get("position") == "end" else "."),
                                                      "format": "The standard block text, unchanged", "anchor": None, "audience": "client"}])


@register("link_policy", "Links must satisfy a policy: https only, no links to listed domains, a minimum number of external sources.",
          {"https_only": {"type": "bool", "required": False, "description": "every link must use https"},
           "blocked_domains": {"type": "list", "required": False, "description": "domains that must not be linked (e.g. competitors)"},
           "min_external": {"type": "int", "required": False, "description": "at least this many external links"}})
def link_policy(page, p):
    problems, recs = [], []
    for l in page.links:
        host = urlparse(l.href).netloc.lower().removeprefix("www.")
        if p.get("https_only") and l.href.startswith("http://"):
            problems.append(f"“{l.text}” links over http"); recs.append({"change_required": f"Change the link on “{l.text}” to https.", "format": "Link target", "anchor": l.text})
        if any(host == d.lower().removeprefix("www.") or host.endswith("." + d.lower()) for d in p.get("blocked_domains") or []):
            problems.append(f"“{l.text}” links to {host}"); recs.append({"change_required": f"Remove the link on “{l.text}” ({host} is not allowed).", "format": "Unlink or link elsewhere", "anchor": l.text})
    if p.get("min_external"):
        host0 = urlparse(page.existing_url or page.url).netloc.lower().removeprefix("www.") if (page.existing_url or page.url).startswith("http") else ""
        ext = sum(1 for l in page.links if l.href.startswith("http") and urlparse(l.href).netloc.lower().removeprefix("www.") != host0)
        if ext < p["min_external"]:
            problems.append(f"only {ext} external link(s), {p['min_external']} required"); recs.append({"change_required": f"Add {p['min_external'] - ext} external source link(s).", "format": "Links to credible sources", "anchor": None})
    return CheckResult(not problems, "Links follow the policy." if not problems else "; ".join(problems), measured={"problems": problems}, recommendations=recs)


def _syllables(word: str) -> int:
    w = word.lower().strip("'’")
    if not w:
        return 0
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(n, 1)


@register("reading_level", "The body must not exceed a reading grade (Flesch-Kincaid grade level).",
          {"max_grade": {"type": "int", "required": True, "description": "highest acceptable grade, e.g. 9 for secondary-school readers"}})
def reading_level(page, p):
    sents = [s for _, t in _scope_texts(page, "body") for s in _sentences(t)]
    words = [w for s in sents for w in re.findall(r"[A-Za-z'’]+", s)]
    if not sents or len(words) < 30:
        return CheckResult(True, "Too little body text to measure reading level.", measured={"skipped": True})
    grade = 0.39 * (len(words) / len(sents)) + 11.8 * (sum(_syllables(w) for w in words) / len(words)) - 15.59
    ok = grade <= p["max_grade"]
    hard = sorted(sents, key=lambda s: -len(s.split()))[:3]
    return CheckResult(ok, f"Reading grade {grade:.1f} (limit {p['max_grade']}).", measured={"grade": round(grade, 1), "words": len(words), "sentences": len(sents)},
                       evidence="; ".join(s[:80] for s in hard) if not ok else None,
                       recommendations=[] if ok else [{"change_required": f"Simplify the copy to reading grade {p['max_grade']} or below (it is {grade:.1f}): shorter sentences, plainer words.",
                                                      "format": "Start with the longest sentences", "anchor": hard[0] if hard else None}])


# ---------------------------------------------------------------- catalogue for the importer / UI

def catalogue() -> list[dict]:
    return [{"type": c.name, "description": c.description, "params": c.params} for c in REGISTRY.values()]


def validate_check(check: dict) -> list[str]:
    if not isinstance(check, dict) or not check.get("type"):
        return ["check has no type"]
    c = REGISTRY.get(check["type"])
    if c is None:
        return [f"unknown check type '{check['type']}' (known: {', '.join(REGISTRY)})"]
    return c.validate({k: v for k, v in check.items() if k != "type"})


def run_check(page: CanonicalPageModel, check: dict) -> CheckResult:
    c = REGISTRY[check["type"]]
    return c.fn(page, {k: v for k, v in check.items() if k != "type"})
