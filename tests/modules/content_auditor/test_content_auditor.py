"""Content Auditor: stored pages audited against the rulebook or an imported brand guide."""

from __future__ import annotations

import base64
import io
import time
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.core.config import get_settings
from src.integrations.evidence_store import LocalEvidenceStore
from src.modules.content_auditor.engine import audit_html
from src.modules.content_auditor.models import AuditRequest, AuditTarget
from src.modules.content_auditor.profiles import ProfileStore
from src.modules.content_auditor.repo import catalog, resolve_target
from src.modules.content_auditor.runs import AuditRunner, AuditStore, side_by_side
from src.modules.content_processor.enums import UrlBadge
from src.modules.content_processor.projects.models import RunState
from src.modules.content_processor.projects.runner import DEFAULT_TENANT, ScrapeRunner
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectStore, SiteSpec
from src.modules.content_processor.webapi.app import create_app
from tests.modules.content_processor.l5_factory import record

SAMPLE = (Path(__file__).parent / "sample_page.html").read_text(encoding="utf-8")
CLIENT = "https://www.example.com"
RIVAL = "https://www.rival.com"
WRITE = {"X-Requested-With": "content-processor"}
GUIDE = """# Brand guide
## Naming
Always write Acme with a capital A.
## Meta
Meta titles must be 60 characters or fewer.
## Headings
Never use exclamation marks in headings.
"""


@dataclass
class Env:
    root: Path
    store: ProjectStore
    project_id: str
    site_ids: dict[str, str]


def _page(title: str, h1: str) -> str:
    start, end = SAMPLE.index("<title>") + 7, SAMPLE.index("</title>")
    return (SAMPLE[:start] + title + SAMPLE[end:]).replace("<h1>", f"<h1>{h1} ", 1)


def _finish(env: Env, role: str, run_id: str, records: list[object]) -> None:
    site = env.site_ids[role]
    folder = env.store.run_dir(env.project_id, site, run_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{run_id}.records.jsonl").write_text(
        "\n".join(r.model_dump_json() for r in records) + "\n",  # type: ignore[attr-defined]
        encoding="utf-8",
    )
    moment = datetime(2026, 11, 30, tzinfo=UTC)
    env.store.save_run(
        RunState(
            run_id=run_id,
            project_id=env.project_id,
            site_id=site,
            status="finished",
            created_at=moment,
            finished_at=moment,
            started_by="test",
            url_count=len(records),
            batch_size=25,
            batches_total=1,
        )
    )


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    monkeypatch.setenv("CP_APP_DATA_ROOT", str(tmp_path / "app_data"))
    monkeypatch.setenv("CP_EVIDENCE_ROOT", str(tmp_path / "evidence"))
    get_settings.cache_clear()
    store = ProjectStore(tmp_path / "app_data")
    project = store.create(
        name="Audit project",
        owner_name="Tester",
        client_name="Example",
        password="password-123",
        client_site=SiteSpec(name="Example", website=CLIENT),
        competitors=[SiteSpec(name="Rival", website=RIVAL)],
    )
    e = Env(tmp_path, store, project.project_id, {s.role: s.site_id for s in project.sites})
    evidence = LocalEvidenceStore(tmp_path / "evidence", DEFAULT_TENANT)

    def html(url: str, body: str, **kw: object) -> object:
        ref = evidence.put(body.encode("utf-8"), "text/html")
        return record(url).model_copy(
            update={"sniffed_mime": "text/html", "payload_sha256": ref.sha256, **kw}
        )

    _finish(
        e,
        "client",
        "c1",
        [
            html(CLIENT + "/term", _page("Term life | Example", "Term life")),
            html(CLIENT + "/whole", _page("Whole life | Example", "Whole life")),
            html(CLIENT + "/blocked", "<html>blocked</html>", badge=UrlBadge.BLOCKED),
            record(CLIENT + "/logo.png").model_copy(update={"sniffed_mime": "image/png"}),
            record(CLIENT + "/lost").model_copy(
                update={"sniffed_mime": "text/html", "payload_sha256": "0" * 64}
            ),
        ],
    )
    _finish(e, "competitor", "r1", [html(RIVAL + "/term", _page("Rival term", "Rival term"))])
    yield e
    get_settings.cache_clear()


def test_engine_audits_a_page_without_models_or_outbound_requests() -> None:
    found = audit_html(
        SAMPLE, "https://www.example-insurer.hk/insurance/term-life", client_layer=None
    )
    rules = {f["rule_id"] for f in found["findings"]}
    assert {"META-001", "FAQ-001"} & rules and not rules & {"META-010", "META-011"}
    assert any(not f["passed"] for f in found["findings"]) and found["recs"]
    assert any("not opened (link checks are off" in s for s in found["skipped"])
    assert found["title"] and found["words"] > 0
    from src.modules.content_auditor.coie import llm, module7

    assert llm.enabled() is False
    assert not module7._public("http://127.0.0.1/admin") and not module7._public("ftp://x.org/a")


def test_repo_lists_projects_and_finds_stored_and_missing_pages(env: Env) -> None:
    projects = catalog(env.store)
    sites = {s["name"]: s["pages"] for s in projects[0]["sites"]}
    assert sites == {"Example": 3, "Rival": 1}  # blocked and image pages are not auditable
    pages, missing = resolve_target(env.store, AuditTarget(project_id=env.project_id))
    assert {p.url for p in pages} == {
        CLIENT + "/term",
        CLIENT + "/whole",
        CLIENT + "/lost",
        RIVAL + "/term",
    }
    only = AuditTarget(project_id=env.project_id, site_ids=[env.site_ids["competitor"]])
    assert [p.url for p in resolve_target(env.store, only)[0]] == [RIVAL + "/term"]
    asked = AuditTarget(
        project_id=env.project_id,
        urls=[CLIENT + "/term/", CLIENT + "/new-page", "https://other.org/x", "not a url"],
    )
    pages, missing = resolve_target(env.store, asked)
    assert [p.url for p in pages] == [CLIENT + "/term"]  # trailing slash: the same page
    by = {m.url: m for m in missing}
    assert by[CLIENT + "/new-page"].reason == "not scraped in this project yet"
    assert by[CLIENT + "/new-page"].site_id == env.site_ids["client"]
    assert "add it as a website first" in by["https://other.org/x"].reason
    assert by["not a url"].reason == "not a web address"
    anywhere = resolve_target(env.store, AuditTarget(urls=[RIVAL + "/term"]))
    assert [p.website for p in anywhere[0]] == ["rival.com"]
    with pytest.raises(ValueError, match="no project"):
        resolve_target(env.store, AuditTarget(project_id="nope"))


def test_a_brand_guide_becomes_a_profile(env: Env) -> None:
    profiles = ProfileStore(env.root / "app_data" / "content_auditor")
    names = [p.profile_id for p in profiles.all()]
    assert names[:2] == ["default", "manulife"]
    guide = env.root / "guide.md"
    guide.write_text(GUIDE, encoding="utf-8")
    draft = profiles.start_import(guide, "guide.md", "Acme")
    assert draft.stats["new"] >= 3 and draft.status == "draft"
    texts = {c["index"]: c["text"] for c in draft.candidates}
    keep = [i for i, t in texts.items() if "capital" in t or "60 characters" in t]
    profile = profiles.confirm(draft.import_id, accepted=keep)
    assert profile.profile_id == "acme" and profile.kind == "imported"
    assert profile.rules_added == len(keep)
    assert profile.active_rules > profiles.get("default").active_rules
    assert "Acme" in profiles.layer_yaml("acme")
    with pytest.raises(ValueError, match="already"):
        profiles.confirm(draft.import_id)
    with pytest.raises(ValueError, match="Only imported"):
        profiles.delete("default")
    profiles.delete("acme")
    assert "acme" not in [p.profile_id for p in profiles.all()]
    empty = env.root / "empty.md"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="No text"):
        profiles.start_import(empty, "empty.md", "Empty")


def test_a_house_guideline_and_a_project_guideline_apply_together(env: Env) -> None:
    data = env.root / "app_data" / "content_auditor"
    profiles = ProfileStore(data)
    house_md = env.root / "house.md"
    house_md.write_text("# Meta\nMeta titles must be 20 characters or fewer.\n", encoding="utf-8")
    house = profiles.confirm(
        profiles.start_import(house_md, "house.md", "House").import_id, make_house=True
    )
    assert house.house and profiles.house_id() == "house" and house.scope == "all"
    assert not profiles.get("default").house
    own_md = env.root / "own.md"
    own_md.write_text(
        "# Meta\nMeta descriptions must be 40 characters or fewer.\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Choose the project"):
        profiles.start_import(own_md, "own.md", "Own", scope="project")
    first = profiles.confirm(
        profiles.start_import(
            own_md, "own.md", "Own guide", scope="project", project_id=env.project_id
        ).import_id
    )
    assert first.scope == "project" and first.client_layer is None
    second = profiles.confirm(
        profiles.start_import(
            own_md, "own.md", "Own guide v2", scope="project", project_id=env.project_id
        ).import_id
    )
    assert profiles.project_guide(env.project_id) == second  # a new one replaces the old
    assert "own-guide" not in [p.profile_id for p in profiles.all()]
    assert profiles.project_layer(env.project_id) is not None
    with pytest.raises(ValueError, match="project only"):
        profiles.set_house(second.profile_id)

    runner = AuditRunner(env.store, profiles, AuditStore(data))
    with pytest.raises(ValueError, match="project guideline"):
        runner.submit(
            AuditRequest(
                profile_id=second.profile_id, target=AuditTarget(project_id=env.project_id)
            )
        )
    run = runner.submit(
        AuditRequest(profile_id="house", target=AuditTarget(project_id=env.project_id))
    )
    assert run.guides == ["House", "Own guide v2"]
    done = runner.run_now(run.audit_id)
    term = next(p for p in done.pages if p.url == CLIENT + "/term")
    assert term.project_guide == "Own guide v2"
    rules = {f["rule_id"] for f in term.findings}
    assert any(r.startswith("CL-HOUSE-") for r in rules)
    assert any(r.startswith("CL-OWN-GUIDE-V2-") for r in rules)
    profiles.delete("house")
    assert profiles.house_id() is None


def test_an_audit_runs_page_by_page_and_compares_websites(env: Env) -> None:
    data = env.root / "app_data" / "content_auditor"
    runner = AuditRunner(env.store, ProfileStore(data), AuditStore(data), workers=2)
    request = AuditRequest(
        target=AuditTarget(project_id=env.project_id, urls=[]), primary_keyword="term life"
    )
    run = runner.submit(request, started_by="Tester")
    assert run.status == "queued" and run.pages_total == 4
    done = runner.run_now(run.audit_id)
    assert done.status == "finished" and len(done.pages) == 4
    lost = next(p for p in done.pages if p.url.endswith("/lost"))
    assert lost.error and "could not be read" in lost.error
    term = next(p for p in done.pages if p.url == CLIENT + "/term")
    assert term.failed > 0 and term.findings and term.title == "Term life | Example"
    assert done.top_rules and done.top_rules[0].failed_pages >= 1
    sides = side_by_side(done)
    assert [s["role"] for s in sides] == ["client", "competitor"]
    assert sides[0]["pages"] == 2 and sides[0]["errors"] == 1 and sides[1]["pages"] == 1
    assert all(0 <= v <= 1 for s in sides for v in s["pass_rate"].values())
    capped = AuditRunner(env.store, ProfileStore(data), AuditStore(data), max_pages=1)
    small = capped.submit(request)
    assert small.pages_total == 1 and small.truncated == 3
    nothing = runner.submit(
        AuditRequest(target=AuditTarget(project_id=env.project_id, urls=[CLIENT + "/none"]))
    )
    assert nothing.status == "finished" and nothing.missing and not nothing.pages
    with pytest.raises(KeyError):
        runner.submit(AuditRequest(profile_id="nope", target=request.target))


def test_api_end_to_end(env: Env) -> None:
    signer = TokenSigner(b"k" * 32)
    exports = env.root / "exports"
    exports.mkdir()
    scrapes = ScrapeRunner(env.store)
    client = TestClient(
        create_app(exports, projects=(env.store, scrapes, signer)), base_url="http://127.0.0.1"
    )
    base = "/api/content-audit"
    repo = client.get(f"{base}/catalog").json()["projects"]
    assert repo[0]["project_id"] == env.project_id and repo[0]["pages"] == 4
    assert [p["profile_id"] for p in client.get(f"{base}/profiles").json()][:2] == [
        "default",
        "manulife",
    ]

    body = {
        "profile_name": "Acme",
        "file_name": "guide.md",
        "content_base64": base64.b64encode(GUIDE.encode()).decode(),
    }
    draft = client.post(f"{base}/guides", json=body, headers=WRITE)
    assert draft.status_code == 200, draft.text
    import_id = draft.json()["import_id"]
    assert client.get(f"{base}/guides/{import_id}").json()["status"] == "draft"
    profile = client.post(f"{base}/guides/{import_id}/confirm", json={}, headers=WRITE).json()
    assert profile["profile_id"] == "acme"
    assert "Acme" in client.get(f"{base}/profiles/acme/rules").text
    bad = {**body, "file_name": "guide.exe"}
    assert client.post(f"{base}/guides", json=bad, headers=WRITE).status_code == 422

    urls = [CLIENT + "/term", CLIENT + "/new-page"]
    check = client.post(
        f"{base}/check", json={"project_id": env.project_id, "urls": urls}, headers=WRITE
    ).json()
    assert check["found"] == 1 and check["missing"][0]["url"] == CLIENT + "/new-page"
    started = client.post(
        f"{base}/audits",
        json={"profile_id": "acme", "target": {"project_id": env.project_id, "urls": urls}},
        headers=WRITE,
    )
    assert started.status_code == 200, started.text
    audit_id = started.json()["audit_id"]
    for _ in range(200):
        one = client.get(f"{base}/audits/{audit_id}").json()
        if one["status"] == "finished":
            break
        time.sleep(0.05)
    assert one["status"] == "finished" and len(one["pages"]) == 1
    assert one["side_by_side"][0]["website"] == "example.com"
    assert one["missing"][0]["reason"] == "not scraped in this project yet"
    assert [a["audit_id"] for a in client.get(f"{base}/audits").json()] == [audit_id]
    xlsx = client.get(f"{base}/audits/{audit_id}/download.xlsx")
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"
    with zipfile.ZipFile(io.BytesIO(xlsx.content)) as book:
        assert "Side by side" in book.read("xl/workbook.xml").decode()
    assert client.get(f"{base}/audits/{audit_id}/download.json").json()["report"] == "content_audit"
    assert client.get(f"{base}/audits/{audit_id}/download.exe").status_code == 404

    refused = client.post(f"{base}/audits/{audit_id}/scrape-missing", json={}, headers=WRITE)
    assert refused.status_code == 401
    token, _ = signer.issue(env.project_id)
    queued = client.post(
        f"{base}/audits/{audit_id}/scrape-missing",
        json={},
        headers={**WRITE, "X-Project-Token": token},
    ).json()
    assert queued["queued"][0]["site_id"] == env.site_ids["client"] and not queued["unplaced"]
    site_urls = {u.url for u in env.store.urls(env.project_id, env.site_ids["client"])}
    assert CLIENT + "/new-page" in site_urls
    assert client.get(f"{base}/audits/aud-nope").status_code == 404
    assert (
        client.post(
            f"{base}/audits",
            json={"profile_id": "x", "target": {"project_id": env.project_id}},
            headers=WRITE,
        ).status_code
        == 404
    )


def test_api_guideline_for_all_projects_and_for_one_project(env: Env) -> None:
    signer = TokenSigner(b"k" * 32)
    exports = env.root / "exports"
    exports.mkdir()
    client = TestClient(
        create_app(exports, projects=(env.store, ScrapeRunner(env.store), signer)),
        base_url="http://127.0.0.1",
    )
    base = "/api/content-audit"

    def upload(name: str, text: str, **extra: object) -> dict[str, object]:
        body = {
            "profile_name": name,
            "file_name": "guide.md",
            "content_base64": base64.b64encode(text.encode()).decode(),
            **extra,
        }
        response = client.post(f"{base}/guides", json=body, headers=WRITE)
        assert response.status_code == 200, response.text
        return dict(response.json())

    house = upload("House", "# Meta\nMeta titles must be 20 characters or fewer.\n")
    saved = client.post(
        f"{base}/guides/{house['import_id']}/confirm", json={"make_house": True}, headers=WRITE
    ).json()
    assert saved["house"] is True and saved["scope"] == "all"
    listed = {p["profile_id"]: p for p in client.get(f"{base}/profiles").json()}
    assert listed["house"]["house"] and not listed["default"]["house"]

    refused = client.post(
        f"{base}/guides",
        json={
            "profile_name": "Own",
            "file_name": "guide.md",
            "content_base64": base64.b64encode(b"Never use exclamation marks.").decode(),
            "scope": "project",
            "project_id": "nope",
        },
        headers=WRITE,
    )
    assert refused.status_code == 422 and "Choose the project" in refused.json()["detail"]
    own = upload(
        "Own",
        "# Meta\nMeta descriptions must be 40 characters or fewer.\n",
        scope="project",
        project_id=env.project_id,
    )
    assert own["scope"] == "project" and own["project_id"] == env.project_id
    mine = client.post(f"{base}/guides/{own['import_id']}/confirm", json={}, headers=WRITE).json()
    assert mine["scope"] == "project" and mine["house"] is False
    assert (
        client.post(
            f"{base}/profiles/{mine['profile_id']}/house", json={}, headers=WRITE
        ).status_code
        == 409
    )

    started = client.post(
        f"{base}/audits",
        json={
            "profile_id": "house",
            "target": {"project_id": env.project_id, "urls": [CLIENT + "/term"]},
        },
        headers=WRITE,
    ).json()
    assert started["guides"] == ["House", "Own"]
    for _ in range(200):
        one = client.get(f"{base}/audits/{started['audit_id']}").json()
        if one["status"] == "finished":
            break
        time.sleep(0.05)
    assert one["pages"][0]["project_guide"] == "Own"

    reset = client.post(f"{base}/profiles/default/house", json={}, headers=WRITE).json()
    assert [p["profile_id"] for p in reset if p["house"]] == ["default"]
