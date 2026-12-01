"""Module 7 — Citation & Source Integrity Audit.

Deterministic:
  CIT-003  every reference URL resolves (no 4xx/5xx, no connection error, no silent
           redirect to a homepage)
  CIT-005  every [n] marker in the text has a reference entry and vice versa

LLM judgment (skipped cleanly without credentials):
  CIT-003  "relevant to the claim" — does the fetched source actually support the
           sentence that cites it?

CIT-001 / CIT-002 / CIT-004 concern what happens *after* content changes, so at baseline
they are reported as not applicable; broken links do produce CIT-004 recommendations.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from .rules.loader import build_prompt
from .llm import judge
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation, Reference

MODULE = "M7"
UA = {"User-Agent": "Mozilla/5.0 (compatible; COIE-Module7/0.1; link check for content audit)"}
CITE_MARK = re.compile(r"\[(\d+)\]")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


# ---------------------------------------------------------------- link checking

LINK_CHECKS: bool = False
"""Platform: reference links are fetched only when an audit run turns this on."""
MAX_REDIRECTS = 5


def _public(url: str) -> bool:
    from src.modules.content_processor.scope.ssrf import check_host

    host = urlparse(url).hostname or ""
    return urlparse(url).scheme in ("http", "https") and bool(host) and check_host(host).allowed


def _guarded_get(url: str, timeout: int):
    """GET following redirects by hand, every hop checked against private networks."""
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        if not _public(current):
            raise requests.exceptions.ConnectionError("address not allowed (private network)")
        r = requests.get(current, headers=UA, timeout=timeout, allow_redirects=False, stream=True)
        if r.is_redirect or r.is_permanent_redirect:
            nxt = r.headers.get("location")
            r.close()
            if not nxt:
                break
            from urllib.parse import urljoin

            current = urljoin(current, nxt)
            continue
        return r
    raise requests.exceptions.TooManyRedirects(f"more than {MAX_REDIRECTS} redirects")


def check_url(url: str, timeout: int = 15, max_text: int = 200_000) -> dict:
    """GET the URL (many sites refuse HEAD). Returns status, final URL, error and, for
    HTML pages, plain text for the relevance pass."""
    out = {"url": url, "status": None, "final_url": None, "error": None, "text": ""}
    try:
        r = _guarded_get(url, timeout)
        out["status"], out["final_url"] = r.status_code, r.url
        ctype = r.headers.get("content-type", "")
        if r.ok and ("html" in ctype or "text" in ctype):
            r.raw.decode_content = True
            raw = r.raw.read(max_text, decode_content=True)
            soup = BeautifulSoup(raw, "lxml")
            for t in soup(["script", "style", "nav", "footer", "noscript"]):
                t.decompose()
            out["text"] = re.sub(r"\s+", " ", soup.get_text(" ")).strip()
        r.close()
    except requests.exceptions.SSLError:
        out["error"] = "SSL error"
    except requests.exceptions.Timeout:
        out["error"] = f"timed out after {timeout}s"
    except requests.exceptions.ConnectionError:
        out["error"] = "connection failed (DNS or host unreachable)"
    except requests.exceptions.RequestException as e:
        out["error"] = f"request failed: {e.__class__.__name__}"
    return out


def _homepage_redirect(original: str, final: Optional[str]) -> bool:
    if not final or final == original:
        return False
    o, f = urlparse(original), urlparse(final)
    return o.path.strip("/") != "" and f.path.strip("/") == "" and not f.query


UNVERIFIABLE = {401, 403, 405, 406, 429, 503}      # the site refused an automated check; a person may still open it


def _verdict(res: dict) -> tuple[Optional[bool], str]:
    """True = reachable, False = broken, None = could not be verified automatically."""
    if res["error"]:
        if "timed out" in res["error"]:
            return None, f"could not be verified automatically ({res['error']}) — please open it manually"
        return False, res["error"]
    s = res["status"]
    if s is None:
        return False, "no response"
    if s in UNVERIFIABLE:
        return None, f"could not be verified automatically (HTTP {s}, the site blocks automated checks) — please open it manually"
    if s >= 400:
        return False, f"HTTP {s}"
    if _homepage_redirect(res["url"], res["final_url"]):
        return False, f"HTTP {s} but redirects to the site homepage ({res['final_url']}) — content likely removed"
    return True, f"HTTP {s}"


# ---------------------------------------------------------------- claim mapping

def claims_by_index(page: CanonicalPageModel) -> dict[int, list[str]]:
    """Map each citation number to the sentence(s) that cite it."""
    out: dict[int, list[str]] = {}
    for s in page.sections:
        if not s.is_core:
            continue
        for para in s.paragraphs:
            for sent in SENTENCE_SPLIT.split(para):
                for m in CITE_MARK.finditer(sent):
                    out.setdefault(int(m.group(1)), []).append(CITE_MARK.sub("", sent).strip())
    return out


# ---------------------------------------------------------------- LLM relevance pass

class SourceVerdict(BaseModel):
    reference_index: int
    supports_claim: bool
    reasoning: str = Field(description="One or two plain sentences. Quote the figure or statement found (or not found) in the source.")
    source_year: Optional[int] = Field(default=None, description="Publication/data year if the source states one.")


class RelevanceJudgment(BaseModel):
    verdicts: list[SourceVerdict]


def llm_relevance(page: CanonicalPageModel, checked: list[tuple[Reference, dict]], claims: dict[int, list[str]],
                  system_prompt: str, result: ModuleResult) -> Optional[RelevanceJudgment]:
    items = [(ref, res) for ref, res in checked
             if ref.index is not None and res["text"] and claims.get(ref.index)]
    if not items:
        result.skipped.append("llm_judgment: no reachable HTML sources with an in-text claim to compare")
        return None

    blocks = []
    for ref, res in items:
        src = res["text"][:6000]
        blocks.append(f"### Reference [{ref.index}]\nReference entry: {ref.text}\nURL: {ref.url}\n"
                      f"Claim(s) in the page that cite it:\n" + "\n".join(f"- {c}" for c in claims[ref.index])
                      + f"\n\nSource text (first {len(src)} chars):\n{src}\n")
    user = (f"Page: {page.url}\n\nFor each reference below, decide whether the source text supports the claim(s) "
            f"that cite it (CIT-003 'relevant to the claim'). Say what you found. Do not infer support that is not in the text.\n\n"
            + "\n".join(blocks))
    return judge(system_prompt, user, RelevanceJudgment, result)


# ---------------------------------------------------------------- entry point

def run(page: CanonicalPageModel, job: JobInput, llm: bool = True, timeout: int = 15, workers: int = 8) -> ModuleResult:
    prompt, active, report = build_prompt(MODULE, job.client, job.uploads, job.project)
    rules = {r["id"]: r for r in active}
    result = ModuleResult(module=MODULE, page_url=page.url)
    result.rule_conflicts += [f"{r['layer']} tried to {r['attempt']} locked rule {r['id']}" for r in report.rejected]

    for rid in ("CIT-001", "CIT-002"):
        if rid in rules:
            result.skipped.append(f"{rid}: applies after content changes; not evaluated at baseline")

    refs = page.references
    claims = claims_by_index(page)

    # --- CIT-005 orphan markers / uncited references -------------------------------------
    if (rule := rules.get("CIT-005")):
        ref_idx = {r.index for r in refs if r.index is not None}
        orphans = sorted(i for i in claims if i not in ref_idx)
        uncited = sorted(i for i in ref_idx if i not in claims)
        problems = []
        if orphans:
            problems.append(f"markers with no reference entry: {orphans}")
        if uncited:
            problems.append(f"reference entries never cited in the text: {uncited}")
        result.findings.append(Finding(rule_id="CIT-005", passed=not problems, severity=rule["severity"], module=MODULE,
                                       message="Citation markers and reference entries match." if not problems else "; ".join(problems),
                                       measured={"orphan_markers": orphans, "uncited_refs": uncited}))

    # --- CIT-003 reachability --------------------------------------------------------------
    cit3 = rules.get("CIT-003")
    with_url = [r for r in refs if r.url]
    for r in refs:
        if not r.url:
            result.skipped.append(f"CIT-003 ref [{r.index}]: no URL to check ({r.text[:60]})")
    if not LINK_CHECKS:
        if with_url:
            result.skipped.append(
                f"CIT-003: {len(with_url)} reference link(s) not opened (link checks are off for this audit)"
            )
        with_url = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda r: check_url(r.url, timeout=timeout), with_url))
    checked = list(zip(with_url, results))

    broken: list[tuple[Reference, str]] = []
    unverified: list[tuple[Reference, str]] = []
    for ref, res in checked:
        ref.http_status = res["status"]
        ok, why = _verdict(res)
        if cit3:
            result.findings.append(Finding(rule_id="CIT-003", passed=ok is not False, severity=cit3["severity"] if ok is False else "minor",
                                           module=MODULE, message=f"Reference [{ref.index}] {why}.", evidence=ref.url,
                                           measured={"status": res["status"], "final_url": res["final_url"], "error": res["error"], "verified": ok}))
        if ok is False:
            broken.append((ref, why))
        elif ok is None:
            unverified.append((ref, why))

    # --- CIT-004 recommendations for broken sources; a manual check for unverifiable ones ------------
    for ref, why in broken:
        cited = claims.get(ref.index or -1, [])
        result.recommendations.append(Recommendation(
            module=MODULE,
            change_required=f"Replace or remove reference [{ref.index}]; the source link no longer works ({why}).",
            format="Updated reference entry at the bottom of the page, and the in-text citation marker if the source changes",
            rationale=("The claim it supports — “" + cited[0] + "” — is left unsourced while the link is broken. "
                       if cited else "A broken reference undermines trust and fails the citation check. ")
                      + "Find the current location of the same source, or a more recent credible source for the same figure.",
            anchor=ref.text, audience="content", rule_ids=["CIT-003", "CIT-004"], needs_client_input=False,
            context={"action": "replace", "target": "reference", "reference_index": ref.index}))
    for ref, why in unverified:
        result.recommendations.append(Recommendation(
            module=MODULE,
            change_required=f"Open reference [{ref.index}] in a browser and confirm it still shows the cited content; it {why}.",
            format="No change if the page opens and matches the claim; otherwise replace the source",
            rationale="Some sites block automated checks, so this link could not be confirmed either way.",
            anchor=ref.text, audience="content", rule_ids=["CIT-003"], needs_client_input=False,
            context={"action": "review", "target": "reference", "reference_index": ref.index}))

    # --- LLM: does each reachable source support its claim? --------------------------------
    if not llm:
        result.skipped.append("llm_judgment: disabled by caller")
        return result
    judgment = llm_relevance(page, checked, claims, prompt, result)
    if judgment and cit3:
        by_idx = {r.index: r for r in refs}
        for v in judgment.verdicts:
            ref = by_idx.get(v.reference_index)
            if not ref:
                continue
            result.findings.append(Finding(rule_id="CIT-003", passed=v.supports_claim, severity=cit3["severity"], module=MODULE,
                                           message=f"Reference [{v.reference_index}] relevance: {v.reasoning}", evidence=ref.url,
                                           measured={"source_year": v.source_year}, source="llm_judgment"))
            if not v.supports_claim:
                result.recommendations.append(Recommendation(
                    module=MODULE,
                    change_required=f"Reference [{v.reference_index}] does not support the claim it is attached to. Replace the source or revise the claim.",
                    format="Updated reference entry and/or revised sentence",
                    rationale=v.reasoning, anchor=ref.text, audience="content", rule_ids=["CIT-003", "CIT-004"],
                    context={"action": "replace", "target": "reference", "reference_index": v.reference_index}))
    return result
