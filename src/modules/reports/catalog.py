"""Which reports a project has, and how each is built from its module's latest data.

Every report is built on request from what the module last saved (no new scrape, pull
or analysis, no cost). A report whose module has nothing yet is listed as not
available, with what to do first.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from src.modules.content_processor.export.tabular import Cell, Table, url_list
from src.modules.content_processor.projects.models import ProjectRecord, RunState
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.reports.writers import Report

__all__ = ["REPORTS", "ReportDef", "build_report", "report_def"]

_DATE: Final = "%d %b %Y %H:%M UTC"
DESKTOP_LABEL: Final = "Written in Claude Desktop"


def _when(moment: datetime) -> str:
    return moment.strftime(_DATE).lstrip("0")


@dataclass(frozen=True)
class Context:
    """What builders read."""

    projects: ProjectStore
    project: ProjectRecord
    analyst_runs: Callable[[str], list[object]] | None = None
    analyst_text: Callable[[object], str | None] | None = None
    """Reads a run's result text (the saved deliverables go into the Word file in full)."""


@dataclass(frozen=True)
class ReportDef:
    """One kind of report."""

    key: str
    module: str
    title: str
    description: str
    missing: str
    build: Callable[[Context], Report | None]


def _overview(ctx: Context) -> Report:
    p = ctx.project
    runs = ctx.projects.runs(p.project_id)
    names = {s.site_id: s.name for s in p.sites}
    last: dict[str, RunState] = {}
    for r in sorted(runs, key=lambda r: r.created_at):
        last[r.site_id] = r
    sites: list[dict[str, Cell]] = []
    for s in p.sites:
        run = last.get(s.site_id)
        sites.append(
            {
                "Website": s.name,
                "Side": "Client" if s.role == "client" else "Competitor",
                "Addresses": ", ".join(s.domains),
                "Note": s.note,
                "Tags": ", ".join(s.tags),
                "Addresses in its list": ctx.projects.url_count(p.project_id, s.site_id),
                "Last scrape": _when(run.created_at) if run else "",
                "Last scrape status": run.status if run else "",
            }
        )
    scrapes: list[dict[str, Cell]] = [
        {
            "Website": names.get(r.site_id, r.site_id),
            "Scrape": r.run_id,
            "Status": r.status,
            "Created": _when(r.created_at),
            "Finished": _when(r.finished_at) if r.finished_at else "",
            "Addresses": r.url_count,
            "Pages done": r.pages_done,
            "Results": ", ".join(f"{k} {v}" for k, v in sorted(r.results.items())),
            "Reports ready": r.reports_ready,
            "Message": r.message,
        }
        for r in sorted(runs, key=lambda r: r.created_at, reverse=True)
    ]
    clients = sum(1 for s in p.sites if s.role == "client")
    return Report(
        key="overview",
        title=f"{p.name}: project overview",
        subtitle=f"Client {p.client_name} · owner {p.owner_name} · created {_when(p.created_at)}",
        summary=[
            f"{clients} client website(s) and {len(p.sites) - clients} competitor website(s).",
            f"{len(runs)} scrape(s); {sum(1 for r in runs if r.status == 'finished')} finished.",
        ],
        tables=[
            Table("Websites", list(sites[0]) if sites else ["Website"], sites),
            Table(
                "Scrapes",
                list(scrapes[0]) if scrapes else ["Website", "Scrape", "Status"],
                scrapes,
            ),
        ],
    )


def _themes(ctx: Context) -> Report | None:
    from src.modules.theming.service import theme_store
    from src.modules.theming.store import theme_tables

    found = theme_store(ctx.projects).latest(ctx.project.project_id)
    if found is None:
        return None
    return Report(
        key="themes",
        title=f"{ctx.project.name}: themes",
        subtitle=f"Theme map built {_when(found.built_at)}",
        summary=[
            f"{len(found.themes)} themes across {len(found.websites)} website(s), "
            f"{len(found.pages)} pages placed.",
        ],
        tables=theme_tables(found),
    )


def _monitoring(ctx: Context) -> Report | None:
    from src.modules.monitoring.service import monitor_store
    from src.modules.monitoring.store import check_tables

    found = monitor_store(ctx.projects).latest(ctx.project.project_id)
    if found is None:
        return None
    high = sum(1 for a in found.alerts if a.severity == "high")
    return Report(
        key="monitoring",
        title=f"{ctx.project.name}: monitoring",
        subtitle=f"Check of {_when(found.created_at)}",
        summary=[f"{len(found.alerts)} alert(s), {high} high; {len(found.websites)} website(s)."],
        tables=check_tables(found),
        data=found.model_dump(mode="json"),
    )


_HISTORY_CHECKS: Final = 200
_SEVERITIES: Final = ("high", "medium", "low", "info")


def _monitoring_history(ctx: Context) -> Report | None:
    from src.modules.monitoring.service import monitor_store

    store = monitor_store(ctx.projects)
    pid = ctx.project.project_id
    ids = store.history(pid)
    checks = []
    for check_id in ids[:_HISTORY_CHECKS]:
        try:
            checks.append(store.get(pid, check_id))
        except (KeyError, ValueError):
            continue
    if not checks:
        return None
    checks.sort(key=lambda c: c.created_at)
    runs: list[dict[str, Cell]] = []
    alerts: list[dict[str, Cell]] = []
    recurring: dict[tuple[str, str, str], dict[str, Cell]] = {}
    for check in checks:
        when = _when(check.created_at)
        row: dict[str, Cell] = {
            "Check": check.check_id,
            "Date": when,
            "Trigger": check.trigger,
            "Websites": len(check.websites),
            "Alerts": len(check.alerts),
        }
        for level in _SEVERITIES:
            row[level.capitalize()] = sum(1 for a in check.alerts if a.severity == level)
        row["New pages"] = sum(len(d.new_pages) for d in check.websites)
        row["Removed pages"] = sum(len(d.removed_pages) for d in check.websites)
        row["Changed pages"] = sum(len(d.changed_pages) for d in check.websites)
        # older checks have none of these: 0 there means "not measured then" as well
        row["SEO regressions"] = check.stats.get("seo_regressions", 0)
        row["Ranking drops"] = check.stats.get("ranking_drops", 0)
        row["Competitor top-3 gains"] = check.stats.get("competitor_gains", 0)
        runs.append(row)
        for a in check.alerts:
            alerts.append(
                {
                    "Date": when,
                    "Severity": a.severity,
                    "Kind": a.kind.replace("_", " "),
                    "Website": a.website,
                    "Alert": a.title,
                    "Detail": a.detail,
                    "Pages": url_list(a.urls),
                    "Check": check.check_id,
                }
            )
            key = (a.kind, a.website, a.severity)
            seen = recurring.setdefault(
                key,
                {
                    "Kind": a.kind.replace("_", " "),
                    "Website": a.website,
                    "Severity": a.severity,
                    "Checks raised": 0,
                    "First seen": when,
                    "Last seen": when,
                    "Latest alert": a.title,
                },
            )
            seen["Checks raised"] = int(seen["Checks raised"] or 0) + 1
            seen["Last seen"] = when
            seen["Latest alert"] = a.title
    alerts.reverse()
    order = {s: i for i, s in enumerate(_SEVERITIES)}
    repeat = sorted(
        recurring.values(),
        key=lambda r: (order.get(str(r["Severity"]), 9), -int(r["Checks raised"] or 0)),
    )
    wrap = frozenset({"Detail", "Pages", "Alert", "Latest alert"})
    first, last = checks[0], checks[-1]
    summary = [
        f"{len(checks)} check(s) from {_when(first.created_at)} to {_when(last.created_at)}; "
        f"{len(alerts)} alert(s) in all, {sum(1 for a in alerts if a['Severity'] == 'high')} high.",
    ]
    if len(ids) > _HISTORY_CHECKS:
        summary.append(f"Only the latest {_HISTORY_CHECKS} of {len(ids)} checks are included.")
    return Report(
        key="monitoring_history",
        title=f"{ctx.project.name}: monitoring history",
        subtitle=f"Every check up to {_when(last.created_at)}",
        summary=summary,
        tables=[
            Table("Checks", list(runs[0]), runs),
            Table(
                "All alerts",
                ["Date", "Severity", "Kind", "Website", "Alert", "Detail", "Pages", "Check"],
                alerts,
                wrap,
                {"Alert": 50, "Detail": 70, "Pages": 60},
            ),
            Table(
                "Recurring alerts",
                list(repeat[0]) if repeat else ["Kind"],
                repeat,
                wrap,
                {"Latest alert": 60},
            ),
        ],
    )


def _recrawl(ctx: Context) -> Report | None:
    from src.modules.monitoring.service import monitor_store
    from src.modules.monitoring.store import plan_tables

    found = monitor_store(ctx.projects).latest_plan(ctx.project.project_id)
    if found is None:
        return None
    check = sum(s.check for s in found.sites)
    skip = sum(s.skip for s in found.sites)
    return Report(
        key="recrawl",
        title=f"{ctx.project.name}: recrawl plan",
        subtitle=f"Plan of {_when(found.created_at)} ({found.trigger})",
        summary=[
            f"{check:,} page(s) to check, {skip:,} carried forward without a request.",
            f"Core pages are checked on every pass (every {found.core_every_days} days when "
            f"scheduled); other pages every {found.other_every_days} days, or sooner when the "
            "sitemap shows a change.",
        ],
        tables=plan_tables(found),
    )


def _research(ctx: Context) -> Report | None:
    from src.modules.research.build import movers
    from src.modules.research.service import research_store
    from src.modules.research.store import research_tables

    store = research_store(ctx.projects)
    found = store.latest(ctx.project.project_id)
    if found is None:
        return None
    previous = store.previous(ctx.project.project_id)
    keywords = sum(len(w.keywords) for w in found.websites)
    return Report(
        key="research",
        title=f"{ctx.project.name}: search data",
        subtitle=f"Snapshot of {_when(found.created_at)} ({found.database} database)",
        summary=[
            f"{keywords:,} ranking keyword(s) across {len(found.websites)} website(s); "
            f"{len(found.demand)} theme(s) with demand.",
            *found.notes,
        ],
        tables=research_tables(found, movers(previous, found) if previous else None),
    )


def _competitors(ctx: Context) -> Report | None:
    from src.modules.research.competitors import SOURCE_LABELS
    from src.modules.research.service import competitor_book

    book = competitor_book(ctx.projects, ctx.project.project_id)
    if not book.suggestions:
        return None
    status = {"suggested": "Suggested", "added": "In the project", "dismissed": "Dismissed"}
    rows: list[dict[str, Cell]] = [
        {
            "Website": s.domain,
            "Status": status[s.status],
            "Found by": ", ".join(SOURCE_LABELS[x] for x in s.sources),
            "Relevance %": round(s.relevance * 100) if s.relevance is not None else None,
            "Keywords in common": s.common_keywords,
            "Their keywords": s.organic_keywords,
            "Their visits / month": s.organic_traffic,
            "Top 10 for pulled keywords": s.search_results,
            "Example keywords": ", ".join(s.example_keywords),
            "First seen": _when(s.first_seen),
            "Last seen": _when(s.last_seen),
            "Times seen": s.times_seen,
        }
        for s in book.suggestions
    ]
    open_ = sum(1 for s in book.suggestions if s.status == "suggested")
    return Report(
        key="competitors",
        title=f"{ctx.project.name}: suggested competitors",
        subtitle=f"Client {book.client_domain or ctx.project.client_name} · updated "
        f"{_when(book.updated_at)}",
        summary=[
            f"{len(rows)} website(s) seen competing with the client; {open_} not decided yet.",
            "Suggestions come from Semrush and the search results; nothing about them is "
            "scraped until one is added to the project.",
        ],
        tables=[Table("Suggested competitors", list(rows[0]), rows)],
    )


def _gaps(ctx: Context) -> Report | None:
    from src.modules.gaps.service import gap_store
    from src.modules.gaps.store import gap_tables

    found = gap_store(ctx.projects).latest(ctx.project.project_id)
    if found is None:
        return None
    open_ = [f for f in found.findings if f.status == "open"]
    return Report(
        key="gaps",
        title=f"{ctx.project.name}: gaps",
        subtitle=f"Gap analysis of {_when(found.created_at)}",
        summary=[
            f"{len(found.findings)} finding(s), {len(open_)} open, "
            f"{sum(1 for f in open_ if f.severity == 'high')} open and high.",
            *found.missing_inputs,
        ],
        tables=gap_tables(found),
    )


def _analyst(ctx: Context) -> Report | None:
    from src.modules.analyst.library import CARDS
    from src.modules.analyst.models import RunRecord

    if ctx.analyst_runs is None:
        return None
    runs = [r for r in ctx.analyst_runs(ctx.project.project_id) if isinstance(r, RunRecord)]
    if not runs:
        return None
    titles = {c.id: c.title for c in CARDS}
    how = {"pack": "context pack", "claude": "Claude", "claude_desktop": DESKTOP_LABEL}
    rows: list[dict[str, Cell]] = []
    saved: list[dict[str, Cell]] = []
    documents: list[tuple[str, str]] = []
    for r in sorted(runs, key=lambda r: r.created_at, reverse=True):
        check = r.verification
        desktop = r.backend == "claude_desktop"
        rows.append(
            {
                "Card": (r.title or r.card_id) if desktop else titles.get(r.card_id, r.card_id),
                "Run": r.run_id,
                "How": how.get(r.backend, r.backend),
                "Written by": r.author or "",
                "Version": r.version if desktop else None,
                "Status": r.status,
                "Started": _when(r.created_at),
                "Finished": _when(r.finished_at) if r.finished_at else "",
                "Cost USD": round(r.cost_usd, 4),
                "Check": ("passed" if check.passed else "needs review") if check else "",
                "Citations found": check.resolved if check else None,
                "Citations": check.references if check else None,
                "Inputs": ", ".join(f"{k}: {v}" for k, v in sorted(r.inputs.items())),
                "Message": r.message,
            }
        )
        if not desktop:
            continue
        for v in sorted(r.versions, key=lambda v: v.version, reverse=True):
            saved.append(
                {
                    "Title": r.title or "",
                    "Version": v.version,
                    "Latest": "yes" if v.version == r.version else "",
                    "Written by": r.author or "",
                    "Module": r.module or "",
                    "Saved": _when(v.saved_at),
                    "Check": "passed" if v.passed else "needs review",
                    "Run": r.run_id,
                }
            )
        text = ctx.analyst_text(r) if ctx.analyst_text is not None else None
        if text:
            heading = f"{r.title or r.card_id} (version {r.version}, {_when(r.created_at)})"
            documents.append((heading, text))
    tables = [Table("Analyst runs", list(rows[0]), rows, wrap_columns=frozenset({"Message"}))]
    summary = [
        f"{sum(1 for r in runs if r.status == 'finished')} finished; total cost "
        f"${sum(r.cost_usd for r in runs):.2f}.",
        "Each run's own result downloads from the Analyst cards tab (Markdown, Word or PDF).",
    ]
    if saved:
        tables.append(Table(DESKTOP_LABEL, list(saved[0]), saved))
        summary.append(
            f"{len(documents)} deliverable(s) written in Claude Desktop, {len(saved)} version(s) "
            "in all; the Word file has the latest version of each in full."
        )
    return Report(
        key="analyst",
        title=f"{ctx.project.name}: analyst card runs",
        subtitle=f"{len(rows)} run(s)",
        summary=summary,
        tables=tables,
        documents=documents,
    )


def _semantic(ctx: Context) -> Report | None:
    from src.modules.content_processor.analysis.semantic_report import read_tables
    from src.modules.content_processor.projects.project_reports import (
        project_report_files,
        project_reports,
    )

    for bundle in project_reports(ctx.projects, ctx.project.project_id):
        files = project_report_files(ctx.projects, ctx.project.project_id, bundle.stamp)
        sidecar = next(
            (p for n, p in files.items() if n.endswith("_semantic_similarity.json")), None
        )
        if sidecar is None:
            continue
        counts = bundle.manifest.get("semantic", {})
        pairs = counts.get("pairs", {}) if isinstance(counts, dict) else {}
        built = datetime.fromisoformat(str(bundle.manifest.get("built_at")))
        return Report(
            key="semantic_similarity",
            title=f"{ctx.project.name}: semantic similarity",
            subtitle=f"From the project report built {_when(built)}",
            summary=[
                f"{counts.get('pages', 0)} pages; {pairs.get('Identical', 0)} identical, "
                f"{pairs.get('Copy', 0)} copy, {pairs.get('High', 0)} high and "
                f"{pairs.get('Moderate', 0)} moderate pairs by meaning; "
                f"{counts.get('series', 0)} recurring series set aside.",
                "Scores are on each page's own content (site furniture removed); see the "
                "Method sheet.",
            ],
            tables=read_tables(sidecar),
        )
    return None


def _statements(ctx: Context) -> Report | None:
    from src.modules.content_processor.analysis.semantic_report import read_tables
    from src.modules.content_processor.projects.project_reports import (
        project_report_files,
        project_reports,
    )

    for bundle in project_reports(ctx.projects, ctx.project.project_id):
        files = project_report_files(ctx.projects, ctx.project.project_id, bundle.stamp)
        sidecar = next(
            (p for n, p in files.items() if n.endswith("_statement_contradictions.json")), None
        )
        if sidecar is None:
            continue
        counts = bundle.manifest.get("statements", {})
        counts = counts if isinstance(counts, dict) else {}
        built = datetime.fromisoformat(str(bundle.manifest.get("built_at")))
        return Report(
            key="statement_contradictions",
            title=f"{ctx.project.name}: statement contradictions",
            subtitle=f"From the project report built {_when(built)}",
            summary=[
                f"{counts.get('statements', 0):,} statements on {counts.get('pages', 0)} pages; "
                f"{counts.get('contradiction', 0)} contradictions in {counts.get('topics', 0)} "
                f"topics, {counts.get('probable', 0)} probable, "
                f"{counts.get('outdated_live', 0)} outdated but still live; "
                f"{counts.get('superseded', 0)} superseded by date and "
                f"{counts.get('condition', 0)} differing by condition set aside.",
                f"Contradiction model: {counts.get('judge') or 'none'}. Dates and conditions "
                "are checked before any verdict; see Breaking points.",
            ],
            tables=read_tables(sidecar),
        )
    return None


REPORTS: Final[tuple[ReportDef, ...]] = (
    ReportDef(
        "overview",
        "content",
        "Project overview",
        "The project's websites, their address lists and every scrape with its results.",
        "",
        _overview,
    ),
    ReportDef(
        "themes",
        "themes",
        "Themes",
        "Every theme with its pages per website, pillar pages, topics, funnel stages and owner.",
        "Build the theme map in the Themes tab first.",
        _themes,
    ),
    ReportDef(
        "monitoring",
        "monitoring",
        "Monitoring",
        "Alerts ranked by severity, what changed on each website and theme drift.",
        "Run a monitoring check in the Monitoring tab first.",
        _monitoring,
    ),
    ReportDef(
        "monitoring_history",
        "monitoring",
        "Monitoring history",
        "Every monitoring check over time: alert counts per check, every alert ever raised "
        "and the alerts that keep coming back.",
        "Run a monitoring check in the Monitoring tab first.",
        _monitoring_history,
    ),
    ReportDef(
        "recrawl",
        "monitoring",
        "Recrawl plan",
        "Which pages the latest recrawl checked or carried forward, and why (core page, "
        "sitemap date, last check).",
        "Preview or run a recrawl in the Monitoring tab first.",
        _recrawl,
    ),
    ReportDef(
        "research",
        "research",
        "Search data",
        "Keywords per website (position, volume, ranking page), demand per theme and movers.",
        "Import a Semrush export or pull from Semrush in the Research tab first.",
        _research,
    ),
    ReportDef(
        "competitors",
        "research",
        "Suggested competitors",
        "Competitors found in the search data, with relevance, overlap, traffic and status.",
        "Add search data in the Research tab first; competitors are suggested from it.",
        _competitors,
    ),
    ReportDef(
        "gaps",
        "gaps",
        "Gaps",
        "What the client is missing, highest priority first, with evidence and next steps.",
        "Build the gap analysis in the Gaps tab first.",
        _gaps,
    ),
    ReportDef(
        "analyst",
        "analyst",
        "Analyst card runs",
        "Every analyst card run of the project: card, status, cost and citation check.",
        "Run an analyst card in the Analyst cards tab first.",
        _analyst,
    ),
    ReportDef(
        "semantic_similarity",
        "content",
        "Semantic similarity",
        "Pages that say the same thing in different words, tiered Identical / Copy / High / "
        "Moderate on their own content, with recurring series, repeated blocks and topic hubs.",
        "Build the project report in the Project reports tab first.",
        _semantic,
    ),
    ReportDef(
        "statement_contradictions",
        "content",
        "Statement contradictions",
        "Statements on two or more pages that say different things about the same subject "
        "(with or without numbers), dates and conditions checked first, with outdated pages "
        "still live and every breaking point listed.",
        "Build the project report in the Project reports tab first.",
        _statements,
    ),
)


def report_def(key: str) -> ReportDef:
    """The report kind; raises `KeyError`."""
    found = next((r for r in REPORTS if r.key == key), None)
    if found is None:
        raise KeyError(key)
    return found


def build_report(
    key: str,
    projects: ProjectStore,
    project_id: str,
    analyst_runs: Callable[[str], list[object]] | None = None,
    analyst_text: Callable[[object], str | None] | None = None,
) -> Report | None:
    """Build one report, or None when its module has nothing yet; raises `KeyError`."""
    ctx = Context(projects, projects.get(project_id), analyst_runs, analyst_text)
    return report_def(key).build(ctx)
