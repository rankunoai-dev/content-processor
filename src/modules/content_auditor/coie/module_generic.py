"""Module MG — generic rule checks.

Runs every active rule that carries a `check:` block (see coie/checkers.py), typically rules
imported from a client's style guide. Findings and recommendations look exactly like the
coded modules' so the Conflict Engine, the deliverable and the dashboard need no changes.
Rules whose check cannot be run (unknown type, bad parameters) are reported loudly, never
silently skipped.
"""
from __future__ import annotations

from .rules.loader import all_rules
from . import checkers
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation

MODULE = "MG"


def run(page: CanonicalPageModel, job: JobInput, llm: bool = True) -> ModuleResult:
    rules = all_rules(job.client, job.uploads, job.project)
    result = ModuleResult(module=MODULE, page_url=page.url)
    generic = {rid: r for rid, r in rules.items() if r.get("check")}
    if not generic:
        result.skipped.append("no rules with a generic check in this rule set")
        return result
    for rid, rule in generic.items():
        check = rule["check"]
        if isinstance(check, dict) and check.get("type") == "keyword_position" and not check.get("term"):
            check = {**check, "term": job.primary_keyword or page.primary_keyword or ""}
        if isinstance(check, dict) and check.get("type") == "heading_case" and not check.get("proper_nouns"):
            # the client's proper nouns live on HDR-001 (global default + client override); the generic check must honour them too
            nouns = (rules.get("HDR-001") or {}).get("params", {}).get("proper_nouns") or []
            check = {**check, "proper_nouns": list(nouns)}
        errors = checkers.validate_check(check)
        if errors:
            result.rule_conflicts.append(f"{rid}: check not run — " + "; ".join(errors))
            continue
        try:
            res = checkers.run_check(page, check)
        except Exception as e:            # a bad parameter must not take the whole audit down
            result.rule_conflicts.append(f"{rid}: check failed — {e.__class__.__name__}: {e}")
            continue
        result.findings.append(Finding(rule_id=rid, passed=res.passed, severity=rule.get("severity", "major"), module=MODULE,
                                       message=res.message, evidence=res.evidence, measured={**res.measured, "check": check.get("type")}))
        for rec in res.recommendations:
            result.recommendations.append(Recommendation(
                module=MODULE, change_required=rec["change_required"], format=rec.get("format", "Edit in place"),
                rationale=rule["text"] + (f" (from {rule['source_layer']} rules)" if rule.get("source_layer") not in (None, "global") else ""),
                anchor=rec.get("anchor"), audience=rec.get("audience", "content"), rule_ids=[rid], proposed_text=rec.get("proposed_text"),
                needs_client_input=rec.get("audience") == "client",
                context={"action": "modify" if rec.get("anchor") else "review", "target": "header" if rec.get("proposed_text", "").startswith("<H") else "text",
                         "check": check.get("type")}))
    if not llm:
        result.skipped.append("llm_judgment: not used by generic checks (all deterministic)")
    return result
