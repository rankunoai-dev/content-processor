"""Persistence for jobs, findings, recommendations, decisions, deliverables, QA runs and
model calls. SQLAlchemy; the engine comes from DATABASE_URL (default: a local SQLite file).
Point DATABASE_URL at PostgreSQL to move — the models are plain SQLAlchemy with JSON
columns and need no change.

    python -m coie.db init            create the tables
    python -m coie.db import-jobs     load the JSON job folders under out/jobs/ (one-off)
    python -m coie.db stats
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from .paths import APP_DIR
ROOT = APP_DIR
# platform: no .env is read here; settings come from the platform's environment

DATABASE_URL = os.getenv("COIE_DATABASE_URL", f"sqlite:///{(ROOT / 'out' / 'coie.db').as_posix()}")
_is_sqlite = DATABASE_URL.startswith("sqlite")
if _is_sqlite:
    Path(DATABASE_URL.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(DATABASE_URL, future=True, connect_args={"check_same_thread": False} if _is_sqlite else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    client: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    page_type: Mapped[str] = mapped_column(String(20), default="other")
    request: Mapped[dict] = mapped_column(JSON)
    page: Mapped[dict] = mapped_column(JSON)
    conflicts: Mapped[dict] = mapped_column(JSON)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    module_runs: Mapped[list["ModuleRun"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    findings: Mapped[list["Finding"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    recommendations: Mapped[list["Recommendation"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    decisions: Mapped[list["Decision"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    deliverables: Mapped[list["Deliverable"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    qa_runs: Mapped[list["QaRun"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    llm_calls: Mapped[list["LlmCall"]] = relationship(back_populates="job", cascade="all, delete-orphan")


class ModuleRun(Base):
    __tablename__ = "module_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    module: Mapped[str] = mapped_column(String(12))
    payload: Mapped[dict] = mapped_column(JSON)        # full ModuleResult, for fidelity
    llm_ran: Mapped[bool] = mapped_column(Boolean, default=False)
    job: Mapped[Job] = relationship(back_populates="module_runs")


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    module: Mapped[str] = mapped_column(String(12), index=True)
    rule_id: Mapped[str] = mapped_column(String(20), index=True)
    passed: Mapped[bool] = mapped_column(Boolean)
    severity: Mapped[str] = mapped_column(String(12))
    message: Mapped[str] = mapped_column(Text)
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    measured: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="deterministic")
    job: Mapped[Job] = relationship(back_populates="findings")


class Recommendation(Base):
    """The Conflict Engine's resolved recommendations — the ones people decide on."""
    __tablename__ = "recommendations"
    __table_args__ = (UniqueConstraint("job_id", "rec_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    rec_id: Mapped[str] = mapped_column(String(20))
    module: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(20))
    needs_client_input: Mapped[bool] = mapped_column(Boolean, default=False)
    payload: Mapped[dict] = mapped_column(JSON)
    job: Mapped[Job] = relationship(back_populates="recommendations")


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (UniqueConstraint("job_id", "rec_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    rec_id: Mapped[str] = mapped_column(String(20))
    decision: Mapped[str] = mapped_column(String(12))
    by: Mapped[str] = mapped_column(String(80), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    resolution: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    implemented: Mapped[bool] = mapped_column(Boolean, default=False)      # the Content Writer's "Done"
    implemented_by: Mapped[str] = mapped_column(String(80), default="")
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    job: Mapped[Job] = relationship(back_populates="decisions")

    def as_dict(self) -> dict:
        return {"decision": self.decision, "by": self.by, "note": self.note, "resolution": self.resolution,
                "implemented": bool(self.implemented), "implemented_by": self.implemented_by or "",
                "at": self.at.isoformat() if self.at else None}


class Deliverable(Base):
    __tablename__ = "deliverables"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    stage: Mapped[str] = mapped_column(String(12))
    path: Mapped[str] = mapped_column(Text)
    applied: Mapped[list] = mapped_column(JSON, default=list)
    skipped: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    job: Mapped[Job] = relationship(back_populates="deliverables")


class QaRun(Base):
    __tablename__ = "qa_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    document: Mapped[str] = mapped_column(String(255))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    job: Mapped[Job] = relationship(back_populates="qa_runs")


class LlmCall(Base):
    __tablename__ = "llm_calls"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[Optional[str]] = mapped_column(ForeignKey("jobs.id"), index=True, nullable=True)
    module: Mapped[str] = mapped_column(String(12))
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(80))
    ok: Mapped[bool] = mapped_column(Boolean)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cached_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    job: Mapped[Job] = relationship(back_populates="llm_calls")


class Setting(Base):
    """Runtime settings changed from the dashboard (e.g. the AI master switch)."""
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


def init_db() -> None:
    Base.metadata.create_all(engine)
    _migrate()


def _migrate() -> None:
    """Columns added after a table was first created (create_all does not alter tables)."""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    wanted = {"decisions": [("implemented", "BOOLEAN DEFAULT 0"), ("implemented_by", "VARCHAR(80) DEFAULT ''")]}
    with engine.begin() as conn:
        for table, cols in wanted.items():
            if table not in insp.get_table_names():
                continue
            have = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in cols:
                if name not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def get_setting(key: str, default=None):
    with SessionLocal() as s:
        row = s.get(Setting, key)
        return row.value.get("v", default) if row else default


def set_setting(key: str, value) -> None:
    with SessionLocal() as s:
        row = s.get(Setting, key)
        if row is None:
            s.add(Setting(key=key, value={"v": value}))
        else:
            row.value = {"v": value}
        s.commit()


# ---------------------------------------------------------------- repository

def save_job(s: Session, job_id: str, request: dict, page: dict, modules: dict[str, dict], conflicts: dict, title: Optional[str]) -> Job:
    job = Job(id=job_id, url=page["url"], title=title, client=request.get("client"), page_type=request.get("page_type", "other"),
              request=request, page=page, conflicts=conflicts, word_count=page.get("word_count_core", 0))
    s.add(job)
    for mod, res in modules.items():
        s.add(ModuleRun(job_id=job_id, module=mod, payload=res, llm_ran=res.get("llm_ran", False)))
        for f in res.get("findings", []):
            s.add(Finding(job_id=job_id, module=mod, rule_id=f["rule_id"], passed=f["passed"], severity=f["severity"],
                          message=f["message"], evidence=f.get("evidence"), measured=f.get("measured"), source=f.get("source", "deterministic")))
    for r in conflicts.get("resolved", []):
        s.add(Recommendation(job_id=job_id, rec_id=r["id"], module=r["module"], status=r.get("status", "open"),
                             needs_client_input=r.get("needs_client_input", False), payload=r))
    return job


def add_llm_calls(s: Session, job_id: Optional[str], calls: list[dict]) -> None:
    for c in calls:
        s.add(LlmCall(job_id=job_id, module=c.get("module", "?"), provider=c.get("provider", "?"), model=c.get("model", "?"),
                      ok=bool(c.get("ok")), error=c.get("error"), input_tokens=c.get("input_tokens", 0) or 0,
                      output_tokens=c.get("output_tokens", 0) or 0, cached_tokens=c.get("cached_tokens", 0) or 0,
                      latency_ms=c.get("latency_ms", 0) or 0))


def load_job(s: Session, job_id: str) -> Optional[dict]:
    job = s.get(Job, job_id)
    if job is None:
        return None
    modules = {m.module: m.payload for m in job.module_runs}
    decisions = {d.rec_id: d.as_dict() for d in job.decisions}
    calls = job.llm_calls
    return {
        "id": job.id,
        "request": job.request, "url": job.url, "title": job.title, "client": job.client, "page_type": job.page_type,
        "created_at": job.created_at.isoformat() if job.created_at else None, "word_count": job.word_count,
        "page": job.page, "modules": modules, "conflicts": job.conflicts, "decisions": decisions,
        "deliverables": [{"name": d.name, "stage": d.stage, "path": d.path, "created_at": d.created_at.isoformat()} for d in job.deliverables],
        "llm": {"calls": len(calls), "ok": sum(1 for c in calls if c.ok), "input_tokens": sum(c.input_tokens for c in calls),
                "output_tokens": sum(c.output_tokens for c in calls), "models": sorted({c.model for c in calls})},
    }


def list_jobs(s: Session) -> list[Job]:
    return list(s.scalars(select(Job).order_by(Job.created_at.desc())))


def upsert_decision(s: Session, job_id: str, rec_id: str, decision: str, by: str, note: str, resolution: Optional[str]) -> Decision:
    d = s.scalar(select(Decision).where(Decision.job_id == job_id, Decision.rec_id == rec_id))
    if d is None:
        d = Decision(job_id=job_id, rec_id=rec_id)
        s.add(d)
    d.decision, d.by, d.note, d.resolution, d.at = decision, by, note, resolution, now()
    if decision != "approve":
        d.implemented, d.implemented_by = False, ""      # only accepted items can be "done"
    return d


def set_implemented(s: Session, job_id: str, rec_id: str, done: bool, by: str) -> Optional[Decision]:
    d = s.scalar(select(Decision).where(Decision.job_id == job_id, Decision.rec_id == rec_id))
    if d is None or d.decision != "approve":
        return None
    d.implemented, d.implemented_by = done, (by if done else "")
    return d


def decisions_for(s: Session, job_id: str) -> dict[str, dict]:
    return {d.rec_id: d.as_dict() for d in s.scalars(select(Decision).where(Decision.job_id == job_id))}


def rec_ids_for(s: Session, job_id: str) -> set[str]:
    return set(s.scalars(select(Recommendation.rec_id).where(Recommendation.job_id == job_id)))


# ---------------------------------------------------------------- one-off import of the JSON job folders

def import_jobs(jobs_dir: Path) -> int:
    init_db()
    n = 0
    with SessionLocal() as s:
        for d in sorted(jobs_dir.iterdir()) if jobs_dir.exists() else []:
            if not (d / "results.json").exists() or s.get(Job, d.name):
                continue
            results = json.loads((d / "results.json").read_text(encoding="utf-8"))
            meta = json.loads((d / "job.json").read_text(encoding="utf-8")) if (d / "job.json").exists() else {}
            job = save_job(s, d.name, meta.get("request", {}), results["page"], results["modules"], results.get("conflicts", {}), meta.get("title"))
            if meta.get("created_at"):
                job.created_at = datetime.fromisoformat(meta["created_at"])
            dec = json.loads((d / "decisions.json").read_text(encoding="utf-8")) if (d / "decisions.json").exists() else {}
            for rid, v in dec.items():
                upsert_decision(s, d.name, rid, v.get("decision", "pending"), v.get("by", ""), v.get("note", ""), v.get("resolution"))
            for f in sorted((d / "deliverables").glob("*.docx")) if (d / "deliverables").exists() else []:
                s.add(Deliverable(job_id=d.name, name=f.name, stage="seo" if "_seo_" in f.name else "lc" if "_lc_" in f.name else "authoring", path=str(f)))
            n += 1
        s.commit()
    return n


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "init"
    if cmd == "init":
        init_db(); print(f"tables ready at {DATABASE_URL}")
    elif cmd == "import-jobs":
        print(f"imported {import_jobs(ROOT / 'out' / 'jobs')} job(s) into {DATABASE_URL}")
    elif cmd == "stats":
        init_db()
        with SessionLocal() as s:
            for t in (Job, Finding, Recommendation, Decision, Deliverable, QaRun, LlmCall):
                print(f"{t.__tablename__:16} {s.scalar(select(func.count()).select_from(t))}")
    else:
        print(__doc__); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
