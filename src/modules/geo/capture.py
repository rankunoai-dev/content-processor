"""Step 7 (RFC 0008): capturing AI answers in the app, as a backup to the uploaded tracker.

Through Bright Data's Web Scraper API: one dataset per surface (ChatGPT, Google AI Mode,
Google AI Overview, Copilot, Perplexity, Gemini), set by the operator
(`CP_BRIGHTDATA_DATASET_*`). Each prompt is asked `CP_GEO_CAPTURE_RUNS` times per surface,
in the setup's country, in fresh sessions; every answer's raw record is kept; the
answers become tracker rows (`method = captured_ui`) and an import like an uploaded
report, so the rest of the module reads them the same way.

The decision of 1 December 2026 applies: chatgpt.com is captured as users see it
(Bright Data's ChatGPT scraper), which conflicts with OpenAI's terms against automated
extraction; the product owner accepted that risk. Every call is capped (`paid.py`).
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import httpx
from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.geo.importer import domain_of, normalise_url
from src.modules.geo.models import CitedUrl, TrackerImport, TrackerRow
from src.modules.geo.paid import (
    GeoBudget,
    GeoPaidError,
    address_refusal,
    brightdata_client,
    post_json,
)

__all__ = [
    "SURFACES",
    "CaptureEstimate",
    "CaptureStatus",
    "answer_of",
    "capture_status",
    "estimate",
    "run_capture",
    "start_capture",
]

# platform -> (settings field of its dataset id, the address the dataset is asked)
SURFACES: Final[dict[str, tuple[str, str]]] = {
    "ChatGPT Search": ("cp_brightdata_dataset_chatgpt", "https://chatgpt.com/"),
    "Google AI Mode": ("cp_brightdata_dataset_ai_mode", "https://google.com/aimode"),
    "Google AI Overview": ("cp_brightdata_dataset_ai_overview", "https://www.google.com/"),
    "Copilot": ("cp_brightdata_dataset_copilot", "https://copilot.microsoft.com/"),
    "Perplexity": ("cp_brightdata_dataset_perplexity", "https://www.perplexity.ai/"),
    "Gemini": ("cp_brightdata_dataset_gemini", "https://gemini.google.com/"),
}
_TEXT_KEYS: Final = (
    "answer_text",
    "answer_text_markdown",
    "answer",
    "response",
    "response_text",
    "text",
    "ai_overview_text",
)
_CITE_KEYS: Final = (
    "citations",
    "sources",
    "links_attached",
    "references",
    "search_sources",
    "ai_overview_sources",
)
_POLL_S: Final = 5.0


class CaptureEstimate(StrictModel):
    """What a capture would ask and cost, and why it may not start."""

    prompts: int
    platforms: list[str]
    runs: int
    answers: int
    worst_case_usd: float
    refused: str = ""
    missing_datasets: list[str] = Field(default_factory=list)


class CaptureStatus(StrictModel):
    """A background capture's state."""

    state: str = "idle"
    started_at: datetime | None = None
    finished_at: datetime | None = None
    done: int = 0
    total: int = 0
    spent_usd: float = 0.0
    import_id: str = ""
    message: str = ""
    eta_seconds: float | None = None


def _token() -> str:
    from src.core.config import get_settings

    s = get_settings()
    return s.brightdata_api_token.get_secret_value() if s.brightdata_api_token else ""


def estimate(
    prompts: Sequence[str], platforms: Sequence[str], runs: int | None = None
) -> CaptureEstimate:
    """The capture's size and worst-case price, and whether it may start."""
    from src.core.config import get_settings

    s = get_settings()
    n = runs or s.cp_geo_capture_runs
    wanted = [p for p in platforms if p in SURFACES]
    missing = [p for p in wanted if not getattr(s, SURFACES[p][0])]
    answers = len(prompts) * len(wanted) * n
    worst = round(answers * s.cp_geo_capture_usd_per_answer, 2)
    refused = ""
    if not s.cp_geo_capture_enabled:
        refused = "capture is switched off (CP_GEO_CAPTURE_ENABLED=false)"
    elif not _token():
        refused = "BRIGHTDATA_API_TOKEN is not set in .env"
    elif s.cp_geo_capture_monthly_cap_usd <= 0:
        refused = "no monthly cap is set (CP_GEO_CAPTURE_MONTHLY_CAP_USD=0 means unset)"
    elif address_refusal(s.cp_brightdata_api_base):
        refused = str(address_refusal(s.cp_brightdata_api_base))
    elif not wanted:
        refused = "none of the chosen platforms can be captured"
    elif missing:
        refused = "no Bright Data dataset is set for " + ", ".join(missing)
    elif worst > s.cp_geo_capture_run_cap_usd:
        refused = (
            f"the capture could cost up to {worst:.2f} USD, above the run cap of "
            f"{s.cp_geo_capture_run_cap_usd:.2f} USD (CP_GEO_CAPTURE_RUN_CAP_USD)"
        )
    elif not prompts:
        refused = "no prompts to capture"
    return CaptureEstimate(
        prompts=len(prompts),
        platforms=wanted,
        runs=n,
        answers=answers,
        worst_case_usd=worst,
        refused=refused,
        missing_datasets=missing,
    )


def answer_of(record: dict[str, Any]) -> tuple[str, list[CitedUrl]]:
    """The answer text and cited sources of one Bright Data record (field names vary)."""
    text = next((str(record[k]) for k in _TEXT_KEYS if record.get(k)), "")
    cites: list[CitedUrl] = []
    seen: set[str] = set()
    for key in _CITE_KEYS:
        for item in record.get(key) or []:
            url = (
                item
                if isinstance(item, str)
                else (
                    item.get("url") or item.get("link") or item.get("href")
                    if isinstance(item, dict)
                    else None
                )
            )
            if not url or not str(url).startswith("http"):
                continue
            u = normalise_url(str(url))
            if u in seen:
                continue
            seen.add(u)
            cites.append(CitedUrl(url=u, domain=domain_of(u), position=len(cites) + 1))
    return text, cites


def _ask(
    client: httpx.Client,
    base: str,
    token: str,
    dataset: str,
    body: list[dict[str, Any]],
    timeout: float,
) -> list[dict[str, Any]]:
    """One scrape request; follows a snapshot when Bright Data answers asynchronously."""
    url = f"{base}/datasets/v3/scrape?dataset_id={dataset}&format=json&include_errors=true"
    response = post_json(client, url, token, body)
    if response.status_code >= 400:
        raise GeoPaidError(f"Bright Data answered {response.status_code}: {response.text[:200]}")
    data: Any = response.json()
    if isinstance(data, dict) and data.get("snapshot_id"):
        snapshot = str(data["snapshot_id"])
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            time.sleep(_POLL_S)
            got = client.get(
                f"{base}/datasets/v3/snapshot/{snapshot}?format=json",
                headers={"Authorization": f"Bearer {token}"},
            )
            if got.status_code == 200:
                data = got.json()
                break
            if got.status_code not in (202, 404):
                raise GeoPaidError(f"Bright Data snapshot answered {got.status_code}")
        else:
            raise GeoPaidError(f"Bright Data did not finish within {timeout:.0f} s")
    if isinstance(data, dict):
        data = [data]
    return [d for d in data if isinstance(d, dict)]


def run_capture(
    project_id: str,
    prompts: Sequence[tuple[str, str]],
    platforms: Sequence[str],
    *,
    country: str,
    raw_folder: Path,
    budget: GeoBudget,
    runs: int | None = None,
    client: httpx.Client | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> TrackerImport:
    """Ask every prompt on every platform `runs` times; the answers as a tracker import."""
    from src.core.config import get_settings

    s = get_settings()
    n = runs or s.cp_geo_capture_runs
    token = _token()
    base = s.cp_brightdata_api_base.rstrip("/")
    cents = max(1, round(s.cp_geo_capture_usd_per_answer * 100))
    raw_folder.mkdir(parents=True, exist_ok=True)
    rows: list[TrackerRow] = []
    warnings: list[str] = []
    total = len(prompts) * len(platforms) * n
    done = 0
    own = client or brightdata_client(s.cp_geo_capture_timeout_s)
    try:
        for platform in platforms:
            dataset = getattr(s, SURFACES[platform][0])
            entry = SURFACES[platform][1]
            for prompt, topic in prompts:
                answers: list[str] = []
                citations: list[list[CitedUrl]] = []
                for run in range(n):
                    body = [
                        {
                            "url": entry,
                            "prompt": prompt,
                            **({"country": country.upper()} if country else {}),
                        }
                    ]
                    budget.reserve(f"capture {platform}", cents)
                    try:
                        records = _ask(own, base, token, dataset, body, s.cp_geo_capture_timeout_s)
                    except GeoPaidError as exc:
                        budget.release()
                        warnings.append(f"{platform}, '{prompt[:60]}', run {run + 1}: {exc}")
                        done += 1
                        continue
                    budget.charge(f"capture {platform}", prompt, cents)
                    digest = hashlib.sha256(f"{platform}|{prompt}|{run}".encode()).hexdigest()[:12]
                    (raw_folder / f"{digest}.json").write_text(
                        json.dumps(records, ensure_ascii=False), encoding="utf-8"
                    )
                    text, cites = answer_of(records[0]) if records else ("", [])
                    answers.append(text)
                    citations.append(cites)
                    done += 1
                    if progress:
                        progress(done, total)
                if not answers:
                    continue
                sets = [{c.url for c in run_cites} for run_cites in citations if run_cites]
                both = sorted(set.intersection(*sets)) if sets else []
                union = set().union(*sets) if sets else set()
                rows.append(
                    TrackerRow(
                        row_id="tr-"
                        + hashlib.sha256(f"{prompt}\x1f{platform}".encode()).hexdigest()[:14],
                        topic=topic,
                        prompt=prompt,
                        platform=platform,
                        runs=len(answers),
                        citations=citations,
                        both_runs=both,
                        overlap_pct=round(100 * len(both) / len(union), 1) if union else None,
                        answers=answers,
                        method="captured_ui",
                    )
                )
    finally:
        budget.release()
        if client is None:
            own.close()
    moment = datetime.now(UTC)
    return TrackerImport(
        import_id=f"geo-{moment:%Y%m%d-%H%M%S}-{moment.microsecond // 1000:03d}",
        project_id=project_id,
        created_at=moment,
        file_name=f"capture through Bright Data ({', '.join(platforms)}, {n} runs)",
        layout="captured in the app",
        rows=rows,
        warnings=warnings,
    )


# -- in the background --------------------------------------------------------------------

_RUNNING: dict[str, threading.Thread] = {}
_GUARD = threading.Lock()


def _status_path(root: Path, project_id: str) -> Path:
    return root / project_id / "capture-status.json"


def capture_status(root: Path, project_id: str) -> CaptureStatus:
    """The latest capture's state (`root` is `<app data>/geo`)."""
    from src.modules.geo.store import read_text_retry

    text = read_text_retry(_status_path(root, project_id))
    if text is None:
        return CaptureStatus()
    status = CaptureStatus.model_validate_json(text)
    with _GUARD:
        alive = project_id in _RUNNING and _RUNNING[project_id].is_alive()
    if status.state == "running" and not alive:
        status = status.model_copy(
            update={"state": "failed", "message": "the capture stopped (the app restarted)"}
        )
    return status


def _write(root: Path, project_id: str, status: CaptureStatus) -> None:
    from src.modules.geo.store import write_atomic

    write_atomic(_status_path(root, project_id), status.model_dump_json())


def start_capture(
    projects: Any,
    project_id: str,
    prompts: Sequence[tuple[str, str]],
    platforms: Sequence[str],
    *,
    country: str,
    runs: int | None = None,
    on_done: Callable[[TrackerImport], None] | None = None,
) -> CaptureStatus:
    """Start a capture in the background; raises `ValueError` when it may not start."""
    from src.core.config import get_settings
    from src.core.eta import eta_book

    s = get_settings()
    est = estimate([p for p, _ in prompts], platforms, runs)
    if est.refused:
        raise ValueError(est.refused)
    root = Path(str(projects.root)) / "geo"
    budget = GeoBudget(
        root,
        monthly_usd=s.cp_geo_capture_monthly_cap_usd,
        job_usd=s.cp_geo_capture_run_cap_usd,
        project_id=project_id,
    )
    refusal = budget.refusal()
    if refusal:
        raise ValueError(refusal)
    with _GUARD:
        running = _RUNNING.get(project_id)
        if running is not None and running.is_alive():
            raise ValueError("A capture for this project is already running.")
        status = CaptureStatus(
            state="running",
            started_at=datetime.now(UTC),
            total=est.answers,
            eta_seconds=round(eta_book(projects.root).estimate("geo_capture", est.answers).seconds),
        )
        _write(root, project_id, status)
        started = time.monotonic()

        def work() -> None:
            nonlocal status
            try:
                raw = root / project_id / "captures" / datetime.now(UTC).strftime("%Y%m%d-%H%M%S")

                def tick(done: int, total: int) -> None:
                    _write(
                        root,
                        project_id,
                        status.model_copy(
                            update={"done": done, "total": total, "spent_usd": budget.spent / 100}
                        ),
                    )

                imported = run_capture(
                    project_id,
                    prompts,
                    est.platforms,
                    country=country,
                    raw_folder=raw,
                    budget=budget,
                    runs=runs,
                    progress=tick,
                )
                if on_done is not None:
                    on_done(imported)
                eta_book(projects.root).record(
                    "geo_capture", time.monotonic() - started, max(est.answers, 1)
                )
                status = status.model_copy(
                    update={
                        "state": "done", "finished_at": datetime.now(UTC), "done": est.answers,
                        "spent_usd": budget.spent / 100, "import_id": imported.import_id,
                        "message": f"{len(imported.rows)} prompt x platform rows captured"
                        + (
                            f"; {len(imported.warnings)} answer(s) failed"
                            if imported.warnings
                            else ""
                        ),
                    }
                )  # fmt: skip
            except Exception as exc:  # noqa: BLE001 - a failed capture is reported, never raised
                status = status.model_copy(
                    update={
                        "state": "failed",
                        "finished_at": datetime.now(UTC),
                        "message": f"{type(exc).__name__}: {str(exc)[:300]}",
                    }
                )
            _write(root, project_id, status)

        thread = threading.Thread(target=work, name=f"geo-capture-{project_id}", daemon=True)
        _RUNNING[project_id] = thread
        thread.start()
    return status
