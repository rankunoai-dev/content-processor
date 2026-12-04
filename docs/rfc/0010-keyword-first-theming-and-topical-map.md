# RFC 0010: Keyword-First Topical Map, Multi-Source Data Fusion, and Scoped Theming

- **Status:** Proposed Architecture Plan
- **Date:** 2026-12-03
- **Context:** Manual enterprise deliverables (`Alix Topical map.xlsx`, `In-depth Keyword Analysis - PDS (1).xlsx`, `Infosys BPM - Financial Service Section - In-depth Keyword Research.xlsx`) vs. current `src/modules/theming/`, `src/modules/research/`, `src/modules/backlinks/`, `src/modules/analytics/`, and `src/modules/lite_scan/`.

---

## 1. Gap Between Current Engine & Manual Reports

| Dimension | Current Engine (`theming` + `research`) | Manual Reports (Alix / PDS / Infosys) |
|---|---|---|
| **Clustering axis** | Scraped pages grouped by TF-IDF (`theming/build.py`), then `place_keywords()` attaches keywords afterward | **Keyword-first**: keywords deduplicated -> grouped into **Planned/Existing Pages** -> rolled up into **Themes / Suites** |
| **Actionability** | `Themes`, `Ownership matrix`, `Topics`, `Pages` | `Executive Guide`, `Themes`, `Priority - Do First`, `Build Plan (Phase 1-4)`, `Existing Pages - Improve`, `Paid to Organic`, `Exclusions`, `Near Me`, `URL Comparison` |
| **Competitor comparison** | Page-count ownership (`client_owned`, `competitor_led`, `contested`, `client_gap`) | **Ranking Zones** (`#1`, `#2-4`, `#5-10`, `#11-20`, `#21-50`, `NTH`) per competitor + **URL Comparison** (`Covered`, `Partial`, `Gap`, `Not comparable`) |
| **Business prioritization** | Intent weights (`transactional` 1.2, `commercial` 1.0, `informational` 0.5) | **Business Fit** (`High` x1.0, `Medium` x0.6, `Low` x0.3) + Paid-to-Organic savings + Golden Formula ROI |
| **Partial-scrape handling** | Unscraped URLs are invisible to TF-IDF theming | Supports **Scoped (single section/business line)** and **Whole-Site** mapping |

---

## 2. Multi-Source Data Fusion & Caps

When a project runs **Theming / Topical Map Build**, pull from all **configured & enabled** connectors, respecting every per-pull and monthly cap, and reusing `CaptureCache` (`src/modules/capture_cache/`) first at `$0`:

1. **Semrush** (`CP_SEMRUSH_ENABLED`, `CP_SEMRUSH_PULL_UNITS=5000`, `CP_SEMRUSH_MONTHLY_UNITS`, `CP_SEMRUSH_KEYWORD_LIMIT=200`, `SHARED_PACER` 500 ms, 14-day `CaptureCache`).
   - *Cap protection*: `phrase_kdi` costs **50 units/line** (vs. `domain_organic` **10 units/line**). Only fetch `phrase_kdi` / `phrase_organic` for top-N priority clusters, never the full raw export.
2. **Ahrefs** (`CP_AHREFS_ENABLED`, `CP_AHREFS_PULL_UNITS=10000`, `CP_AHREFS_MONTHLY_UNITS`, `CP_AHREFS_REFDOMAINS_LIMIT`, `CP_AHREFS_PAGES_LIMIT`, `AHREFS_PACER`, 14-day `CaptureCache`).
3. **Google Search Console (GSC)** (`CP_GSC_ENABLED`, `CP_GSC_ROW_LIMIT`, `CP_GSC_MAX_REQUESTS=10`, `CP_GSC_PERIOD_DAYS`, `CP_GSC_MIN_INTERVAL_MS=300`) -> actual clicks, impressions, CTR, avg position per `(query, landing_page)`.
4. **Google Analytics 4 (GA4)** (`CP_GA4_ENABLED`, `CP_GA4_MAX_REQUESTS=20`, `CP_GA4_PERIOD_DAYS`, `CP_GA4_MIN_INTERVAL_MS=500`) -> sessions, engagement, conversions/key events per landing page.
5. **Optional Imports**: Google Ads Search Terms / Spend CSV (for `Paid to Organic` shift), Profound / GEO tracker (`src/modules/geo/`), and Ahrefs/Semrush CSV uploads.

### Graceful Fallback Matrix (When Credentials Are Missing)

| Missing Source | Fallback Behavior |
|---|---|
| **No GSC** | Use Semrush/Ahrefs ranking URL + position + `estimated_visits(volume, position)` instead of GSC clicks/impressions; mark metrics as `estimated`. |
| **No GA4** | Score conversion potential via `intent_weight * business_fit * (volume * (1 + cpc))` instead of GA4 conversions. |
| **No Semrush & No Ahrefs** | Fall back to GSC queries + scraped `PageStamp` + `Catalog` offerings + `ThemeMap` (offline `$0` mode). |
| **No Competitor Scrape** | Use `lite_scan` sitemap inventory (`CP_LITE_SCAN_MAX_PAGES=150`) + `CaptureCache` competitor keywords + Bright Data `live_reader` (capped by `CP_LIVE_READ_MAX_PAGES_PER_RUN`). |

---

## 3. Scoped (Limited URLs) vs. Whole-Site Mode

Projects often scrape only **one business line or URL subset** (e.g., Infosys Financial Services or GEP Supply Chain). Add a `scope` parameter to `POST /api/projects/{project_id}/themes`:

- **`scope="auto"` (default)**:
  - Compare `len(scraped_pages)` against the site's sitemap count (`read_sitemaps`, if available) or `CaptureCache` URLs.
  - If `< 40%` of the domain is scraped, mark the run as **`scoped`**, slice `CaptureCache` keywords via `slice_keywords_for_project(scraped_urls=...)`, and surface a UI prompt offering **"Expand to Whole-Site Map (via Sitemap + Lite Scan)"**.
- **`scope="project_urls"`**: strictly map only the scraped URLs and matching keywords/offerings.
- **`scope="whole_site"`**: combine scraped pages + sitemap inventory (`lite_scan/infer.py`) + full-domain `CaptureCache` keywords so unscraped sections appear as `unscraped_sitemap_url` targets rather than false `BUILD` gaps.

---

## 4. Target Pipeline Architecture

1. **Ingest & Normalize**: Union keywords from Semrush, Ahrefs, GSC, Ads CSV, and `CaptureCache`. Normalize URLs (`_url_key`).
2. **Deduplicate & Denoise**:
   - Collapse plural / word-order variants `(page_cluster, sorted_stemmed_words)` using `max(volume)` so total demand is never inflated (prevents 8.42M raw vs. 4.99M unique inflation seen in Alix).
   - Filter homonym noise (terms whose SERP/context conflicts with the client's `Catalog` + negative domain terms, e.g., `krnl executor`).
3. **Cluster into Planned Pages -> Themes**:
   - Match keywords to existing scraped URLs (`Playground.stamps` + vector/TF-IDF similarity) or sitemap URLs.
   - Cluster unmapped keywords into **Planned Pages** (`BUILD` vs. `OPTIMIZE`) and assign `page_type` (`Service/Money`, `Guide`, `Comparison`, `By-State/Local`, `Glossary`) and `funnel` (`BOFU`, `MOFU`, `TOFU`).
   - Flag **Exclusions** (`outside_offering_scope` vs. `route_to_blog_tofu`) and **Near-Me / Local** intent separately.
4. **Score & Prioritise**:
   - Compute `business_fit` (`High=1.0`, `Med=0.6`, `Low=0.3`) against `Catalog` offerings.
   - Compute `business_priority` (volume, KD, business_fit, GA4/CPC value, paid-ads spend) and assign `build_phase` (`Phase 1`..`Phase 4`).
5. **Competitor Ranking Zones & URL Comparison**:
   - Compute `#1`, `#2-4`, `#5-10`, `#11-20`, `#21-50`, `NTH` counts + search volume across client + every competitor.
   - Produce page-level `Covered` / `Partial` / `Gap` / `Not comparable` against competitor pages.
6. **Multi-Tab Excel Export (`topical_map.xlsx`)**:
   - Tabs: `Executive Guide`, `Themes`, `Ranking Zones`, `Priority - Do First`, `Pages (Build & Optimize)`, `Existing Pages - Improve`, `Keywords`, `Paid to Organic`, `Exclusions`, `Near Me`.

---

## 5. Edge Cases & Breaking Points

1. **Volume Double-Counting**: Summing raw keyword variants inflates demand by 40–70%. **Fix**: mandatory variant-group `max(volume)` rollup.
2. **Homonym / Off-Topic Pollution**: Broad domain/seed pulls inject unrelated terms (`krnl executor`, celebrity queries). **Fix**: negative-term filter + `Catalog`/theme-centroid cosine floor.
3. **1-URL-to-Many-Clusters Collision**: One broad guide ranking for 10+ distinct intents gets assigned to multiple planned pages. **Fix**: enforce 1 primary owner cluster per URL + route secondary clusters to `Existing Pages - Improve` or `keyword-cannibalisation`.
4. **JS-Rendered Thin Captures**: Pages captured with 4 words of body text (e.g., `gep.com` JS-hydrated pages) break pure TF-IDF clustering. **Fix**: weight `title`, `h1`, `url_segments`, `breadcrumbs`, and GSC/Semrush ranking keywords for that URL when `main_word_count < 50`.
5. **Semrush Unit Exhaustion**: Unbounded `phrase_kdi` (50 units/line) or multi-competitor pulls can blow `CP_SEMRUSH_PULL_UNITS`. **Fix**: `CaptureCache` first + reserve `phrase_kdi` for top-N unmapped clusters only.
6. **Missing GSC / GA4 Silent Zeros**: Priority formulas that multiply by `ga4_conversions` or `gsc_clicks` zero out everything when unconfigured. **Fix**: explicit `metric_source` flag (`actual` vs. `estimated`) and fallback scoring weights.

---

## 6. Recommended Action Card & Module Additions

1. **New Card: `paid-to-organic-shift`** — Fuses Google Ads spend/terms CSV with Semrush/GSC rankings & KD to identify high-spend terms without an organic Page-1 asset.
2. **New Card: `ranking-zone-battlecard`** — Produces the Infosys/PDS-style `#1`, `#2-4`, `#5-10`, `#11-20`, `NTH` table and volume share across client + all competitors.
3. **New Card: `scope-exclusion-audit`** — Separates out-of-scope keywords from TOFU blog opportunities before creating a service-page blueprint.
4. **Theming UI & API Enhancement**: Add `scope` (`auto` | `project_urls` | `whole_site`) and `data_coverage` banner showing which sources (`Semrush`, `Ahrefs`, `GSC`, `GA4`, `Ads`, `LiteScan`) contributed to the Topical Map.
