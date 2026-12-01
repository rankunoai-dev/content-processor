"""The COIE engine inside the platform: one call audits one page's stored HTML.

The engine (`coie/`, vendored from the content-auditor project) is set up before its first
import: it writes under `<app data>/content_auditor` (never the source tree), keeps its own
SQLite file there (never the platform's `DATABASE_URL`), looks for client rule layers in
the profiles folder first, never calls a model (rule-based checks only), and opens
reference links only when an audit asks, each host checked against private networks.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Final

__all__ = [
    "DEFAULT_PROFILE",
    "audit_html",
    "clients_dir",
    "data_dir",
    "projects_dir",
    "rule_count",
    "setup",
]

DEFAULT_PROFILE: Final = "default"
_LOCK = threading.Lock()
_READY: list[Path] = []
DOCUMENT_ONLY: Final = frozenset({"META-010", "META-011"})
"""Rules about the Word brief template (its empty Suggested title/description fields): a
web page has no such fields, so they are left out of page audits."""


def data_dir() -> Path:
    """`<app data>/content_auditor`."""
    from src.core.config import get_settings

    return Path(str(get_settings().cp_app_data_root)) / "content_auditor"


def clients_dir() -> Path:
    """Where imported profiles' rule layers are written."""
    return data_dir() / "rules" / "clients"


def projects_dir() -> Path:
    """Where project guidelines' rule layers are written (one file per guideline)."""
    return data_dir() / "rules" / "projects"


def setup() -> None:
    """Point the engine at the platform's folders (once, before its first import)."""
    with _LOCK:
        clients_dir().mkdir(parents=True, exist_ok=True)
        # read on every lookup, so it follows the current settings
        os.environ["COIE_CLIENTS_DIR"] = str(clients_dir())
        if _READY:
            return
        root = data_dir()
        os.environ["COIE_APP_DIR"] = str(root)
        os.environ.setdefault("COIE_DATABASE_URL", f"sqlite:///{(root / 'coie.db').as_posix()}")
        _READY.append(root)


def rule_count(client_layer: str | None, project_layer: Path | None = None) -> int:
    """Rules active for a profile (the rulebook, its client layer, a project layer)."""
    setup()
    from src.modules.content_auditor.coie.rules.loader import all_rules

    project = project_layer if project_layer is not None and project_layer.exists() else None
    return len(all_rules(client_layer, [], project))


def _plain(value: Any) -> Any:
    return value.model_dump(mode="json") if hasattr(value, "model_dump") else value


def audit_html(
    html: str,
    url: str,
    *,
    client_layer: str | None,
    project_layer: Path | None = None,
    primary_keyword: str | None = None,
    secondary_keywords: list[str] | None = None,
    page_type: str = "other",
    check_links: bool = False,
) -> dict[str, Any]:
    """Every rule-based check on one page: findings, reconciled recommendations, skips."""
    setup()
    from src.modules.content_auditor.coie import module0, module7, run
    from src.modules.content_auditor.coie.conflicts import resolve
    from src.modules.content_auditor.coie.models import JobInput

    module7.LINK_CHECKS = check_links
    page = module0.build(html, url, source="live", page_type=page_type)
    job = JobInput(
        primary_keyword=primary_keyword or page.primary_keyword,
        secondary_keywords=list(secondary_keywords or page.secondary_keywords or []),
        prompts=[],
        client=client_layer,
        project=project_layer,
    )
    results = {name: fn(page, job, llm=False) for name, fn in run.MODULES.items()}
    report = resolve(results, job, page)
    findings = [
        _plain(f) for r in results.values() for f in r.findings if f.rule_id not in DOCUMENT_ONLY
    ]
    skipped = [f"{name}: {s}" for name, r in results.items() for s in r.skipped]
    skipped.append("META-010, META-011: about the Word brief template, not checked on web pages")
    recs = [r for r in report.resolved if not set(r.rule_ids) <= DOCUMENT_ONLY]
    h1 = next((h.text for h in page.headers if h.level == 1), None)
    return {
        "title": page.meta_title or h1,
        "words": int(page.word_count_core or 0),
        "findings": findings,
        "recs": [_plain(r) for r in recs],
        "skipped": [s for s in skipped if "llm_judgment" not in s],
    }
