"""Run the pipeline on one page: Module 0 (ingest), then the selected modules.

    python -m coie.run tests/fixtures/sample_page.html --client manulife --no-llm
    python -m coie.run https://example.com/page --client manulife -k "term life insurance" -s "life cover" --out out.json
    python -m coie.run page.html --client manulife --modules M1,M3
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import module0, module1, module2, module3, module4, module5, module6, module7, module_generic
from .conflicts import ConflictReport, resolve
from .models import JobInput, ModuleResult

# Order matters once: M7 fills reference HTTP statuses that M6 reports on. MG runs the
# generic (config-driven) checks of imported rules.
MODULES = {"M1": module1.run, "M2": module2.run, "M3": module3.run, "M5": module5.run, "M4": module4.run,
           "M7": module7.run, "M6": module6.run, "MG": module_generic.run}
ICON = {True: "PASS", False: "FAIL"}


def print_result(res: ModuleResult) -> None:
    print(f"\n== Module {res.module}  ({'LLM ran' if res.llm_ran else 'deterministic only'})")
    for f in sorted(res.findings, key=lambda f: (f.passed, f.rule_id)):
        tag = f"{ICON[f.passed]} {f.rule_id:9} {f.severity:7} {'llm' if f.source == 'llm_judgment' else 'det':3}"
        print(f"  {tag}  {f.message}")
    for r in res.recommendations:
        tagline = "@client " if r.needs_client_input else ""
        print(f"\n  RECOMMENDATION [{', '.join(r.rule_ids)}] {tagline}{r.change_required}")
        if r.anchor:
            print(f"    anchor   : {r.anchor}")
        if r.proposed_text:
            print(f"    proposed : {r.proposed_text}")
        print(f"    rationale: {r.rationale}")
    if res.rule_conflicts:
        print("\n  rule conflicts:")
        for c in res.rule_conflicts:
            print(f"   - {c}")
    if res.skipped:
        print("\n  skipped:")
        for s in res.skipped:
            print(f"   - {s}")


def print_conflicts(report: ConflictReport) -> None:
    s = report.summary
    print(f"\n== Conflict Engine  {s['recommendations_in']} recommendations in → {s['recommendations_out']} out  "
          f"(duplicates {s['duplicate']}, merges {s['merge']}, dependencies {s['dependency']}, contradictions {s['contradiction']})")
    for c in report.conflicts:
        flag = "auto" if c.auto_resolved else "DECISION"
        print(f"  {flag:8} {c.kind:13} {' + '.join(c.rec_ids):14} {c.explanation}  → {c.resolution}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", help="URL or path to a saved .html file")
    ap.add_argument("--client")
    ap.add_argument("-k", "--primary-keyword")
    ap.add_argument("-s", "--secondary-keyword", action="append", default=[])
    ap.add_argument("-p", "--prompt", action="append", default=[], help="research prompt (repeatable)")
    ap.add_argument("--prompts-file", type=Path, help="research prompts, one per line (# comments ignored)")
    ap.add_argument("--upload", action="append", default=[], type=Path, help="module rule upload (repeatable)")
    ap.add_argument("--project", type=Path)
    ap.add_argument("--modules", default=",".join(MODULES), help=f"comma-separated subset of {','.join(MODULES)}")
    ap.add_argument("--page-type", default="other", choices=["product", "blog", "landing", "other"])
    ap.add_argument("--render", action="store_true", help="use Playwright for JS-rendered pages")
    ap.add_argument("--no-llm", action="store_true", help="rule-based checks only (also the default while the AI master switch is off)")
    ap.add_argument("--llm", action="store_true", help="use the model for this run (still needs the master switch: COIE_LLM_ENABLED=1 or the dashboard toggle)")
    ap.add_argument("--out", type=Path, help="write page model + results as JSON")
    ap.add_argument("--docx", type=Path, metavar="DIR", help="also write the SEO-stage Content Recommendations .docx into DIR")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):          # Windows consoles default to cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    selected = [m.strip().upper() for m in args.modules.split(",") if m.strip()]
    unknown = [m for m in selected if m not in MODULES]
    if unknown:
        ap.error(f"unknown module(s) {unknown}; choose from {list(MODULES)}")

    page = module0.ingest(args.target, render=args.render, page_type=args.page_type)
    print(f"== Module M0  {page.url}")
    print(f"  title      : {page.meta_title!r}")
    print(f"  description: {page.meta_description!r}")
    print(f"  headers    : {len(page.headers)}   sections: {len(page.sections)}   ctas: {len(page.ctas)}   references: {len(page.references)}")
    print(f"  core words : {page.word_count_core}   excluded: "
          + ", ".join(f"{k}={v}" for k, v in page.word_count_by_kind.items() if k not in ("core", "faq")))

    prompts = list(args.prompt)
    if args.prompts_file:
        prompts += [ln.strip() for ln in args.prompts_file.read_text(encoding="utf-8").splitlines()
                    if ln.strip() and not ln.lstrip().startswith("#")]
    job = JobInput(primary_keyword=args.primary_keyword, secondary_keywords=args.secondary_keyword, prompts=prompts,
                   client=args.client, uploads=args.upload, project=args.project)
    from .service import apply_template_defaults
    for note in apply_template_defaults(job, page):
        print(f"  template   : {note}")
    from .llm import enabled as ai_enabled
    use_llm = (args.llm or not args.no_llm) and ai_enabled()
    if not args.no_llm and not ai_enabled():
        print("  (AI rewriting is switched off: rule-based checks only. Set COIE_LLM_ENABLED=1 or turn it on in the dashboard.)")
    results: dict[str, ModuleResult] = {}
    for name in selected:
        results[name] = MODULES[name](page, job, llm=use_llm)
        print_result(results[name])

    report = resolve(results, job, page)
    print_conflicts(report)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"page": page.model_dump(mode="json"),
                                        "modules": {k: v.model_dump(mode="json") for k, v in results.items()},
                                        "conflicts": report.model_dump(mode="json")},
                                       indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nwrote {args.out}")

    if args.docx:
        from .deliverable import build
        path = build(page, results, job, stage="seo", out_dir=args.docx, resolved=report.resolved)
        print(f"wrote {path}")

    blockers = [f for r in results.values() for f in r.failed() if f.severity == "blocker"]
    return 1 if blockers else 0


if __name__ == "__main__":
    sys.exit(main())
