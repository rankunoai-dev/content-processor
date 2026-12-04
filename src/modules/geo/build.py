"""The full GEO build (RFC 0008 steps 2-6) of one tracker import.

Reads the import with the setup (step 1), matches every prompt to the client's pages and
rankings (2), finds each row's cause and builds the scored plan (3), reads the winning
pages of the top actions live (4), writes the briefs (5), and adds the off-site,
technical and measurement sheets (6). Everything is kept in `build.json` next to the
import and in its workbook. Network use: the live reads of cited third-party pages, the
client's robots.txt and its cited addresses; nothing paid, nothing to any AI platform.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.content_processor.export.tabular import Cell, Table, write_xlsx
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.content_processor.webapi.projects_api import KnowledgeAccess
from src.modules.geo.analysis import STATE_WORDS, Analysis, analyse
from src.modules.geo.briefs import BriefIndex, write_briefs
from src.modules.geo.context import load_inputs
from src.modules.geo.diagnose import Action, RowDiagnosis, diagnose
from src.modules.geo.match import PromptMatch, match_prompts
from src.modules.geo.report import geo_book, geo_tables
from src.modules.geo.sources import CitedPassage, Reader, read_winning_pages
from src.modules.geo.technical import (
    FetchStatus,
    FetchText,
    OffsiteRow,
    RobotsRow,
    UrlCheck,
    blocked_search_bots,
    check_urls,
    copilot_rows,
    measurement,
    offsite_rows,
    robots_rows,
)

__all__ = ["BuildResult", "BuildStatus", "build_status", "full_build", "load_build", "start_build"]


class BuildResult(StrictModel):
    """Everything one full build found."""

    import_id: str
    built_at: datetime
    seconds: float = 0.0
    matches: list[PromptMatch] = Field(default_factory=list)
    diagnoses: list[RowDiagnosis] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list)
    passages: list[CitedPassage] = Field(default_factory=list)
    briefs: list[BriefIndex] = Field(default_factory=list)
    robots: list[RobotsRow] = Field(default_factory=list)
    url_checks: list[UrlCheck] = Field(default_factory=list)
    offsite: list[OffsiteRow] = Field(default_factory=list)
    copilot: list[dict[str, Any]] = Field(default_factory=list)
    plan: list[dict[str, Any]] = Field(default_factory=list)
    changes: list[dict[str, Any]] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class BuildStatus(StrictModel):
    """A background build's state."""

    state: str = Field(description="idle, running, done or failed")
    import_id: str = ""
    started_at: datetime | None = None
    finished_at: datetime | None = None
    step: str = ""
    message: str = ""
    eta_seconds: float | None = None


def _folder(projects: ProjectStore, project_id: str, import_id: str) -> Path:
    from src.modules.geo.service import geo_store

    return geo_store(projects).import_folder(project_id, import_id)


def load_build(projects: ProjectStore, project_id: str, import_id: str) -> BuildResult | None:
    """The saved full build of an import, or None."""
    path = _folder(projects, project_id, import_id) / "build.json"
    if not path.exists():
        return None
    return BuildResult.model_validate_json(path.read_text(encoding="utf-8"))


def _previous(
    projects: ProjectStore, project_id: str, import_id: str, analysis: Analysis
) -> Analysis | None:
    from src.modules.geo.service import geo_store

    store = geo_store(projects)
    older = [i for i in store.history(project_id) if i < import_id]
    if not older:
        return None
    try:
        return analyse(store.load(project_id, older[0]), analysis.setup)
    except (KeyError, ValueError):
        return None


def full_build(
    projects: ProjectStore,
    access: KnowledgeAccess | None,
    project_id: str,
    import_id: str,
    *,
    reader: Reader | None = None,
    fetch_text: FetchText | None = None,
    fetch_status: FetchStatus | None = None,
    progress: Callable[[str], None] | None = None,
) -> tuple[BuildResult, Path]:
    """Run steps 2-6 on one import; returns the result and the workbook's path."""
    from src.core.config import get_settings
    from src.core.eta import eta_book
    from src.modules.geo.service import geo_store, setup_for

    started = time.monotonic()
    settings = get_settings()
    say = progress or (lambda _s: None)
    store = geo_store(projects)
    imported = store.load(project_id, import_id)
    setup = setup_for(projects, project_id)
    analysis = analyse(imported, setup)
    say("reading the project's data")
    inputs = load_inputs(projects, access, project_id, setup)
    notes = list(inputs.notes)
    prompts = list(dict.fromkeys((r.prompt, r.topic) for r in analysis.rows))[
        : settings.cp_geo_max_prompts
    ]
    if len({p for p, _ in prompts}) < len({r.prompt for r in analysis.rows}):
        notes.append(
            f"only the first {settings.cp_geo_max_prompts} prompts were matched "
            "(CP_GEO_MAX_PROMPTS)"
        )
    say(f"matching {len(prompts)} prompts to the client's pages")
    matches = match_prompts(prompts, setup, inputs.site)
    say("checking the client's cited addresses and robots.txt")
    if fetch_status is None:
        from src.modules.geo.technical import fetch_status as live_status

        fetch_status = live_status
    if fetch_text is None:
        from src.modules.geo.technical import fetch_text as live_text

        fetch_text = live_text
    checks = check_urls(analysis, fetch_status, limit=settings.cp_geo_max_url_checks)
    broken = frozenset(c.url for c in checks if c.broken)
    robots = robots_rows(setup.owned_domains, fetch_text)
    for r in blocked_search_bots(robots):
        notes.append(f"{r.bot} is blocked on {r.domain}: {r.effect}")
    say("finding the cause of every gap")
    diagnoses, actions = diagnose(analysis, matches, broken=broken)
    say("reading the winning pages")
    if reader is None and settings.cp_geo_max_live_reads > 0 and settings.cp_live_read_enabled:
        from src.modules.geo.paid import unlocker_reader
        from src.modules.geo.sources import live_reader_for, with_fallback

        paid = unlocker_reader(projects.root, project_id)
        reader = with_fallback(live_reader_for(), paid)
        if paid is None:
            notes.append(
                "winning pages that refuse the free reader are not read: set "
                "BRIGHTDATA_API_TOKEN, BRIGHTDATA_UNLOCKER_ZONE and a GEO monthly cap"
            )
    passages = read_winning_pages(
        actions, imported, setup, reader, limit=settings.cp_geo_max_live_reads
    )
    folder = store.import_folder(project_id, import_id)
    say("writing the briefs")
    briefs = write_briefs(
        folder,
        actions,
        analysis,
        matches,
        passages,
        limit=settings.cp_geo_briefs,
        page_text=inputs.page_text,
    )
    media = store.media(project_id)
    offsite = (
        offsite_rows(analysis, backlinks=inputs.backlinks, media=media) if setup.offsite else []
    )
    plan, changes = measurement(
        analysis,
        _previous(projects, project_id, import_id, analysis),
        ai_sessions=inputs.ai_sessions,
        matches=matches,
    )
    result = BuildResult(
        import_id=import_id,
        built_at=datetime.now(UTC),
        seconds=round(time.monotonic() - started, 1),
        matches=list(matches.values()),
        diagnoses=diagnoses,
        actions=actions,
        passages=passages,
        briefs=briefs,
        robots=robots,
        url_checks=checks,
        offsite=offsite,
        copilot=copilot_rows(matches, robots),
        plan=plan,
        changes=changes,
        notes=notes,
    )
    (folder / "build.json").write_text(result.model_dump_json(), encoding="utf-8")
    path = store.workbook(project_id, import_id)
    write_xlsx(path, geo_book([*geo_tables(analysis), *build_tables(result, analysis)]))
    eta_book(projects.root).record("geo_build", time.monotonic() - started, max(len(prompts), 1))
    return result, path


def _t(
    name: str,
    rows: list[dict[str, Cell]],
    wrap: set[str] | None = None,
    widths: dict[str, float] | None = None,
) -> Table:
    return Table(
        name=name,
        columns=list(rows[0]) if rows else ["(none)"],
        rows=rows,
        wrap_columns=frozenset(wrap or set()),
        widths=widths or {},
    )


def build_tables(result: BuildResult, analysis: Analysis) -> list[Table]:
    """The sheets of steps 2-6, after the step-1 sheets."""
    by_prompt = {m.prompt: m for m in result.matches}
    by_row = {r.row_id: r for r in analysis.rows}
    action_of: dict[tuple[str, str], str] = {}
    for a in result.actions:
        for p in a.prompts:
            action_of.setdefault((a.type, p), a.action_id)
    plan_rows: list[dict[str, Cell]] = [
        {
            "Action": a.action_id,
            "Priority (0-100)": a.priority,
            "Type": a.type,
            "What to do": a.title,
            "Target page": a.target_url,
            "Topic": a.topic,
            "Prompts": len(a.prompts),
            "Rows": a.rows,
            "Platforms": ", ".join(a.platforms),
            "Why": "\n".join(a.causes[:4]),
            "Also": "\n".join(a.details[:6]),
            "Winning pages read": "\n".join(a.competitor_urls[:3]),
            "Brief": next((b.file for b in result.briefs if b.action_id == a.action_id), ""),
            **{f"Factor: {k}": v for k, v in a.factors.items()},
            "Owner": "",
            "Status": "proposed",
        }
        for a in result.actions
    ]
    cause_rows: list[dict[str, Cell]] = []
    for d in result.diagnoses:
        r = by_row.get(d.row_id)
        if r is None:
            continue
        m = by_prompt.get(r.prompt)
        cause_rows.append(
            {
                "Topic": r.topic,
                "Prompt": r.prompt,
                "Platform": r.platform,
                "State": STATE_WORDS[r.state],
                "Cause": d.cause_words,
                "Action type": d.action_type,
                "Action": "" if d.held_back else action_of.get((d.action_type, r.prompt), ""),
                "Held back (holdout)": "yes" if d.held_back else "no",
                "Matched client page": m.best.url if m and m.best else "",
                "Relevance": (
                    m.best.relevance
                    if m and m.best and m.best.relevance is not None
                    else (m.best.score if m and m.best else "")
                ),
                "Answer in first third": ""
                if not (m and m.best and m.best.early is not None)
                else ("yes" if m.best.early else "no"),
                "Best position for its searches": m.best_position
                if m and m.best_position is not None
                else "",
                "Searches found": ", ".join(q.query for q in (m.queries if m else [])[:5]),
                "Demand": m.demand if m else 0,
                "Other causes": "\n".join(d.also[:5]),
                "Score": d.score,
            }
        )
    passage_rows: list[dict[str, Cell]] = [
        {
            "Action": p.action_id,
            "Prompt": p.prompt,
            "Winning page": p.url,
            "Kind": p.kind,
            "Title": p.title,
            "Answer position (0 = top)": p.position_share if p.position_share is not None else "",
            "Figures": p.figures,
            "Question headings": p.question_headings,
            "Words": p.words,
            "Brands named": ", ".join(p.names),
            "Passage (theirs: never copy)": p.passage,
            "Could not read": p.error,
        }
        for p in result.passages
    ]
    brief_rows: list[dict[str, Cell]] = [
        {"Action": b.action_id, "Brief file": b.file, "Words": b.words, "Draft run": b.draft_run}
        for b in result.briefs
    ]
    offsite: list[dict[str, Cell]] = [
        {
            "Source": o.domain,
            "Kind": o.kind,
            "Citations": o.citations,
            "Rows": o.rows,
            "Rows where the client is absent": o.rows_client_absent,
            "Competitors it names": ", ".join(o.competitors_named),
            "Domain Rating (Ahrefs)": o.domain_rating if o.domain_rating is not None else "",
            "Links to (Ahrefs)": ", ".join(o.links_to),
            "Mentions the client (media reports)": o.mentions_client,
            "Topics": ", ".join(o.topics),
            "Platforms": ", ".join(o.platforms),
            "Most cited pages": "\n".join(o.top_urls),
            "Angle": o.angle,
        }
        for o in result.offsite
    ]
    robots: list[dict[str, Cell]] = [
        {
            "Domain": r.domain,
            "Crawler": r.bot,
            "Used by": r.used_by,
            "Allowed": "yes" if r.allowed else ("no" if r.allowed is False else "unknown"),
            "What blocking it does": r.effect,
            "Note": r.note,
        }
        for r in result.robots
    ]
    urls: list[dict[str, Cell]] = [
        {
            "Cited client address": c.url,
            "Citations": c.citations,
            "HTTP status": c.status if c.status is not None else "",
            "Ends at": c.final_url,
            "Broken": "yes" if c.broken else "no",
            "Redirected": "yes" if c.redirected else "no",
            "Error": c.error,
        }
        for c in result.url_checks
    ]
    notes: list[dict[str, Cell]] = [{"Note": n} for n in result.notes] or [
        {"Note": "nothing missing"}
    ]
    return [
        _t(
            "Action plan",
            plan_rows,
            {"What to do", "Why", "Also", "Winning pages read"},
            {"What to do": 60, "Why": 60, "Also": 60, "Target page": 50},
        ),
        _t(
            "Cause per row",
            cause_rows,
            {"Prompt", "Cause", "Other causes"},
            {"Prompt": 50, "Cause": 60, "Matched client page": 50},
        ),
        _t(
            "Winning pages",
            passage_rows,
            {"Passage (theirs: never copy)"},
            {"Winning page": 50, "Passage (theirs: never copy)": 90},
        ),
        _t("Briefs", brief_rows),
        _t(
            "Off-site",
            offsite,
            {"Angle", "Most cited pages"},
            {"Source": 28, "Angle": 60, "Most cited pages": 60},
        ),
        _t(
            "AI crawlers (robots.txt)",
            robots,
            {"What blocking it does"},
            {"What blocking it does": 60},
        ),
        _t("Cited client addresses", urls, set(), {"Cited client address": 70, "Ends at": 60}),
        _t("Copilot readiness", list(result.copilot), {"Problems"}, {"Page": 60}),
        _t(
            "Measurement plan",
            list(result.plan),
            {"Prompt"},
            {"Prompt": 60, "Matched client page": 50},
        ),
        _t("Changes since last report", list(result.changes), {"Prompt"}, {"Prompt": 60}),
        _t("Build notes", notes, {"Note"}, {"Note": 120}),
    ]


# -- running in the background ------------------------------------------------------------

_RUNNING: dict[str, threading.Thread] = {}
_GUARD = threading.Lock()


def _status_path(projects: ProjectStore, project_id: str) -> Path:
    from src.modules.geo.service import geo_store

    return geo_store(projects).folder(project_id) / "build-status.json"


def _write_status(projects: ProjectStore, project_id: str, status: BuildStatus) -> None:
    from src.modules.geo.store import write_atomic

    write_atomic(_status_path(projects, project_id), status.model_dump_json())


def build_status(projects: ProjectStore, project_id: str) -> BuildStatus:
    """The latest background build's state."""
    from src.modules.geo.store import read_text_retry

    text = read_text_retry(_status_path(projects, project_id))
    if text is None:
        return BuildStatus(state="idle")
    status = BuildStatus.model_validate(json.loads(text))
    with _GUARD:
        alive = project_id in _RUNNING and _RUNNING[project_id].is_alive()
    if status.state == "running" and not alive:
        status = status.model_copy(
            update={"state": "failed", "message": "the build stopped (the app restarted)"}
        )
    return status


def start_build(
    projects: ProjectStore, access: KnowledgeAccess | None, project_id: str, import_id: str
) -> BuildStatus:
    """Start the full build in the background (one per project at a time)."""
    from src.core.eta import eta_book

    with _GUARD:
        running = _RUNNING.get(project_id)
        if running is not None and running.is_alive():
            raise ValueError("A GEO build of this project is already running.")
        rows = 0
        try:
            from src.modules.geo.service import geo_store

            rows = len({r.prompt for r in geo_store(projects).load(project_id, import_id).rows})
        except (KeyError, ValueError):
            pass
        eta = eta_book(projects.root).estimate("geo_build", max(rows, 1)).seconds
        status = BuildStatus(
            state="running",
            import_id=import_id,
            started_at=datetime.now(UTC),
            step="starting",
            eta_seconds=round(eta),
        )
        _write_status(projects, project_id, status)

        def run() -> None:
            def say(step: str) -> None:
                _write_status(projects, project_id, status.model_copy(update={"step": step}))

            try:
                result, _path = full_build(projects, access, project_id, import_id, progress=say)
                _write_status(
                    projects,
                    project_id,
                    status.model_copy(
                        update={
                            "state": "done",
                            "finished_at": datetime.now(UTC),
                            "step": "done",
                            "message": (
                                f"{len(result.actions)} actions, {len(result.briefs)} briefs"
                            ),
                        }
                    ),
                )
            except Exception as exc:  # noqa: BLE001 - a failed build is reported, never raised
                _write_status(
                    projects,
                    project_id,
                    status.model_copy(
                        update={
                            "state": "failed",
                            "finished_at": datetime.now(UTC),
                            "message": f"{type(exc).__name__}: {str(exc)[:300]}",
                        }
                    ),
                )

        thread = threading.Thread(target=run, name=f"geo-build-{project_id}", daemon=True)
        _RUNNING[project_id] = thread
        thread.start()
    return status
