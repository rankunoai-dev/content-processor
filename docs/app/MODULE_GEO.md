# Module: AI answers (GEO content)

Status: **step 1 built 2026-12-01** on `feat/geo-content` (`src/modules/geo/`). Design and later steps: [RFC 0008](../rfc/0008-geo-content-module.md).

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

## Not yet (RFC 0008 steps 2–7)

- Prompt-to-page matching on the knowledge base, and the ranking diagnosis from Search Console and Semrush.
- The cause trees and a priority-scored action plan.
- Cited competitor passages through the live reader.
- Briefs and drafts (Claude Opus 5.5 or a context pack), citation-checked, with compliance flags.
- The off-site and technical sheets: AI-crawler robots check, broken cited URLs, Bing indexing.
- The measurement plan.
- In-app capture through Bright Data, off until keys and caps are set.
