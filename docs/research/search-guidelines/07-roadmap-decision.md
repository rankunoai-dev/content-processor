# 07. Roadmap decision: what to build so the app does 90% of an analyst's work

December 2026. Written by the product decision agent from the six research files, the README, the app context and the code on `feat/research-guidelines` (`src/modules/`, `docs/LANE_LOG.md`).

**The goal it is judged against:** an app that does 90% of the tasks an SEO, GEO or AEO analyst does for agency clients, with output an analyst would hand to a client.

**Already decided by the owner, and respected here:** cards become specialist agents (rulebook + code checks first + AI rubric + calibration); AI answer sampling is hybrid (own sampling of a controlled prompt set + one tracker import) under a stable monthly cap; reputation research is opt-in per client, on request only. **Treated as done (being built separately, "Phase 0"):** Google-compatible robots.txt parser, current structured-data rules, the Indexability Gate, and the fixes to wrong advice (FAQ markup, meta description length, DR as authority, refresh by word count/date, briefs that copy competitors, intent tagger, "helpful content update" wording).

Marks: "(estimate)" means my own estimate. References such as "06 §3" are to the research files in this folder.

---

## The decision in one page

- **Coverage today: 42% of analyst hours (estimate), 49% of the work that is not human by nature.** Phase 0 (in flight) lifts it to 45%. Most of that change is accuracy (less wrong advice), not new coverage.
- **Phase 1 moves the most for the least.** Six builds, all aimed at **monthly** deliverables, take coverage to **59%** (68% of the work that is not human by nature). They are the Reporting Hub, the AI Sampling Lab with its answer grader, the prompt fan-out planner, the monthly Technical & Indexation report, the On-page Optimisation Sheet, and the content quality gate with the Google rulebook.
- **Phase 2 brings content and quality depth, to 68%.** This is the content inventory and pruning plan, Needs Met, page quality/YMYL/trust, schema and appearance, internal linking, template standards, the SEO writer and the traffic-drop diagnostic.
- **Phase 3 covers off-site work and client types, to 75%.** This is the off-site planner, community, local, international, commerce, the tracking audit, the IA blueprint and spam watch.
- **Phase 4 adds services that are built when sold, staying at 75%.** It adds coverage only for clients who buy those services: migration, reputation and reviews (opt-in), and agentic-commerce readiness.
- **The honest ceiling is about 75% of all analyst hours** and 87% of the work that is not human by nature. Here, human by nature means client calls, approvals, outreach relationships, community posting and SME review, about 13% of hours. Most of the remaining gap is the off-site programme (PR, outreach, community, 17% of hours), which is relationship work. The app can prepare it but should not do it. **90% of analysis and deliverable production is in reach. 90% of every hour an analyst bills is not, and the app should not try** (§6).
- **Verdicts on 79 deduplicated proposals:** 6 BUILD NOW, 27 BUILD LATER, 37 MERGE INTO another item, 9 DON'T BUILD.
- **Agents:** the 18 cards become **8 specialist agents** plus **1 orchestrator**. They share 12 building blocks. Local and commerce are **rulebook packs**, not more agents.

---

## 1. The analyst task universe

**What a "task" is.** It is a unit of client work that appears in the agency's SOW (06 §2) or in the cards (00). I merged tasks that are always done together. This gives 79 tasks. The SOW is the main evidence for cadence: every activity has a frequency in the Masterlist (06 §1, §5.3). The agency's own Claude skills (monthly report data deck, schema gap analysis, GBP comparison, GEO prompt research and writing, category page copy and taxonomy, IA theme clustering, close-variant keywords) confirm that monthly reporting, prompt research, schema, local and category work are done by hand today.

**Weight = expected analyst hours per client per year, for a typical retainer client (estimate).** It is cadence × hours per instance:

- Monthly (M) = 12 a year, Quarterly (Q) = 4, Half-yearly (H) = 2, One-time (1x) = 1 in the first year.
- Work that only some clients buy is scaled by the share of clients who need it (estimate): ecommerce 40%, local 30%, international 30%, migration 15% a year, optional governance and brand-risk work 30%.
- Hours per instance are my estimates for a mid-size site (a few thousand URLs, 3 competitors). Total: **2,481 hours per client-year**. The absolute number does not matter; the shares do.

**What "can the app do it" means, and the credit it gets:**

| Status | Meaning | Credit |
|---|---|---|
| **Y** (yes) | The app produces the deliverable at hand-over quality; the analyst reviews and approves. | 0.9 (the 0.1 is the human review that always stays) |
| **D** (drafted) | The app drafts the whole deliverable, but key decisions or heavy edits are the analyst's. | 0.7 |
| **P** (partly) | The data or part of the analysis exists, but the named deliverable, an input or a step is missing. | 0.4 |
| **N** (no) | Nothing in the app produces it, or it is human by nature. | 0 |

"Y" assumes the project's connections are set up: Semrush, GSC, GA4 and Ahrefs, plus a scrape of the client and competitors. Without them, real coverage is far lower. The 100-question analyst test of 26 November 2026 answered 3 questions fully, 32 partly and 65 not at all, mostly for lack of data in the project. **Onboarding the data is part of the product, not a detail.**

Columns: SOW ref; cadence; weight (hours/yr); status Today, after Phase 0 (P0), after Phases 1 to 4; the proposal that closes the gap.

**Research (market, audience, demand)** (9 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | Competitor set & Competitive Analysis & Growth Opportunity Report (SEO side) | E; cards 7-9,16,18 | Q | 40 | Y | Y | Y | Y | Y | Y | - |
| R2 | AI-answer competitor & source-pattern scan (GEO side of the competitive report) | E (GEO) | Q | 24 | P | P | Y | Y | Y | Y | AI Sampling Lab |
| R3 | ICP, personas & intent framework | F | 1x | 12 | P | P | P | P | D | D | Strategy template fill (P3) |
| R4 | Keyword universe research, clustering & value matrix | G; card 9 | M | 80 | Y | Y | Y | Y | Y | Y | - |
| R5 | Keyword intent / interpretation / freshness labelling | G; card 8 | M | 24 | P | D | D | Y | Y | Y | Intent fix (P0), Needs Met (P2) |
| R6 | Keyword-to-URL mapping & new page needs | G; card 10 | M | 36 | Y | Y | Y | Y | Y | Y | - |
| R7 | Prompt universe & fan-outs mapped to pages (Prompt Research and Mapping) | G (GEO) | M | 60 | P | P | Y | Y | Y | Y | Prompt fan-out planner |
| R8 | SERP feature & intent opportunity per keyword | card 8 | M | 24 | P | Y | Y | Y | Y | Y | Wrong-advice fixes (P0) |
| R9 | New topic ideas & new category/collection opportunities | P, E8 | M | 36 | Y | Y | Y | Y | Y | Y | - |

**Technical** (15 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | Monthly technical crawl audit & prioritised fix list | H; card 3 | M | 72 | P | P | Y | Y | Y | Y | Technical & Indexation monthly |
| T2 | Indexability & indexation reconciliation with Search Console | H | M | 36 | P | D | Y | Y | Y | Y | Gate (P0) + GSC URL Inspection (P1) |
| T3 | robots.txt, AI-crawler access & snippet/AI controls | H (GEO); 03 P1 | M | 18 | P | D | Y | Y | Y | Y | Parser (P0) + controls check (P1) |
| T4 | Sitemaps, status codes, redirect chains, soft 404s, host/URL variants | H | M | 42 | P | P | Y | Y | Y | Y | Technical & Indexation monthly |
| T5 | Canonical & duplicate URL resolution | H | M | 24 | P | P | P | Y | Y | Y | Canonical & duplicate resolver |
| T6 | JavaScript rendering (raw vs rendered) & mobile parity | H | Q | 12 | N | N | N | P | Y | Y | Raw/rendered (P2), mobile (P3) |
| T7 | CWV & Page Speed report by template | I | Q | 20 | P | P | P | Y | Y | Y | CWV template report |
| T8 | Post-fix validation / release QA | H; every row | M | 24 | P | P | Y | Y | Y | Y | Technical & Indexation monthly |
| T9 | Structured data audit & enhancement (incl. Product/Offer, review markup) | R, E2, E13 | 1x | 12 | P | P | P | Y | Y | Y | Schema & Appearance agent |
| T10 | New schema opportunity with JSON-LD specs | R | 1x | 8 | N | N | N | Y | Y | Y | Schema & Appearance agent |
| T11 | International: hreflang, market targeting, locale AI sampling | Y | woven (30%) | 5 | P | P | P | P | Y | Y | International auditor |
| T12 | Faceted navigation & crawl efficiency (ecom) | E7 | 1x (40%) | 4 | P | P | P | P | Y | Y | Commerce pack |
| T13 | Site migration: redirect map, launch QA, post-launch watch | AA | 15%/yr | 6 | P | P | P | P | P | Y | Migration guard |
| T14 | GA4/GTM tracking audit (Tracking Baseline Report) | B | 1x | 10 | N | N | N | N | Y | Y | Tracking audit |
| T15 | Hacked/injected spam & security checks | H | M | 6 | N | N | N | N | Y | Y | Spam & abuse watch |

**Content** (16 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | Sitewide content inventory & audit | M | 1x | 30 | P | P | P | Y | Y | Y | Content inventory & pruning |
| C2 | Pruning & consolidation plan with redirect/merge map | M | 1x | 10 | P | P | P | Y | Y | Y | Content inventory & pruning |
| C3 | Cannibalisation diagnosis & consolidation plan | cards 2, 11 | Q | 16 | Y | Y | Y | Y | Y | Y | - |
| C4 | Topical coverage map, clusters & pillars | L; card 5 | H | 12 | Y | Y | Y | Y | Y | Y | - |
| C5 | Funnel & offering coverage vs competitors | cards 6, 7 | Q | 16 | Y | Y | Y | Y | Y | Y | - |
| C6 | Content briefs | P; card 17 | M | 96 | D | Y | Y | Y | Y | Y | Brief fix (P0) |
| C7 | New content creation from approved briefs | P | M | 96 | P | P | P | D | D | D | SEO content writer |
| C8 | Content refresh queue & freshness/date integrity | card 15; Q (GEO) | M | 32 | D | D | D | Y | Y | Y | Refresh fix (P0), Freshness check (P2) |
| C9 | Content enhancement of priority pages (E-E-A-T, facts, structure) | Q | M | 72 | P | P | P | D | D | D | SEO content writer + Quality bundle |
| C10 | Head-to-head page gap vs a competitor page | card 16 | M | 24 | D | Y | Y | Y | Y | Y | Gap fix (P0) |
| C11 | Content structure & template standards per page type (incl. PLP/PDP) | O, E9-E11 | 1x | 18 | N | N | N | Y | Y | Y | Template standards |
| C12 | E-E-A-T compliance & page-quality audit | S; card 1 | 1x | 10 | D | D | D | Y | Y | Y | Quality bundle |
| C13 | Draft compliance & brand-guide check | Content Auditor | M | 24 | Y | Y | Y | Y | Y | Y | - |
| C14 | Image, video & alt text optimisation | E12, Q | M | 16 | P | P | D | Y | Y | Y | On-page sheet (P1), Appearance (P2) |
| C15 | Brand risk & misinformation governance doc (optional) | T | 30% | 4 | P | P | D | D | D | D | Misconception log (P1) |
| C16 | Marketplace content integrity (truth standard, gates, fix queue) | E15 | 20% | 6 | P | P | P | P | Y | Y | Commerce pack |

**On-page** (3 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| O1 | On-page optimisation sheet: rewritten title, meta, H1 per priority URL, CTR fixes | Q | M | 90 | P | P | Y | Y | Y | Y | On-page optimisation sheet |
| O2 | Internal link insertions (source passage, anchor, target) | N | Q | 20 | P | P | P | Y | Y | Y | Internal linking program |
| O3 | Internal linking blueprint & IA / navigation blueprint | N, K | 1x | 21 | P | P | P | D | D | D | Internal linking (P2), IA blueprint (P3) |

**Off-page** (8 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | Backlink profile audit (anchors, lost, risky patterns) | U | Q | 16 | P | P | P | P | Y | Y | Off-site authority planner |
| F2 | Link gap target list with pitches | card 12 | M | 60 | D | D | D | D | Y | Y | Off-site authority planner |
| F3 | AI-cited third-party source target list | W (GEO) | M | 36 | P | P | P | P | Y | Y | Sampling Lab + off-site planner |
| F4 | Digital PR storylines & campaign pipeline | U | M | 72 | P | P | P | P | D | D | Off-site authority planner |
| F5 | Outreach relationships, negotiation, securing placements | W | M | 96 | N | N | N | N | N | N | stays human |
| F6 | Placement & coverage tracking | U | M | 24 | N | N | N | N | Y | Y | Off-site authority planner |
| F7 | Community question map & answer framework | V | M | 48 | N | N | N | N | D | D | Community opportunity mapper |
| F8 | Community participation (posting, engagement) | V | M | 72 | N | N | N | N | N | N | stays human (never automate) |

**Local** (2 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| L1 | Local SEO audit: GBP, location pages, NAP, local rank & AI misattribution | Z | 30% | 13 | N | N | N | N | Y | Y | Local presence |
| L2 | Review analysis & response playbook | X | H (50%) | 8 | N | N | N | N | N | D | Reviews analyst (opt-in) |

**Ecommerce** (3 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| E1 | Commerce KPIs by category | E1 | M (40%) | 10 | P | P | Y | Y | Y | Y | Reporting Hub |
| E2 | Feed, Merchant Center & feed-site-schema consistency | E3, E4 | M (40%) | 20 | N | N | N | N | Y | Y | Commerce pack |
| E3 | Agentic commerce readiness (ACP, open protocol) | E5, E6 | 1x (40%) | 2 | N | N | N | N | N | D | Readiness checklist |

**GEO / AEO** (9 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 | AI readiness audit of priority pages/templates | J; card 4 | 1x + Q | 16 | D | Y | Y | Y | Y | Y | GEO readiness fix (P0) |
| G2 | AI visibility baseline over a defined prompt set | A (GEO) | 1x | 10 | P | P | Y | Y | Y | Y | AI Sampling Lab |
| G3 | Monthly AI answer sampling & rubric scoring, prompt log | D (GEO) | M | 72 | P | P | Y | Y | Y | Y | AI Sampling Lab |
| G4 | AI misconception log, correction plan & re-test | T, E15, S (GEO) | M | 36 | N | N | Y | Y | Y | Y | AI Sampling Lab (grader) |
| G5 | Citation source patterns (domains and pages AI cites) | E (GEO) | M | 24 | Y | Y | Y | Y | Y | Y | - |
| G6 | GEO action plan & prompt-to-page mapping | GEO build | M | 48 | Y | Y | Y | Y | Y | Y | - |
| G7 | GEO answer drafts & passage rewrites | card 13 | M | 48 | D | D | Y | Y | Y | Y | Content quality gate |
| G8 | Google AI performance & AI referral reporting | D; 03 P1 | M | 12 | P | P | Y | Y | Y | Y | Reporting Hub |
| G9 | Entity & brand identity clarity (Organization, sameAs, key facts) | E14, S | 1x | 3 | P | P | P | Y | Y | Y | Schema & Appearance agent |

**Measurement & reporting** (8 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M1 | KPI framework & measurement plan | A | 1x | 6 | N | N | D | D | D | D | Reporting Hub |
| M2 | Baseline Performance Report & dashboard export | A | 1x | 12 | P | P | Y | Y | Y | Y | Reporting Hub |
| M3 | Monthly Performance Report (SEO + GEO) | D | M | 96 | P | P | D | Y | Y | Y | Reporting Hub |
| M4 | Quarterly Business Review | D | Q | 48 | P | P | D | Y | Y | Y | Reporting Hub |
| M5 | Rank, traffic & competitor change monitoring | D; card 14 | M | 30 | Y | Y | Y | Y | Y | Y | - |
| M6 | Release & change annotation log | D | M | 12 | N | N | Y | Y | Y | Y | Reporting Hub |
| M7 | Traffic drop & core update diagnosis | 01 N6 | 3/yr | 18 | P | P | P | Y | Y | Y | Traffic drop diagnostic |
| M8 | Executive Competitive Briefing | card 18 | Q | 16 | Y | Y | Y | Y | Y | Y | DR wording fix (P0) |

**Project work** (6 tasks)

| ID | Task | SOW ref | Cadence | h/yr | Today | P0 | P1 | P2 | P3 | P4 | Closed by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| W1 | Client calls, kick-offs, workshops | all | M | 72 | N | N | N | N | N | N | stays human |
| W2 | Roadmap prioritisation & 30/60/90 plan | all | Q | 16 | P | P | D | D | D | D | Orchestrator + Reporting Hub |
| W3 | Implementation specs & developer tickets | every row | M | 72 | P | P | D | Y | Y | Y | Fix specs from each agent |
| W4 | Approvals, sign-off, account management | all | M | 48 | N | N | N | N | N | N | stays human |
| W5 | Governance RACI, SOP pack & training | C | 30% | 5 | N | N | N | N | N | N | not built (template) |
| W6 | SME review of YMYL content | Q | M | 36 | N | N | N | N | N | N | stays human |


**Weight by group (share of all analyst hours, estimate):** content 19%, off-page 17%, research 14%, technical 12%, GEO/AEO 11%, project work 10%, measurement and reporting 10%, on-page 5%, ecommerce 1.3%, local 0.8%. Local and ecommerce look small because they are averaged over all clients. For a shop or a multi-location client they are 15-25% of the work (estimate), and Open question 1 is about that.

---

## 2. Coverage today and after each phase

Coverage = Σ (weight × credit) / Σ weight. "Producible" leaves out the 6 tasks that are human by nature (329 h, 13%): client calls and workshops, approvals and account management, outreach relationships and negotiation, community posting, SME review of YMYL content, and governance/RACI work.

| Point in time | Share of all analyst hours | Share of producible work | Tasks at Y / D / P / N |
|---|---|---|---|
| **Today** | **42%** | 49% | 12 / 7 / 40 / 20 |
| After Phase 0 (in flight: robots, schema rules, gate, wrong-advice fixes) | 45% | 52% | 16 / 7 / 36 / 20 |
| **After Phase 1** | **59%** | 68% | 32 / 11 / 19 / 17 |
| After Phase 2 | 68% | 78% | 49 / 7 / 9 / 14 |
| After Phase 3 | 75% | 86% | 61 / 9 / 1 / 8 |
| After Phase 4 | 75% | 87% | 62 / 11 / 0 / 6 |

By group (share of the group's hours covered), today → after Phase 4:

| Group | Today | P1 | P2 | P3 | P4 |
|---|---|---|---|---|---|
| Research | 69% | 87% | 88% | 89% | 89% |
| Technical | 35% | 67% | 81% | 89% | 90% |
| Content | 56% | 62% | 82% | 83% | 83% |
| On-page | 40% | 74% | 87% | 87% | 87% |
| Off-page | 22% | 22% | 22% | 49% | 49% |
| GEO/AEO | 55% | 89% | 90% | 90% | 90% |
| Measurement & reporting | 47% | 74% | 89% | 89% | 89% |
| Project work | 14% | 25% | 31% | 31% | 31% |
| Ecommerce (all clients averaged) | 12% | 28% | 28% | 84% | 89% |
| Local (all clients averaged) | 0% | 0% | 0% | 56% | 82% |

How to read it:

1. **Today the app is a strong research and GEO-analysis tool with no reporting or monthly engine.** Every monthly deliverable in the SOW (Technical report, Monthly Performance Report, prompt research, on-page optimisations, light-touch AI sampling) is P today (06 §3). Monthly work is about 80% of all hours (estimate, from the table), so that is where coverage is lost.
2. **Phase 1 is +14 points for 6 builds**, because every one of them lands on a monthly deliverable. Phase 2 adds +9 points with 15 builds, Phase 3 adds +7 with 9 builds, and Phase 4 adds +0.4 with 3 builds. Returns fall quickly. That is why Phase 4 is "build when a client buys it", not a roadmap commitment.
3. **Where these numbers could be wrong:** the hours are estimates, and "Y" is judged from the code and the research files, not from a test on a real client. Phase 1 should end with a rerun of the 100-question test and one real monthly report checked by an analyst. That replaces my estimate with a measurement.

---

## 3. Verdict on every proposal

Effort (estimate): **S** = up to 1 week for one developer, **M** = 2-4 weeks, **L** = 1-2 months, **XL** = more than 2 months. "Coverage" is the gain in points of all analyst hours that the item drives (estimate, from the table above). Sources are given as file and section or number (for example 06 #1 = file 06, proposal 1).

### 3.1 BUILD NOW (Phase 1): 6

| # | Proposal (sources) | Why, judged against the goal | Effort | Depends on | Risk if skipped |
|---|---|---|---|---|---|
| 1 | **Measurement & Reporting Hub**: KPI framework, frozen baseline, Monthly Performance Report, QBR, annotation log, category grouping for shops, Google's own AI data (GSC AI features, `googsrc` AI traffic in GA4), Sheets/Looker export (06 #3; 03 P1 "Google AI visibility report"; README T1 #3) | Monthly + quarterly reporting is the largest single block of recurring hours (M3 + M4 + M2 + M6 + G8 + E1 ≈ 190 h/yr, estimate), it is in every SOW (06 §2.1 A, D) and it is the deliverable the client actually reads. It drives about +3 points, plus part of the roadmap and ticket work (W2, W3). GSC, GA4, Semrush, monitoring and download writers already exist; the missing parts are the KPI object, the frozen baseline and the assembly in the agency's shape (06 §5). | L | GSC/GA4 connections per project; Sampling Lab for the GEO KPIs (ships in the same phase) | The app stays a toolbox: analysts still build every monthly report by hand in decks (the agency's monthly report data deck skill shows this is done by hand today). |
| 2 | **AI Sampling Lab** with **AI answer grader**: versioned prompt set (prompt log), controlled sampling, rubric scoring (mention, citation, position, sentiment, accuracy against the site's own facts, Needs Met of the answer), misconception log, re-test report (06 #1; 05 N3; README T1 #2) | "Light-touch AI sampling / prompt log + rubric" is named as a tool in about 30 GEO rows (06 §3). It closes R2, G2, G3 and G4 (about +3.5 points). **It is smaller than it looks:** `geo/capture.py` already captures answers from six surfaces through Bright Data under caps, `geo/importer.py` reads tracker exports, and `geo/analysis.py` decides cited/mentioned. Still missing: direct API sampling for the controlled set (owner's hybrid decision), prompt-set versioning, the rubric grader and the misconception log. | M | Caps (`paid.py` pattern); one tracker chosen (Open question 2) | The GEO half of every SOW row stays dependent on a third-party tracker the agency cannot audit, and the "misconception" deliverables (06 §2.15) cannot be produced. |
| 3 | **Prompt Fan-out Planner**: theme-level prompt universe with follow-ups, objections, constraints and edge cases, mapped to pages, which becomes the Lab's prompt set (06 #2) | Monthly SOW deliverable "Prompt Research and Mapping" (06 §2.3 G). The agency already does it by hand (the `geo-prompt-research` and `geo-prompt-writer` skills). It drives about +1 point and is the input the Lab needs. `geo/match.py` already maps prompts to pages. | S | Research keywords, GSC queries; intent fix (P0) | The Lab samples an arbitrary prompt set, so the KPIs are not defensible to the client. |
| 4 | **Technical & Indexation monthly report**: merge `feat/technical-fixes`, then add the gate's verdicts, sitemap audit, redirects/status/soft 404, host and URL variant probe, robots and AI controls (`nosnippet`, `data-nosnippet`, Google-Extended), GSC URL Inspection reconciliation on priority URLs, month-on-month delta, post-fix validation from the next scrape (06 #4; 02 P1-P3; 03 P1 "AI eligibility and controls"; README T2 #8) | The Technical Audit is monthly in the SOW (06 §2.4 H) and the most cited deliverable; T1, T2, T4 and T8 together are about 170 h/yr (estimate); with the developer tickets it feeds (W3), about +4 points. `analyst/technical.py` and the hygiene playbook branch (committed locally 14 Dec, not merged) hold most of it. Note: Search Console has no API for the Page Indexing report, only URL Inspection (quota-limited), so reconciliation covers priority URLs, not the whole site. | M | Phase 0 gate and parser; owner merges the technical-fixes branch | The most frequent deliverable stays a head-tag checklist (02 §4); clients compare it with Screaming Frog/Sitebulb and find it thinner. |
| 5 | **On-page Optimisation Sheet**: per priority URL, the rewritten title, meta description, H1 and alt texts, with the keyword pool, the CTR evidence (high impressions, low CTR) and a post-update tracking line (new; gap named in 06 §3 row Q) | "On-Page Optimizations" is a monthly SOW deliverable (06 §2.7 Q), about 90 h/yr, about +2 points. Today the app finds the issues but never writes the fix. Card 10, the inventory and the page report's CTR opportunities give all the inputs. | S | Content quality gate (#6) for the rewrites | The most repeated hands-on analyst task stays manual: the app says "title too long" but not what the title should be. |
| 6 | **Content quality gate + Google quality rulebook**: every text the app writes (titles, meta, briefs, drafts, alt text, JSON-LD) passes a check that facts are cited, there are no fake authors, no near-copy of a competitor, no stuffing, metadata is fact-checked, the drafts-per-family limit holds and YMYL text routes to an SME. The rulebook from 01 §2 becomes a Content Auditor profile and the shared part of every agent's prompt (01 N5, N14; README §2, T1 #7) | It adds little coverage by itself (G7 from D to Y). It is a **condition for "output an analyst would hand to a client"**: the app writes more from Phase 1 on, and Google says AI text, including metadata and schema, is held to the same bar (01 §2.5). `analyst/verify.py` and `geo/compliance.py` already do part of it. | S | none | Every new writing feature becomes a liability: one fabricated stat or near-copied passage in a client deliverable costs more trust than the feature earns. |

### 3.2 BUILD LATER: 27

**Phase 2: content quality and site structure (15)**

| # | Proposal (sources) | Why, judged against the goal | Effort | Depends on | Risk if skipped |
|---|---|---|---|---|---|
| 7 | **Content Inventory & Pruning Planner**: one URL-level action table (keep, update, merge, redirect, retire) with the redirect/merge map; absorbs the doorway, scaled-content and intent-aware cannibalisation checks (06 #5; README T2 #9) | Sold to every client once and heavy (C1 + C2 ≈ 40 h, estimate, about +1 point). The inputs exist across cards 2, 11, 15, duplicates and decays; the work is the join and one verdict per URL. | M | Needs Met (#8) for the intent split; Quality bundle (#9) | Analysts keep stitching 4 card outputs into one spreadsheet by hand. |
| 8 | **Needs Met Evaluator**: per (keyword or prompt, client page): interpretations, intents, Know Simple, multi-part coverage, Needs Met score capped by page quality, and the one change that moves it up a level (05 N2; adds the LLM layer of 05 N1; README T1 #4) | It upgrades the core cards (10, 16, 17, 4) from "covers the topic" to "satisfies the search". It also gives the Needs Met share KPI for reports (05 N10). Coverage comes mostly through quality (R5 to Y). | M | Intent fix (P0); Quality bundle for the cap | Briefs and mappings stay topic-based; "stuck page" diagnoses stay mechanical (05 §4). |
| 9 | **Page Quality Rater** (Quality bundle core): Lowest to Highest per page with rater triggers, run on samples per template, not every page (04 N1; README T1 #5) | It makes the E-E-A-T audit (C12) and content enhancement defensible and calibrated (28 rater examples, 04 §6.3). Running it on samples by template keeps the AI cost bounded. | M | YMYL (#10), trust checker (#11) | The E-E-A-T card keeps treating trust as one column of four (04 §4). |
| 10 | **YMYL Classifier** (04 N3) | Cheap, and it sets how strict every other check is. The client base (insurance, finance) is YMYL (01 N11). | S | none | Health and money pages get the same bar as blog posts. |
| 11 | **Trust Information Checker**: About, contact, policies, authors and disclosures present; no AI (04 N4) | Deterministic, $0, feeds #9 and the E-E-A-T card. | S | none | The Quality agent spends AI tokens on checks code can do. |
| 12 | **Authorship & Who/How/Why Audit**: bylines, author pages, reviewer lines, disclosure, fabricated-author flags. Internal evidence only (01 N3; on-site part of 04 N5) | Feeds C12 and every writing agent; fake authors are deception (01 §2.4). | M | Page stamps gain author fields | The E-E-A-T audit misses the first thing a client's legal team asks about. |
| 13 | **Freshness & Date Integrity check**: freshness class from the query, mildly vs significantly outdated, date bumps without real change, for client and competitors (05 N4; merges 04 N9, 01 N7, 03 P2) | Replaces the wrong refresh triggers properly (C8 to Y). Scrape history makes "date changed, content did not" provable. | S | Intent classes; monitoring diffs | The refresh queue keeps flagging timeless pages for age. |
| 14 | **Schema & Search Appearance**: existing schema audit against the current rules, entity graph (`@id`, `sameAs`), new types per page type with JSON-LD built only from verified page facts, markup truthfulness, rich-result eligibility matrix, title link/snippet/site name/favicon, media checks (06 #6; 03 P1 search appearance card, markup truthfulness; 03 P2 entity details, media for search) | Structured data audit and new schema opportunity are sold once to every client (06 §2.8 R) and done by hand today (`schema-gap-analysis` skill). T9 + T10 + G9 + C14 total about 40 h, about +0.7 points. Phase 0 supplies the rules. | M | SD rules (P0) | The agency keeps doing schema gap work outside the app; wrong-advice fixes have no positive deliverable to land in. |
| 15 | **Internal Linking Program**: hub/spoke blueprint, exact insertions (passage, anchor, target), validation on the next scrape (06 #9) | Quarterly deliverable; `research/links.py` already suggests links and `linkaudit` finds orphans. About +1 point. | M | none | Linking advice stays "add more links" without insertions. |
| 16 | **Template & Page-Type Standards**: required modules and section order per page type, taken from the client's and competitors' winning pages, plus compliance per page; includes PLP/PDP standards (06 #8) | One-time deliverable in the SOW (O) plus the PLP/PDP rows for shops (E9-E11). The agency's `product-page-template-check` and `landing-page-wireframe-spec` skills show it is done by hand. | M | Page types (inventory); GEO cited passages | Template-level advice (06 §5.8) has no home. |
| 17 | **CWV Template Report**: CWV by template, field vs lab, impact/effort, post-fix check; absorbs holistic page experience and interstitials (06 #11; 01 N10; 02 P3) | Quarterly SOW deliverable (I). The PSI data exists; grouping by template is the missing step. Small effort for +0.5 points. | S | Template grouping | The CWV module stays a list of per-page scores. |
| 18 | **Canonical & Duplicate Resolver**: near-duplicate clusters × declared canonicals × redirects × sitemap × hreflang × internal links; conflicts and the canonical Google will likely pick (02 P1) | Joins two things the app already has; feeds the technical report and the pruning plan (T5). | M | Technical monthly (#4) | Canonical conflicts stay invisible; merge plans may target non-canonical URLs. |
| 19 | **Raw vs Rendered Diff**: what exists only after JavaScript, noindex in raw HTML, the 2 MB limit (02 P1) | Needed for JS-heavy clients, and the GEO reason "AI crawlers don't run JS" (inference). Needs the scraper to store raw HTML too. | M | Scraper change | JS-only content problems are found only by hand. |
| 20 | **SEO Content Writer**: new pages from an approved brief and enhancement rewrites of priority pages, through the quality gate, with an SME slot for YMYL (new; gap in 06 §3 rows P and Q) | C7 + C9 total about 170 h/yr (estimate), the largest content block, about +2 points at "drafted" credit. Card 13 already writes GEO drafts from client facts; this extends it to SEO pages. | M | Gate (#6); Needs Met (#8); Quality bundle | Briefs end at the brief; the most hours-heavy content task stays manual. |
| 21 | **Traffic Drop & Core Update Diagnostic**: before/after per update, small vs large drops, other causes ruled out, then a helpful-content and spam-risk assessment of the most affected templates (01 N6 + N1) | Clients ask "was it the update?" several times a year (01 N6). GSC, GA4 decays and monitoring exist. M7 = 18 h, plus quality of answers on the most stressful client conversation. | M | Quality bundle; update dates feed | Analysts answer drops ad hoc, and some still say "penalty" without a manual action (README §2.9). |

**Phase 3: off-site, client types, structure (9)**

| # | Proposal (sources) | Why | Effort | Depends on | Risk if skipped |
|---|---|---|---|---|---|
| 22 | **Off-site Authority Planner**: PR storylines from client data, a third-party target list scored by topical fit × how often AI cites it × the client's absence (DR only as a third-party estimate), pitch drafts, coverage/placement tracker, backlink profile audit with anchors (06 #14) | Off-page is 17% of hours and 22% covered. This is the analysis half of it (F1, F2, F3, F4, F6, about +3 points). | M | Sampling Lab citations; Ahrefs | The off-site programme stays almost fully manual. |
| 23 | **Community Opportunity Mapper**: Reddit/Quora question map, answer framework from approved facts, calendar (06 #15) | Monthly SOW row (V), about +1.5 points. The app prepares; **people post** (§6). | M | SERP `site:` queries via Semrush/SE Ranking | Community work has no data behind it. |
| 24 | **Local Presence** pack: GBP audit, NAP across site/schema/directories, location page template check, local rank and local AI misattribution; includes Visit-in-Person fit (06 #17; 05 N8) | For multi-location clients it is a large share of the work. The agency's `multi-location-gbp-comparison` skill shows demand. SE Ranking Local data is available. | M | GBP or SE Ranking Local access | Local clients get nothing local from the app. |
| 25 | **International & hreflang**: hreflang matrix (return tags, x-default, canonical conflicts), market structure, localisation checklist, locale-based AI sampling; includes locale/language fit (02 P2; 06 #18; 05 N9) | "Woven in" for clients who need it (06 §1). The hreflang rules are deterministic. | M | Sampling Lab by locale | Wrong hreflang goes unnoticed on international clients. |
| 26 | **Commerce Integrity & Feed** pack: category truth standard, gates, top offenders, fix queue, feed ↔ site ↔ schema diff, Merchant Center diagnostics, faceted navigation, merchant-listing readiness (06 #7; 02 P2 crawl efficiency; 03 P2 ecommerce listing readiness) | Carries 9 of the 15 ecommerce SOW rows and the whole Content Integrity method (06 §2.15). Low weight on average, but it is the main work for shop clients. **Move it to Phase 2 if shops are ≥30% of revenue** (Open question 1). | L | Merchant Center access or feed files | Ecommerce clients get a generic SEO tool. |
| 27 | **Tracking & Measurement Audit** (GA4 Admin API, GTM API, read-only) (06 #12) | One-time "Tracking Baseline Report" (06 §2.1 B); it also protects the Reporting Hub from bad data. | M | GA4/GTM access | Reports are built on tracking nobody checked. |
| 28 | **IA & Navigation Blueprint**: navigation extracted, URL patterns, target taxonomy vs competitors (06 #10) | One-time SOW deliverable (K); the agency does it by hand (`website-ia-theme-clustering` skill). It stays "drafted": IA is a judgement call. | M | Themes; internal linking (#15) | IA work stays outside the app. |
| 29 | **Spam & Abuse Watch**: cheap deterministic spam checks (unqualified sponsored/UGC links, keyword-density outliers, city-list blocks, injected pages and links), hacked-content alerts for the client, "do not imitate" flags on competitor moves (01 N2 cheap subset; 01 N12; 04 N10) | Monitoring already diffs every scrape; adding these alerts is cheap and protects the client (T15). | S-M | Monitoring | Hacked or injected content is found by the client, not the agency. |
| 30 | **Mobile Parity Check**, on a sample of templates (02 P2) | Mobile-first indexing uses only the mobile version (02 §2.12). Most sites are responsive, so a sample per template is enough. | M | Second render per template | Rare but severe misses on sites with separate mobile layouts. |

**Phase 4: built when a client buys it (3)**

| # | Proposal (sources) | Why | Effort | Depends on | Risk if skipped |
|---|---|---|---|---|---|
| 31 | **Migration Guard**: old→new redirect map by matching meaning across two crawls, pre-launch staging diff, post-launch watch; absorbs the redirect & migration auditor (06 #16; 02 P2) | Optional and occasional (about 15% of clients a year, estimate), but very valuable when sold. The two-crawl diff and monitoring already exist. Build it the first time a migration is sold. | L | Monitoring; two crawls | A sold migration is run on spreadsheets. |
| 32 | **Reputation & Reviews** (opt-in): reputation dossier by outside web search, review themes from platforms with APIs (GBP, Trustpilot), response playbook drafts; **no social listening** (04 N2; 06 #19) | The owner decided it is opt-in and on request only. Per-client search cost. It also feeds the page-quality rating ("reputation research is required", 04 §2.9). | M | Search API with a per-request cap | The E-E-A-T audit stays on-site only; reputation clients are served by hand. |
| 33 | **Agentic Commerce Readiness** checklist (ACP, open protocol), worded as readiness, not promises (06 #20; 06 §5.9) | A pitched GEO-for-ecommerce item, small effort, but the standards move fast. Build it on first sale and keep it as a rulebook. | S | Commerce pack | A sales promise without a deliverable. |

The **ICP & Intent Framework** (06 #13) is not a module: it is listed under MERGE below, as a template-fill mode of the Site Structure & Strategy agent in Phase 3. The interview inputs stay human.

### 3.3 MERGE INTO another item: 37

| Proposal (source) | Merged into | Why not separate |
|---|---|---|
| AI answer grader / AI Answer Needs Met Grader (05 N3; README T1 #2) | #2 AI Sampling Lab | Grading is the Lab's scoring step; separate, it has no input. |
| Google AI visibility report (03 P1) | #1 Reporting Hub | The same KPIs, same monthly report. |
| Needs Met KPI in the executive briefing (05 N10) | #1 Reporting Hub (from Phase 2) | A KPI, not a module. |
| robots.txt auditor (02 P1) | Phase 0 parser + #4 Technical monthly | The parser is in flight; the audit is a section of the report. |
| Sitemap auditor (02 P1) | #4 Technical monthly | A section of the monthly report. |
| Host & URL normalisation probe (02 P2) | #4 Technical monthly | About 10 requests per host; a check, not a card. |
| GSC indexing reconciliation (02 P3) | #4 Technical monthly | Same report; limited to priority URLs by the API quota. |
| AI eligibility & controls audit (03 P1) | Phase 0 gate + #4 | Snippet controls are indexability-type facts. |
| GEO readiness v2 (03 P0) | Phase 0 fixes + #8 Needs Met | The FAQ part is in flight; "non-commodity" and fan-out coverage are Needs Met questions. |
| Server health for crawling (02 P3) | #4 Technical monthly | TTFB and 5xx rates from crawl timings: a section, with a caveat (proxy timings are noisy). |
| Google quality rulebook for the Content Auditor (01 N14) | #6 Content quality gate | One rulebook, used by the gate, the Content Auditor and every agent prompt. |
| Query intent & interpretation classifier (05 N1) | Phase 0 intent fix + #8 Needs Met | The labels are in flight; the interpretation layer needs the same LLM call as Needs Met. |
| Know Simple answer check (05 N5) | #8 Needs Met | One step of the Needs Met rubric. |
| Multi-part coverage check (05 N6) | #8 Needs Met | Same. |
| Intent-aware cannibalisation filter (05 N7) | #7 Pruning planner (cannibalisation skill) | It is the step before a merge verdict. |
| Templated pages & doorway detector (01 N4) | #7 Pruning planner | Twin families are already in the technical-fixes branch; the verdict is a pruning action. |
| Scaled / copied content detector (04 N6) | #7 Pruning planner | Same input (similarity), same output (action per URL). |
| Helpful Content & Spam-Risk Audit (01 N1) | #21 Traffic drop diagnostic + Quality bundle (#9) | It is the second step after a drop, and the quality rubric otherwise; a separate card would duplicate #9. |
| Reviews quality audit (01 N8) | #9 Quality bundle (review-page rubric) | A page-type rubric inside page quality. |
| Third-party & section integrity / site reputation abuse (01 N9) | #21 and #29 | One rubric item; few clients host partner sections. |
| Page experience audit, holistic (01 N10) | #17 CWV template report | Same report, same template grouping. |
| Interstitial & ad load detector (02 P3) | #17 (interstitials only) | Interstitials matter; ad density does not for this client base (see DON'T). |
| Freshness integrity monitor (01 N7) | #13 Freshness & date integrity | Same check. |
| Freshness-by-purpose (04 N9) | #13 | Same. |
| Date integrity monitor (03 P2) | #13 | Same. |
| Entity & business details check (03 P2) | #14 Schema & Appearance | Same data (Organization, WebSite, LocalBusiness). |
| Media for search (03 P2) | #14 | Image and video appearance is search appearance. |
| Markup truthfulness check (03 P1) | #14 | Same structured data, same report. |
| SERP Appearance & Rich Result Eligibility card (03 P1) | #14 | The same agent with the schema audit. |
| Ecommerce listing readiness (03 P2) | #26 Commerce pack | Same feed and product data. |
| Crawl efficiency / faceted navigation (02 P2) | #26 Commerce pack (and #4 for large sites) | Faceted navigation is mainly a shop problem. |
| Redirect & migration auditor (02 P2) | #31 Migration Guard | Same deliverable. |
| Author & credential verifier (04 N5), on-site part | #12 Authorship audit | External registry checks stay human (see DON'T). |
| YMYL & accuracy check (01 N11), classification part | #10 YMYL classifier | The consensus part is a DON'T. |
| Competitor spam watch (01 N12), Spam & abuse watch (04 N10) | #29 Spam & Abuse Watch | One alert set in Monitoring. |
| ICP & Intent Framework (06 #13) | Site Structure & Strategy agent, template-fill mode (Phase 3) | Interview inputs are human; the app fills the framework from them plus search evidence. |

(36 rows; the spam-watch row holds two proposals, 01 N12 and 04 N10, so 37 proposals are merged.)

### 3.4 DON'T BUILD: 9

| Proposal (source) | Why not, against the goal |
|---|---|
| **CRO Analyst** (06 #22) | A new service line outside SEO/GEO/AEO. It needs heatmap and session tools (Clarity/Hotjar) and A/B testing infrastructure the app does not have. It would be XL effort for zero coverage of the stated goal. If the agency sells CRO, buy a CRO tool. |
| **Claim & Consensus Checker against outside sources** (04 N8; consensus part of 01 N11) | Checking each YMYL claim against "expert consensus" needs a trusted source list per vertical, web search per claim (cost grows with page count) and judgement that is error-prone. The SOW already puts **SME review** on content enhancement (06 §2.7 Q), so a person does this anyway. The app keeps what it does well: internal contradictions (already built) and uncited figures (`geo/compliance.py`). |
| **Governance Pack Generator** (06 #21) | Optional, one-time (06 §2.1 C), and it is mostly a Word template filled from a workshop. An analyst with a good template does it in hours; the app would add a form in front of the same template. |
| **Brand Positioning & Community Building templates** (06 #23) | Influencers, partnerships, newsletters: AA New Elements outside SEO/GEO/AEO (06 §2.14). |
| **Social listening for reputation** (part of 06 #19) | The sheet itself notes it "needs a high-cost tool like Mentionlytics" (06 §1). Reviews from platforms with APIs, opt-in (#32), cover the SEO/GEO need. |
| **Ad & Layout Experience Analyzer** (04 N7) | Ad density matters for ad-funded publishers. The agency's clients are insurers, B2B and retail (inference from the eval projects and skills), and no SOW row asks for it. Interstitials move into #17. |
| **Agent-readiness audit** (03 P3) | Emerging; no SOW row and no client demand yet. Revisit when agentic browsing shows up in GSC or GA4 data. |
| **Discover & Favorites** (03 P3) | Publisher-only features; no SOW row. |
| **Domain History Check** (01 N13) | Expired-domain abuse is rare for agency clients (01 N13 says so itself). An analyst checks the Wayback Machine in five minutes when it matters. |

Also not built, as parts of merged items: multi-user-agent cloaking and computed-style hidden-text detection from 01 N2. They need renderer changes, are rare on legitimate client sites, and the cheap spam checks in #29 catch the common cases. Also not built: external credential registry checks from 04 N5. Licensing boards differ per country and per profession, and a person verifies the few authors that matter.

**Count:** 6 BUILD NOW + 27 BUILD LATER (15 in Phase 2, 9 in Phase 3, 3 in Phase 4) + 37 MERGE + 9 DON'T BUILD = **79 deduplicated proposals**.

---

## 4. The roadmap

Each phase ships on its own: at the end of each, the agency can sell or deliver something it could not before.

### Phase 0: in flight (treated as done) → 45%

Robots parser, structured-data rules, Indexability Gate, wrong-advice fixes. Most of the gain is accuracy. Phase 1 builds on the gate and the parser.

### Phase 1: the monthly engine → 59% (68% of producible work)

**Builds:** #1 Reporting Hub · #2 AI Sampling Lab with grader · #3 Prompt Fan-out Planner · #4 Technical & Indexation monthly (first, merge `feat/technical-fixes`) · #5 On-page Optimisation Sheet · #6 Content quality gate + Google rulebook. **Enabling work:** the agent shell for the 4 agents these builds touch (Technical, GEO, Content Production, Reporting), and the rule-based orchestrator v1 with the deliverable catalogue and scheduled cadences (§5).

**Ships:** every monthly SOW deliverable that the app can produce, in the agency's shape (Plan, Assessment, Recommendations, Implementation & QA, Monitoring; 06 §5): Monthly Performance Report and QBR with an SEO and a GEO view, Baseline Performance Report, Technical & Indexation report, Prompt Research and Mapping, AI visibility baseline and monthly sampling, misconception log and re-test, On-Page Optimizations.

**Why this set and not more:** it is the smallest set that turns the app from "analysis on request" into "the monthly retainer runs through it". Monthly work is about 80% of hours (estimate). It reuses the most existing code: GEO capture/import/analysis, technical.py and the branch, GSC/GA4/Semrush, monitoring, workbook writers. The **quality track** (page quality, YMYL, Needs Met) is deliberately Phase 2. It makes existing cards *better* but adds less coverage per unit of effort than the GEO and reporting track. This answers README decision 2: **GEO track first, quality track second.**

**Exit test:** one real client's monthly report produced end to end and accepted by an analyst with edits under 1 hour. The 100-question test rerun on a project with all data connected.

### Phase 2: content quality and site structure → 68% (78%)

**Builds:** #7 Pruning planner · #8 Needs Met · #9-#12 Quality bundle (page quality, YMYL, trust, authorship) · #13 Freshness · #14 Schema & Appearance · #15 Internal linking · #16 Template standards · #17 CWV by template · #18 Canonical resolver · #19 Raw vs rendered · #20 SEO Content Writer · #21 Traffic drop diagnostic. All 8 agents are live, and the orchestrator gains free-text requests (LLM planner over the catalogue).

**Ships:** the one-time audits sold to every new client (Content Inventory & Pruning, Structured Data Audit & New Schema Opportunity, E-E-A-T Compliance, Template Standards, Internal Linking Framework, CWV report), content production from brief to draft, and the traffic-drop answer.

**Order inside the phase:** the Quality bundle and Needs Met first (they feed the rest), then the Pruning planner and the Writer, then the rest.

### Phase 3: off-site, client types and structure → 75% (86%)

**Builds:** #22 Off-site Authority Planner · #23 Community Mapper · #24 Local pack · #25 International · #26 Commerce pack (earlier if Open question 1 says so) · #27 Tracking audit · #28 IA blueprint · #29 Spam & Abuse Watch · #30 Mobile parity.

**Ships:** the analysis half of PR, outreach and community; local, international and ecommerce clients served by rulebook packs; the Tracking Baseline Report.

### Phase 4: when sold → 75% (87%)

**Builds:** #31 Migration Guard, #32 Reputation & Reviews (opt-in), #33 Agentic commerce readiness, each started by the first client who buys it.

**What stays out on purpose:** the 13% of hours in §6, and the DON'T list.

---

## 5. The agent architecture

### 5.1 Eight specialist agents (18 cards → 8)

Each agent has the hybrid shape the owner chose: **rulebook** (its guidelines with sources from these files, plus the agency's own methods), **code checks first**, **AI rubric** only for judgement, **calibration examples**, and the **house deliverable shape**. One agent owns several deliverables. Its "modes" are the old cards and the new deliverables, all sharing one rulebook.

| Agent | Cards it absorbs | New deliverables it owns | Rulebook from |
|---|---|---|---|
| **1. Technical & Search Appearance** | 3 Technical Hygiene | Technical & Indexation monthly, CWV by template, Schema & Appearance, International, Migration, mobile parity | 02, 03 §2B-2L |
| **2. Demand & Intent** | 8 SERP & intent, 9 Keyword treemap, 10 Keyword-to-page map | Prompt fan-outs, Needs Met scorecard, ICP template fill | 05, 06 G |
| **3. Site Structure & Strategy** | 5 Topic clusters, 6 Funnel, 7 Offering coverage | Internal linking program, IA blueprint, template standards | 02 §2.8, 04 §4.7, 06 K-O |
| **4. Content Inventory & Quality** | 1 E-E-A-T, 2 Page cannibalisation, 11 Keyword cannibalisation (2 and 11 merge into one consolidation skill), 15 Refresh | Content inventory & pruning, page quality, freshness, traffic-drop diagnostic, spam-risk | 01, 04 |
| **5. Content Production** | 13 GEO draft, 16 Head-to-head gap, 17 Brief | On-page optimisation sheet, SEO content writer, enhancement rewrites. Everything passes the gate | 01 §2.1, §2.5; 03 §2B-2C; 05 §3 |
| **6. GEO & AI Visibility** | 4 AI answer readiness | Sampling Lab analysis, answer grading, misconception log and re-test, GEO plan | 03 §2A, 05 §3 (answer rubric) |
| **7. Authority & Off-site** | 12 Backlink outreach | Off-site authority planner, community mapper, reputation & reviews (opt-in) | 01 §2.8 (link spam), 06 U-X |
| **8. Reporting & Competitive Intelligence** | 14 Competitor radar, 18 Executive briefing | Baseline, Monthly report, QBR, KPI framework, tracking audit | 06 §2.1, §5 |

That accounts for all 18 cards: 1 + 3 + 3 + 4 + 3 + 1 + 1 + 2.

**Not agents: vertical rulebook packs.** **Local** (GBP, NAP, Visit-in-Person) and **Commerce** (feeds, Merchant Center, PLP/PDP, integrity) are loaded into agents 1, 3, 4 and 5 when the client profile says "local" or "ecommerce". A separate Local agent and Commerce agent would duplicate the technical, content and schema skills they need (inference). One exception: the Commerce pack's feed gates and fix queue are deterministic code in a module, and agents read them through tools.

**Why 8 and not 18 or 3:** 18 agents would repeat the same rulebooks (the E-E-A-T, refresh and pruning cards all need 01 and 04) and drift apart. 3 agents would carry rulebooks too large to apply reliably. The cut follows **which rulebook a decision needs**, which is also how analyst roles split in agencies (technical, content, GEO, off-site, reporting).

### 5.2 Shared building blocks (code first, called by every agent)

| Block | What it decides | Status |
|---|---|---|
| Indexability Gate + Google robots parser | Can Google index this URL, and why not, in Search Console names | Phase 0 |
| Structured data rules | Required vs recommended, active vs retired | Phase 0 |
| Intent classifier (labels) + Needs Met evaluator (interpretations, Know Simple, freshness class) | What each keyword or prompt needs, and whether a page meets it | P0 + Phase 2 |
| YMYL classifier · Trust checker · Page Quality rater | How strict to be; Lowest to Highest | Phase 2 |
| Content quality gate | Every text the app writes, before a human sees it | Phase 1 |
| Evidence verifier (`analyst/verify.py`) | Every reference resolves; quotes are verbatim; claims are cited | exists |
| Sampling Lab store | Prompt log (versioned), answers, scores, misconceptions | Phase 1 |
| Template grouping (twin families from the technical-fixes branch) | Findings reported by template, every URL listed | Phase 1 (merge) |
| Client profile | Client type (ecom, local, international, YMYL), priority themes, agreed KPIs, competitors, approved facts and claims, compliance profile (`geo/` setup) | Phase 1 (extend the GEO setup to the project) |
| Rulebook store | Google rulebook + agency methods + client brand guide, quoted with sources | Phase 1 |
| Deliverable writer (`analyst/workbook.py` + house shape) | Agency report names, 5-part shape, SEO and GEO views, workbook + narrative | exists, extend in Phase 1 |
| Budget & spend (`analyst/policy.py`, `geo/paid.py`) | Every paid call priced, reserved and capped | exists |

### 5.3 The orchestrator (planner)

Keep it as simple as the goal allows:

1. **A deliverable catalogue, not free planning.** About 40 entries, one per SOW deliverable name (06 §5.2). Each entry lists the agent(s), the blocks to run first, the data it needs (connections, scrape age), its cadence, and its worst-case cost. The orchestrator **chooses from the catalogue**; it never invents a new workflow.
2. **Three triggers:** the **schedule** (cadences from 06 §5.3: monthly, quarterly, half-yearly, once at onboarding); a **request** picked from the catalogue; and, from Phase 2, a **free-text request** that an LLM maps to one or more catalogue entries, with the plan shown to the analyst before any paid step.
3. **Preflight before any cost:** which data is missing or stale ("GSC not connected: the Monthly report will have no clicks"), what it will cost, and what needs approval (opt-in reputation searches, sampling above the cap).
4. **Run order:** deterministic blocks first, then agents (in parallel when independent), then the gate, then the verifier, then assembly into **one document with an SEO and a GEO view** (06 §5.4).
5. **Hand-off:** every output lands in an **approval queue** (§6). Nothing goes to a client or a third party from the app.

Phase 1 ships steps 1, 2 (schedule and catalogue requests), 3, 4 and 5. The free-text planner comes in Phase 2, once enough agents exist for a choice to matter.

---

## 6. What stays human

**The share:** about 13% of analyst hours are human by nature (6 tasks, 329 h of 2,481, estimate). Another 12% (estimate) stays human inside deliverables the app drafts (the D and P residuals: decisions, edits, SME review). Most of that 12% is not a gap to close. It is the review that makes the output safe to hand over.

| Stays human | Why | How the app hands it off |
|---|---|---|
| Client calls, kick-offs, workshops (W1) | Relationships and context the data does not hold | The app prepares the pack: agenda, KPI changes, decisions needed, and an interview template for ICP/personas whose answers go back into the client profile. |
| Approvals, sign-off, account management (W4) | Accountability to the client | Approval queue: each deliverable has a **"Decisions for you"** section at the top, with each decision, its evidence and the app's recommendation. Status: drafted → reviewed → approved → sent. |
| KPI targets and priorities (M1, W2) | Business trade-offs the client owns | The app proposes KPI sets and a 30/60/90 plan with impact/effort; the analyst and client choose. |
| Outreach relationships, negotiation, securing placements (F5) | People, money and trust between organisations | The app gives target lists, pitches and a tracker. **It never sends an email or contacts a third party.** |
| Community participation (F8) | Posting by an automated system as a brand voice is astroturfing; disclosure and community rules apply (inference from 01 §2.8) | Question map, answer framework and approved facts; a person posts and records the link in the tracker. |
| SME review of YMYL content (W6) | Expert consensus and legal liability (04 §2.4) | Drafts on YMYL pages carry a mandatory **"Reviewed by"** slot; the gate blocks "approved" until it is filled. |
| Destructive actions: delete, merge, redirect, noindex, retire | Irreversible traffic risk; "deleting content is a last resort" (01 §2.11) | The pruning plan and migration map are recommendations with evidence; each destructive row needs per-row approval. |
| Edge-case verdicts: misconception or legitimate simplification, spam risk or legitimate template, YMYL "maybe" | Judgement where the rubric is uncertain | Agents give a confidence level; low-confidence rows go to a **"needs a human"** list with the evidence, not into the client-facing table. |
| Governance, RACI, training (W5) | Organisational design inside the client | Not built (DON'T list); the agency keeps its Word templates. |
| Credential verification of named experts | Registries differ per country and profession | The authorship audit lists the authors that matter; a person verifies them. |

**Rule for every agent:** when a decision is a client's or an expert's, the agent writes the decision, the options and its recommendation. It does not decide.

---

## 7. Open questions for the owner (5)

1. **What share of the agency's revenue comes from ecommerce, multi-location and international clients?** It decides whether the Commerce pack (#26) moves from Phase 3 to Phase 2. **Recommendation:** if shops are 30% or more of revenue, move the Commerce pack to Phase 2 right after the Quality bundle. The Content Integrity method (06 §2.15) is the most differentiated thing the agency sells.
2. **The Sampling Lab budget: which tracker, and what cap?** **Recommendation:** import from the one tracker the agency already pays for. Semrush is already wired with a 20,000-unit monthly cap, so use its AI tracking if the subscription includes it; otherwise use SE Ranking, which the agency's GEO skills already use. Own sampling only for the controlled prompt set (about 50-100 prompts per client, 3 runs, ChatGPT and Perplexity by API, Google AI Overviews and AI Mode through the existing Bright Data capture, since Google offers no answer API). Cap it at **$40 per client per month and a global cap of $40 × the number of active clients (estimate)**. When the cap is reached, the monthly sample shrinks in a stable order (holdout first), so the cost is flat month to month.
3. **Is outreach and community execution part of "the analyst's 90%"?** **Recommendation:** no. Count them as human (as this roadmap does) and let the app prepare them. Automating outreach or posting is a spam and reputation risk for the agency, and it would make the 90% target look reachable by doing things the app should not do.
4. **May `feat/technical-fixes` be merged at the start of Phase 1?** Phase 1 #4 builds on it (committed locally 14 December 2026, never pushed). **Recommendation:** yes, through the guard as usual. Check its twin-family and Opportunity Score levels by eye on the first shop client, since they were never run on real data.
5. **What form must the monthly report take for clients: workbook, Google Sheets/Looker, or deck?** **Recommendation:** workbook plus a Google Sheets export that the agency's Looker Studio dashboards read, plus a one-page narrative in the analysts' style (Summary, Logic used, verdict + reason per row). Decks stay a human step until one real month has been checked.
