"""Module 1 — Header & Structure Intelligence.

Deterministic checks on the page's heading set as Module 0 captured it:

  HDR-001  sentence case (with a client-supplied proper-noun allowlist)
  HDR-005  exactly one H1
  HDR-006  no skipped levels
  HDR-007  no duplicate heading text

Every header change is emitted as a Recommendation formatted the way the rulebook wants
header changes delivered: level in angle brackets (HDR-003), as a comment on the existing
header rather than inline text (HDR-004).

Topic-coverage judgment (does the heading set cover the search intent?) belongs to the
LLM pass and is not implemented yet — see `run()`.
"""
from __future__ import annotations

import re
from typing import Optional

from .rules.loader import build_prompt
from .models import CanonicalPageModel, Finding, Header, JobInput, ModuleResult, Recommendation

MODULE = "M1"

# Words that may stay capitalised anywhere in a sentence-case heading, regardless of client.
ALWAYS_OK = {"I"}
CLAUSE_BREAK = re.compile(r"[:—–]$|^[—–-]$")      # a word ending in ':' or a bare dash starts a new clause


def _is_acronym(word: str) -> bool:
    core = re.sub(r"[^\w]", "", word)
    return len(core) >= 2 and core.isupper()


def _protected_indices(words: list[str], proper_nouns: list[str]) -> set[int]:
    """Indices of words whose capitalisation we must not question."""
    protected = {0}
    # "2. Protect …" — after a list marker the first *word* starts the sentence and keeps its
    # capital. "3 Reasons …" — a plain number is itself the sentence start, so "Reasons" is not.
    if re.fullmatch(r"\(?\d{1,3}[.)]", words[0]):
        first_word = next((i for i, w in enumerate(words) if w[:1].isalpha()), 0)
        protected.add(first_word)
    shouting = len(words) >= 3 and all(_is_acronym(w) for w in words if len(w) > 1)
    for i, w in enumerate(words):
        if w in ALWAYS_OK or (_is_acronym(w) and not shouting) or any(ch.isdigit() for ch in w):
            protected.add(i)
        if i > 0 and CLAUSE_BREAK.search(words[i - 1]):
            protected.add(i)                      # first word after a colon / dash
    lowered = [re.sub(r"[^\w]", "", w).lower() for w in words]
    for phrase in sorted(proper_nouns, key=len, reverse=True):
        toks = [re.sub(r"[^\w]", "", t).lower() for t in phrase.split()]
        if not toks:
            continue
        for start in range(len(lowered) - len(toks) + 1):
            if lowered[start:start + len(toks)] == toks:
                protected.update(range(start, start + len(toks)))
    return protected


def sentence_case(text: str, proper_nouns: list[str], lowercase_evidence: Optional[set[str]] = None) -> tuple[bool, str, list[str]]:
    """Return (is_sentence_case, proposed_rewrite, offending_words).

    `lowercase_evidence`: words seen in lowercase elsewhere in the same document. A
    capitalised heading word that the document itself writes in lowercase is demonstrably
    not a proper noun, so it is an offender even when it stands alone."""
    words = text.split()
    if len(words) < 2:
        return True, text, []
    protected = _protected_indices(words, proper_nouns)
    eligible = [i for i in range(len(words)) if i not in protected and words[i][0].isalpha()]
    offenders = [words[i] for i in eligible if words[i][0].isupper()]
    proven = [w for w in offenders if lowercase_evidence and re.sub(r"[^\w]", "", w).lower() in lowercase_evidence]
    # Title case = a clear majority of the words we're allowed to judge are capitalised, or
    # every judgeable word is (catches short headings like "Why Choose Manulife"). A single
    # capitalised word among several lowercase ones is left alone — it may be an unlisted
    # proper noun — unless the document proves otherwise by writing it in lowercase.
    ratio = len(offenders) / max(len(eligible), 1)
    is_title = bool(offenders) and (ratio == 1.0 or (len(offenders) >= 2 and ratio > 0.5) or bool(proven))
    if not is_title:
        return True, text, []
    fix = set(offenders) if ratio == 1.0 or (len(offenders) >= 2 and ratio > 0.5) else set(proven)
    proposed = [w.lower() if (i not in protected and w in fix) else w for i, w in enumerate(words)]
    return False, " ".join(proposed), sorted(fix, key=offenders.index)


def _finding(rule: dict, passed: bool, message: str, evidence: Optional[str] = None, measured: Optional[dict] = None) -> Finding:
    return Finding(rule_id=rule["id"], passed=passed, severity=rule["severity"], module=MODULE,
                   message=message, evidence=evidence, measured=measured)


def _header_change(header: Header, proposed: str, rationale: str, rule_ids: list[str]) -> Recommendation:
    return Recommendation(
        module=MODULE,
        change_required=f"Change this header to: <H{header.level}> {proposed}",
        format="Change the existing header in place; keep the level marker in angle brackets and the header in bold",
        rationale=rationale, anchor=header.text, audience="seo",
        rule_ids=sorted(set(rule_ids + ["HDR-003", "HDR-004"])),
        proposed_text=f"<H{header.level}> {proposed}",
        context={"action": "modify", "target": "header", "header_level": header.level})


def run(page: CanonicalPageModel, job: JobInput, llm: bool = True) -> ModuleResult:
    _prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=page.url)
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]
    headers = page.headers

    if not headers:
        result.findings.append(Finding(rule_id="HDR-005", passed=False, severity="major", module=MODULE,
                                       message="Page has no headings at all."))
        return result

    # --- HDR-001 sentence case ---------------------------------------------------------
    if (rule := rules.get("HDR-001")):
        if rule["params"].get("case", "sentence") != "sentence":
            result.skipped.append(f"HDR-001: case style '{rule['params']['case']}' not implemented; only sentence case is checked")
        else:
            nouns = [n for n in rule["params"].get("proper_nouns", []) if isinstance(n, str) and "{{" not in n]
            # words the document itself writes in lowercase (body, meta, its own title line)
            evidence_text = " ".join([page.core_text(), page.meta_title or "", page.meta_description or "", page.document_title or ""])
            lowercase_seen = {w for w in re.findall(r"\b[a-z][a-z'’-]+\b", evidence_text)}
            bad = []
            for h in headers:
                ok, proposed, offenders = sentence_case(h.text, nouns, lowercase_seen)
                if not ok:
                    bad.append(h)
                    rationale = f"The header is in title case ({', '.join(offenders)} capitalised); headers use sentence case unless the brand guidelines say otherwise."
                    rule_ids = ["HDR-001"]
                    if h.marker and not h.marker.startswith("<"):     # one comment per header: case + brackets together
                        rationale += " The level marker is also written without angle brackets; the rulebook asks for <H1>, <H2>, <H3>."
                        rule_ids.append("HDR-003")
                    result.recommendations.append(_header_change(h, proposed, rationale, rule_ids))
            result.findings.append(_finding(
                rule, not bad,
                "All headers are in sentence case." if not bad else f"{len(bad)} of {len(headers)} headers are in title case.",
                evidence="; ".join(h.text for h in bad) or None,
                measured={"title_case_count": len(bad), "allowlist": nouns}))

    # --- HDR-005 one H1 ----------------------------------------------------------------
    if (rule := rules.get("HDR-005")):
        h1s = [h for h in headers if h.level == 1]
        result.findings.append(_finding(
            rule, len(h1s) == 1,
            "Exactly one H1." if len(h1s) == 1 else ("No H1 on the page." if not h1s else f"{len(h1s)} H1s on the page."),
            evidence="; ".join(h.text for h in h1s) or None, measured={"h1_count": len(h1s)}))

    # --- HDR-006 skipped levels ---------------------------------------------------------
    if (rule := rules.get("HDR-006")):
        skips = []
        prev = None
        for h in headers:
            if prev is not None and h.level > prev + 1:
                skips.append(f"H{prev} → H{h.level} at “{h.text}”")
            prev = h.level
        result.findings.append(_finding(
            rule, not skips, "No skipped heading levels." if not skips else "Skipped heading levels: " + "; ".join(skips),
            measured={"skips": skips}))

    # --- HDR-007 duplicates --------------------------------------------------------------
    if (rule := rules.get("HDR-007")):
        seen: dict[str, int] = {}
        for h in headers:
            key = re.sub(r"\W+", " ", h.text).strip().lower()
            seen[key] = seen.get(key, 0) + 1
        dupes = [k for k, n in seen.items() if n > 1]
        result.findings.append(_finding(
            rule, not dupes, "No duplicate headings." if not dupes else "Duplicate headings: " + "; ".join(dupes),
            measured={"duplicates": dupes}))

    # --- HDR-003 level markers (only documents that write them: "<H3>" vs "H3") ---------------
    if (rule := rules.get("HDR-003")):
        marked = [h for h in headers if h.marker]
        if not marked:
            result.skipped.append("HDR-003: no level markers in this input (live page or style-based headings); applied to this module's recommendations instead")
        else:
            bad = [h for h in marked if not h.marker.startswith("<")]
            result.findings.append(_finding(rule, not bad,
                                            "Every heading level is written in angle brackets." if not bad
                                            else f"{len(bad)} heading marker(s) written without angle brackets: " + "; ".join(f"“{h.marker} {h.text}”" for h in bad),
                                            evidence="; ".join(h.text for h in bad) or None))
            already = {r.anchor for r in result.recommendations if r.context.get("target") == "header"}
            for h in bad:
                if h.text in already:                      # the sentence-case comment on this header already covers the brackets
                    continue
                result.recommendations.append(Recommendation(
                    module=MODULE, change_required=f"Write the heading level in angle brackets: <H{h.level}> {h.text}",
                    format="Comment on the existing header (HDR-004); the marker becomes <H{level}>".replace("{level}", str(h.level)),
                    rationale="The rulebook asks for the recommended heading level in angle brackets, <H1> <H2> <H3>, so the Content team can tell the level at a glance.",
                    anchor=h.text, audience="seo", rule_ids=["HDR-003", "HDR-004"], proposed_text=f"<H{h.level}> {h.text}",
                    context={"action": "modify", "target": "header", "header_level": h.level, "marker_fix": True}))
    for rid in ("HDR-002", "HDR-004"):
        if rid in rules:
            result.skipped.append(f"{rid}: output-formatting rule, applied to this module's recommendations rather than checked against the page")
    result.skipped.append("llm_judgment: disabled by caller" if not llm
                          else "llm_judgment: topic-coverage review of the heading set not implemented yet")
    return result
