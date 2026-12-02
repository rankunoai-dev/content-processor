# COIE inside the platform

This folder is the COIE engine from the `content-auditor` project (`coie/` and `rules/`, as of 1 Dec 2026), copied so the platform's Content Auditor module (`src/modules/content_auditor/`) can run it. It keeps its own style and is excluded from the platform's ruff and mypy runs.

## Left out

`api.py` (its own FastAPI server), `simple_app.py` (the portable launcher), `batch.py` (its own queue), `checklist.py` and `qa.py` (command-line folder check and post-edit QA), the Next.js dashboard, `build/`, `dist/`, `portable/`, `out/`, `inbox/` and the project's `.env`. The platform provides the web app, the queue and the storage.

## Changed (search for "platform")

| File | Change | Why |
|---|---|---|
| all modules | `from rules.loader import` became `from .rules.loader import` | one package |
| `paths.py` | `APP_DIR` is `COIE_APP_DIR`, else `<app data>/content_auditor` | never write into the source tree |
| `db.py` | reads `COIE_DATABASE_URL` (default SQLite under `APP_DIR`), no `.env` | the generic `DATABASE_URL` is the platform's Postgres on Railway |
| `llm.py` | `enabled()` always False; no `.env` | client data goes to no model until the data policy allows it |
| `rules/loader.py` | `client_layer_path()`: `COIE_CLIENTS_DIR` folders first, then `rules/clients` | imported profiles live in app data |
| `module7.py` | `LINK_CHECKS` (off by default); `_guarded_get` follows redirects by hand and checks every host with `scope.ssrf.check_host` | reference links are third-party requests; never private networks |

To take a newer COIE: copy the same files again and re-apply this table (`scripts` are not needed; the changes are small and marked).
