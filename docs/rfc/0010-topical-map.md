# RFC 0010: Topical map (keyword themes, pages to build, and what to do first)

**Status**: Steps 1-6 built on `feat/topical-map`, tested on GEP · **Date**: 2026-12-03

**Goal**: the theming module produces, from a project, the reports the analysts make by hand: every search grouped into themes and pages, the client's own page for each, where competitors are ahead, and what to do first. It must work with whatever the project has: no Search Console, no GA4, or only part of the website scraped.

**References**: `Alix Topical map.xlsx` (23,525 keywords, 413 pages, 13 themes) and `In-depth Keyword Analysis - PDS (1).xlsx` (11,735 keywords, 6 suites, 58 clusters, 2 competitors).

## 1. Decisions in short

1. **Start from searches, not pages.** Today's theme map groups scraped pages by shared words. On GEP it gives 625 themes with names such as "AI | GEP" and "NEWS RELEASE". It stays, as one input.
2. **Uploaded exports are the main source; API units fill the gaps.** An Alix-sized list costs about 235,000 Semrush units; the monthly cap is 20,000. The same data exported from the Semrush or Ahrefs website uses no API units.
3. **The analyst approves the theme list, then the engine sorts the keywords.** Claude labels them in batches; a local model checks the labels and replaces Claude when it is off.
4. **Never turn "unknown" into "none".** A missing difficulty is not 0, and a page we have not read is not a missing page.
5. **Every figure in the text comes from the same data as the tables.**

## 2. What the manual reports contain, and where each part comes from

| Column or sheet | Best source | If that is missing | Exists today? |
|---|---|---|---|
| Keyword list | Uploaded Semrush / Ahrefs / Google Ads exports, Search Console | Semrush API for top keywords; words from the client's titles and H1s | Semrush export yes; the rest partly |
| Monthly searches, CPC | Semrush or Ahrefs | Search Console impressions, shown in their own column, never added to searches | Yes |
| Difficulty (KD) | Semrush or Ahrefs | "unknown" | Semrush API pull does not ask for it (section 7) |
| Intent | Semrush `In` column, else rules | Rules (`research/intent.py`) | Rules only |
| Client position, ranking URL | Search Console (real), else Semrush / Ahrefs | "not known" | Yes |
| Competitor positions | Semrush / Ahrefs per competitor | Left blank, with a note | Semrush yes |
| Ads cost, "we run ads" | Google Ads search-terms and keywords exports | Columns left out | **No.** New importer |
| Theme / suite, page / cluster | Approved theme list + labelling (section 5) | Local model | **No** |
| Page type, funnel | Rules per page group | Same | Partly |
| Business fit | Offering catalog + setup form | Analyst fills it in | Catalog yes |
| Already have a page, existing URL | All known client URLs (section 4) | "not found in the N URLs known" | Partly |
| Topical gap, URL comparison | Competitor scrape or lite scan, theme by theme | Competitor ranking URLs only | Partly |
| "Near me" list | Keyword rules + positions | Same | **No** |
| Not-offered list with reasons | Offering catalog + labelling | Analyst review | **No** |
| AI visibility | GEO module | Left out | Yes |
| Conversions and value per page | GA4 | CPC as a rough value, labelled | Yes |

Google Ads matters more than expected: 14,406 of Alix's 23,525 keywords (61%) were found in its ads search terms.

## 3. What the manual reports get wrong (do not copy)

| Found in the workbooks | Effect | Rule here |
|---|---|---|
| "transfer on death deed" and "...deeds" each count 14,800 | Alix totals 8.4M searches; merging plurals and word order gives 5.0M | Keep both rows, count demand once |
| Difficulty 0 on 18,830 keywords, 467 of them with 1,000+ searches | Many are probably missing values, read as "easy", and they drive the priority list | Blank is unknown; never ranks as easy |
| "krnl executor", "xeno executor" (game scripts) inside the Executor theme | False demand | Relevance check, with an excluded list |
| One article is the "existing page" for 13 planned pages | 13 pages told to optimise the same URL | One URL serves one planned page; the others merge or are built |
| "Already ranks: Y" at position 91 | Looks covered | Bands: 1-3, 4-10, 11-20, 21-100, none |
| Priority cannot be recomputed from the columns shown | Nobody can defend the order | Every factor has its own column |
| PDS states both 11,735 and 10,884 keywords | Client sees two totals | Text generated from the tables |

## 4. Setup: what the engine asks for, and what it does on its own

**Readiness check first.** Before any spend, a screen lists every source as connected, uploaded, missing or over its cap, with what each missing one removes from the report and what the pull would cost.

**Client URLs.** The engine joins every address it can find for free: scraped pages, project addresses, sitemaps, Search Console pages, ranking URLs and GA4 landing pages. Then:

| Share of known URLs scraped | What happens |
|---|---|
| 80% or more | Full result |
| Less | Works on all known URLs. Unread ones are matched by address and ranking keyword, marked "not read" |
| No sitemap and fewer than 50 URLs | Asks for a URL list (paste or upload), or continues with a warning |

Rows may offer "scrape these 40 pages" for unread pages that matter; a person starts it.

**Setup form** (prefilled): country and language, brand names, competitors, services offered and *not* offered, places served, section of the website (for one business line), sources allowed, spending limit for this run.

**What each situation gives:**

| Project has | Result |
|---|---|
| Everything | Full report |
| No Search Console | Positions from Semrush / Ahrefs; no branded click share; lower confidence |
| No GA4 | No conversion value; CPC used, labelled |
| No Google Ads | No paid-to-organic sheet |
| No Semrush or Ahrefs, API or export | Search Console only: themes and page mapping, no searches per month and no competitors |
| Only a scrape | Themes and pages from content; demand "unknown"; not presented as a keyword report |
| Prospect, nothing connected | Exports + sitemap only |

## 5. How it works

```
sources -> keyword list -> clean -> theme list (analyst approves) -> label
        -> page groups -> match to client URLs -> decide -> score -> workbook, app, cards
```

1. **Collect.** Order: uploaded exports, shared capture cache, free APIs, paid APIs last. Each value keeps its source and date. A stopped run resumes.
2. **Clean.** Merge variants for counting; mark client brand, competitor brand, "near me", place names, language. Nothing is deleted: excluded keywords go to their own sheet with the reason.
3. **Theme list.** Suggested from the offering catalog, the site's menus, the biggest keywords and Ahrefs parent topics. The analyst renames, merges and approves. Saved per project, so the next run keeps the same themes.
4. **Label.** Claude Haiku 5.5 assigns theme, page topic and fit in batches, limited to the approved list. The local model learns from the labels and flags disagreements; those and low-confidence rows go to "Needs review". Analyst corrections are kept and reused.
5. **Page groups.** Inside a theme, keywords share a page when several signals agree: same parent topic, same ranking page, close meaning. Live search results are checked only for large groups the signals disagree on.
6. **Match to the client's URLs.** Search Console landing page first, then ranking URL, then page content. The current cannibalisation plan settles conflicts.
7. **Decide.** Optimise, build, merge, fix (page exists but is blocked or failing), defend, or leave.
8. **Score.** `extra visits x business fit x funnel value x chance of ranking / effort`. Extra visits come from deduplicated searches and the click curve already in use. Unknown factors count as neutral and are listed.

### Why this method: tested on the analysts' own labels

Offline, $0, on this machine. "Correct" means the same group as the analysts chose, on keywords the engine had not seen.

| Method | PDS suites (6) | PDS clusters (58) | Alix themes (13) | Alix pages (410) |
|---|---|---|---|---|
| Matching by meaning to the theme names | 56% | 35% | 38% | 45% |
| Same, with 25 examples per group | 68% | 61% | 53% | 56% |
| **Learning from 5% labelled keywords** | **88%** | **72%** | **76%** | 47% |
| Learning from 10% | 91% | 78% | 79% | 54% |
| Learning from 10%, its surest 60% | 98% | 91% | 93% | 69% |

- Grouping by shared ranking page alone matches the PDS clusters 59-67% of the time, so it is a supporting signal.
- Pages are the hard level: 410 groups that overlap. That is why page groups use several signals and a review step.
- The labels are imperfect (section 3), so these are agreement figures, not accuracy.
- Claude labelling ran on GEP (see section 13); it has not been scored against the analysts' labels.
- Speed: 23,525 keywords embedded in 37 seconds.

## 6. Cost and caps

Current caps: Semrush 20,000 units a month (11,000 a pull), Ahrefs 5,000 (2,000 a pull), Bright Data $10, Claude $20.

| Call | Cost | Under today's caps |
|---|---|---|
| Semrush keywords of a domain (searches, KD, CPC, intent, position, URL) | 10 units a keyword | 2,000 keywords a month |
| Semrush metrics for a chosen list | 10 units a keyword, 100 a call | Same budget |
| Semrush live top 10 for one keyword | 100 units | Only disputed groups, at most 20 a run |
| Ahrefs keywords of a domain | about 24 units a keyword | About 200 a month: use exports |
| **Ahrefs parent topic for a chosen list** | 2 units a keyword (minimum 50 a call) | 1,000 a pull |
| Search Console, GA4, sitemaps | Free | Search Console returns at most 50,000 rows a day per search type |
| Claude Haiku labelling, 25,000 keywords | Estimated under $1 | Fits |

Default split of one run's Semrush units: client 40%, competitors 40%, metrics for keywords without them 10%, disputed groups 10%. The worst case is shown and reserved before the run; reaching a cap keeps what was collected and says what is missing.

Semrush marks its v3 API as deprecated, so calls go through one adapter that can move to v4.

## 7. Breaking points found in today's code

| # | Problem | Effect | Fix |
|---|---|---|---|
| 1 | Semrush pull does not ask for difficulty or intent, which come at no extra cost | Every API keyword has no KD | Add two columns |
| 2 | Search Console pull reads one page of 5,000 rows | PDS had 105,255 | Read further pages, day by day |
| 3 | Shared cache keeps the limit a list was cut at, but nothing checks it | 200 is read as the whole website | Refuse a list cut far shorter than asked |
| 4 | Cache slicing keeps only keywords on scraped pages or matching topic words | Removes exactly the gaps we look for | The topical map reads the unsliced list |
| 5 | Keyword importer does not know Ahrefs columns ("Current position", "Current URL") | Ahrefs exports refused | Add names and UTF-16 |
| 6 | John Hancock's search, Search Console, backlink and GA4 data is dummy data imported as if real | A client report with invented numbers | Mark and block it; re-import real data |
| 7 | Snapshots are one JSON file | 100,000 keywords strain 1-4 GB of memory | SQLite per run, read in parts |
| 8 | Page themes change at each rebuild and other modules follow them | Reports shift without a reason | Approved theme list with fixed ids |

## 8. Edge cases

| Case | Handling |
|---|---|
| Client competes with its own brands | Brands are client websites, never competitors |
| Same keyword from Semrush and Ahrefs with different searches | One main provider per run; the other kept for reference |
| Several countries or languages | One map per market; never summed |
| Keywords too new or too rare for tools | Kept with Search Console impressions |
| Search Console hides rare queries | Report says totals are incomplete |
| "Near me" and city keywords | Own sheet; one location page pattern, not hundreds of pages |
| A competitor's brand | Own group; used only for comparison pages |
| A keyword fits two themes | One main theme, second noted |
| One page ranks for many topics | Owner decided once; the rest merge or are built |
| Two client pages rank for one keyword | Sent to the cannibalisation plan |
| Page exists but is noindex, redirected or failing | "Fix", not "build" |
| PDF ranks instead of a page | Suggest an HTML page |
| Seasonal searches | 12-month average, peak month when known |
| Regulated subjects (insurance, legal) | Compliance profile from the GEO setup |
| Excel: text starting with `=`, more than 1M rows | Escaped; split over sheets |
| Wrong or old export uploaded | Columns, country and date shown before import |
| Confidential project | No shared cache and no Claude; local model only |
| Claude off or over its cap | Local model on the analyst's labels; lower confidence shown |
| Two people build at once | Second one waits |
| Website redesign between runs | Redirects followed; old URLs kept as aliases |

## 9. Output

**Workbook** (the analysts' layout): Summary · Themes · Do first · Pages · Keywords · Existing pages to improve · Competitor gaps · Topical coverage · Paid to organic · Near me · New topics · Excluded with reasons · Needs review · Build plan · Sources and limits. A sheet without data is left out, and the last sheet says why.

**App**: the Themes tab gets "Topical map" beside today's "Site themes": readiness, theme approval, themes table, pages, review queue, build with countdown, download.

**Changes since last time**: positions gained, pages built, themes growing.

## 10. Other modules and action cards

| Where | Addition |
|---|---|
| New tool `get_topical_map` | Read by cards and Claude Desktop |
| Cards "Keyword-to-Page Mapping", "High-Value Keyword Treemap", "Topic Cluster & Pillar Map" | Read the finished map instead of regrouping 200 keywords each time |
| Card "Content brief" | Starts from a planned page with its keywords and competitor pages |
| New card: Paid-to-organic shift | Which ads terms to support with pages. Savings are a range, never the full ads cost |
| New card: Local search plan | "Near me", location pages, Google Business Profiles |
| New card: Theme strategy | One theme: hub, supporting pages, links, order of work |
| Gap Analysis | One finding per planned page, not per keyword |
| GEO | Prompts matched to the same themes; planned pages reused |
| Monitoring | Visibility per theme over time |
| Lite scan | Reads competitor pages in the themes that matter, not 150 spread over the site |
| Internal link audit | Links from hub to supporting pages |
| Content Auditor | Checks a page against its planned keywords |
| Portfolio | Themes won and lost per client |

## 11. Build order

| Step | Work | Done when |
|---|---|---|
| 1 | Fix breaking points 1, 2, 3, 5, 6 | KD filled on an API pull; a 100,000-row Search Console property read in full |
| 2 | Keyword list: importers (Ahrefs, Google Ads), URL list, readiness screen | Alix and PDS exports load with matching counts |
| 3 | Clean, theme approval, labelling, review queue | On PDS: 90% of suites and 80% of clusters match the analysts |
| 4 | Page groups and matching to client URLs | Analyst accepts at least 80% of 100 sampled pages; no URL owned twice |
| 5 | Decisions, scoring, workbook | Every total recomputes from the Keywords sheet |
| 6 | App screens, tool, cards | First real client report |
| 7 | Other modules, changes over time | Second run keeps theme ids |

Step 3 is the go / no-go point: if Claude labelling misses the target, the approved list plus analyst review still works, with more manual checking.

## 12. Open decisions

1. **Exports or higher caps?** Recommended: exports for large lists, caps unchanged.
2. **Google Ads**: exports first. Its API needs Google's approval, and Keyword Planner needs at least Basic access.
3. **First project**: GEP (decided 3 December 2026). PDS and Alix are references for the layout only.

## 13. First real result: GEP (3 December 2026)

No Search Console access (the service account is not a user of gep.com), no Google Ads, no uploads: Semrush, the sitemap and the scrape only.

| Measure | Value |
|---|---|
| Keywords | 1,170 (352 set aside with a reason) |
| Client addresses known / read | 5,832 / 5,230 |
| Themes / planned pages | 15 / 270 (217 already exist, 53 to build) |
| Time | 1.5 to 5 minutes |
| Cost | 8,490 Semrush units for the keyword lists (saved for 14 days) and about 3,000 for keyword figures and tests; about $0.35 of Claude for a first build |
| Rebuild with the same data | half a minute, $0, the same pages |

Found and fixed on real data: listing pages chosen as targets, broad terms ranked first ("artificial intelligence"), pages that point to another page, misspelt competitor names, pages known by an abbreviation, "does not rank" said about a list that was cut.

Not built yet: live search results for disputed groups, the new action cards (paid-to-organic, local, theme strategy), changes between two maps, findings in Gap Analysis, Ahrefs parent topics.

## 14. Levels, coverage and certainty (4 December 2026)

From the team's keyword clustering playbook and the review of the first GEP report.

- **Levels:** product line (L0, from the setup) > theme (L1) > sub-theme (L2) > page (L3).
- **Coverage is one-sided.** A competitor page counts only when a source names its address (a page list or a ranking). "The competitor has none" is never claimed. `coverage.py`.
- **A page is missing** when a competitor ranks in the top 20 with a page of the right kind, and no client page uses the same words or ranks on page one.
- **Certainty:** two fresh theme lists, each from half of the searches, compared one to one with the list in use; the local model's agreement; the team's own groups; the share of client pages that fit. `confidence.py`. On GEP the first list had a "Terms Explained" theme that came back 12% of the time: themes may no longer be a kind of content or an industry.
- **Positions:** a ranking list sorted by volume gives its own floor; a ranking row without a position means checked and not found. Tools disagree on volume ("strategic sourcing": 2,400 and 140), so "not in the top 100" needs the same tool to know the search.
- **From the playbook:** score = searches in reach x (100 - difficulty) / 100 and its tiers, build numbers, SEO and business reasons, content focus, breadcrumbs, reasons for every search set aside, the one-page-per-cluster test (cards).

| GEP | Value |
|---|---|
| Searches | 6,378 (1,302 set aside) |
| Themes / sub-themes / pages | 14 / 89 / 547 (364 exist, 183 to build) |
| Client URLs in themes | 3,153 of 5,876 known |
| Searches where competitors lead | 848, all with a client position status and a client URL |
| Missing pages | 24 |
| Fresh theme lists | 16 and 15 themes; 77% of searches sorted alike |
| Team's own 586 searches | 82% stay with their group |
| Cost | $1.76 for a new build, $0 for a rebuild with the same data |

Not built: cannibalisation and redirect sheets from the playbook in this workbook (the cannibalisation card has them), a setup form for product lines and buyers.
