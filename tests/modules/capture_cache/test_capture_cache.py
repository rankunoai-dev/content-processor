"""Tests for the shared cross-project capture cache, business-line slicing, and enrichment."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from src.modules.capture_cache import (
    CaptureCache,
    CaptureEntry,
    cache_for,
    domain_key,
    slice_keywords_for_project,
)
from src.modules.content_processor.projects.enrich import auto_enrich_project
from src.modules.content_processor.projects.store import ProjectStore, SiteSpec
from src.modules.research.models import KeywordRow, WebsiteResearch
from src.modules.research.service import research_store


def test_capture_cache_put_and_ttl(tmp_path: Path) -> None:
    cache = CaptureCache(tmp_path / "cache")
    now = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    entry = CaptureEntry(
        platform="semrush",
        key=domain_key("https://www.gep.com/software", "us"),
        domain="gep.com",
        scope="us",
        captured_at=now - timedelta(days=5),
        ttl_days=14,
        payload={"keywords": [{"keyword": "source to pay"}]},
    )
    cache.put(entry)
    assert cache.get_fresh("semrush", entry.key, now=now) is not None
    assert cache.get_fresh("semrush", entry.key, max_age_days=3, now=now) is None
    assert cache.get_fresh("semrush", entry.key, max_age_days=0, now=now) is None


def test_slice_keywords_for_business_line() -> None:
    kws = [
        KeywordRow(
            keyword="procurement software",
            position=3,
            url="https://www.gep.com/software/gep-smart",
            volume=1000,
        ),
        KeywordRow(
            keyword="supply chain visibility",
            position=5,
            url="https://www.gep.com/software/gep-nexxe",
            volume=800,
        ),
        KeywordRow(
            keyword="strategic sourcing",
            position=8,
            url="https://www.gep.com/consulting/sourcing",
            volume=500,
        ),
    ]
    smart_only = slice_keywords_for_project(
        kws, scraped_urls=["https://www.gep.com/software/gep-smart"]
    )
    assert [k.keyword for k in smart_only] == ["procurement software"]

    nexxe_only = slice_keywords_for_project(kws, topic_terms=["supply chain"])
    assert [k.keyword for k in nexxe_only] == ["supply chain visibility"]

    fallback = slice_keywords_for_project(kws, scraped_urls=["https://www.gep.com/unmatched"])
    assert len(fallback) == 3


def test_auto_enrich_hydrates_second_project_from_shared_cache_and_skips_confidential(
    tmp_path: Path,
) -> None:
    projects = ProjectStore(tmp_path / "projects")
    pub = projects.create(
        name="GEP Supply Chain",
        owner_name="Owner",
        client_name="GEP",
        password="secret-password-1",
        client_site=SiteSpec(name="GEP", website="gep.com"),
    )
    conf = projects.create(
        name="Confidential Client",
        owner_name="Owner",
        client_name="GEP",
        password="secret-password-2",
        client_site=SiteSpec(name="GEP", website="gep.com"),
        confidential=True,
    )
    now = datetime.now(UTC)
    site_payload = WebsiteResearch(
        website="gep.com",
        name="GEP",
        role="client",
        source="semrush_api",
        pulled_at=now,
        keywords=[
            KeywordRow(
                keyword="procurement software",
                position=3,
                url="https://www.gep.com/software/gep-smart",
                volume=1000,
            ),
        ],
    )
    cache_for(projects.root).put(
        CaptureEntry(
            platform="semrush",
            key=domain_key("gep.com", "us"),
            domain="gep.com",
            scope="us",
            captured_at=now,
            ttl_days=14,
            payload=site_payload.model_dump(mode="json"),
        )
    )

    res_pub = auto_enrich_project(projects, None, pub.project_id, allow_paid=False)
    assert res_pub["semrush_cached"] == 1
    assert research_store(projects).latest(pub.project_id) is not None

    res_conf = auto_enrich_project(projects, None, conf.project_id, allow_paid=False)
    assert res_conf["semrush_cached"] == 0
    assert research_store(projects).latest(conf.project_id) is None
