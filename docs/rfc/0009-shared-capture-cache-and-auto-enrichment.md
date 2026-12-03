# RFC 0009: Shared Capture Cache, Business-Line Slicing & Post-Scrape Auto-Enrichment

- **Status:** Phase 1 implemented (`feat/shared-capture-cache`)
- **Date:** 2026-12-03

## Problem

1. **Duplicate paid API calls across projects:** Semrush, Ahrefs, GSC, GA4, and GEO prompt captures are stored per project (`<app_data>/<module>/<project_id>/`). If one project pulls `gep.com` or `coupa.com`, a second project for another business line (e.g., *GEP Supply Chain* vs. *GEP Procurement*) cannot reuse that recent pull and spends API units again.
2. **Disconnected post-scrape workflow:** After a scrape finishes (`stamp`, `catalog`, `index`, `inventory`), Theme Map, Research, Backlinks, Gaps, and Competitor Focused Scans do not run automatically, so Action Cards cannot use them until an analyst clicks through multiple tabs.

## Architecture

### 1. Shared Capture Cache (`<app_data>/capture_cache/`)

- **Storage layout:** `<app_data>/capture_cache/<platform>/<key>.json`
  - `semrush/<domain>__<database>.json`
  - `ahrefs/<domain>.json`
  - `gsc/<domain>.json`
  - `geo/<surface>__<prompt_hash>.json`
- **Cache entry (`CaptureEntry`):**
  - `platform`, `key`, `domain`, `scope` (e.g., `us`), `captured_at` (UTC), `ttl_days`, `source` (`api` vs. `standin`), `payload` (the **full, unfiltered** domain response).
- **Cache-first rule:** Before any platform API call runs (unless `refresh=True`), check `CaptureCache.get_fresh(platform, key, max_age_days=...)`. If present and fresh, return the cached full payload at **$0 / 0 units**.
- **Write-through rule:** Every successful real API pull writes the full, unfiltered domain payload to `CaptureCache.put(...)`.
- **Confidentiality guard:** Projects with `confidential=True` never read from or write to the shared cache (`skip_cache=True`).

### 2. Business-Line / Topic Slicing

When a project only targets a subset of a website (specific scraped URLs or business-line themes):
- The **full** domain capture stays preserved in `capture_cache`.
- When importing/reusing into a project (`slice_keywords_for_project`), keywords are filtered to those whose ranking URL (or normalized path) is in the project's scraped URLs or whose words match the project's theme/offering terms — falling back to the full list when the project covers the whole site or has no narrower filter.

### 3. Post-Scrape Auto-Enrichment (`auto_enrich_project`)

After a client scrape completes its knowledge build (or when triggered manually):
- **Step A ($0, always safe):**
  1. Build/refresh the **Theme Map** (`theme_map_for`).
  2. Check `CaptureCache` for fresh Semrush and Ahrefs captures on the client and its competitors; slice and save them into the project at **$0**.
  3. Build the **Page Report** and **Gap Findings**.
- **Step B (Paid APIs & Competitor Focused Scans — off by default):**
  - Gated behind `CP_AUTO_ENRICH_ENABLED=true` and existing per-run/monthly caps:
    - Pull missing/stale Semrush & Ahrefs data (cache-first, write-through).
    - Queue **Focused Scans (≤ 20 key pages)** for unscraped competitors.
