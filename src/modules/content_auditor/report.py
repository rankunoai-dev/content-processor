"""An audit as a download.

Side by side per website, pages, findings, recommendations, addresses that need scraping,
and the rules that fail most.
"""

from __future__ import annotations

from src.modules.content_auditor.models import AuditRun
from src.modules.content_auditor.runs import side_by_side
from src.modules.content_processor.export.tabular import Cell, Table, url_list
from src.modules.reports.writers import Report

__all__ = ["audit_report"]


def audit_report(run: AuditRun) -> Report:
    """The audit as a `Report` (written by the shared download writers)."""
    sites = side_by_side(run)
    rules = sorted({r for s in sites for r in s["pass_rate"]})
    summary_rows: list[dict[str, Cell]] = []
    for s in sites:
        row: dict[str, Cell] = {
            "Website": s["website"],
            "Side": "Client" if s["role"] == "client" else "Competitor",
            "Pages audited": s["pages"],
            "Failed checks": s["failed"],
            "Blockers": s["blockers"],
            "Major": s["major"],
            "Minor": s["minor"],
            "Recommendations": s["recommendations"],
            "Pages not read": s["errors"],
        }
        for rule in rules:
            rate = s["pass_rate"].get(rule)
            row[f"{rule} pass %"] = None if rate is None else round(rate * 100)
        summary_rows.append(row)
    pages: list[dict[str, Cell]] = [
        {
            "Website": p.website,
            "URL": p.url,
            "Title": p.title or "",
            "Words": p.words,
            "Checks passed": p.passed,
            "Checks failed": p.failed,
            "Blockers": p.blockers,
            "Major": p.major,
            "Minor": p.minor,
            "Recommendations": p.recommendations,
            "Problem": p.error or "",
        }
        for p in run.pages
    ]
    findings: list[dict[str, Cell]] = [
        {
            "Website": p.website,
            "URL": p.url,
            "Rule": f["rule_id"],
            "Module": f["module"],
            "Severity": f["severity"],
            "What was found": f["message"],
            "Evidence": (f.get("evidence") or "")[:500],
        }
        for p in run.pages
        for f in p.findings
        if not f["passed"]
    ]
    recs: list[dict[str, Cell]] = [
        {
            "Website": p.website,
            "URL": p.url,
            "Change required": r.get("change_required", ""),
            "Format": r.get("format", ""),
            "Why": r.get("rationale", ""),
            "Where (text on the page)": (r.get("anchor") or "")[:300],
            "Rules": ", ".join(r.get("rule_ids", [])),
            "Needs the client": "Yes" if r.get("needs_client_input") else "",
        }
        for p in run.pages
        for r in p.recs
    ]
    missing: list[dict[str, Cell]] = [
        {"URL": m.url, "Why it was not audited": m.reason} for m in run.missing
    ]
    failing: dict[str, list[str]] = {}
    for p in run.pages:
        for f in p.findings:
            if not f["passed"]:
                failing.setdefault(str(f["rule_id"]), []).append(p.url)
    top: list[dict[str, Cell]] = [
        {
            "Rule": r.rule_id,
            "Module": r.module,
            "Severity": r.severity,
            "Pages failing": r.failed_pages,
            "Page URLs": url_list(failing.get(r.rule_id, []), "Failed checks"),
            "Example": r.message,
        }
        for r in run.top_rules
    ]
    wrap = frozenset({"What was found", "Evidence", "Change required", "Why", "Example", "Format"})
    audited = sum(1 for p in run.pages if p.error is None)
    return Report(
        key="content_audit",
        title=f"Content audit: {run.label or run.profile_name}",
        subtitle=f"Audited {run.finished_at or run.created_at:%d %b %Y %H:%M} UTC against "
        f"{run.profile_name}",
        summary=[
            f"{audited} page(s) audited, {sum(p.failed for p in run.pages)} failed checks, "
            f"{sum(p.recommendations for p in run.pages)} recommendations.",
            *(
                [f"{len(run.missing)} address(es) not audited: they need scraping first."]
                if run.missing
                else []
            ),
            *([f"{run.truncated} page(s) left out by the page limit."] if run.truncated else []),
        ],
        tables=[
            Table(
                "Side by side", list(summary_rows[0]) if summary_rows else ["Website"], summary_rows
            ),
            Table(
                "Pages",
                list(pages[0]) if pages else ["URL"],
                pages,
                widths={"URL": 60, "Title": 40},
            ),
            Table(
                "Failed checks",
                ["Website", "URL", "Rule", "Module", "Severity", "What was found", "Evidence"],
                findings,
                wrap,
                {"URL": 50, "What was found": 70, "Evidence": 50},
            ),
            Table(
                "Recommendations",
                [
                    "Website",
                    "URL",
                    "Change required",
                    "Format",
                    "Why",
                    "Where (text on the page)",
                    "Rules",
                    "Needs the client",
                ],
                recs,
                wrap,
                {"URL": 50, "Change required": 60, "Why": 60},
            ),
            Table(
                "Rules failing most",
                ["Rule", "Module", "Severity", "Pages failing", "Page URLs", "Example"],
                top,
                wrap | {"Page URLs"},
                {"Page URLs": 70, "Example": 60},
            ),
            Table("Not audited", ["URL", "Why it was not audited"], missing, widths={"URL": 70}),
        ],
        data=run.model_dump(mode="json"),
    )
