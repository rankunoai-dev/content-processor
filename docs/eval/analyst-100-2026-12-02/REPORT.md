# 100 SEO analyst questions vs the engine — third run (John Hancock, 2 December 2026)

Same 100 blind questions ([questions.txt](questions.txt)), same project (John Hancock), same rules as the
26 November runs ([TESTER_BRIEF.md](TESTER_BRIEF.md)): four Claude agents acting as Claude Desktop, 25
questions each, only the engine's read-only tools through [tool.py](tool.py), no code, no stored files,
no web, no own knowledge, each grading itself. Tools: 25 now (19 on 26 November), listed in [TOOLS.md](TOOLS.md).
Raw answers: `results_*.jsonl`.

## Scorecard

| Run | Answered | Partial | Not answered | Useful (answered + partial) |
|---|---|---|---|---|
| 26 Nov, first run | 3 | 32 | 65 | 35 |
| 26 Nov, after tool fixes | 14 | 24 | 62 | 38 |
| **2 Dec, today's main** | **24** | **47** | **29** | **71** |

37 questions improved on the second run, 1 dropped (Q10, multiple H1s: graded stricter because the
extra H1 text is not shown).

Why the 76 others fell short:

| Reason | 26 Nov (2nd) | 2 Dec |
|---|---|---|
| No data in the project | 61 | **35** |
| Tool gap | 8 | 31 |
| Not collected | 17 | 9 |
| Retrieval miss | 0 | 1 |

"Tool gap" went up because many questions moved from "not answered, no data" to "partial": the data is
now there and the tester could get further, then hit a limit of the tool (see below).

## Read this before quoting the numbers

- **The project's search, Search Console, backlink and GA4 figures are dummy data.** They were imported
  as CSV from the engine's built-in stand-ins in a smoke test on 27 November. Testers marked every answer
  that rests on them: 22 questions (2 answered, 14 partial). Those prove the tools work, not facts about
  John Hancock; several tools then gave absurd advice (keywords routed to fund press releases).
- **Real data behind the 24 answers:** 22 rest only on the scraped pages (685 pages, two scrapes: 27 Oct
  and 27 Nov).
- **One tester rebuilt the stored gap report** (`get_gap_findings` with `rebuild=true`) because the stored
  one dated from 3 November, before the keyword import. That changed the stored report.

## What changed since 26 November

- More data in the project: a second scrape (685 pages instead of 272, now with product, About-us and
  help-centre pages), theme map, monitoring, and the dummy search/backlink/GA4 imports.
- New tools: `get_technical_checks`, `get_internal_links` (from the scrape alone), `get_structured_data`,
  `get_core_web_vitals`, `get_geo_brief`, paging on issue lists.

## Answered (24)

1 missing descriptions (415 of 670), 2 term-life maximum (the page states none), 4 duplicate titles (295),
5 noindex (17 podcast episodes), 6 SEO issue summary, 15 thin pages (69, 60 real), 18 conflicting rates
(none: no page quotes rates), 21 cannibalisation for one keyword (dummy), 24 orphan pages (113), 33 LTC
elimination period, 35 broken internal links (1,347, mostly links to blocked pages), 40 FAQ schema (none
declared), 45 5xx errors (none), 49 high-bounce landing pages (dummy), 55 long titles (459), 59 mixed
content (none), 69 three quick wins, 70 Organization schema (one item, on /individual only), 72 title =
H1 (383), 74 parameter URLs (none), 76 financial strength rating (one article, A+ A.M. Best), 82 soft
404s (none), 88 BreadcrumbList (none declared, breadcrumbs visible), 97 changes since the last crawl.

## Tool gaps left (31)

1. **No "every page that mentions X".** Search returns 15-25 passages, so consistency and compliance
   questions (Vitality wording, eligibility ages, disclaimers, "guaranteed" claims) cannot be completed
   (Q8, 48, 62, 67, 86, 93).
2. **Short exact phrases are dropped by the reranker.** "no medical exam", "ExpressTrack", "guaranteed"
   returned nothing though they are word for word on pages; long natural questions found them (Q77, 93).
3. **Lists stop one level short:** extra H1 text not shown (Q10), images without alt counted per page
   without the file (Q19), duplicate-title groups hard to count, `list_pages` gives 37 rows with
   limit 300 (Q34), issue lists page at 75.
4. **No per-page link view:** inbound links to one page, link suggestions for a chosen page (Q57, 85),
   crawl depth (Q23).
5. **Crawl and index:** no robots.txt view, no reason why a page was "blocked", no sitemap membership,
   redirects show 0 on 726 addresses (Q14, 28, 29).
6. **Missing fields:** author/byline (Q30, 52), CTA position (Q41), content needing JavaScript (Q42),
   funnel stage per URL (Q63), `page_type` empty on product pages, accordion FAQs not detected (Q95).
7. **Dummy data shown as real:** `get_analytics` labels the stand-in GA4 figures "real visits", and
   monitoring marks the stand-in search data `dummy: false`.
8. **Inconsistent numbers:** for the same two scrapes `get_changes` reports 49 new / 60 changed pages,
   `get_monitoring_alerts` 393 new / 271 changed; the monitoring summary says 0 high alerts but lists
   about 10.
9. **Speed:** the first `get_seo_issues` call took over 3 minutes; several searches 1-2 minutes.

## Not collected (9)

AI Overviews and featured snippets (Q27, 54), anchor text of referring domains (Q37), questions people
ask (Q44), Google index coverage (Q46), local listings (Q53), branded misspellings and brand bidding
(Q78), X-Robots-Tag headers (Q91), status of external links (Q98).

## What would move the score most

1. **Data, no code:** add two or three competitors (a lite scan is enough) and real Semrush, Search
   Console, Ahrefs and GA4 data instead of the stand-ins. Most of the 35 "no data" questions need only that.
2. **A "pages that mention X" tool** with exact-phrase matching that skips the reranker.
3. **Full lists:** the offending element in each issue (H1 text, image file), working paging on `list_pages`.
4. **Per-page link tool** (inbound, outbound, suggestions, depth).
5. **Label stand-in data as dummy** everywhere it is shown.
