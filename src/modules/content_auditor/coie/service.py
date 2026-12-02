"""Run one audit and store it — shared by the HTTP API and the batch worker, so a page
audited in a batch is identical to one audited from the form."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import unquote

from pydantic import BaseModel, Field

from . import db, llm, module0
from .conflicts import resolve
from .models import JobInput, ModuleResult
from .run import MODULES

from .paths import APP_DIR
ROOT = APP_DIR


class AuditRequest(BaseModel):
    target: str = Field(description="URL or path to a saved .html file")
    client: Optional[str] = "manulife"
    primary_keyword: Optional[str] = None
    secondary_keywords: list[str] = Field(default_factory=list)
    prompts: list[str] = Field(default_factory=list)
    page_type: Literal["product", "blog", "landing", "other"] = "other"
    modules: Optional[list[str]] = None
    llm: bool = False


def job_input(request: dict) -> JobInput:
    return JobInput(primary_keyword=request.get("primary_keyword"), secondary_keywords=request.get("secondary_keywords", []),
                    prompts=request.get("prompts", []), client=request.get("client"))


def summary(modules: dict, conflicts: dict, decisions: dict) -> dict:
    findings = [f for m in modules.values() for f in m["findings"]]
    failed = [f for f in findings if not f["passed"]]
    recs = conflicts.get("resolved", [])
    by_decision = {k: 0 for k in ("approve", "reject", "defer", "pending")}
    for r in recs:
        by_decision[decisions.get(r["id"], {}).get("decision", "pending")] += 1
    return {"findings": len(findings), "failed": len(failed),
            "blockers": sum(1 for f in failed if f["severity"] == "blocker"),
            "major": sum(1 for f in failed if f["severity"] == "major"),
            "minor": sum(1 for f in failed if f["severity"] == "minor"),
            "recommendations": len(recs), "needs_decision": len(conflicts.get("needs_decision", [])),
            "client_gaps": sum(1 for r in recs if r.get("needs_client_input")), "decisions": by_decision}


def resolve_target(target: str) -> str:
    """URLs pass through; relative file paths are resolved against the repo root."""
    if target.startswith(("http://", "https://")):
        return target
    p = Path(target)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise FileNotFoundError(f"file not found: {target}")
    return str(p)


def apply_template_defaults(job: JobInput, page) -> list[str]:
    """Keywords read from the document's template table fill in what the brief left empty.
    The brief (form / CLI) always wins. Returns a note of what was taken from the document."""
    notes = []
    if not job.primary_keyword and page.primary_keyword:
        job.primary_keyword = page.primary_keyword
        notes.append(f"primary keyword from the document: {page.primary_keyword!r}")
    if not job.secondary_keywords and page.secondary_keywords:
        job.secondary_keywords = list(page.secondary_keywords)
        notes.append(f"{len(page.secondary_keywords)} secondary keyword(s) from the document")
    return notes


def run_audit(req: AuditRequest) -> str:
    """Ingest, run the modules, reconcile, persist. Returns the job id. Raises on ingest failure."""
    target = resolve_target(req.target)
    page = module0.ingest(target, page_type=req.page_type)
    job = job_input(req.model_dump())
    apply_template_defaults(job, page)
    selected = [m.upper() for m in (req.modules or list(MODULES))]
    use_llm = req.llm and llm.enabled()       # the master switch wins over the per-audit flag
    llm.drain_usage()
    results: dict[str, ModuleResult] = {}
    for name in MODULES:                      # pipeline order (M7 before M6)
        if name in selected:
            results[name] = MODULES[name](page, job, llm=use_llm)
    report = resolve(results, job, page)
    calls = llm.drain_usage()

    raw = unquote(Path(page.url).stem if page.source == "file" else (Path(page.url).name or Path(page.url).parent.name or "page"))
    slug = re.sub(r"[^A-Za-z0-9]+", "-", raw).strip("-")[:40] or "page"
    job_id = f"{slug}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]}"
    modules_json = {k: v.model_dump(mode="json") for k, v in results.items()}
    # display title only: the audit itself still reports a missing meta title (META-001)
    h1 = next((h.text for h in page.headers if h.level == 1), None)
    display_title = page.meta_title or h1 or (Path(target).name if page.source == "file" else page.url)
    request = {**req.model_dump(), "primary_keyword": job.primary_keyword, "secondary_keywords": job.secondary_keywords}
    with db.SessionLocal() as s:
        db.save_job(s, job_id, request, page.model_dump(mode="json"), modules_json, report.model_dump(mode="json"), display_title)
        db.add_llm_calls(s, job_id, calls)
        s.commit()
    return job_id
