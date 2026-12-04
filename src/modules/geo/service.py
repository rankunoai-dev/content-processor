"""The GEO module's operations: the setup form, tracker imports and their workbook."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.modules.content_processor.export.tabular import write_xlsx
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.geo.analysis import STATE_WORDS, Analysis, analyse
from src.modules.geo.importer import read_tracker
from src.modules.geo.models import Competitor, GeoSetup, TrackerImport
from src.modules.geo.report import KIND_WORDS, geo_book, geo_tables
from src.modules.geo.store import GeoStore

__all__ = [
    "GeoSummary",
    "build_report",
    "draft_setup",
    "geo_store",
    "import_tracker",
    "save_setup",
    "setup_for",
    "summary_of",
]


def geo_store(projects: ProjectStore) -> GeoStore:
    """The store under `<app data>/geo`."""
    return GeoStore(Path(str(projects.root)) / "geo")


def draft_setup(projects: ProjectStore, project_id: str) -> GeoSetup:
    """A setup prefilled from the project: the client's name and websites, its competitors."""
    project = projects.get(project_id)
    owned = [d for s in project.sites if s.role == "client" for d in s.domains]
    competitors = [
        Competitor(name=s.name, domains=list(s.domains))
        for s in project.sites
        if s.role == "competitor"
    ]
    return GeoSetup(
        project_id=project_id,
        brand_names=[project.client_name],
        owned_domains=owned or [project.client_name.lower().replace(" ", "") + ".com"],
        competitors=competitors,
        saved=False,
    )


def setup_for(projects: ProjectStore, project_id: str) -> GeoSetup:
    """The saved setup, else the draft from the project."""
    saved = geo_store(projects).setup(project_id)
    return saved if saved is not None else draft_setup(projects, project_id)


def save_setup(projects: ProjectStore, setup: GeoSetup, *, by: str = "") -> GeoSetup:
    """Check and keep the setup form; raises `ValueError` listing every problem."""
    projects.get(setup.project_id)
    problems = setup.problems()
    if problems:
        raise ValueError("; ".join(problems))
    kept = setup.model_copy(
        update={"saved": True, "updated_at": datetime.now(UTC), "updated_by": by}
    )
    return geo_store(projects).save_setup(kept)


def build_report(projects: ProjectStore, imported: TrackerImport) -> tuple[Analysis, Path]:
    """Read the import with the project's setup and write its workbook."""
    setup = setup_for(projects, imported.project_id)
    analysis = analyse(imported, setup)
    path = geo_store(projects).workbook(imported.project_id, imported.import_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_xlsx(path, geo_book(geo_tables(analysis)))
    return analysis, path


def import_tracker(
    projects: ProjectStore,
    project_id: str,
    file_name: str,
    data: bytes,
    *,
    mapping: Mapping[str, str] | None = None,
    by: str = "",
) -> tuple[Analysis, Path]:
    """Read a tracker report, keep it, and build its workbook; raises `TrackerImportError`."""
    projects.get(project_id)
    imported = read_tracker(project_id, file_name, data, mapping=mapping, created_by=by)
    geo_store(projects).save_import(imported, data)
    return build_report(projects, imported)


@dataclass(frozen=True)
class GeoSummary:
    """What the app shows of one import."""

    import_id: str
    file_name: str
    created_at: str
    layout: str
    prompts: int
    rows: int
    states: dict[str, int]
    rates: dict[str, float]
    platforms: list[dict[str, object]]
    suggestions: list[dict[str, object]]
    warnings: list[str]
    setup_saved: bool

    def as_dict(self) -> dict[str, object]:
        """For the API."""
        return dict(self.__dict__)


def summary_of(analysis: Analysis) -> GeoSummary:
    """The app's view of an analysis."""
    platforms: list[dict[str, object]] = []
    for name, members in analysis.by("platform").items():
        platforms.append(
            {
                "platform": name,
                "rows": len(members),
                **analysis.rates(members),
                "states": analysis.counts(members),
            }
        )
    return GeoSummary(
        import_id=analysis.imported.import_id,
        file_name=analysis.imported.file_name,
        created_at=analysis.imported.created_at.isoformat(),
        layout=analysis.imported.layout,
        prompts=len({r.prompt for r in analysis.rows}),
        rows=len(analysis.rows),
        states={STATE_WORDS[k]: v for k, v in analysis.counts().items()},
        rates=analysis.rates(analysis.rows),
        platforms=platforms,
        suggestions=[
            {
                "domain": s.domain,
                "kind": s.kind,
                "kind_words": KIND_WORDS[s.kind],
                "citations": s.citations,
                "rows": s.rows,
                "in_setup": s.in_setup,
            }
            for s in analysis.suggestions
        ],
        warnings=list(analysis.imported.warnings),
        setup_saved=analysis.setup.saved,
    )


def save_capture(projects: ProjectStore, imported: TrackerImport) -> tuple[Analysis, Path]:
    """Keep a capture as an import (its rows as the 'original') and build its workbook."""
    raw = imported.model_dump_json().encode("utf-8")
    geo_store(projects).save_import(imported.model_copy(update={"file_name": "capture.json"}), raw)
    return build_report(projects, imported)


DRAFT_CARD = "geo-answer-draft"


def start_drafts(
    projects: ProjectStore,
    runner: Any,
    submit: Any,
    project_id: str,
    action_ids: list[str],
    backend: str,
) -> list[dict[str, str]]:
    """Start one `geo-answer-draft` card run per action (context pack or Claude)."""
    from src.modules.analyst.library import card
    from src.modules.geo.build import load_build

    store = geo_store(projects)
    import_id = store.latest_id(project_id)
    if import_id is None:
        raise ValueError("No prompt-tracker report has been added yet.")
    build = load_build(projects, project_id, import_id)
    if build is None:
        raise ValueError("Build the full report first (it writes the briefs).")
    chosen = card(DRAFT_CARD)
    by_id = {a.action_id: a for a in build.actions}
    briefs = {b.action_id: b for b in build.briefs}
    started: list[dict[str, str]] = []
    for action_id in action_ids:
        action = by_id.get(action_id)
        if action is None or action_id not in briefs:
            started.append({"action": action_id, "run": "", "status": "no brief for this action"})
            continue
        inputs: dict[str, object] = {
            "project": project_id,
            "action": action_id,
            "topic": action.prompts[0][:300],
        }
        if action.target_url:
            inputs["url"] = action.target_url
        record = runner.start(chosen, inputs, backend)
        if record.status == "queued":
            submit(chosen, record)
        briefs[action_id].draft_run = record.run_id
        started.append(
            {
                "action": action_id,
                "run": record.run_id,
                "status": record.status,
                "message": record.message,
            }
        )
    build.briefs = list(briefs.values())
    folder = store.import_folder(project_id, import_id)
    (folder / "build.json").write_text(build.model_dump_json(), encoding="utf-8")
    return started


def drafts_status(projects: ProjectStore, runner: Any, project_id: str) -> list[dict[str, object]]:
    """Each brief's draft run, its state, and the compliance flags of its text."""
    from src.modules.geo.build import load_build
    from src.modules.geo.compliance import check_text

    store = geo_store(projects)
    import_id = store.latest_id(project_id)
    build = load_build(projects, project_id, import_id) if import_id else None
    if build is None:
        return []
    setup = setup_for(projects, project_id)
    out: list[dict[str, object]] = []
    for b in build.briefs:
        item: dict[str, object] = {
            "action": b.action_id,
            "brief": b.file,
            "run": b.draft_run,
            "status": "",
            "flags": [],
        }
        if b.draft_run:
            try:
                record = runner.runs.get(b.draft_run)
            except (KeyError, FileNotFoundError, ValueError):
                item["status"] = "missing"
                out.append(item)
                continue
            item["status"] = record.status
            item["backend"] = record.backend
            text_file = record.files.get("deliverable")
            if text_file:
                path = runner.runs.folder(b.draft_run) / text_file
                if path.exists():
                    flags = check_text(path.read_text(encoding="utf-8"), setup)
                    item["flags"] = [f.model_dump() for f in flags]
                    item["must_fix"] = sum(1 for f in flags if f.severity == "must fix")
        out.append(item)
    return out
