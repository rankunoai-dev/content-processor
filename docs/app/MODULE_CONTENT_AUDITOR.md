# Content Auditor (pages against the rulebook or a brand guide)

`src/modules/content_auditor/`. Audits stored pages with the COIE engine (vendored in `coie/`, see its `PLATFORM.md`): headings (M1), keywords (M2), meta title and description (M3), FAQs (M4), missing sections (M5), statistics (M6), references (M7) and the imported guide's own checks (MG), then the Conflict Engine merges and orders the recommendations. Rule-based only: no model is called.

## Profiles (`profiles.py`)

- `default`: the global rulebook (68 active rules in strict mode).
- `manulife`: COIE's bundled client layer.
- **Guideline for all projects** (`scope: all`): an imported guide written as a client layer (`<app data>/content_auditor/rules/clients/<id>.yaml`). One of them may be the **house guideline** (`settings.json`, `POST /profiles/{id}/house`, or "use it by default" on confirm): every audit starts from it. "Reset the default to the RankUno rulebook" (`POST /profiles/default/house`) goes back to the rulebook alone.
- **Guideline for one project** (`scope: project`, `project_id`): written as the rulebook's project layer (`rules/projects/<id>.yaml`, layer order global < client < project) and applied by itself to every page of that project, whatever profile the audit uses (also for address lists that mix projects: per page). A project has one; a new one replaces it. It cannot be chosen as the audit's profile.
- New rules are numbered per guideline (`CL-<PROFILE-ID>-NNN`) so a house rule and a project rule never collide.
- Imported: a brand guide (PDF, .docx, .txt, .md; at most 15 MB) read by COIE's importer without a model (`extract_text`, `heuristic_candidates`, `diff`): every must/never/always clause becomes a candidate, wired to a generic checker when it names something measurable (`wired`), `needs_values` when the checker is right but the guide gives no number, else `judgement`. The draft (`<app data>/content_auditor/imports/`) is reviewed (keep/drop, optional edits of text, severity, check); confirming writes `<app data>/content_auditor/rules/clients/<id>.yaml` with `to_yaml` and loads it with `build_prompt` (a layer that does not load is removed). The global rulebook is never changed. Locked rules stay locked.

## Pages (`repo.py`)

- Central repository: every project and website with the number of auditable pages in its latest finished scrape (HTML, stored payload, not BLOCKED/FAILED).
- Target: a project (all websites or chosen ones; every page, or a list of addresses), or a list of addresses looked up in every project. Addresses are matched by `url_key` (and with or without a trailing slash); missing ones come back with the reason and, when the domain is known, the website they belong to.
- HTML: the rendered view when the scrape rendered the page, else the downloaded source (`load_html`). Nothing is fetched.

## Audits (`runs.py`)

- `AuditRunner.submit`: checks the profile and the target, lists missing addresses, caps at `CP_CONTENT_AUDIT_MAX_PAGES` (500), queues. One audit at a time; pages `CP_CONTENT_AUDIT_WORKERS` (2) at a time.
- Per page: `engine.audit_html` (findings, reconciled recommendations, skips). META-010/011 (empty Suggested fields of the Word brief template) are left out of web pages. A page whose stored copy cannot be read is kept with its error; one page never stops the audit.
- Results: `<app data>/content_auditor/audits/aud-*.json`; `side_by_side` per website (pages, failed checks by severity, recommendations, pass rate per rule); `top_rules`.
- Reference links (CIT-003) are opened only with `check_links`; each host and redirect is checked against private networks.

## API (`api.py`)

`GET /api/content-audit/catalog`, `GET /profiles`, `GET /profiles/{id}/rules`, `POST /profiles/{id}/delete`, `POST /guides` (base64 file), `GET /guides/{id}`, `POST /guides/{id}/confirm`, `POST /check`, `POST /audits`, `GET /audits`, `GET /audits/{id}` (with `side_by_side`), `GET /audits/{id}/download.{xlsx|csv|docx|pdf|json}`, `POST /audits/{id}/scrape-missing` (adds each missing address to its website and queues a scrape; needs the project unlocked). Writes are on the app's write list (`_CONTENT_AUDIT_PATH`) and need the editor role when accounts are on.

## App

`/content-audit` (menu and home tile): 1 rules (profile, or upload a guide and review its rules), 2 pages (scraped project with websites and optional addresses, or an address list; keywords, page type, reference-link checks; "Check the addresses"), 3 audits (progress, side by side, rules failing most, every page with failed checks and recommendations, addresses to scrape, downloads).

## Settings

| Setting | Default | Range |
|---|---|---|
| `CP_CONTENT_AUDIT_MAX_PAGES` | 500 | 1-5000 |
| `CP_CONTENT_AUDIT_WORKERS` | 2 | 1-8 |

## Tried

John Hancock (670 stored pages): 40 pages in 46 s (about 1.1 s a page with 2 workers), no unreadable pages; most failing rules FAQ-001, META-006 (description length), META-004 (brand suffix). COIE's style-guide fixture: 16 rules (10 automatic, 2 need a value, 4 judgement), as in COIE's own tests.

## Not done

- AI judgement passes (topic coverage, rewrites, claim-source relevance): off until the data policy allows a model.
- COIE's Word deliverables (comments and tracked changes) and post-edit QA (M8-M10): the engine has them; the module does not offer them yet.
- Per-page keywords (one primary and secondary set per audit).
