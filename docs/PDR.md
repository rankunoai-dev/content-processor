# Content Processor — Project Definition Report (PDR)

> **Date:** 2026-12-15  
> **Repository:** `content-processor` (`src/modules/`, `webui/`, `deploy/`)  
> **Note:** Generated locally from the repository's architecture, deployment, and module documentation (`docs/ARCHITECTURE.md`, `docs/WORK_BREAKDOWN.md`, `docs/guide/GUIDE.md`, `docs/LANE_LOG.md`, `deploy/README.md`).

---

## 1. Summary

**Content Processor** is Rankuno's evidence-backed web acquisition, verification, and SEO/content intelligence platform. It visits client and competitor websites, captures page content across raw HTML, rendered browser views, PDFs, Office documents, and images, and assigns every URL an honest, evidence-backed terminal verdict rather than silently dropping missing or blocked content.

On top of the core capture engine, the platform provides integrated modules for **SEO technical inventory**, **theming & topical mapping**, **keyword research & cannibalisation**, **backlinks**, **GA4 analytics**, **monitoring & gap tracking**, **AI answer readiness (GEO)**, **content auditing (COIE)**, **analyst action cards** (with optional Claude/OpenRouter synthesis), and an **MCP server** for Claude Desktop.

**Current standing:** Core acquisition, durable ledgers, verification, reporting/exports, and the React web UI (`webui/`) are implemented and active on `main`. Containerized deployment (`Dockerfile`, `deploy/start.sh`, `deploy/README.md`) is ready for single-instance cloud hosting (such as Railway), and the team guardrails (`scripts/guard/`) and the Railway health check and first-admin setup are on `main` too. *(Status lines updated 23 December 2026.)*

---

## 2. Business Requirements

### 2.1 Problems Solved
1. **Silent capture gaps in standard scrapers:** Conventional crawlers miss content behind tabs, accordions, client-side JavaScript, forms, or bot blocks, and treat error/login pages as valid content.
2. **Unverifiable SEO & content audits:** Analysts need every finding, count, and recommendation tied to stored original bytes (evidence hashes) and exact page URLs.
3. **Fragmented SEO workflows:** Combining crawl data, Google Search Console (GSC), GA4, Semrush, Ahrefs, internal link audits, duplicate/contradiction checks, and AI answer readiness in one project workspace.
4. **Uncontrolled paid-tool spend:** Paid unblocking (Bright Data T4/T5) and LLM calls (Claude/OpenRouter) must stay off by default and enforce hard per-run, daily, and monthly caps.

### 2.2 Target Users
* **SEO & Content Analysts:** Run scrapes, review `NEEDS_REVIEW` / `PARTIAL` / `BLOCKED` queues, run analyst action cards, and export Excel/CSV/PDF deliverables.
* **Project Owners / Account Leads:** Create projects, configure credentials/connections, unlock projects for edits, and approve paid access tiers.
* **Engineering / Ops:** Maintain worker pipelines, deployment, guardrails, and monitoring.

### 2.3 Goals & Success Measures
* **Honest completeness:** Every submitted URL receives one terminal badge (`VERIFIED_WITHIN_SCOPE`, `NEEDS_REVIEW`, `PARTIAL`, `BLOCKED`, `FAILED`, `EXCLUDED`) with typed gaps—nothing disappears from the denominator.
* **Scale & durability:** Support runs of 5,000+ URLs (architecture headroom to 50,000) surviving worker/browser crashes and restarts via resumable ledgers and URL capture history.
* **Cost & politeness:** $0 default operation using local/free tiers (T1 HTTP, T2 Chrome-like HTTP, T3 Playwright Chromium, Tesseract OCR, Ollama `bge-m3` / CPU FastEmbed); paid tiers require explicit approval and cap checks.

---

## 3. Scope

### 3.1 In Scope (Implemented Modules under `src/modules/`)

| Module | Purpose |
|---|---|
| `content_processor` | Core acquisition (T1/T2/T3), state exploration, source-vs-render reconciliation, evidence store, durable SQLite/Postgres ledgers, verification & gaps |
| `lite_scan` | Fast, low-memory competitor scans (plain HTTP downloads, capped per section, no browser) |
| `research` | Keyword research, Semrush integration & stand-in, Google Search Console (GSC) import/API pulls, keyword intent, cannibalisation plans |
| `backlinks` | Ahrefs integration & stand-in (Domain Rating, referring domains, link intersect, authority gap) |
| `analytics` | GA4 post-click traffic/conversion tracking and decay detection |
| `theming` & `topical_map` | Content theming, semantic similarity, duplication/contradiction audits, L0–L3 topical maps & coverage vs. competitors |
| `geo` | AI answer readiness (8-check per-page audit), prompt-tracker analysis, priority GEO plans |
| `content_auditor` | Brand-guide / rulebook page auditing (vendored COIE engine) |
| `gaps`, `monitoring`, `linkaudit`, `vitals` | Gap tracking, ranking/schema/link drift alerts & email digests, internal link audit, Core Web Vitals (PageSpeed Insights, gated by API key) |
| `analyst` | Ready-made analyst action cards (context packs or Claude/OpenRouter deliverables with citation & quote verification) |
| `capture_cache` | Cross-project shared domain API capture cache (respecting `confidential` projects) |
| `accounts`, `connections`, `workspace`, `portfolio` | Team accounts, encrypted credential vault (`cryptography`), project passwords, portfolio overview |
| `reports`, `report_core` | Unified workbook builder (`Start here` sheet, column definitions, CSV/Excel/PDF downloads on every screen) |
| `mcp_server` | MCP server exposing whole-site, search, readiness, and topical-map tools to Claude Desktop |

### 3.2 Out of Scope / Non-Goals
* **Server-side source code or CMS drafts** (only publicly/authorizedly served responses are captured).
* **Personalized per-user experiences** or proving the absence of undiscovered interactive states.
* **A single "overall coverage %" score** (replaced by explicit status vectors and typed gaps).
* **Legacy Office binaries (`.doc`, `.xls`, `.ppt`)** without an approved LibreOffice system install (modern `.docx`, `.xlsx`, `.pptx` are supported).
* **Per-project access** (sign-in is by role for the whole installation: any viewer reads every project and any editor changes every project; see §4.4).

---

## 4. Technical Scope

### 4.1 Architecture

```mermaid
flowchart LR
    UI["Web UI (React / Ant Design)<br/>& MCP Server"] --> API["FastAPI Server<br/>(webapi)"]
    API --> Ledger["Ledger & Storage<br/>(SQLite / Postgres + /data volume)"]
    Ledger --> Fetch["Fetch Worker<br/>(T1/T2 HTTP)"]
    Ledger --> Browser["Browser Worker<br/>(T3 Playwright Chromium)"]
    Ledger --> Doc["Doc Worker<br/>(PyMuPDF, Office, Tesseract OCR)"]
    Ledger --> Verify["Verify & Index<br/>(Reconcile, Gaps, Embeddings, SEO Inventory)"]
    Fetch --> Egress["Public-Only Egress /<br/>Optional Bright Data (T4/T5)"]
    Browser --> Egress
    Verify --> Reports["Exports & Analyst Cards<br/>(Excel, CSV, PDF, Claude/OpenRouter)"]
```

* **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2 (`StrictModel`), `httpx`, `curl_cffi`, `selectolax`, Playwright Chromium, PyMuPDF/pdfplumber/pypdf, `python-docx`/`openpyxl`/`python-pptx`, Tesseract OCR, ReportLab.
* **Frontend:** React + TypeScript + Ant Design (`webui/`), built into static assets served by FastAPI at `/`.
* **Storage:**
  * **Durable state:** SQLite under `/data` by default, or Postgres (`CP_DATABASE_URL`, with `pgvector` support).
  * **Evidence & caches:** Content-addressed, compressed/deduplicated evidence store (`CP_EVIDENCE_ROOT`), URL capture history (`CP_URL_HISTORY_ROOT`), vector/knowledge store (`CP_KNOWLEDGE_ROOT`), spend logs (`CP_SPEND_DIR`), and app data (`CP_APP_DATA_ROOT`).

### 4.2 Data Sources & Integrations
* **Websites:** Direct HTTP (T1/T2) and Playwright Chromium (T3); optional Bright Data proxies/unblocker (T4/T5, off by default).
* **SEO & Analytics APIs/Exports:** Google Search Console (API & export), GA4, Semrush, Ahrefs, PageSpeed Insights.
* **LLMs & Embeddings:** Local Ollama (`bge-m3` 1024-d embeddings) with CPU `fastembed` fallback; optional Anthropic Claude / OpenRouter for analyst cards and topical labelling (strictly capped).

### 4.3 Hosting & Deployment
* **Containerization:** Single multi-stage `Dockerfile` (Node 20 builds `webui/`, Python 3.11-slim runtime with Playwright Chromium, Tesseract OCR, and Noto/DejaVu/Liberation fonts) started via `deploy/start.sh`.
* **Persistent Volume:** Mount `/data` (`CP_DATA_ROOT`) so projects, accounts, evidence, URL history, knowledge indexes, spend logs, and audit logs survive redeploys.
* **Cloud Target (Railway):**
  * Single instance per `/data` volume (queue enforces one scrape at a time).
  * Recommended container memory: **2–4 GB** (4 GB for PDF/OCR-heavy clients; `CP_DOC_PARALLEL_TASKS=1` in container).
  * Health check: configure Railway's Healthcheck Path to `/` (`deploy/start.sh` adds `healthcheck.railway.app` and `RAILWAY_PUBLIC_DOMAIN` to `CP_ALLOWED_HOSTS`).

### 4.4 Security & Access Control
* **Read access:** Once team accounts exist, or when the server listens beyond its own machine, every `/api/` route needs sign-in and reading needs at least the viewer role (`src/modules/accounts/access.py`, `deploy/README.md`). With no account at all, reads are open and the server must stay on this machine.
* **Write & admin access:** Access is by role (viewer, reviewer, editor, admin), not per project: any signed-in editor can change any project. Without accounts, project changes need the project unlock password. A server listening beyond localhost with no accounts file fails closed with HTTP `503` on `/api/` routes.
* **Network & SSRF safety:** Strict host/origin allowlists (`CP_ALLOWED_HOSTS`, `CP_ALLOWED_ORIGINS`), SSRF filtering (blocking metadata/private/CGNAT/rebinding IPs), and read-only GET-only browser exploration (cookie banners rejected, forms never submitted).
* **Secrets:** Encrypted credentials vault via `cryptography`. Confidential projects (`confidential=True`) are meant to be kept out of MCP/Claude Desktop and shared cross-project caches; the audit of 22 December 2026 found gaps in this rule that are still being fixed, so do not rely on it yet.

---

## 5. Non-Functional Requirements

| Area | Requirement / Control |
|---|---|
| **Politeness & Rate Limiting** | Per-host robots.txt enforcement, crawl-delay respect, ≥1 s spacing, automatic 15-minute circuit breaker on repeated failures/429s |
| **Access Escalation** | Per-URL escalation first; site-wide tier escalation only after 3 distinct pages block at the same tier; paid tiers (T4/T5) require explicit per-site approval; T6 off (requires dual sign-off) |
| **Cost Caps** | Hard per-run, daily, and monthly caps enforced via `CostLedger` and `/data/spend` logs for Bright Data and Claude/OpenRouter |
| **Memory & Performance** | Container idle ~250 MB; HTML scrape 0.8–1.2 GB; PDF/OCR scrape 1.5–2.5 GB; `CP_RUN_CACHE_ENTRIES` (default 4, lower to 2 at 1 GB); streaming exports & SEO inventory |
| **Resumability & Integrity** | Crash-safe leased tasks, evidence integrity verification via SHA-256 hashes, 30-day default URL reuse cache |
| **Auditability** | Append-only run events, `AUDIT_LOG_PATH` (`/data/logs/audit.jsonl`), sign-in and download audit log (`audit/user_actions.jsonl`) |

---

## 6. Status, Milestones, Open Items & Risks

### 6.1 Milestones
*(No target dates have been set yet.)*

| Milestone | Status | Target Date |
|---|---|---|
| Core acquisition, verification, ledgers & evidence store | Complete (on `main`) | — |
| SEO modules (Research, Backlinks, GA4, Theming, Topical Map, GEO, Content Auditor, Analyst Cards, MCP) | Complete (on `main`) | — |
| Container packaging (`Dockerfile`, `deploy/start.sh`, `deploy/README.md`) | Complete (on `main`) | — |
| Team guardrails (`scripts/guard/`, hooks, CI) | Complete (on `main`); GitHub ruleset import still with the owner | TBD |
| Railway health check and first-admin setup (`deploy/start.sh`) | Complete (on `main`); first Railway build not yet verified | TBD |
| Cloud production deployment with `/data` volume | Not started | TBD |

### 6.2 Open Items & Risks
* **No per-project access:** every signed-in account sees every project; needed before more people get accounts.
* **Repository visibility & history:** Team guardrails memory notes the repository was public with evaluation workbooks (`docs/eval/`) and that git-history secret scanning (`gitleaks`) is still pending owner approval.
* **Open audit items from Dec 2026 (`docs/LANE_LOG.md`):** FAQ accordions in Content Auditor, two conflicting meta-description length rules, slow GEP `/links` endpoint, offering-catalog noise, all-pair exact duplicates, and news flag in the semantic verdict.
* **Audit of 22 December 2026:** a whole-codebase bug audit found open problems in access control, paid-API handling, report accuracy and memory use on large sites; fixes are in progress in that order.
* **Container memory ceiling:** PDF/OCR-heavy scrapes can reach 2.5 GB peak; 1–2 GB containers risk OOM unless batch sizes are lowered or upgraded to 4 GB.

---

## 7. Team, Ways of Working & Glossary

### 7.1 Team & Roles
* **Repository Owner:** Approves merges to `main`, manages GitHub rulesets, secrets, and cloud hosting configuration.
* **Contributors / Interns:** Work on feature branches only; pushes to `main` are blocked by guardrails (`chore/team-guardrails`) and must pass automated checks (`ruff`, `mypy --strict`, `pytest`, reviewer gates).

### 7.2 Ways of Working
* Read `docs/LANE_LOG.md`, `docs/WORK_BREAKDOWN.md`, and `docs/CONTRACT_REQUESTS.md` before starting changes.
* Keep `docs/guide/GUIDE.md` and `Content_Processor_Guide.docx` (`python scripts/build_guide.py`) updated for user-visible feature changes.
* Append a summary entry to `docs/LANE_LOG.md` when landing work.

### 7.3 Glossary
* **Evidence Store:** Content-addressed archive storing raw bytes, headers, and screenshots by SHA-256 hash.
* **Gap:** A typed record explaining exactly what could not be captured or verified on a page (e.g., `SOFT_404_SUSPECTED`, `VISIBLE_TEXT_NOT_EXTRACTED`).
* **Verdict / Badge:** The single terminal status assigned to a URL (`VERIFIED_WITHIN_SCOPE`, `NEEDS_REVIEW`, `PARTIAL`, `BLOCKED`, `FAILED`, `EXCLUDED`).
* **Access Tiers (T1–T6):** T1 plain HTTP, T2 Chrome-like HTTP (`curl_cffi`), T3 Playwright Chromium, T4/T5 Bright Data proxies/unblocker (paid, gated), T6 special access (off).
* **Analyst Action Card:** A structured SEO/content deliverable run over a project's verified data, either as a free context pack or synthesized by Claude/OpenRouter with citation checks.
