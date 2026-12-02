# Module: AI answers (GEO content)

Status: **steps 1-7 built 2026-12-01/02** on `feat/geo-content` (`src/modules/geo/`). Design: [RFC 0008](../rfc/0008-geo-content-module.md).

The analyst uploads the team's **prompt-tracker report**. It holds, for every prompt on every AI platform, run twice:

- whether the client and its competitors are cited and mentioned;
- the cited URLs of each run and the citation overlap between runs;
- mention snippets and the full answers.

The module reads every row against the project's **setup** and shows where the client stands. Later steps match each prompt to the client's own pages and rankings and write the actions. **Nothing is sent to any AI platform:** step 1 reads only the uploaded file.

## The setup form

The setup is saved per project in `<app data>/geo/<project>/setup.json`. Until it is saved, a draft prefilled from the project is used: the client's name, the client websites' domains, and the competitor websites.

| Section | Fields |
|---|---|
| A. Brand and market | brand names and aliases in every language, product names that count as a mention, owned domains, market, answer languages, compliance profile |
| B. Competitors and labelled sources | name, domains, other names; kind (competitor, aggregator, publisher, regulator, ignore); read (track only, read cited pages live, scrape key pages) |
| C–D. Prompts and platforms | prompt source (upload, capture, both); platforms analysed: ChatGPT Search, Google AI Overview, Google AI Mode, Copilot, Perplexity, Gemini, Claude |
| E. Content scope and rules | focus topics, buying stages, content types, pages never to change, folders for new pages, brand and tone guidelines, approved claims, claims never to make, compliance reviewer |
| F. Off-site | include off-site actions, outlets never to approach |
| G. Output | diagnosis / briefs / drafts, writer (context pack $0 or Claude Opus 5.5), cost limit per report, draft languages, holdout share |

On saving, the setup refuses:

- a competitor name that is also a client name;
- a competitor domain that is also an owned domain;
- an unknown platform;
- a malformed reviewer email.

## Reading a tracker report

`importer.read_tracker` reads `.xlsx` (the largest sheet) or `.csv`.

**Columns.**

- Headers are matched to fields (`importer.FIELDS`); the team's Hong Kong layout is recognised by name.
- For other layouts, a mapping field → header can be passed.
- Prompt and platform are required.

**Cell values.**

- Rates such as "1 of 2 (50%)" give the number of runs and hits.
- Citation cells such as "1. hsbc.com.hk - https://…" give each run's sources in order.
- URLs are normalised: host lower-cased, fragment removed, `utm_*`, `gclid`, `fbclid` and `srsltid` removed.
- Platform names are normalised ("COPILOT" reads "Copilot").

**What is kept.** The upload, its rows (`import.json`) and the workbook are kept under `<app data>/geo/<project>/imports/<import id>/`.

## What the module reads itself

The tracker's Yes/No flags are kept, but the module reads the evidence first.

**What counts.**

| The client is | when |
|---|---|
| **cited** | a run cites an owned domain (subdomains count) |
| **mentioned** | the run's answer names a brand or product name |

- Names in spaced scripts match as whole words. Captured answers glue words ("ManulifeSun Life"), so a capital letter after the name still ends it.
- Names in Chinese and other unspaced scripts match as substrings, which catches 宏利.
- Competitors are read the same way, from their domains and names.
- Where the tracker's flags differ, the row says so.

**First check on the Manulife Hong Kong tracker.** The tracker's competitor columns are empty, yet the answers name or cite competitors in 320 of 416 rows. The tracker also counted manulife.com pages for other countries (Singapore, the Philippines) as citations, and missed answers that name 宏利.

**Per row.**

- **State:** cited and mentioned, cited not mentioned, mentioned not cited, neither.
- **Steady:** the client's presence is the same in every run.
- **Competitors** cited and named.
- **Open slot:** under 30% of the cited sources repeat between runs.
- **Owned pages cited**, the **top sources** with their kind, and a **first step** from the state and the kind of source that wins.

**Source kinds** (`classify.kind_of`) are decided in this order:

1. the setup's owned domains;
2. the setup's competitors and labelled sources;
3. well-known regulators and government suffixes, forums and video, reference sites, aggregators and publishers;
4. otherwise "not labelled".

Search-engine self-links (`google.com`) are counted but never shown as a winning source.

## The workbook

| Sheet | What it shows |
|---|---|
| Summary | Citation rate, mention rate and share of voice; rows per state, not steady, open slots, competitor present, owned pages cited, disagreements with the tracker, platforms left out |
| By platform, By topic | The same figures per platform and per topic |
| Prompt diagnosis | One row per prompt × platform, gaps first (competitor present and open slots first within them): state, cited and mentioned "n of runs", steady, competitors cited and named, overlap, owned pages cited, top sources with kinds, first step, disagreement |
| Cited sources | Every cited domain with its kind, citations, rows, rows where the client is absent or named, platforms, topics, most cited pages |
| Competitors | Each competitor of the setup: rows citing it, rows naming it, rows where it is in the answer and the client is not |
| Suggested competitors | The domains cited most that are not the client's, with a first guess of their kind and whether the setup has them |
| Setup used, How to read | The setup this workbook was built with; the method |

## API

| Route | What |
|---|---|
| `GET /api/geo/fields` | The fields a column mapping may name |
| `GET /api/projects/{id}/geo/setup` | The saved setup, or the draft |
| `POST /api/projects/{id}/geo/setup` | Save it (unlock token) |
| `POST /api/projects/{id}/geo/import` | `{file_name, content_base64, mapping?}` (25 MB at most, unlock token) |
| `POST /api/projects/{id}/geo/rebuild` | Read the latest import again with today's setup (unlock token) |
| `GET /api/projects/{id}/geo` | The latest import's summary (read in memory) |
| `GET /api/projects/{id}/geo/workbook` | Its workbook |

## In the app

The project tab **AI answers (GEO)** has two parts.

**Prompt-tracker report.**

- Upload the report, download the workbook, or read the latest report again.
- Headline figures, and a table per platform.
- The suggested sources, each added to the setup with one click as a competitor or another source.

**Setup.** The form in sections A–G.

## The full build (steps 2-6): `build.full_build`, in the background from the tab

Started with **Build the full report** (`POST .../geo/build`), it runs in a thread with its status and an ETA (kind `geo_build`, per prompt) and writes `build.json`, `briefs/A###.md` and the workbook next to the import. Network: the cited third-party pages (live reader, `CP_GEO_MAX_LIVE_READS`, 30), the client's robots.txt and its cited addresses (`CP_GEO_MAX_URL_CHECKS`, 60); nothing to any AI platform.

| Step | Module | What it does |
|---|---|---|
| 2. Matching | `match.py`, `context.py` | Each prompt searched in the client's knowledge base (the analyst retriever: meaning + keywords + reranker; without a reranker, a meaning score of 0.5 at least); the best page, its passage, whether it is in the first 30% of the page; the prompt's searches = Semrush keywords and Search Console queries sharing at least two content words (60%+ of the search's words); the client's best position and whether its ranking page is the matched page; the page's facts from the page report, GA4 (conversions, AI-assistant sessions), the theme map (buying stage) and the stamps (noindex, canonical elsewhere) |
| 3. Causes and plan | `diagnose.py` | Each row down its state's cause tree: a failing cited client address -> **fix**; cited and mentioned -> **defend** (unsteady noted); cited, not mentioned -> **update** (name the brand in the cited passage; third-party mentions as a second cause); otherwise no page -> **create**, a page that does not rank for the prompt's searches -> **ranking** ("ranking unknown" when the project has no search data), not extractable (answer below the first third, noindex, canonical elsewhere, thin, no question heading) -> **update**, third-party sources win -> **offsite**, else **update** (compare with the winners). Actions merged (one per page, one create and one off-site per topic) and scored `demand x value x severity x steadiness x winnability / effort` (all factors kept; 0-100 relative). The holdout (`holdout_share`, a stable hash of the prompt) gets no action. |
| 4. Winning pages | `sources.py` | For create, update and ranking actions: up to three cited non-client pages per action (best positions, one per domain) read live; when a page refuses the free reader and Bright Data is configured, through the Web Unlocker (`paid.unlocker_reader`); the passage answering the prompt, its position, figures, question headings, the brands it names, whether it is dated; compared with the client's passage |
| 5. Briefs | `briefs.py` | One Markdown brief per top action (`CP_GEO_BRIEFS`, 20): why, the prompts and platforms, the client's page and passage (and its text), the client's other passages, the searches, what the winning pages do (theirs: compared, never copied), the setup's rules and compliance profile, and the shape per action type |
| 6. Off-site, technical, measurement | `technical.py` | Off-site: every third-party source cited, by topic, with rows where the client is absent, competitors it names, Domain Rating and links from the backlink data, the media-mention reports (`POST .../geo/media`) and an honest angle per kind. Technical: robots.txt per owned domain for OAI-SearchBot, ChatGPT-User, GPTBot, Googlebot, Google-Extended, Bingbot, PerplexityBot, Perplexity-User, ClaudeBot, Claude-SearchBot, Claude-User, Applebot-Extended, CCBot (what blocking each does); cited client addresses checked (404/410/5xx = broken; 401/403/429 = "refuses automated checks"); Copilot readiness of the matched pages. Measurement: each prompt's group (acted on / held back), its rates now, the matched page's GA4 AI-assistant sessions, the next tracker run; changes since the previous import |

New sheets after the step-1 sheets: Action plan, Cause per row, Winning pages, Briefs, Off-site, AI crawlers (robots.txt), Cited client addresses, Copilot readiness, Measurement plan, Changes since last report, Build notes.

## Drafts (step 5): the `geo-answer-draft` analyst card

**Draft as context packs** or **Draft with Claude** on the chosen actions (`POST .../geo/drafts`) starts one run of the card per action through the analyst module (its budget caps, data policy and citation check apply). The card prefetches `get_geo_brief` (a new analyst tool, module `geo`; also in Claude Desktop under the new `geo` scope), `search_knowledge` on the main prompt in the client's website, and the target page. Every statement must cite a client passage; a fact without one goes under "Needs a source from the client". `GET .../geo/drafts` shows each run and the compliance flags of its draft (`compliance.check_text`: superlatives and absolute promises, comparisons naming a competitor, the setup's claims never to make, figures without a source reference, the profile's reminders, no reviewer named; "must fix" for regulated profiles).

## Capture in the app (step 7): `capture.py`, Bright Data

Off until `CP_GEO_CAPTURE_ENABLED=true`, `BRIGHTDATA_API_TOKEN`, a dataset id per surface (`CP_BRIGHTDATA_DATASET_CHATGPT`, `_AI_MODE`, `_AI_OVERVIEW`, `_COPILOT`, `_PERPLEXITY`, `_GEMINI`) and `CP_GEO_CAPTURE_MONTHLY_CAP_USD` (0 = unset) are set. Each prompt asked `CP_GEO_CAPTURE_RUNS` (3) times per ticked surface in the setup's country through `POST /datasets/v3/scrape` (an asynchronous snapshot is followed); every call priced at `CP_GEO_CAPTURE_USD_PER_ANSWER` before it is sent and reserved under a file lock (`paid.GeoBudget`, cents, `<app data>/geo/units.jsonl`) against the run cap and the month; a pacer and 429 retries; requests only to `api.brightdata.com` or a stand-in on this computer. Raw records are kept (`geo/<project>/captures/<time>/`); the answers become an import (`method = captured_ui`) read like an upload. chatgpt.com is captured as users see it: a decision of 1 December 2026, accepting the conflict with OpenAI's terms.

## More routes

| Route | What |
|---|---|
| `POST /api/projects/{id}/geo/build`, `GET .../geo/build` | Start the full build (unlock token), its status and ETA |
| `GET .../geo/actions` | The plan, briefs, notes, blocked crawlers, broken addresses, holdout, changes |
| `GET .../geo/briefs/{A###}` | One brief |
| `POST .../geo/drafts`, `GET .../geo/drafts` | Draft actions (`pack` or `claude`); the runs and their compliance flags |
| `POST .../geo/media` | A media-mention workbook or CSV (outlets, mentioned, last 12 months, sentiment) |
| `GET .../geo/capture`, `POST .../geo/capture` | The capture's size, cost and refusal; start it (unlock token) |

## Checked on real data (1-2 December 2026)

- **John Hancock** (six prompts, against the real knowledge base): four answered prompts matched to the right client pages (beneficiary change -> the life-insurance help centre; claim payouts -> the payouts article), two new-content actions (long-term care costs, term life for seniors), a defend action for Vitality; johnhancock.com answers 403 to the checker, reported as "refuses automated checks", not broken; most winning pages (NerdWallet, Policygenius, Forbes, Investopedia) refuse the free reader: the Bright Data unlocker reads them once configured.
- **Manulife Hong Kong** (416 rows, no scrape of manulife.com.hk yet): 21 actions in 66 s (8 create per topic, 7 defend, 6 update), off-site led by bowtie.com.hk (162 citations, 53 rows where Manulife is absent), the Insurance Authority and 10life; every AI crawler allowed on manulife.com.hk; 52 rows held back as the comparison.
