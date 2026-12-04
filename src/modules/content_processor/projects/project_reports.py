"""Project reports: duplication and contradictions across all of the client's websites.

A website's scrape writes its own report bundle. This module combines the
**latest finished scrape of every client website** (the main website and its
brands) into one project bundle, from the records files already on disk, so
nothing is scraped again:

- `<project>_contradictions_by_topic.{xlsx,csv,jsonl}`: one row per topic stated
  in two or more ways (`analysis.topics`), with sheets for differences by
  condition and for time-bound figures (news and press pages, dated figures).
- `<project>_project_report.xlsx`: the page-by-page project report each scrape
  writes (Pages with whole content, Matching content between pages with the
  shared text, Shared text by line), for all of the client's websites; with one
  client website it is that scrape's own workbook, copied.
- `<project>_duplication.xlsx`: the R2 near-duplicate pairs and groups (80%+),
  each row with its website(s), so the same text on two brands shows up too.
- `<project>_statement_contradictions.xlsx` (+ `.json` sidecar): statements on two or
  more pages that say different things about the same subject (`analysis.statements`):
  pairs by meaning, dates and conditions checked first, rules and the local
  contradiction model as judges.
- `<project>_semantic_similarity.xlsx` (+ `.json` sidecar for the Downloads module):
  pages that say the same thing in different words (`analysis.semantic`), tiered
  Identical / Copy / High / Moderate on their own content, with recurring series,
  repeated blocks and topic hubs set apart. Skipped, with the reason in the manifest,
  when `CP_SEMANTIC_ENABLED` is off or no meaning model is available.
- `<project>_competitors.xlsx` (only when asked): each competitor's own
  contradictions and duplicate pages, on separate sheets. A competitor never
  enters the client's contradictions: a competitor saying something else is not
  a contradiction.
- `manifest.json`: which scrape of which website was used, and the counts.

Bundles live in `<project>/reports/<stamp>/`; every build is kept. Builds run in the
background (`start_project_reports`), one at a time per project, each in its own
process (`report_command.build_subprocess`, the `cli project-report` command) so
the web server's memory does not grow with the largest project; the child's
stderr tail is kept next to the bundles (`reports/<stamp>.log`, or
`reports/failed-<started>.log` when the build failed).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.core.config import get_settings
from src.core.eta import Eta, eta_book
from src.modules.content_processor.analysis.overlap import (
    OverlapConfig,
    OverlapPair,
    find_overlaps,
    r2a_table,
    r2b_table,
)
from src.modules.content_processor.analysis.passage_topics import TopicCache, label_passages
from src.modules.content_processor.analysis.review import (
    FALSE,
    LOW,
    REASON_COLUMN,
    REVIEW,
    VERDICT_COLUMN,
    WORTH,
    PageFacts,
    duplication_verdict,
    is_file_url,
)
from src.modules.content_processor.analysis.semantic import (
    SemanticConfig,
    SemanticPage,
    SemanticPair,
    SemanticResult,
    VectorCache,
    _assign_series,
    analyse_semantic,
    load_stamps,
)
from src.modules.content_processor.analysis.semantic_report import (
    PageSeo,
    SeoContext,
    join_key,
    listed_pairs,
    semantic_guide,
    semantic_tables,
    wording_duplicates,
    write_tables,
)
from src.modules.content_processor.analysis.standing_text import (
    StandingText,
    find_standing_text,
    page_paragraphs,
)
from src.modules.content_processor.analysis.topics import (
    TopicResult,
    facts_from_records,
    find_topics,
    is_time_bound_url,
    topic_rows,
    topic_tables,
)
from src.modules.content_processor.contracts import UrlRecord
from src.modules.content_processor.enums import ContentLayer
from src.modules.content_processor.export.bundle import report_file
from src.modules.content_processor.export.commands import RecordFiles
from src.modules.content_processor.export.project_report import project_report_sheets
from src.modules.content_processor.export.review_book import BookGuide, finish_workbook
from src.modules.content_processor.export.tabular import (
    Cell,
    Table,
    write_csv,
    write_jsonl,
    write_xlsx,
)
from src.modules.content_processor.knowledge.assist import LocalChat, LocalOnlyError
from src.modules.content_processor.knowledge.embedders import (
    Embedder,
    model_kind,
    open_embedder,
)
from src.modules.content_processor.knowledge.models import PageStamp
from src.modules.content_processor.projects.models import ProjectRecord, RunState, SiteRecord
from src.modules.content_processor.projects.report_guides import duplication_guide
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.content_processor.projects.verdicts import excluded_urls

if TYPE_CHECKING:
    from src.modules.content_processor.projects.report_command import Builder, BuildOutcome

__all__ = [
    "ProjectReport",
    "ReportSource",
    "BuildStatus",
    "build_project_reports",
    "build_eta",
    "build_status",
    "report_units",
    "start_project_reports",
    "project_report_files",
    "project_reports",
    "report_sources",
    "semantic_embedder",
    "zip_project_report",
]

PREVIEW_CHARS = 1500
"""Shared spans of a duplicate pair are shown up to this length."""
_STAMP = re.compile(r"^\d{8}-\d{6}(?:-\d+)?$")
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


@dataclass(frozen=True)
class ReportSource:
    """One website and the scrape the project report reads for it."""

    site_id: str
    site_name: str
    role: str
    main: bool
    run_id: str | None
    finished_at: datetime | None
    pages: int
    reason: str
    """Why the website has no usable scrape ('' when it has one)."""
    records: Path | None = None

    def as_dict(self) -> dict[str, Any]:
        """For the manifest and the API."""
        return {
            "site_id": self.site_id,
            "site_name": self.site_name,
            "role": self.role,
            "main": self.main,
            "run_id": self.run_id,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "pages": self.pages,
            "reason": self.reason,
        }


@dataclass
class ProjectReport:
    """One built project bundle."""

    stamp: str
    folder: Path
    manifest: dict[str, Any] = field(default_factory=dict)


def _latest_finished(runs: Sequence[RunState]) -> RunState | None:
    done = [r for r in runs if r.status == "finished"]
    return max(done, key=lambda r: r.finished_at or r.created_at) if done else None


def report_sources(store: ProjectStore, project: ProjectRecord) -> list[ReportSource]:
    """Every website with its latest finished scrape, client websites first."""
    main = project.main_site()
    out: list[ReportSource] = []
    ordered = sorted(project.sites, key=lambda s: (s.role != "client", s is not main))
    for site in ordered:
        run = _latest_finished(store.runs(project.project_id, site.site_id))
        is_main = main is not None and site.site_id == main.site_id
        if run is None:
            out.append(_source(site, is_main, None, None, "No finished scrape yet."))
            continue
        records = store.run_dir(project.project_id, site.site_id, run.run_id) / (
            f"{run.run_id}.records.jsonl"
        )
        if not records.is_file():
            out.append(_source(site, is_main, run, None, "The scrape's page records are missing."))
            continue
        out.append(_source(site, is_main, run, records, ""))
    return out


def _source(
    site: SiteRecord, main: bool, run: RunState | None, records: Path | None, reason: str
) -> ReportSource:
    return ReportSource(
        site_id=site.site_id,
        site_name=site.name,
        role=site.role,
        main=main,
        run_id=run.run_id if run else None,
        finished_at=(run.finished_at or run.created_at) if run else None,
        pages=run.pages_done if run else 0,
        reason=reason,
        records=records,
    )


def _reports_root(store: ProjectStore, project_id: str) -> Path:
    return store.project_dir(project_id) / "reports"


def _lock(project_id: str) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(project_id, threading.Lock())


def _prefix(project: ProjectRecord) -> str:
    return _UNSAFE.sub("_", project.name).strip("._-")[:60] or project.project_id


def _new_stamp(root: Path, now: datetime) -> str:
    base = now.strftime("%Y%m%d-%H%M%S")
    stamp, n = base, 2
    while (root / stamp).exists():
        stamp, n = f"{base}-{n}", n + 1
    return stamp


def _with_websites(table: Table, websites: dict[str, str], pairs: bool) -> Table:
    """R2 rows with the website of each URL; pairs also say whether they cross websites."""
    rows: list[dict[str, Cell]] = []
    for row in table.rows:
        extra: dict[str, Cell]
        if pairs:
            a = websites.get(str(row.get("url_a", "")), "")
            b = websites.get(str(row.get("url_b", "")), "")
            extra = {"website_a": a, "website_b": b, "across_websites": "yes" if a != b else "no"}
        else:
            extra = {"website": websites.get(str(row.get("url", "")), "")}
        rows.append({**row, **extra})
    if pairs:
        rows.sort(
            key=lambda r: (r["across_websites"] != "yes", -float(str(r.get("jaccard_pct") or 0)))
        )
    added = ["website_a", "website_b", "across_websites"] if pairs else ["website"]
    return Table(name=table.name, columns=[*table.columns, *added], rows=rows)


def _sources_table(sources: Sequence[ReportSource]) -> Table:
    rows: list[dict[str, Cell]] = [
        {
            "Website": s.site_name,
            "Role": ("client (main website)" if s.main else "client (brand)")
            if s.role == "client"
            else "competitor",
            "Scrape used": s.run_id or "",
            "Scrape finished": s.finished_at.isoformat() if s.finished_at else "",
            "Pages": s.pages,
            "Note": s.reason,
        }
        for s in sources
    ]
    return Table(
        name="Websites used",
        columns=["Website", "Role", "Scrape used", "Scrape finished", "Pages", "Note"],
        rows=rows,
        widths={"Website": 30, "Role": 22, "Scrape used": 30, "Scrape finished": 26, "Note": 50},
    )


def _load(sources: Sequence[ReportSource]) -> tuple[RecordFiles, dict[str, str]]:
    """The records as a stream, and each URL's website (one light pass: URLs only)."""
    websites: dict[str, str] = {}
    for source in sources:
        if source.records is None:
            continue
        excluded = excluded_urls(source.records, source.run_id or "")
        with source.records.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                url = json.loads(line).get("requested_url")
                if isinstance(url, str) and url not in excluded:
                    websites[url] = source.site_name
    return (
        RecordFiles(
            [
                (s.records, excluded_urls(s.records, s.run_id or ""))
                for s in sources
                if s.records is not None
            ]
        ),
        websites,
    )


def _load_stamps(sources: Sequence[ReportSource]) -> dict[str, PageStamp]:
    stamps: dict[str, PageStamp] = {}
    for source in sources:
        if source.records is not None:
            stamps.update(load_stamps(source.records))
    return stamps


def semantic_embedder() -> tuple[Embedder | None, str]:
    """The meaning model for the semantic workbook, or None with the reason there is none.

    The best available: bge-m3 on the model server, else the CPU fallback model. The
    words-only stand-in is never used for meaning scores.
    """
    settings = get_settings()
    try:
        embedder, note = open_embedder("auto", settings.cp_model_endpoint, settings.cp_embed_model)
    except Exception as exc:  # noqa: BLE001 - LocalOnlyError, RuntimeError: shown in the manifest
        return None, f"no embedding model: {str(exc)[:200]}"
    if model_kind(embedder.model) == "words only":
        return None, (
            "no meaning model is available (only the words-only stand-in): install the CPU "
            "fallback model or a model server"
        )
    return embedder, note


def _semantic_config() -> SemanticConfig:
    settings = get_settings()
    return SemanticConfig(
        max_paragraphs=settings.cp_semantic_max_paragraphs,
        embed_batch=settings.cp_semantic_embed_batch,
        max_pairs=settings.cp_semantic_max_pairs,
    )


def seo_context(store: ProjectStore, project_id: str) -> SeoContext | None:
    """Each page's buying stage (theme map) and search, GA4 and link figures (page report).

    None when the project has neither; a part that cannot be read is left out.
    """
    funnel: dict[str, str] = {}
    pages: dict[str, PageSeo] = {}
    sources: list[str] = []
    try:
        from src.modules.theming.service import theme_store

        theme_map = theme_store(store).latest(project_id)
    except Exception:  # noqa: BLE001 - an optional input; the workbook builds without it
        theme_map = None
    if theme_map is not None:
        funnel = {join_key(p.url): p.funnel_stage for p in theme_map.pages}
        sources.append(f"buying stages from the theme map of {theme_map.built_at:%d %b %Y}")
    try:
        from src.modules.research.service import research_store

        report = research_store(store).latest_pages(project_id)
    except Exception:  # noqa: BLE001 - an optional input
        report = None
    if report is not None:
        for row in report.pages:
            pages[join_key(row.url)] = PageSeo(
                keywords=row.keywords,
                best_position=row.best_position,
                visits=round(row.visits, 1),
                gsc_clicks=row.gsc_clicks,
                gsc_impressions=row.gsc_impressions,
                ga_conversions=row.ga_conversions,
                ga_sessions=row.ga_sessions,
                inbound_links=row.inbound_body_links,
                pagerank=row.pagerank,
            )
        parts = ["search data"]
        if report.gsc_period:
            parts.append("Search Console")
        if report.ga4_snapshot_id:
            parts.append("GA4")
        sources.append(f"{', '.join(parts)} from the page report of {report.built_at:%d %b %Y}")
    if not funnel and not pages:
        return None
    return SeoContext(pages=pages, funnel=funnel, source="; ".join(sources))


def _finish(path: Path, guide: BookGuide) -> str:
    """Add Summary, Logic used and the review layout; '' when done, else why not."""
    try:
        finish_workbook(path, guide)
    except ImportError:
        return "openpyxl is not installed: plain sheets only (no Summary or row colours)"
    except Exception as exc:  # noqa: BLE001 - the plain workbook is still useful
        return f"could not finish the workbook: {type(exc).__name__}: {str(exc)[:200]}"
    return ""


def _finished_label(clients: Sequence[ReportSource]) -> str:
    dates = sorted(s.finished_at for s in clients if s.finished_at)
    when = f"collected {dates[-1]:%d %b %Y}" if dates else "latest scrape"
    return f"{', '.join(s.site_name for s in clients)}, {when}"


def _label_topics(
    result: SemanticResult, listed: frozenset[frozenset[str]], cache_path: Path
) -> dict[str, Any]:
    """Name what the listed passages are about; without a model, from the pages' own words."""
    settings = get_settings()
    chat: LocalChat | None = None
    note = ""
    if settings.cp_topic_max_calls > 0:
        try:
            chat = LocalChat(settings.cp_model_endpoint, settings.cp_topic_model, timeout_s=60.0)
        except LocalOnlyError as exc:
            note = str(exc)[:200]
    cache = TopicCache(cache_path)
    try:
        report = label_passages(
            listed_pairs(result, listed)[0], result.pages, chat, cache, settings.cp_topic_max_calls
        )
    finally:
        cache.close()
        if chat is not None:
            chat.close()
    return {**report.summary(), **({"note": note} if note else {})}


def _build_semantic(
    folder: Path,
    prefix: str,
    project_id: str,
    clients: Sequence[ReportSource],
    records: Iterable[UrlRecord],
    websites: dict[str, str],
    *,
    enabled: bool | None,
    embedder: Embedder | None,
    seo: SeoContext | None = None,
    standing: StandingText | None = None,
    project_name: str = "",
    listed: frozenset[frozenset[str]] = frozenset(),
) -> tuple[dict[str, Any], list[SemanticPair]]:
    """Write the semantic workbook; on any failure the bundle still builds, with a note.

    Also returns the pairs with the same wording, for the duplication report.
    """
    if enabled is None:
        enabled = get_settings().cp_semantic_enabled
    if not enabled:
        return {"skipped": "switched off (CP_SEMANTIC_ENABLED=false)"}, []
    note = ""
    if embedder is None:
        embedder, note = semantic_embedder()
        if embedder is None:
            return {"skipped": note}, []
    cache_path = get_settings().cp_knowledge_root / "semantic" / f"{project_id}.sqlite"
    try:
        cache = VectorCache(cache_path)
        try:
            result: SemanticResult = analyse_semantic(
                records,
                websites,
                _load_stamps(clients),
                embedder,
                cache,
                _semantic_config(),
                standing=standing,
            )
        finally:
            cache.close()
        topics = _label_topics(result, listed, cache_path)
        tables = semantic_tables(result, seo, listed)
        xlsx_path = folder / f"{prefix}_semantic_similarity.xlsx"
        write_xlsx(xlsx_path, [t for t in tables if t.name not in ("Summary", "Method")])
        finished = _finish(xlsx_path, semantic_guide(tables, project_name or "The client's"))
        write_tables(folder / f"{prefix}_semantic_similarity.json", tables)
    except Exception as exc:  # noqa: BLE001 - the rest of the bundle is still useful
        return {
            "skipped": f"the semantic analysis failed: {type(exc).__name__}: {str(exc)[:300]}"
        }, []
    wording = wording_duplicates(result)
    summary = result.summary()
    summary["topics"] = topics
    summary["first_review"] = _verdict_counts(tables)
    summary["wording_pairs_to_duplication"] = len(wording)
    if finished:
        summary["workbook_note"] = finished
    if note:
        summary["model_note"] = note
    return summary, wording


def _build_statements(
    folder: Path,
    prefix: str,
    project_id: str,
    clients: Sequence[ReportSource],
    records: Iterable[UrlRecord],
    websites: dict[str, str],
    *,
    embedder: Embedder | None,
    standing: StandingText | None = None,
    project_name: str = "",
) -> dict[str, Any]:
    """Write the statement contradiction audit; on any failure the bundle still builds."""
    from src.modules.content_processor.analysis.nli_local import open_local_nli
    from src.modules.content_processor.analysis.statements import (
        AuditConfig,
        audit_statements,
        audit_tables,
        statement_guide,
    )

    settings = get_settings()
    if not settings.cp_statement_audit_enabled:
        return {"skipped": "switched off (CP_STATEMENT_AUDIT_ENABLED=false)"}
    note = ""
    if embedder is None:
        embedder, note = semantic_embedder()
        if embedder is None:
            return {"skipped": note}
    judge, judge_note = None, "switched off (CP_NLI_LOCAL=false)"
    if settings.cp_nli_local:
        judge, judge_note = open_local_nli(
            settings.cp_model_cache_dir, settings.cp_nli_model, threads=settings.cp_nli_threads
        )
    config = AuditConfig(
        min_similarity=settings.cp_statement_min_similarity,
        max_pairs=settings.cp_statement_max_pairs,
        max_statements=settings.cp_statement_max,
        embed_batch=settings.cp_semantic_embed_batch,
    )
    cache_path = settings.cp_knowledge_root / "semantic" / f"{project_id}.sqlite"
    try:
        cache = VectorCache(cache_path)
        try:
            result = audit_statements(
                records,
                websites,
                _load_stamps(clients),
                embedder,
                cache,
                judge=judge.both_ways if judge else None,
                judge_name=judge.model if judge else "",
                config=config,
                standing=standing,
            )
        finally:
            cache.close()
        if judge is None:
            result.notes.append(f"contradiction model: {judge_note}")
        tables = audit_tables(result)
        xlsx_path = folder / f"{prefix}_statement_contradictions.xlsx"
        write_xlsx(
            xlsx_path, [t for t in tables if t.name not in ("Breaking points", "How to read")]
        )
        finished = _finish(
            xlsx_path, statement_guide(tables, result, project_name or "The client's")
        )
        write_tables(folder / f"{prefix}_statement_contradictions.json", tables)
    except Exception as exc:  # noqa: BLE001 - the rest of the bundle is still useful
        return {"skipped": f"the statement audit failed: {type(exc).__name__}: {str(exc)[:300]}"}
    summary = result.summary()
    summary["first_review"] = _verdict_counts(tables)
    if finished:
        summary["workbook_note"] = finished
    if note:
        summary["model_note"] = note
    return summary


def _page_facts(
    records: Iterable[UrlRecord], stamps: Mapping[str, PageStamp]
) -> dict[str, PageFacts]:
    """What the first review needs per page: title, date, series, file or page, placeholder."""
    light: list[SemanticPage] = []
    files: dict[str, bool] = {}
    placeholders: set[str] = set()
    for record in records:
        url = record.requested_url
        if url in files:
            continue
        mime = (record.sniffed_mime or "").lower()
        files[url] = bool(mime and "html" not in mime) or is_file_url(url)
        if any("placeholder" in w for w in record.warnings) or any(
            "lorem ipsum" in b.normalized_text.lower()
            for b in record.blocks
            if b.role == "main" and b.layer == ContentLayer.RENDERED_VISIBLE
        ):
            placeholders.add(url)
        stamp = stamps.get(url) or (stamps.get(record.final_url) if record.final_url else None)
        published = ""
        moment = (stamp.published_at if stamp else None) or record.page_published_at
        if moment is not None:
            published = moment.date().isoformat()
        light.append(
            SemanticPage(
                url=url,
                website="",
                title=(stamp.title if stamp else None) or "",
                h1=(stamp.h1 if stamp else None) or "",
                section="",
                page_type="",
                published=published,
                robots_meta=(stamp.robots_meta if stamp else None) or "",
                canonical_self=None,
                paragraphs=[],
                captured_words=0,
                placeholder=url in placeholders,
            )
        )
    _assign_series(light, SemanticConfig())
    return {
        p.url: PageFacts(
            url=p.url,
            title=p.title,
            h1=p.h1,
            published=p.published,
            series=p.series_id or "",
            is_file=files.get(p.url, False),
            placeholder=p.placeholder,
            error=bool(_ERROR_PAGE.search(p.title) or _ERROR_PAGE.search(p.h1))
            or "/error" in p.url.lower(),
            news=is_time_bound_url(p.url),
            noindex="noindex" in p.robots_meta.lower(),
        )
        for p in light
    }


_ERROR_PAGE = re.compile(r"(?:error|404|page not found|not found)", re.I)
PRESS_PAIR = "press releases (shared template)"
CONTENT_PAIR = "content"
STRICT_DUPLICATE = 0.8
PARTIAL_LOW = 0.5
CONTAINED_MIN = 0.8
_DUP_PAIR_COLUMNS = (
    "url_a",
    "url_b",
    "containment_a_in_b_pct",
    "containment_b_in_a_pct",
    "jaccard_pct",
    "shared_shingles",
    "shared_spans",
)
_VERDICT_ORDER = {WORTH: 0, REVIEW: 1, LOW: 2, FALSE: 3}


def _facts(facts: Mapping[str, PageFacts], url: str) -> PageFacts:
    return facts.get(url) or PageFacts(
        url=url, is_file=is_file_url(url), news=is_time_bound_url(url)
    )


def _review_pairs(
    table: Table, facts: Mapping[str, PageFacts], band: str, websites: Mapping[str, str]
) -> Table:
    """Trim a pair sheet to what the client reads and add the first review."""
    across = len(set(websites.values())) > 1
    rows: list[dict[str, Cell]] = []
    for row in table.rows:
        a, b = str(row["url_a"]), str(row["url_b"])
        verdict = duplication_verdict(
            _facts(facts, a),
            _facts(facts, b),
            band=band,
            jaccard=float(str(row.get("jaccard_pct") or 0)) / 100,
        )
        out: dict[str, Cell] = {}
        if "pair_kind" in table.columns:
            out["pair_kind"] = row.get("pair_kind", "")
        if "inside" in table.columns:
            out["inside"] = row.get("inside", "")
        out.update({c: row.get(c, "") for c in _DUP_PAIR_COLUMNS})
        out["shared_spans"] = _preview(str(row.get("shared_spans") or ""))
        if across:
            out["website_a"] = websites.get(a, "")
            out["website_b"] = websites.get(b, "")
        out[VERDICT_COLUMN] = verdict.value
        out[REASON_COLUMN] = verdict.reason
        rows.append(out)
    rows.sort(
        key=lambda r: (
            _VERDICT_ORDER.get(str(r[VERDICT_COLUMN]), 4),
            -float(str(r.get("jaccard_pct") or 0)),
        )
    )
    columns = list(rows[0]) if rows else [*_DUP_PAIR_COLUMNS, VERDICT_COLUMN, REASON_COLUMN]
    return Table(
        name=table.name,
        columns=columns,
        rows=rows,
        wrap_columns=frozenset({"shared_spans", REASON_COLUMN}),
        widths={
            "url_a": 55,
            "url_b": 55,
            "shared_spans": 70,
            "inside": 22,
            "pair_kind": 22,
            VERDICT_COLUMN: 22,
            REASON_COLUMN: 70,
        },
    )


def _review_groups(table: Table, pairs: Table) -> Table:
    """Each group gets the most common first review of the pairs inside it."""
    members: dict[str, set[str]] = defaultdict(set)
    for row in table.rows:
        members[str(row["group_id"])].add(str(row["url"]))
    verdicts: dict[str, Counter[tuple[str, str]]] = defaultdict(Counter)
    group_of = {url: g for g, urls in members.items() for url in urls}
    for row in pairs.rows:
        g = group_of.get(str(row["url_a"]))
        if g is not None and g == group_of.get(str(row["url_b"])):
            verdicts[g][(str(row[VERDICT_COLUMN]), str(row[REASON_COLUMN]))] += 1
    rows: list[dict[str, Cell]] = []
    for row in table.rows:
        g = str(row["group_id"])
        found = verdicts.get(g)
        value, reason = (
            max(found.items(), key=lambda item: (item[1], -_VERDICT_ORDER.get(item[0][0], 4)))[0]
            if found
            else (REVIEW, "Linked through other pages of the group; check the group as a whole")
        )
        rows.append(
            {
                "group_id": g,
                "group_size": row["group_size"],
                "url": row["url"],
                "overlap_to_group_pct": row["overlap_to_group_pct"],
                "shared_block_count": row["shared_block_count"],
                VERDICT_COLUMN: value,
                REASON_COLUMN: reason,
            }
        )
    return Table(
        name=table.name,
        columns=[
            "group_id",
            "group_size",
            "url",
            "overlap_to_group_pct",
            "shared_block_count",
            VERDICT_COLUMN,
            REASON_COLUMN,
        ],
        rows=rows,
        wrap_columns=frozenset({REASON_COLUMN}),
        widths={"url": 70, VERDICT_COLUMN: 22, REASON_COLUMN: 70},
    )


def _add_wording_pairs(
    strong: Table,
    others: Sequence[Table],
    wording: Sequence[SemanticPair],
    facts: Mapping[str, PageFacts],
) -> int:
    """Pairs the similarity check found with the same wording, missing from every sheet."""
    listed = {
        frozenset((str(r["url_a"]), str(r["url_b"]))) for t in (strong, *others) for r in t.rows
    }
    added = 0
    for pair in wording:
        key = frozenset((pair.a, pair.b))
        if key in listed:
            continue
        listed.add(key)
        verdict = duplication_verdict(
            _facts(facts, pair.a), _facts(facts, pair.b), band="meaning_check"
        )
        same = f", same-text ratio {pair.same_text}" if pair.same_text is not None else ""
        row: dict[str, Cell] = dict.fromkeys(strong.columns, "")
        row.update(
            {
                "url_a": pair.a,
                "url_b": pair.b,
                "shared_spans": (
                    f"The same wording, found by the similarity check ({pair.why}; word "
                    f"overlap {pair.overlap}{same}). The five-word phrase check did not list "
                    "this pair (a thin page, or text the scrape marked as page furniture)."
                ),
                VERDICT_COLUMN: verdict.value,
                REASON_COLUMN: verdict.reason,
            }
        )
        strong.rows.append(row)
        added += 1
    strong.rows.sort(
        key=lambda r: (
            _VERDICT_ORDER.get(str(r[VERDICT_COLUMN]), 4),
            -float(str(r.get("jaccard_pct") or 0)),
        )
    )
    return added


def _duplication_tables(
    records: Iterable[UrlRecord],
    websites: dict[str, str],
    standing: StandingText | None = None,
    facts: Mapping[str, PageFacts] | None = None,
) -> tuple[list[Table], dict[str, object]]:
    """The four duplication sheets with a first review; standing text left out first."""
    drop = standing.is_boilerplate if standing is not None else None
    facts = facts or {}
    overlap = find_overlaps(records, drop=drop)
    pairs_raw = r2b_table(overlap)
    groups_raw = r2a_table(overlap)
    summary = {**overlap.summary()}
    summary.pop("skipped", None)

    # 50-80%: the same measure one band lower, without the pairs already listed above.
    wide = find_overlaps(records, OverlapConfig(threshold=PARTIAL_LOW), drop=drop)
    wide.pairs = [p for p in wide.pairs if p.jaccard < STRICT_DUPLICATE]
    partial_raw = r2b_table(wide)
    _mark_kinds(partial_raw)

    # A short page inside a longer one: containment 80%+, overall overlap under 50%.
    inside = find_overlaps(
        records, OverlapConfig(metric="containment", threshold=CONTAINED_MIN), drop=drop
    )
    inside.pairs = [p for p in inside.pairs if p.jaccard < PARTIAL_LOW]
    contained_raw = r2b_table(inside)
    by_urls = {(p.a.url, p.b.url): p for p in inside.pairs}
    for row in contained_raw.rows:
        row["inside"] = _inside_words(by_urls[(str(row["url_a"]), str(row["url_b"]))])
    contained_raw.columns = ["inside", *contained_raw.columns]
    _mark_kinds(contained_raw)

    pairs = _review_pairs(pairs_raw, facts, "strong", websites)
    pairs.name = "Duplicate pages (80%+)"
    groups = _review_groups(groups_raw, pairs)
    groups.name = "Duplicate groups (80%+)"
    partial = _review_pairs(partial_raw, facts, "partial", websites)
    partial.name = "Partial overlap (50-80%)"
    contained = _review_pairs(contained_raw, facts, "contained", websites)
    contained.name = "Contained pages (80%+ inside)"
    summary["pairs_across_websites"] = sum(
        1 for r in pairs.rows if r.get("website_a", "") != r.get("website_b", "")
    )
    summary["partial_pairs_50_80"] = len(partial.rows)
    summary["partial_pairs_press_template"] = sum(
        1 for r in partial.rows if r.get("pair_kind") == PRESS_PAIR
    )
    summary["contained_pairs"] = len(contained.rows)
    summary["standing_text_left_out"] = drop is not None
    return [pairs, groups, partial, contained], summary


def _mark_kinds(table: Table) -> None:
    """A first column telling content pairs from press releases sharing a template."""
    for row in table.rows:
        both_press = is_time_bound_url(str(row.get("url_a", ""))) and is_time_bound_url(
            str(row.get("url_b", ""))
        )
        row["pair_kind"] = PRESS_PAIR if both_press else CONTENT_PAIR
    table.columns = ["pair_kind", *[c for c in table.columns if c != "pair_kind"]]


def _verdict_counts(tables: Sequence[Table]) -> dict[str, dict[str, int]]:
    """First-review counts per sheet, for the manifest."""
    out: dict[str, dict[str, int]] = {}
    for table in tables:
        if VERDICT_COLUMN in table.columns:
            out[table.name] = dict(Counter(str(r[VERDICT_COLUMN]) for r in table.rows))
    return out


def _inside_words(pair: OverlapPair) -> str:
    """'A inside B (92% of A)': which page is contained, and how much of it."""
    if pair.containment_a_in_b >= pair.containment_b_in_a:
        return f"A inside B ({pair.containment_a_in_b * 100:.0f}% of A)"
    return f"B inside A ({pair.containment_b_in_a * 100:.0f}% of B)"


def _preview(text: str) -> str:
    """The start of a long shared text; the website's own report holds all of it."""
    if len(text) <= PREVIEW_CHARS:
        return text
    return (
        text[:PREVIEW_CHARS].rstrip()
        + " … [shortened: the full text is in the website's own report]"
    )


def build_project_reports(
    store: ProjectStore,
    project_id: str,
    *,
    include_competitors: bool = False,
    built_by: str = "",
    now: datetime | None = None,
    semantic: bool | None = None,
    embedder: Embedder | None = None,
    seo: SeoContext | None = None,
) -> ProjectReport:
    """Build a project bundle from the latest finished scrape of each website.

    `semantic` (default: the `CP_SEMANTIC_ENABLED` setting) adds the semantic similarity
    workbook, scored with `embedder` (default: the best meaning model available). `seo`
    replaces the project's own search figures (default: theme map and page report).
    Raises `ValueError` when no client website has a finished scrape.
    """
    project = store.get(project_id)
    with _lock(project_id):
        sources = report_sources(store, project)
        clients = [s for s in sources if s.role == "client" and s.records is not None]
        if not clients:
            msg = "None of the client's websites has a finished scrape yet."
            raise ValueError(msg)
        competitors = [s for s in sources if s.role == "competitor" and s.records is not None]
        moment = now or datetime.now(UTC)
        root = _reports_root(store, project_id)
        stamp = _new_stamp(root, moment)
        folder = root / stamp
        tmp = root / f".{stamp}.tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        prefix = _prefix(project)
        used = [s for s in sources if s.role == "client" or include_competitors]

        records, websites = _load(clients)
        topics = find_topics(facts_from_records(records, websites))
        _write_topics(tmp, prefix, topics, used)
        # Disclaimers, about-us paragraphs, sign-up text: every version, found once and used
        # by all three reports (left out of similarity and duplication, labelled in statements).
        standing = find_standing_text(page_paragraphs(records))
        stamps = _load_stamps(clients)
        facts = _page_facts(records, stamps)
        dup_sheets, duplication = _duplication_tables(records, websites, standing, facts)
        listed = frozenset(
            frozenset((str(r["url_a"]), str(r["url_b"])))
            for t in (dup_sheets[0], *dup_sheets[2:])
            for r in t.rows
        )
        semantic_started = time.monotonic()
        semantic_summary, wording = _build_semantic(
            tmp,
            prefix,
            project_id,
            clients,
            records,
            websites,
            enabled=semantic,
            embedder=embedder,
            seo=seo if seo is not None else seo_context(store, project_id),
            standing=standing,
            project_name=project.name,
            listed=listed,
        )
        if "skipped" not in semantic_summary:
            eta_book(store.root).record(
                "semantic_workbook", time.monotonic() - semantic_started, len(records)
            )
        added = _add_wording_pairs(dup_sheets[0], dup_sheets[2:], wording, facts)
        duplication["pairs_added_from_similarity"] = added
        duplication["first_review"] = _verdict_counts(dup_sheets)
        duplication["standing_text_sections"] = len(standing.families)
        dup_xlsx = tmp / f"{prefix}_duplication.xlsx"
        write_xlsx(dup_xlsx, dup_sheets)
        dup_note = _finish(
            dup_xlsx,
            duplication_guide(
                project.name, len(records), _finished_label(clients), standing, added
            ),
        )
        if dup_note:
            duplication["workbook_note"] = dup_note
        duplication["project_report"] = _write_project_report(
            tmp / f"{prefix}_project_report.xlsx", clients, records
        )

        statements_summary = _build_statements(
            tmp,
            prefix,
            project_id,
            clients,
            records,
            websites,
            embedder=embedder,
            standing=standing,
            project_name=project.name,
        )

        competitor_counts: dict[str, object] = {}
        if include_competitors and competitors:
            sheets: list[Table] = []
            for source in competitors:
                own, own_sites = _load([source])
                found = find_topics(facts_from_records(own, own_sites))
                label = source.site_name[:14]
                sheets.extend(topic_tables(found, name_prefix=f"{label} – ")[:1])
                pairs = _with_websites(r2b_table(find_overlaps(own)), own_sites, pairs=True)
                pairs.name = f"{label} – Duplicates"
                sheets.append(pairs)
                competitor_counts[source.site_name] = {
                    "contradictions": len(found.on("contradiction")),
                    "duplicate_pairs": len(pairs.rows),
                }
            write_xlsx(tmp / f"{prefix}_competitors.xlsx", [*sheets, _sources_table(competitors)])

        manifest: dict[str, Any] = {
            "kind": "project_reports",
            "version": 1,
            "project_id": project_id,
            "project_name": project.name,
            "stamp": stamp,
            "built_at": moment.isoformat(),
            "built_by": built_by,
            "include_competitors": include_competitors,
            "websites": [s.as_dict() for s in sources],
            "pages": len(records),
            "contradictions": topics.summary(),
            "duplication": duplication,
            "semantic": semantic_summary,
            "statements": statements_summary,
            "competitors": competitor_counts,
        }
        manifest["files"] = sorted(p.name for p in tmp.iterdir()) + ["manifest.json"]
        (tmp / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        tmp.replace(folder)
    return ProjectReport(stamp=stamp, folder=folder, manifest=manifest)


def _write_project_report(
    path: Path, clients: Sequence[ReportSource], records: Iterable[UrlRecord]
) -> str:
    """The page-by-page project report (Pages, Matching content, …) for the client's websites.

    With one client website, its scrape already wrote exactly this workbook: it is copied.
    """
    if (
        len(clients) == 1
        and clients[0].records is not None
        and clients[0].run_id
        and not excluded_urls(clients[0].records, clients[0].run_id)  # else rebuilt without them
    ):
        reports = clients[0].records.parent / "reports"
        existing = report_file(reports, clients[0].run_id, "project_report.xlsx")
        if existing is not None:
            shutil.copyfile(existing, path)
            return f"copied from the scrape {clients[0].run_id}"
    write_xlsx(path, project_report_sheets(records))
    return f"built from {len(clients)} website(s)"


def _write_topics(
    folder: Path, prefix: str, topics: TopicResult, used: Sequence[ReportSource]
) -> None:
    sheets = topic_tables(topics)
    write_xlsx(folder / f"{prefix}_contradictions_by_topic.xlsx", [*sheets, _sources_table(used)])
    write_csv(folder / f"{prefix}_contradictions_by_topic.csv", sheets[0])
    rows: list[dict[str, object]] = []
    for sheet in ("contradiction", "condition", "time_bound"):
        for topic, row in zip(topics.on(sheet), topic_rows(topics.on(sheet)), strict=True):
            rows.append(
                {
                    "sheet": sheet,
                    **row,
                    "versions": [
                        {
                            "value": v.value_text,
                            "facts": [
                                {
                                    "url": f.url,
                                    "website": f.website,
                                    "quote": f.quote,
                                    "section": f.section,
                                    "block_id": f.block_id,
                                    "evidence_ids": list(f.evidence_ids),
                                }
                                for f in v.facts
                            ],
                        }
                        for v in topic.versions
                    ],
                }
            )
    write_jsonl(folder / f"{prefix}_contradictions_by_topic.jsonl", rows)


@dataclass
class BuildStatus:
    """A project's report build that runs, or the last one that failed."""

    building: bool
    started_at: datetime
    include_competitors: bool
    error: str = ""
    units: float = 0.0
    """Pages the build reads (for its time estimate)."""


_STATUS: dict[str, BuildStatus] = {}


def build_status(project_id: str) -> BuildStatus | None:
    """The running build, or the last failed one (None when the last build succeeded)."""
    with _LOCKS_GUARD:
        return _STATUS.get(project_id)


def report_units(sources: Sequence[ReportSource], include_competitors: bool) -> int:
    """Pages a project report would read: the client's, plus the competitors' when asked."""
    return sum(
        s.pages
        for s in sources
        if s.records is not None and (s.role == "client" or include_competitors)
    )


def build_eta(store: ProjectStore, status: BuildStatus) -> Eta:
    """How long the whole build of `status` should take (kind `project_reports`, per page)."""
    return eta_book(store.root).estimate("project_reports", status.units)


def start_project_reports(
    store: ProjectStore,
    project_id: str,
    *,
    include_competitors: bool = False,
    built_by: str = "",
    wait: bool = False,
    build: Builder | None = None,
) -> BuildStatus:
    """Build in the background (large websites take minutes); `wait` builds right away.

    The build itself runs in a child process (`build`, by default
    `report_command.build_subprocess` with the `CP_PROJECT_REPORT_TIMEOUT_S` limit);
    this thread only waits for it and records how it went. Raises `ValueError` when
    no client website has a finished scrape or a build runs.
    """
    project = store.get(project_id)
    sources = report_sources(store, project)
    if not any(s.role == "client" and s.records for s in sources):
        msg = "None of the client's websites has a finished scrape yet."
        raise ValueError(msg)
    status = BuildStatus(
        building=True,
        started_at=datetime.now(UTC),
        include_competitors=include_competitors,
        units=float(report_units(sources, include_competitors)),
    )
    with _LOCKS_GUARD:
        current = _STATUS.get(project_id)
        if current is not None and current.building:
            msg = "A project report is already being built for this project."
            raise ValueError(msg)
        _STATUS[project_id] = status
    if build is None:
        from src.modules.content_processor.projects.report_command import build_subprocess

        builder: Builder = build_subprocess
    else:
        builder = build

    def run() -> None:
        started = time.monotonic()
        try:
            outcome = builder(store.root, project_id, include_competitors, built_by)
            _keep_log(_reports_root(store, project_id), status.started_at, outcome)
            error = "" if outcome.ok else f"The report could not be built: {outcome.reason}"
            if outcome.ok:
                eta_book(store.root).record(
                    "project_reports", time.monotonic() - started, status.units
                )
        except Exception as exc:  # noqa: BLE001 - shown to the person who asked
            error = f"The report could not be built: {str(exc)[:300]}"
        with _LOCKS_GUARD:
            if not error:
                _STATUS.pop(project_id, None)
                return
            _STATUS[project_id] = BuildStatus(
                building=False,
                started_at=status.started_at,
                include_competitors=include_competitors,
                error=error,
            )

    if wait:
        run()
    else:
        threading.Thread(target=run, name=f"project-reports-{project_id}", daemon=True).start()
    return status


def _keep_log(root: Path, started_at: datetime, outcome: BuildOutcome) -> Path | None:
    """Write the child's stderr tail next to the bundles; None when there is nothing to say."""
    if outcome.ok and not outcome.stderr.strip():
        return None
    stamp = outcome.stamp
    name = f"{stamp}.log" if outcome.ok and stamp else f"failed-{started_at:%Y%m%d-%H%M%S}.log"
    root.mkdir(parents=True, exist_ok=True)
    path = root / name
    head = (
        f"project report build started {started_at.isoformat()}; "
        f"exit code {outcome.returncode}"
        + ("; stopped after the time limit" if outcome.timed_out else "")
        + "\n\n"
    )
    path.write_text(head + outcome.stderr, encoding="utf-8")
    return path


def project_reports(store: ProjectStore, project_id: str) -> list[ProjectReport]:
    """Built bundles, newest first."""
    root = _reports_root(store, project_id)
    if not root.is_dir():
        return []
    out: list[ProjectReport] = []
    for folder in root.iterdir():
        manifest_path = folder / "manifest.json"
        if not _STAMP.match(folder.name) or not manifest_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append(ProjectReport(stamp=folder.name, folder=folder, manifest=manifest))
    return sorted(out, key=lambda r: r.stamp, reverse=True)


def project_report_files(store: ProjectStore, project_id: str, stamp: str) -> dict[str, Path]:
    """A bundle's files by name (the stamp is checked; names come from the listing)."""
    if not _STAMP.match(stamp):
        return {}
    folder = _reports_root(store, project_id) / stamp
    if not folder.is_dir():
        return {}
    return {
        p.name: p for p in sorted(folder.iterdir()) if p.is_file() and not p.name.endswith(".zip")
    }


def zip_project_report(store: ProjectStore, project_id: str, stamp: str) -> Path | None:
    """The bundle as one zip, made once and kept next to it."""
    files = project_report_files(store, project_id, stamp)
    if not files:
        return None
    folder = _reports_root(store, project_id) / stamp
    archive = folder / f"{_UNSAFE.sub('_', project_id)}_{stamp}_reports.zip"
    # One build at a time per project, through a temporary file of its own: two first
    # downloads at once never share one, and the second finds the archive made.
    with _lock(project_id):
        if archive.is_file():
            return archive
        fd, tmp_name = tempfile.mkstemp(dir=folder, prefix=f".{archive.name}.", suffix=".tmp")
        tmp = Path(tmp_name)
        try:
            with (
                os.fdopen(fd, "wb") as handle,
                zipfile.ZipFile(handle, "w", compression=zipfile.ZIP_DEFLATED) as bundle,
            ):
                for name, path in files.items():
                    bundle.write(path, arcname=name)
            os.replace(tmp, archive)
        finally:
            tmp.unlink(missing_ok=True)
    return archive
