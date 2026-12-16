# Deploying the content processor (Railway or any container host)

The `Dockerfile` at the repository root builds one image with the web app server, the
scrape workers (Playwright's bundled Chromium, Tesseract OCR) and the report builders.
`deploy/start.sh` is its start command. Nothing in this folder runs on a workstation;
the workstation setup stays `scripts/bootstrap.ps1`.

## Deploy on Railway, step by step

1. **Repository.** Railway builds from GitHub. Make the repository private first: it has
   held client workbooks (`docs/eval`), and the image leaves `docs/` out, but the
   repository itself is what Railway reads. Connect only the account that owns it.
2. **New service.** In a Railway project: New, GitHub Repo, pick this repository and the
   branch to deploy (`main`). Railway finds the `Dockerfile` at the root and builds it;
   the first build takes 10 to 15 minutes (Chromium, fonts, Python packages).
3. **Size.** Settings, Resources: 4 GB of memory (see Memory).
4. **Volume.** Add a volume to the service with the mount path `/data`. Without it every
   project, account and report is lost at the next deploy.
5. **Variables** (Variables tab; the full list is below):
   - `ENVIRONMENT=production`
   - `CP_BOOTSTRAP_ADMIN_USERNAME`, `CP_BOOTSTRAP_ADMIN_PASSWORD` (10 or more characters)
     and optionally `CP_BOOTSTRAP_ADMIN_NAME`: the first admin, created once on the empty
     volume (see Sign-in)
   - the API keys the team uses (Semrush, Ahrefs, PageSpeed, GA4, vault key and so on),
     copied from the workstation's `.env` one by one, never committed
6. **Public address.** Settings, Networking: Generate Domain (or add the custom domain).
   `start.sh` adds it, and Railway's health-check host, to `CP_ALLOWED_HOSTS`, and sets
   `CP_APP_BASE_URL` from it. A custom domain must also be added to `CP_ALLOWED_HOSTS`.
7. **Health check.** Settings, Deploy: Healthcheck Path `/` (see Health check).
8. **Deploy**, then open the address, sign in with the bootstrap admin, choose a new
   password when asked, and add the team on the Accounts page. Then delete
   `CP_BOOTSTRAP_ADMIN_PASSWORD` from the variables (it is no longer used).

## Sign-in

A server that listens beyond its own machine requires sign-in for every `/api/` route,
reads included. Only the web app's files (`/`, scripts, styles) load without it, so the
sign-in page can show. The server refuses to start on a public address while no account
exists, so a fresh volume needs its first admin before the first start:

- **Bootstrap variables** (the Railway way): when the volume is mounted (on Railway,
  every data folder, `/data` itself included, lies under `RAILWAY_VOLUME_MOUNT_PATH`;
  `/data` and `/data/` are both fine) and holds no accounts, `start.sh` runs
  `cli accounts bootstrap-admin`, which creates an admin from
  `CP_BOOTSTRAP_ADMIN_USERNAME` / `CP_BOOTSTRAP_ADMIN_PASSWORD` when the volume has no
  accounts, and does nothing once any account exists, so the variables can never add or
  reset an admin later. The password is temporary: it must be changed at the first
  sign-in. A password under 10 characters stops the start with the reason in the deploy
  log, and so does a missing volume (an admin on the container's own disk would be wiped
  at the next deploy). The settings are removed before the server starts, so no process
  of the app sees them, and every start reminds you to delete them once accounts exist.
- **Command line**, where a shell is available before the server starts:
  `python -m src.modules.content_processor.cli accounts create-admin --username <name>`.

## Memory

Railway containers have 1 to 4 GB of memory and shared vCPUs. Measured on real sites:

| Work | Peak memory per batch |
| --- | --- |
| HTML-only scrape (browser renders, state exploration) | 0.8 to 1.2 GB |
| PDF-heavy scrape (documents and OCR as well) | 1.5 to 2.5 GB |
| Web app server, idle | about 250 MB plus the parsed runs it keeps |

The image also carries two CPU models, each downloaded into `/data/model_cache` at
first use and held in memory while in use:

| Model | Used by | Memory |
| --- | --- | --- |
| Embedding model (the `fallback` extra) | search, semantic similarity, the bot, when no Ollama is reachable | about 300 to 500 MB |
| Contradiction model (`CP_NLI_LOCAL`, on by default; about 87 MB download) | the statement contradiction audit in project reports | about 300 MB |

A project report can hold both at once, on top of a scrape. Choose **4 GB**. On a 2 GB
service set `CP_NLI_LOCAL=false` (the statement audit then lists pairs from rule signals
only, as "probable") and keep to HTML-only sites.

Rules that keep a 2 GB container alive:

- `CP_DOC_PARALLEL_TASKS=1` (set in the image). One document is read at a time; 2 is
  acceptable at 4 GB. Never 4 (the workstation default) in a container.
- One scrape at a time. The shared queue already enforces this for the whole instance;
  do not run a second instance against the same data folder.
- Scrapes and project reports already run in their own processes, so the server's own
  memory does not grow with the largest site. The server keeps at most
  `CP_RUN_CACHE_ENTRIES` (default 4) fully parsed runs in memory; lower it to 2 at 1 GB.
- Choose the 4 GB size for PDF-heavy clients, or lower the batch size of their scrapes.

## Persistent volume

Mount one volume at `/data` (the image's `CP_DATA_ROOT`). `deploy/start.sh` places these
under it unless their own variable is set:

| Folder | Variable | What is lost without it |
| --- | --- | --- |
| `/data/app_data` | `CP_APP_DATA_ROOT` | projects, URL lists, scrapes, reports, the unlock-token key, the email outbox, accounts and the record of sign-ins and downloads (`audit/user_actions.jsonl`) |
| `/data/logs` | `AUDIT_LOG_PATH` (`/data/logs/audit.jsonl`) | the app's own log (scrapes, errors, warnings) |
| `/data/evidence` | `CP_EVIDENCE_ROOT` | the captured pages every claim cites |
| `/data/url_history` | `CP_URL_HISTORY_ROOT` | the latest capture of every URL (reuse between scrapes) |
| `/data/knowledge_store` | `CP_KNOWLEDGE_ROOT` | the search index of each website (SQLite, when Postgres is not used) |
| `/data/model_cache` | `CP_MODEL_CACHE_DIR` | the downloaded CPU embedding model (only with the `fallback` extra) |
| `/data/spend` | `CP_SPEND_DIR` | paid-tier spend and approval logs (the caps rely on them) |
| `/data/exports` | `CP_EXPORTS_DIR` | the analyst API's exports folder (`--exports`) |

Railway: add a volume to the service and set its mount path to `/data`. The image runs as
root, so a freshly created volume is writable without further steps.

Sign-in fails closed. Once the server listens beyond the container and the accounts file
(`/data/app_data/accounts/accounts.json`) cannot be found, for example because the volume
is not mounted, every `/api/` request gets `503` until an admin exists again. It is never
opened to anyone.

## Health check

There is no `/healthz` route. Point the platform's health check at `/`: it serves the
built web app's `index.html` and answers `200` without a sign-in (only `/api/` routes are
locked), so a `200` there means the server is up and the image's web app is in place.

On Railway, open the service's Settings, set **Healthcheck Path** to `/`, and leave the
timeout at its default of 300 seconds (`RAILWAY_HEALTHCHECK_TIMEOUT_SEC` raises it).
Railway sends the check with the Host header `healthcheck.railway.app`, which the host
guard would refuse with `400`, failing the deploy. `start.sh` therefore adds
`healthcheck.railway.app`, and the service's `RAILWAY_PUBLIC_DOMAIN`, to
`CP_ALLOWED_HOSTS` whenever it runs on Railway (it sees `RAILWAY_ENVIRONMENT_NAME` or
`RAILWAY_SERVICE_ID`). Entries already in the list are kept and not repeated. Railway
owns that name, so a browser page cannot use it to reach the app (the DNS-rebinding
guard still holds).

The repository has no `railway.json`: Railway marks config-as-code as deprecated, so the
path is set in the service settings. Railway checks only at the start of a deploy, not
afterwards. Another platform's health check needs its own `Host` value added to
`CP_ALLOWED_HOSTS` by hand.

## Environment variables for a deployment

Set these on the service (see `.env.example` for every setting):

| Variable | Value | Why |
| --- | --- | --- |
| `PORT` | set by Railway | the server listens on it (`start.sh` passes it as `--port`) |
| `CP_BIND_HOST` | `0.0.0.0` (image default) | reachable from the platform's proxy |
| `CP_ALLOWED_HOSTS` | `myapp.up.railway.app` or `*.up.railway.app` | the server refuses every other `Host` header (DNS-rebinding guard). On Railway, `start.sh` adds `healthcheck.railway.app` and `RAILWAY_PUBLIC_DOMAIN` itself (see Health check) |
| `CP_ALLOWED_ORIGINS` | usually unset | hosts in `CP_ALLOWED_HOSTS` are accepted as origins; add a full origin only when the pages are served from another address |
| `CP_APP_BASE_URL` | `https://myapp.up.railway.app` | links in queue emails; on Railway `start.sh` sets it from `RAILWAY_PUBLIC_DOMAIN` when unset |
| `CP_BROWSER_CHANNEL` | `chromium` (image default) | no Google Chrome in the image; the bundled Chromium is used |
| `CP_DOC_PARALLEL_TASKS` | `1` (image default) | see Memory |
| `CP_CONTENT_AUDIT_MAX_PAGES`, `CP_CONTENT_AUDIT_WORKERS` | `500`, `2` (defaults) | Content Auditor: pages per audit, pages audited at once (CPU only). Its engine keeps a small SQLite file under the app data folder (`COIE_DATABASE_URL` to move it); it never reads `DATABASE_URL` |
| `CP_LITE_SCAN_MAX_PAGES`, `CP_LITE_SCAN_PER_SECTION` | `150`, `3` (defaults) | competitor lite scans: pages per scan, pages per address section; plain downloads, no browser, so memory stays low |
| `CP_PDF_FONT`, `CP_PDF_FONT_BOLD` | optional paths to `.ttf` files | the PDF downloads' font; without them the built-in Latin font is used and other scripts show as `?` (a Noto or DejaVu font on the volume covers them) |
| `CP_RENDER_NAVIGATION_TIMEOUT_S`, `CP_RENDER_MAX_PAGE_TIME_S`, `CP_RENDER_SETTLE_WINDOW_S` | `30`, `150`, `12` | how long the browser waits for a page to arrive, for one whole page, and for it to stop changing; raise the first two on a slow link, where every render would otherwise fail as `render_timeout` and open the website's circuit |
| `CP_DATABASE_URL` | optional Postgres DSN | the task ledger and, with pgvector, the knowledge base; without it the SQLite store under `/data` is used |
| `CP_SMTP_*`, `CP_SMTP_FROM` | optional | queue emails; otherwise they are written to `/data/app_data/outbox/` |
| `ENVIRONMENT` | `production` | refuses to boot with guardrails off |
| `CP_BOOTSTRAP_ADMIN_USERNAME`, `CP_BOOTSTRAP_ADMIN_PASSWORD`, `CP_BOOTSTRAP_ADMIN_NAME` | first deploy only | the first admin on an empty volume (see Sign-in); delete the password once it has been changed |

## The browser in the image

Scrapes render pages with a real browser. On a workstation that is the installed Google
Chrome (`CP_BROWSER_CHANNEL=chrome`); when Chrome is absent the renderer falls back to
Playwright's bundled Chromium by itself (`src/integrations/browser_client.py`, `start()`).
The image sets `CP_BROWSER_CHANNEL=chromium` so the bundled browser is used straight away,
without a failed Chrome launch first. The Dockerfile installs that Chromium and its system
libraries (`playwright install --with-deps chromium`) into `/ms-playwright`, pinned to the
Playwright version in `pyproject.toml`'s `browser` extra. Chromium runs with its sandbox
off (Playwright's default), which is what lets it run as root in a container.

## Building and running elsewhere

```sh
docker build -t content-processor .
docker run --rm -p 8780:8780 -v cp-data:/data \
  -e CP_ALLOWED_HOSTS=localhost,127.0.0.1 -e CP_APP_BASE_URL=http://localhost:8780 \
  content-processor
```

Then open http://localhost:8780/. A smaller image leaves out the fonts for CJK scripts
(`fonts-noto-cjk`, about 60 MB) when no client site uses them.

## What the image does not include

- Ollama or any model server: the CPU embedding model (the `fallback` extra, in the image)
  stands in, downloaded into `/data/model_cache` at first use (about 220 MB). To use an
  Ollama on the private network instead, set `CP_MODEL_ENDPOINT` to its private address
  (private addresses are accepted as they are). `CP_ALLOW_REMOTE_MODEL_ENDPOINT=true` is
  only for a model server of your own on a public https address, and page text is sent
  to it. A slimmer image without it:
  `--build-arg EXTRAS=browser,docs,unblock,office,pdf`.
- Tesseract language packs beyond `eng` and `osd`: add `tesseract-ocr-<lang>` packages to
  the `apt-get install` line for the client's languages.
- Bright Data credentials (paid tiers stay off until `BRIGHTDATA_ENABLED=true` and caps are set).
