# Search guidelines research: what the analyst-card agents should know

December 2026. Six researcher agents read Google's own guidance and the agency's service catalogue, so that each analyst card can become a specialist agent with its own rules. This page brings their findings together. Every claim in the six files cites its source (URL, or section and page of the rater guidelines); points marked "(inference)" are the agents' own reasoning.

## The files

| File | Source | Size of the source |
|---|---|---|
| [00-APP_CONTEXT.md](00-APP_CONTEXT.md) | The app's modules and 18 cards, as briefed to the agents | |
| [01-helpful-content-and-spam.md](01-helpful-content-and-spam.md) | Creating helpful content, Search Essentials, spam policies, ranking systems guide, AI-generated content, core updates | 24 pages |
| [02-seo-starter-and-crawling.md](02-seo-starter-and-crawling.md) | SEO Starter Guide and every article it links, crawling and indexing, international, page experience | 47 pages, 134 rules, 71 machine checks |
| [03-appearance-structured-data-ai.md](03-appearance-structured-data-ai.md) | AI optimization guide (AI Overviews, AI Mode), titles, snippets, images, video, structured data, ecommerce, local | 52 pages, 117 rules, ~20 schema types |
| [04-quality-raters-page-quality.md](04-quality-raters-page-quality.md) | Search Quality Rater Guidelines (10 Dec 2026), Part 1: page quality, YMYL, E-E-A-T, reputation | pp. 1-94 |
| [05-quality-raters-needs-met.md](05-quality-raters-needs-met.md) | Rater Guidelines, Parts 2-3: user intent, query interpretations, Needs Met, freshness | pp. 95-189 |
| [06-agency-sow-services.md](06-agency-sow-services.md) | The agency's SOW Mastersheet: 26 core + 15 ecommerce activities, new service lines | 6 sheets |

Each research file has the same six parts: sources, guidelines, what code can check vs what needs an AI judgement (with rubrics), what each card and module should take in and misses today, proposed new modules and cards, and the design of the matching agent (prompt, rubric, output, calibration examples).

## 1. Problems in the app today (confirmed)

These were checked in the code, not only reported by the agents.

1. **robots.txt is not read the way Google reads it.** `governor/robots.py` and `geo/technical.py` use Python's `urllib.robotparser`. Tested: with `Disallow: /private/` and `Allow: /private/public-page`, it says the page is blocked (Google: allowed, longest match wins), and it ignores `Disallow: /*.pdf$` (Google: blocked). So "blocked for Googlebot" findings and the GEO bot-access check can be wrong in both directions. (02, §2.4)
2. **The app recommends FAQ markup, which Google retired.** `geo/readiness.py` tells users to "Add a short FAQ and mark it up as FAQPage", and `knowledge/inventory.py` still scores FAQPage, HowTo and Course as rich results. FAQ rich results left Search on 2026-05-07; HowTo in 2023. The same table lists the rating or review on SoftwareApplication and WebSite name and url as only recommended, while Google requires them. (03, §2L)

Reported by the agents, to check before acting:

3. "Meta description longer than 160 characters" is an issue code, but Google sets no length limit; truncation is a display matter, not an error. (03, §2C)
4. The backlink and executive cards present Ahrefs Domain Rating as authority; Google says third-party scores "don't correspond to any of Google's own signals". (01, B24)
5. The content refresh card flags thin word counts and stale dates; Google lists changing dates without real changes, and writing to a word count, as warning signs. (01, §2.1)
6. The brief and head-to-head gap cards build content from what competitors cover, which pushes toward "mainly summarizing what others have to say". (01, §2.1; 04, §7.1)
7. The intent tagger (`research/intent.py`) gives one of four labels by word rules: no interpretations, no Know Simple, no Visit-in-Person, no freshness. (05, §4)
8. Inventory counts and several cards say "helpful content update"; that system was folded into core ranking in March 2024. (01, §2.6)

## 2. Rules every agent must carry

The shared instructions the six files agree on. They become the common part of every agent's system prompt.

1. **People first.** Recommend only changes that help people; flag anything done mainly for search engines as a risk. Use Google's self-assessment questions (01, §2.1) as the test.
2. **Trust is the gate.** E-E-A-T is not a ranking factor in itself, and "trust is most important". Standards rise with YMYL level (health, money, safety, society). (01 §2.3; 04 §2.4, §2.10)
3. **Classify first.** Every page is judged by its purpose and YMYL level; every keyword by its interpretations, intents and freshness class, before any score. (04 §3.1; 05 §3)
4. **Quality caps relevance.** An untrustworthy, outdated or inaccurate page cannot meet a need well ("Useless is useless"). (05 §2.8)
5. **Original value over coverage.** Briefs and drafts must ask for what competitors lack (first-hand experience, data, testing, expert input), not restate what they cover. (01 §2.1; 04 §2.14)
6. **Never recommend:** date changes without real changes, word-count targets, mass pages from a template without unique value, keyword stuffing, bought or swapped links, fabricated or AI authors, hidden text, scaled AI text without review. (01 §2.8)
7. **AI text is held to the same bar**, fact-checked before publishing, including title, description, structured data and alt text. (01 §2.5)
8. **No special tricks for AI search.** No llms.txt, chunking, "writing for AI" or special schema is needed; pages must be indexed and allowed a snippet. What helps: unique, accurate, current content with sources and authors. (03 §2A)
9. **Name things as Google does:** "core ranking systems", not "the helpful content update"; never call a third-party score a Google signal; never say "penalty" without a manual action.
10. **Group by template.** Fixes are made in templates; report by template or page type, with every affected URL listed. (06 §5)
11. **Evidence on every row**, with URLs and a validation step the next scrape can run. (06 §5)
12. **The agency's deliverable shape:** Plan, Assessment, Recommendations, Implementation & QA, Monitoring & Reporting; one report with an SEO and a GEO view; the agency's report names. (06 §5)

## 3. Shared building blocks (used by many agents)

Several proposals from different files are the same idea. Built once, they feed every agent.

| Block | What it decides | Used by | From |
|---|---|---|---|
| **Indexability gate** | Can Google index this URL, and if not why (named as in Search Console's Page Indexing report) | every card that picks or fixes a page | 02 P1 |
| **Google-compatible robots.txt parser** | Fixes problem 1 | gate, GEO bot access, technical cards | 02 P1 |
| **YMYL classifier** | Page and theme YMYL level; sets how strict every other check is | E-E-A-T, quality, briefs, drafts, refresh | 04 N3, 01 N11 |
| **Query intent & interpretation classifier** | Per keyword: interpretations, intents, Know Simple, freshness class, local | keyword, brief, cannibalisation, GEO, funnel | 05 N1 |
| **Page quality rater** | Lowest to Highest, with the rater-guideline triggers | E-E-A-T, refresh, briefs, executive, Needs Met cap | 04 N1 |
| **Trust information checker** (no AI) | About, contact, policies, authors, disclosures present | E-E-A-T, quality rater | 04 N4, 01 N3 |
| **Content quality gate** for every draft the app writes | Facts cited, no fake authors, no near-copies, metadata fact-checked | GEO draft, brief, cannibalisation rewrites | 01 N5 |
| **Structured data rules, current** | Fixes problem 2; Google's required vs recommended, with status and dates | technical, schema, GEO, ecommerce | 03 P0 |
| **Google quality rulebook** in the Content Auditor | Every guideline as a checkable rule | Content Auditor, all agents | 01 N14 (low effort) |

## 4. What changes in each of the 18 cards

| # | Card | Main changes | Files |
|---|---|---|---|
| 1 | E-E-A-T & Trust Proof Audit | YMYL step first; trust as the gate; outside reputation research; authors, conflicts of interest, fabricated authors | 01, 04 |
| 2 | Page Cannibalization Diagnostic | Intent split before a merge (different reasonable intents can each keep a page); canonical signals; scaled-content risk | 02, 04, 05 |
| 3 | Technical SEO / GEO Hygiene | Indexability gate, Google robots semantics, sitemaps, canonical conflicts, raw vs rendered, 404 quality, drop wrong issue codes | 02, 03 |
| 4 | AI Answer Readiness (GEO) | Eligibility first (indexed, snippet allowed, Search Console AI control); quality and originality gate; drop FAQ markup advice | 03, 04, 05 |
| 5 | Topic Cluster & Pillar Map | Site purpose and topic coherence; off-topic sections as a risk | 04 |
| 6 | Customer Journey Funnel Audit | Stages from query intent, not only page type | 05 |
| 7 | Offering & Theme Coverage Matrix | Unchanged in principle; uses the classifiers | |
| 8 | Search Intent & SERP Feature Opportunity | Interpretations and intents per keyword; retired SERP features removed | 03, 05 |
| 9 | High-Value Keyword Treemap | Needs Met share as a KPI | 05 |
| 10 | Keyword-to-Page Mapping | Owner page must meet the dominant intent; right page type; indexable | 02, 05 |
| 11 | Keyword Cannibalisation | Intent-aware: consolidate same intent, differentiate different intents | 05 |
| 12 | Backlink Outreach | All link-spam types; no DR as authority | 01 |
| 13 | AI Answer Content Draft | Content quality gate; real author or reviewer for YMYL; no AI manipulation | 01, 04 |
| 14 | Competitor Strategy Radar | Flag spam-like competitor moves ("do not imitate") | 01, 04 |
| 15 | Content Decay & Refresh | Freshness by purpose and query; flag date bumps without change; no word-count trigger | 01, 04, 05 |
| 16 | Head-to-Head Gap | Calibrate on quality, not only coverage; ask for original value | 01, 04 |
| 17 | Content Brief | Intent, freshness class, the "standout" element, original value, format by intent | 01, 04, 05 |
| 18 | Executive Briefing | Page-quality distribution, Needs Met share, YMYL risk; correct naming of signals | 01, 04, 05 |

## 5. New modules and cards, ranked

Merged across the six files (duplicates joined). Priority weighs how many deliverables a piece unlocks, how often clients receive them, and whether it corrects wrong advice today.

**Tier 1: build first**
1. **Fixes 1 and 2** (robots parser, structured data rules) and the **Indexability gate**: wrong advice today; everything depends on them.
2. **AI Sampling Lab**: our own sampling of AI answers with a versioned prompt log and rubric, plus an **AI answer grader** (does the answer meet the prompt, is it accurate, is the cited page good). About 30 GEO deliverables in the SOW depend on it. (06 #1, 05 N3)
3. **Measurement & Reporting Hub**: baseline, monthly report, quarterly review, with Google's own AI metrics from Search Console. (06 #3, 03 P1)
4. **Query intent classifier** and **Needs Met evaluator**: does the client's page satisfy each target search, scored as raters score. (05 N1, N2)
5. **Page quality rater** with the **YMYL classifier**, **trust information checker** and a **reputation research agent**. (04 N1-N4)
6. **Helpful content & spam-risk audit** with a **spam policy scanner** that runs on every scrape. (01 N1, N2)
7. **Content quality gate** for everything the app writes. (01 N5)

**Tier 2**
8. Monthly technical & indexation report, with sitemap auditor, canonical & duplicate resolver, raw vs rendered diff. (02, 06 #4)
9. Content inventory & pruning planner (one action per URL: keep, update, merge, redirect, retire). (06 #5)
10. Schema coverage & opportunity, with a markup truthfulness check. (06 #6, 03 P1)
11. SERP appearance & rich result eligibility card. (03 P1)
12. Templated pages & doorway detector. (01 N4)
13. Prompt fan-out planner. (06 #2)
14. Authorship & who/how/why audit. (01 N3, 04 N5)
15. Freshness monitor (by purpose and query; date-bump detection). (05 N4, 01 N7, 04 N9)
16. Core update impact analyser. (01 N6)
17. Tracking & measurement audit (GA4, GTM). (06 #12)
18. Internal linking program; IA & navigation blueprint; CWV by template. (06 #9-11)

**Tier 3: by client type**
19. Commerce integrity & feed module (Merchant Center, feed vs site vs schema), and ecommerce listing readiness. Tier 1 for ecommerce clients. (06 #7, 03 P2)
20. Hreflang auditor; site migration guard; mobile parity; crawl efficiency for large sites. (02 P2, 06 #16, #18)
21. Local presence; reviews quality audit; community opportunity mapper; off-site authority planner. (06, 01 N8)
22. Reputation & reviews analyst; governance pack generator; agentic commerce readiness; CRO analyst. (06)

## 6. How a card becomes an agent

The files agree on a hybrid shape for each specialist agent:

1. **Rulebook**: its guidelines, quoted with sources, from these files plus the agency's own methods (from the organisation-wide collection).
2. **Code first**: the shared blocks and deterministic checks run before any AI, so the agent reasons over facts, not guesses.
3. **Rubric for judgement**: the AI scores only what code cannot (purpose, helpfulness, intent satisfaction), using the rubrics in each file's section 3.
4. **Calibration**: each agent is tested against the examples the files collected (28 page-quality and 30 Needs Met examples from the rater guidelines).
5. **Output**: the agency's deliverable shape and report names, every row with URLs and evidence.

## 7. Decisions for us

1. Fix problems 1 and 2 now, separately from the agent work? They give wrong advice today.
2. Which Tier 1 items first: the GEO side (Sampling Lab, grader) or the quality side (page quality, intent, Needs Met)?
3. AI Sampling Lab: which source of AI answers (engine APIs, SE Ranking or Semrush AI tracking, Ahrefs Brand Radar), and a monthly cost cap.
4. Reputation research needs outside web searches per site (cost per client); allowed for all clients, or opt-in?
5. Ecommerce clients: do we need Merchant Center access to build the commerce module?
6. The SOW sheet itself: the "SEO + Ecom" sheet repeats the GEO rows, and the Dashboard and Masterlist lists differ (06 §1). Worth correcting before it drives agent outputs.

## Caveats

- The rater guidelines are the 10 December 2026 edition. The PDF is 12.7 MB, so it was converted to text; example ratings shown only as images were read from rendered pages where needed (05).
- Google moved "AI features and your website" to its AI optimization guide on 2026-12-02; file 03 cites the new guide.
- Points 3 to 8 in section 1 are the agents' findings from reading the code, not yet tested.
