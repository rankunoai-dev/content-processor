# App context for the research agents

The **content processor** (RankUno) is an SEO / GEO platform. It scrapes a client's website and its competitors' websites completely (rendered pages, every tab and accordion, PDFs), stores every page's text with evidence, and builds modules on top. Analysts use it to produce client deliverables.

## Modules today

- **Content Scraper**: full-site capture, page-by-page reports, duplicate and near-duplicate content, contradictions between pages, semantic similarity (same meaning in other words) with matching passages.
- **Knowledge base**: every page split into passages, embedded, searchable across websites (RAG), with page stamps (title, H1, dates, schema, page type, CTAs).
- **SEO inventory**: per page: head tags, links, images, structured data, ~40 issue codes (titles, descriptions, canonicals, hreflang, alt text, schema errors, links that need scripts).
- **Themes**: subjects each website covers, pillar pages, topics, funnel stage (learn/compare/decide/onboard/support), ownership vs competitors.
- **Topical map**: keyword-first theming, page plan, missing pages vs competitors.
- **Research**: Semrush rankings, keyword metrics, SERPs; Google Search Console; page report (cannibalisation, link suggestions, CTR opportunities, stuck pages).
- **Backlinks**: Ahrefs domain rating, referring domains, link intersect.
- **Analytics**: GA4 landing pages, leaky pages, decays, AI referrals.
- **Core Web Vitals**: PageSpeed Insights per page.
- **Monitoring**: changes between scrapes, SEO regressions, ranking moves, alerts.
- **Gaps**: what the client lacks vs competitors, prioritised.
- **AI answers (GEO)**: prompt-tracker import, citations and mentions in AI answers, plan, briefs, drafts.
- **Content Auditor**: pages checked against a rulebook or a client brand guide.
- **Link audit, Portfolio, Downloads, Accounts, Connections.**

## The 18 analyst cards today

An analyst card is a packaged analyst workflow: Claude, with tools over the app's data, writes a cited deliverable. **The plan is to turn each card into a specialist agent with its own guidelines, rubric and checks.**

| # | Card | Module | Produces | What it does |
|---|---|---|---|---|
| 1 | E-E-A-T & Trust Proof Audit | content | Trust & Credibility Matrix | Checks how well the client proves Experience, Expertise, Authoritativeness and Trust compared with competitors: ratings, credentials, proof, disclosures. |
| 2 | Page Cannibalization Diagnostic | content | Pruning & 301 Merge Plan | Finds pages of one website that compete with each other for the same topic and proposes which to keep, merge, redirect or differentiate. |
| 3 | Technical SEO / GEO Hygiene | content | High-Priority Fix Checklist | Turns the website's crawl issues (titles, descriptions, canonicals, headings, structured data, images, links) into a prioritised fix list. |
| 4 | AI Answer Readiness (GEO) Audit | content | GEO Readiness Scorecard | Checks whether the website's pages are easy for AI assistants and AI search to quote: direct answers, FAQs, facts with numbers, entities, structured data, dates. |
| 5 | Topic Cluster & Pillar Map | theming | Hub-and-Spoke IA Blueprint | Organises the website's pages into hub-and-spoke topic clusters and finds orphan spokes, missing spokes and diluted pillars. |
| 6 | Customer Journey Funnel Audit | theming | Missing Funnel Stage Report | Maps the client's and competitors' content to funnel stages (learn, compare, decide, onboard, support) and finds the stages the client leaves empty. |
| 7 | Offering & Theme Coverage Matrix | theming | Offering Coverage Matrix | Lines up the client's offerings against each competitor's, theme by theme, and shows where the client is missing, thinner or differently positioned. |
| 8 | Search Intent & SERP Feature Opportunity | research | SERP Win Opportunity Score | For a keyword, reads who ranks, the intent and the SERP features, and scores the client's chance to win each feature. |
| 9 | High-Value Keyword Treemap | research | Revenue Potential Matrix | Groups the keywords the client and competitors rank for by theme and value, showing where the traffic and the gaps are. |
| 10 | Keyword-to-Page Mapping | research | Keyword Map | Assigns each target keyword to one rightful owner URL, flags missing or weak pages where competitors win, and prescribes evidence-backed on-page upgrades. |
| 11 | Keyword Cannibalisation & Consolidation Plan | research | Cannibalisation Plan | Makes each search land on the one page that should rank for it: competing pages, the consolidation pattern for each, and the exact link, text, title and redirect changes, written out in full. |
| 12 | Backlink & Link-Intersect Outreach Plan | research | Link Outreach Plan | Turns the backlink data into an outreach plan: the authority gap with each competitor, the websites that link to competitors but not to the client, which client pages deserve those links, and the pitch for each. |
| 13 | AI Answer Content Draft (GEO) | geo | GEO Content Draft | Writes the content one action of the GEO plan asks for (a new answer page, a rewritten passage, an off-site pitch), from the client's own pages only, shaped for AI engines to cite it and name the brand, and checked for compliance before review. |
| 14 | Competitor Strategy Radar & Drift Detector | monitoring | Alert: New Pages & Pivots | Reads what a competitor changed between its last two scrapes (new pages, rewrites, pricing, messaging) and what it signals. |
| 15 | Content Decay & Refresh Queue | monitoring | Priority Content Update List | Ranks the website's pages that most need a refresh: stale dates, outdated facts, thin content, and (with the Research module) falling rankings. |
| 16 | Head-to-Head Competitor Gap Audit | gap | Feature & Content Comparison | Compares one client page with one competitor page on the same topic and shows exactly what the competitor covers that the client does not. |
| 17 | Winning Content Brief Generator | gap | Rank-Ready H1/H2/FAQ Brief | Writes a rank-ready brief for one keyword from what the competitors' best pages cover: title, H1, outline, FAQs, elements, internal links. |
| 18 | Executive Competitive Briefing | playground | Executive Briefing | Board-ready competitive intelligence report across every module: KPI scorecard, share-of-voice by theme, keyword/content/proof gaps, authority, technical risk, competitor moves, and a 30/60/90-day roadmap. |
