# 06. The agency's service catalogue (SOW Mastersheet) mapped to the app

Source: `SOW Mastersheet.xlsx` (agency scope-of-work master list), read in full, every sheet and every non-empty cell, with openpyxl (values, not formulas). No client names, prices or personal names are copied here. The one worked example in the sheet names a large US retailer and a branded earbuds model; both are described generically below.

Read with: `00-APP_CONTEXT.md` (modules and the 18 analyst cards).

---

## 1. What the file contains

| Sheet | Used range | What it holds |
|---|---|---|
| **Dashboard** | A3:E31 | Two lists. "Overall" has 27 rows of Main activity → Sub activity (A/B). "Ecom Additions" has 15 rows (D/E). No descriptions. It works as the table of contents of the offer. |
| **SEO + GEO + Ecom - Masterlist** | A1:K46 | The main catalogue. Rows 2–27 hold **26 core activities**. Columns: Pillar, Activity, Applicable For, SEO summary (why), SEO deliverables (client-facing; really the *method*: Plan / Assessment / Recommendations & Action Plan / Implementation Guidance & QA / Monitoring & Reporting), SEO tools, SEO Deliverables (the *named* client deliverable), Frequency, GEO summary (why), GEO Deliverables, Frequency. Rows 31–46 hold an **Ecommerce** block of **15 activities**, with only Pillar, Activity, Applicable For, SEO why, SEO deliverables, SEO tools and GEO why filled in. Named deliverable and frequency are given only for the PLP row. |
| **GEO + Ecom** | A1:E47 | A sales pitch for a GEO program for ecommerce enterprises (A1, merged), then 27 core rows (3–29) and 15 ecom rows (33–47). Columns: Pillar, Activity, "Applicable For" (holds the GEO *why*), GEO deliverables (method), GEO tools. |
| **SEO + Ecom** | A1:E47 | Same layout, with an SEO pitch in A1. **Anomaly:** its core rows 3–29 are word-for-word the GEO rows (header still reads "GEO deliverables / GEO tools"). Its ecommerce rows 33–47 are the SEO versions. Probably a copy-paste slip (inference). The SEO core content lives in the Masterlist. |
| **AA New Elements** | A1:E46 (17 merged ranges) | Proposed new service lines: CRO (5 activities), Brand Positioning (5), Reputation Management (2), Community Building (2). Then "Action Items" and a list of candidate pillars, with the same list repeated in rows 34–45. |
| **Content Integrity Example** | A1:A240 (one column, about 120 non-empty lines) | A worked method for "content integrity" on a marketplace: category truth standard → gates and fix queues → template improvements → GEO misconception testing, plus a week-by-week delivery timeline. |

Structural points that matter for the app:

- **Every activity uses the same five-part shape:** *Plan → Assessment → Recommendations & Action Plan → Implementation Guidance & QA → Monitoring & Reporting*. This is the agency's house template. Agents should produce it (see §5).
- **Every activity has an SEO "why" and a GEO "why".** Most named deliverables are the same document serving both, with GEO wording added (AI bot crawlability, prompt fan-outs, LLM answers, AI referenceability).
- **The Dashboard, the Masterlist and the GEO/SEO sheets do not list exactly the same activities.** The Dashboard and GEO sheets have *Measurement & KPI Framework*, *Ongoing Monitoring, Reporting & Optimization Cadence*, *AI Readiness Audit*, and *Sitewide Content Inventory & Audit* and *Content Pruning & Consolidation* as separate rows. The Masterlist instead has *Performance Benchmark & Baseline Reporting*, *Content Structure & Template Standards for SEO and AI*, a merged *Sitewide Content Inventory, Audit & Pruning*, and no AI Readiness Audit row.
- **Some rows are marked optional or "woven in":** Governance (optional), Brand Risk (optional), Migration (optional, when applicable). International and Local SEO are "Not to be considered as a separate activity but instead deliverables can be woven into clients with such needs". Reputation & Reviews carries a note: "Needs a high-cost tool like Mentionlytics".

---

## 2. The full service catalogue

Format per activity. **Why:** SEO / GEO. **Deliverable:** the named client-facing deliverable (Masterlist col G/J). **Method:** the five-part content. **Tools:** SEO tools / GEO tools. **Frequency.** **For:** the applicability column ("Both" = SEO and GEO). Wording is the agency's, lightly trimmed.

### 2.1 Program Setup & Measurement

**A. Performance Benchmark & Baseline Reporting** (Dashboard: *Measurement & KPI Framework*). For: Both. Frequency: once at the start of the campaign.
- Why (SEO): Define success metrics and reporting so SEO ties to outcomes and can be governed at scale. Why (GEO): Define AI visibility metrics so progress is tracked consistently over time.
- Deliverable: **Baseline Performance Report**, current performance across the KPI set. SEO KPIs: page-1 impressions, clicks, ranking positions, conversions. GEO KPIs: Share of Voice, brand mentions, citations, referral traffic and conversions.
- Method (SEO): KPI definitions and segmentation by agreed themes/markets; baseline report; measurement gaps and fixes; dashboard spec + QA checklist; reporting cadence and exec summary format.
- Method (GEO): KPI definitions (GEO SOV, mentions, citations, sentiment) + sampling method (cadence/segmentation); baseline across a defined prompt set; measurement process refinements (prompt set coverage, scoring consistency); prompt log template + QA rules; reporting cadence and exec summary format.
- Tools: GSC, GA4, Looker Studio/Power BI, rank tracker (STAT/Semrush/Ahrefs/AccuRanker), GTM. GEO tools: prompt log + rubric, controlled AI answer sampling, Looker/Power BI, optional Brandwatch/Talkwalker.

**B. Analytics & Tracking Setup (GA4/GTM/Conversions)** (GEO: *Measurement Process*). For: Both. Frequency: 1 audit report at the start of the campaign.
- Why: Ensure reporting reflects real business outcomes and supports optimization decisions. GEO: Ensure AI visibility reporting is aligned to content changes with a consistent audit trail.
- Deliverable: **Tracking Baseline Report**, the current state of analytics implementation, event configuration, conversion accuracy and data quality across agreed KPIs.
- Method (SEO): tracking review (GA4 setup, key events, conversions, attribution basics); tracking fixes and event design aligned to goals; tagging/spec document + validation checklist; ongoing data quality checks and anomaly notes.
- Method (GEO): logging standards tied to reporting cadence; sampling design and segmentation improvements; prompt log + rubric QA rules (repeatability, versioning); consistency checks for scoring and sampling.
- Tools: GA4, GTM, DebugView/Tag Assistant, Looker/Power BI. GEO: prompt log + rubric, controlled AI answer sampling, change log/freshness tracker.

**C. Governance, Enablement & Training (Optional).** For: Both. Frequency: one time.
- Why: Sustain quality and consistency across teams so work scales without regressions. GEO: Sustain consistency so AI answers remain accurate as content evolves.
- Deliverables: **Operating Model RACI** (roles and responsibilities across content, technical, analytics, SEO/GEO, product and engineering); **Governance SOP Pack** (content QA, metadata rules, release QA, documentation standards, approvals, escalation pathways); **Governance Cadence Framework** (e.g., monthly QA reviews, quarterly governance refresh, escalation flow).
- Method: operating model (roles, approvals, publishing rules); SOPs and checklists; governance cadence. GEO: standards for clarity, attribution and freshness; templates/checklists; cadence for reviewing high-risk pages and recurring misconceptions.
- Tools: Docs/Confluence/Notion, QA checklists, Jira/Asana. GEO: clarity/attribution checklist, light-touch AI sampling, change log/freshness tracker.

**D. Ongoing Monitoring & Reporting** (Dashboard: *Ongoing Monitoring, Reporting & Optimization Cadence*). For: Both. Frequency: Monthly + Quarterly.
- Why: Maintain momentum with a repeatable review loop that turns performance signals into actions. GEO: Maintain AI visibility progress with consistent sampling and action tracking.
- Deliverables: **Monthly Performance Report**; **Quarterly Performance Report (QBR)**, "a periodic baseline showing current KPI performance and trends for the reporting period, serving as the foundation for insights and action planning."
- Method (SEO): monthly/quarterly reporting for agreed KPIs; insight summaries by theme/page type/market; prioritized next actions; release validation and annotation process.
- Method (GEO): monthly/quarterly SOV/mentions/citations/sentiment for the defined prompt set; pattern summaries (misconceptions, gaps, citation/source patterns); prioritized next actions; change-logging standards for major updates.
- Tools: GSC, GA4, rank tracker, Looker/Power BI, annotation log. GEO: prompt log + rubric, controlled AI answer sampling, Looker/Power BI, change log/freshness tracker.

### 2.2 Market & Strategy

**E. Competitive Landscape Analysis.** For: Both. Frequency: Quarterly.
- Why: Identify organic competitors and winning patterns to focus efforts on high-return gaps. GEO: Identify competing brands and source patterns influencing AI answers within priority themes.
- Deliverable: **Competitive Analysis & Growth Opportunity Report**. SEO: consolidated analysis of organic competitors, SERP behavior and category-level gaps, with a prioritized opportunity map. GEO: a program to scan AI answers for priority themes, map competing brands and common source patterns, and produce theme-level opportunities to improve representation, citations and referenceability.
- Method: competitor set by SERP overlap for priority themes; SERP feature review by cluster; gap and opportunity map by theme/page type; evidence pack (sample SERPs/URLs). GEO: AI answer competitor scan; source pattern observations; theme-level opportunities; periodic recheck.
- Tools: Google Search, Ahrefs/Semrush, GSC. GEO: controlled AI answer sampling, prompt log + rubric.

### 2.3 Audience & Demand

**F. ICP, Personas & Intent Mapping.** For: Both. Frequency: one time.
- Why: Align pages to buyer intent so SEO drives qualified traffic and conversions. GEO: Align content to how people ask and evaluate so answers reflect the brand accurately.
- Deliverable: **ICP & Intent Definition Framework**, Ideal Customer Profiles and intent patterns mapped by journey stage and page types for priority themes.
- Method: ICP and persona set for agreed markets/LOBs; intent map by journey stage and page type; priority theme/page-type plan; brief inputs checklist. GEO: question patterns; AI intent map (question types + expected answer formats); priority content modules; clarity and attribution guidance for key facts.
- Tools: stakeholder workshops, GSC, GA4, Ahrefs/Semrush. GEO: light-touch AI sampling, prompt log + rubric, clarity checklist.

**G. Demand Research & Clustering (Keywords + Prompt Fan-outs).** For: Both. Frequency: Monthly.
- Why: Build demand coverage using keyword clusters mapped to page types and business goals. GEO: Expand coverage of real questions using fan-outs so follow-ups are answered clearly and consistently.
- Deliverables: **Keyword Intelligence & Page-Type Mapping**, a clustered keyword universe mapped to URLs, page types and intent. **Prompt Research and Mapping**, a clustered prompt/keyword universe expanded with fan-outs (follow-ups, objections, constraints, edge cases) and mapped to owned pages/modules.
- Method: keyword universe and intent labels; clustering to page types; keyword-to-URL mapping and new page needs; maintenance rules to avoid cannibalization. GEO: theme-level prompt universe; clusters plus fan-outs (follow-ups, objections, constraints, edge cases, implementation); mapping to pages/modules; defined prompt set for periodic sampling.
- Tools: Ahrefs/Semrush, GSC, AlsoAsked/AnswerThePublic, rank tracker. GEO: controlled AI sampling, prompt log + rubric, fan-out worksheet.

### 2.4 Technical & Foundation

**H. Technical Audit.** For: Both. Frequency: Monthly.
- Why: Remove technical issues that limit crawling, indexing and organic performance. GEO: Ensure priority pages are accessible and technically consistent so AI systems can use them accurately.
- Deliverable: **In-depth Technical Optimization & Indexation Governance Report**, a full audit of crawlability (GEO: *AI bot* crawlability), indexation, redirects, duplication and performance, with prioritized fixes.
- Method: technical audit (crawl/indexability, canonicals, redirects, duplication, rendering checks); prioritized fixes with URL examples and solutions; validation checklist. GEO: technical consistency review (fetchability, redirect stability, duplicate variants, rendered access to key content); post-fix consistency checklist.
- Tools: Screaming Frog/Sitebulb, GSC, Chrome DevTools. GEO: Screaming Frog (rendered extraction), status/headers checks, robots validators, light-touch AI sampling.

**I. CWV & Page Speed.** For: Both. Frequency: Quarterly.
- Why: Improve real-user performance to support competitiveness and conversions. GEO: Keep priority pages fast and stable so content loads predictably and is consistently usable as a reference.
- Deliverable: **CWV & Page Speed Optimization Report**, Core Web Vitals and performance gaps with prioritized *template-level* improvements (layout shifts, late loading of key content, slow rendering; GEO adds "so summaries extracted by AI remain stable").
- Method: CWV summary by template and priority pages (field data where available); template-level improvements (impact/effort); post-fix verification (field/lab).
- Tools: PSI, CrUX, Lighthouse, GSC, DevTools. GEO adds rendered checks and light-touch AI sampling.

**J. AI Readiness Audit** (Dashboard and GEO sheets only). For: GEO.
- Why: Improve how clearly pages are understood and reused in AI answers through clarity, attribution and freshness.
- Method/deliverable: AI readiness report for priority pages/templates (clarity, structure, attribution, update signals); prioritized page/template improvements to increase accurate mentions/citations; **AI-ready page checklist** (clarity, attribution, freshness markers, consistency).
- Tools: AI readiness checklist, light-touch AI sampling, prompt log + rubric.

### 2.5 Structure & Findability

**K. Information Architecture & Navigation Framework** (Dashboard: *Information Architecture & Content Structure (taxonomy, hubs, templates/modules)*). For: Both. Frequency: one time.
- Why: Improve sitewide findability and hierarchy through clearer taxonomy, navigation paths and hub-level relationships. GEO: Ensure AI systems correctly interpret site-wide relationships, category boundaries and topical hierarchy, reducing misattribution, mixed-intent answers and category confusion.
- Deliverable: **Information Architecture & Navigation Blueprint**, a navigational framework based on competitive research and semantic relationships defining taxonomy, hub/spoke relationships and primary/secondary navigation.
- GEO method: structure review for clarity (where key info lives, label/section consistency); structure standards; template/module guidance.

### 2.6 Content Discovery & Rationalization

**L. Topical Coverage Map (Entity-based).** For: Both. Frequency: Half-yearly.
- Why: Create a clear view of topic coverage and relationships to guide structure and relevance decisions. GEO: …so content is easier to interpret and reuse accurately in AI answers.
- Deliverable: **Topical Coverage Map**, core topics, supporting entities and relationships. It is "used to power: internal linking recommendations, sitewide content audit, pruning/consolidation, information architecture."
- Tools: Screaming Frog/Sitebulb, GSC, Ahrefs/Semrush, spreadsheets/diagramming. GEO: site crawl + structure exports, topic mapping worksheet, light-touch AI sampling, clarity checklist.

**M. Sitewide Content Inventory, Audit & Pruning.** For: Both. Frequency: one time.
- Why: Identify low-value, duplicate or outdated pages and consolidate into a cleaner, more authoritative set of URLs that improve rankings, reduce cannibalization and support governance. GEO: identify pages most likely reused in AI answers, and improvements that increase accuracy and trust. (GEO pruning: reduce conflicting versions of information and strengthen a smaller set of consistent pages.)
- Deliverable: **Sitewide Content Inventory, Audit & Pruning Strategy**, a unified audit with URL-level actions (update, merge, consolidate, redirect, retire) supported by a simplified **redirect/merge map**.
- Method: content audit (performance + quality); prioritized URL actions; content QA checklist. GEO: AI-oriented content audit (clarity, attribution, update signals); consistency risks summary; consolidation guidance to reduce contradictions; consistency + freshness checks; periodic sampling for recurring confusion patterns.
- Tools: Screaming Frog/Sitebulb, GSC, GA4, Looker/Power BI. GEO: light-touch AI sampling, prompt log + rubric, rendered checks, freshness tracker.

**N. Internal Linking Program (Topic-led).** For: Both. Frequency: Quarterly.
- Why: Improve crawl discovery and topical relevance through internal linking across priority themes. GEO: improve topic connections and clarity.
- Deliverable: **Semantic Internal Linking & Search Authority Framework**, a theme-level linking blueprint improving discovery, authority flow and topic connectivity.
- Method: internal linking review (orphans, weak hubs, anchor issues); theme-level linking plan (hub/spoke, navigation modules, anchors); link insertion rules + validation checks; periodic link health and hub performance review. GEO: standards for linking to key pages and consistent anchor language.
- Tools: Screaming Frog/Sitebulb, GSC, GA4.

**O. Content Structure & Template Standards for SEO and AI** (Masterlist only). For: Both. Frequency: one time.
- Why: Ensure page layouts, modules and content sections are consistently structured so key information is easy to locate, interpret and reuse.
- Deliverable: **Content Structure & Template Standardization Framework**, a template-level blueprint defining required modules, section ordering, naming conventions and content standards for key page types.
- Method: IA review (taxonomy, hubs, orphan sections, URL patterns); target IA map + navigation/linking approach; template/module blueprint for key page types.
- Tools: Screaming Frog/Sitebulb, GSC, GA4, diagramming tools.

### 2.7 Content Build & Optimization

**P. New Content Strategy & Production.** For: Both. Frequency: Monthly.
- Why: Publish new pages efficiently to capture demand and support conversions. GEO: publish pages that are easy to summarize accurately and more likely to be referenced.
- Deliverables: **New Topic Ideas** (data-backed ideas mapped to themes, page types and intent; GEO adds prompt fan-outs); **Content Briefs & Templates** (headings, key topics, internal link targets, metadata guidance, clarity/attribution rules based on SERP, or on LLM answers, competition and user needs); **New Content Creation** (pages produced from finalized briefs, aligned to template standards).
- Method: roadmap and publishing plan; unified brief template + standards; editorial workflow and QA checklist; production; performance tracking plan. GEO: roadmap aligned to common question types; brief standards for clarity, attribution and update markers; editorial accuracy/freshness checks; sampling plan for mention/citation patterns.
- Tools: GSC, GA4, Ahrefs/Semrush, Docs, Jira/Asana. GEO: light-touch AI sampling, prompt log + rubric, freshness tracker.

**Q. On-page Optimization & Content Enhancement (includes refresh/re-optimization).** For: Both. Frequency: Monthly.
- Why: Improve rankings, CTR and conversions by optimizing priority pages. GEO: improve answer accuracy and reduce outdated responses by keeping pages clear and current.
- Deliverables: **On-Page Optimizations** (page-level titles, meta descriptions, header tags, internal linking and alt tags, based on mapped keyword pools and prioritized URLs); **Content Enhancement considering E-E-A-T (Reviewed by SMEs)** (value-focused copy, section structure, freshness cues, facts and stats, media/alt, FAQs, internal anchors).
- Method: priority URL list and on-page gaps; page-level recommendations; publishing checklist; post-update tracking plan. GEO: clarity gaps and outdated sections; enhancements for accurate summaries (clear sections, explicit constraints, helpful tables); freshness governance (update triggers, cadence, "last updated" guidance); sampling.
- Tools: GSC, Screaming Frog/Sitebulb, GA4, rank tracker.

### 2.8 Structured Data & Trust

**R. Structured Data & Metadata (Schema, OG/Twitter).** For: Both. Frequency: one time.
- Why: Improve rich result eligibility and strengthen search understanding of entities/content. GEO: reduce ambiguity and improve machine understanding of key entities and page purpose.
- Deliverables: **Existing Structured Data Audit & Enhancement** (fix errors, improve completeness, add properties for entity clarity, align to priority templates); **New Schema Opportunity** (new schema types and field-level recommendations by page type: product, category, FAQ, article, brand, with JSON-LD specifications. GEO version: schema that improves how AI extracts and reuses facts, e.g., product attributes, comparison points, FAQs, policy markers).
- Method: coverage plan by template/page type; prioritized fixes; JSON-LD specs/examples + validation checklist; validation report and recheck cadence. GEO: standards for consistent naming and key facts; fixes for conflicting signals; periodic spot checks.
- Tools: Rich Results Test, Schema Validator, GSC Enhancements, Screaming Frog.

**S. Trust, Credibility & E-E-A-T.** For: Both. Frequency: one time.
- Why: Strengthen trust signals affecting rankings and user confidence. GEO: improve accuracy and reduce misrepresentation through clear attribution, sourcing and updates.
- Deliverable: **Site-wide E-E-A-T Compliance Audit**, authorship disclosure, editorial standards, sourcing practices, factual claim support, review/approval processes, policy placement, trust modules.
- Method: E-E-A-T review for priority page types; improvements (author/reviewer setup, policy pages, trust modules, claim support); editorial policy pack + page trust checklist; governance plan. GEO: trust/attribution review (author/editor, dates, sourcing cues, claim clarity); sampling for misconceptions/sentiment.
- Tools: documentation tools, content QA checklist, schema tools (Org/Person).

**T. Brand Risk & Misinformation Control (Optional).** For: Both. Frequency: one time.
- Why: Reduce reputational/compliance risk by standardizing handling of sensitive topics and claims. GEO: reduce incorrect AI answers by making limitations and verified facts explicit and current.
- Deliverable: **Brand Risk & Misinformation Governance Document**, standards and workflows for sensitive claims, required disclaimers, corrections and rapid-update governance.
- Method: governance outline (approvals, review routing); standards for claim support, disclaimers, update cadence; escalation workflow. GEO: standards for high-risk pages; **rapid correction playbook** (what to update and how to verify); sampling for misconceptions and sentiment shifts.
- Tools: Docs/Confluence, compliance workflow, content QA checklist.

### 2.9 Authority & Off-page

**U. Digital PR & Earned Media Program (non-brand, always-on).** For: Both. Frequency: Monthly.
- Why: Earn authoritative non-brand coverage and links on priority themes. GEO: earn trusted non-brand references that improve accurate attribution across AI answers.
- Deliverable: **Non-Brand Enterprise Digital PR Strategy**, storylines, campaign pipeline, outreach rules, compliance steps, link acquisition governance. GEO adds source-type targets that improve AI referenceability (authoritative reviews, data studies, expert quotes).
- Method: always-on PR strategy; campaign pipeline (data-led stories, seasonal angles); outreach with approvals/compliance; placements + link acquisition reporting. GEO: referenceable pipeline (data-led, quotable POVs); verifiable claims + consistent naming; source-type tracking + sampling.
- Tools: Ahrefs, Semrush, outreach workflow, coverage tracker (source-type tags).

**V. Community Participation Program (always-on).** For: Both. Frequency: Monthly.
- Why: Build demand and credibility through sustained participation. GEO: improve brand representation and trust through consistent, accurate participation.
- Deliverable: **Community Participation Reddit and Quora**: (1) **Answer Framework** (answer structure, messaging, fact requirements, internal link rules, compliance guardrails); (2) **Topic & Question Opportunity Map** (topics, high-intent questions, contribution opportunities by theme); (3) **Content & Engagement Calendar** (monthly/quarterly, with approved angles, facts and reference links).
- Tools: Reddit/Quora search, Google Search (site:), GA4 (UTMs), program tracker.

**W. Third-Party Presence & Partnerships Program (always-on).** For: Both. Frequency: Monthly.
- Why: Strengthen discoverability and trust through consistent presence across third-party properties. GEO: improve accuracy and consistency of brand facts across authoritative third-party sources.
- Deliverable: **Industry-Relevant Paid Backlink Acquisition Plan**: (1) a prioritized list of authoritative, topic-aligned third-party sites (GEO: those "frequently cited, referenced, or used as sources in AI-generated answers for the priority themes"), with publishing standards and outreach recommendations; (2) outreach, negotiation and securing contextual backlinks.
- Tools: Google Search, placement tracker, Ahrefs (verification). GEO: source tracker, light-touch AI sampling.

### 2.10 Brand & Reputation

**X. Reputation & Reviews Program (always-on).** For: Both. Frequency: Half-yearly. Note in sheet: needs a high-cost listening tool.
- Why: Improve trust and conversion through a consistent, policy-compliant review engine. GEO: improve sentiment and reduce misinformation by reinforcing accurate, current facts in public responses.
- Deliverable: **Enterprise Reputation Management & Compliance Strategy**: (1) analysis of social, community and review platforms (sentiment patterns, recurring issues, category themes); (2) a response playbook (responses, escalations, feedback routing, compliance, templates, tone, workflow).
- Tools: review dashboards, CRM/support tools, GA4. GEO: light-touch AI sampling, review theme tracker.

### 2.11 Market Expansion & Localization (woven into clients that need them)

**Y. International SEO (hreflang, market targeting, localization).** For: Both. No frequency given.
- Why: Ensure each market/language is correctly targeted and avoids conflicting indexing. GEO: keep market facts and constraints clear so AI answers don't mix regions or eligibility.
- Deliverables: (1) **Website Structure** (targeting across domains/subfolders/parameters, e.g. ccTLD vs subfolder); (2) **Regional Language SEO Specialist Enablement** (native-language specialists for keyword research, competitor insights, writing, review); (3) **GEO Localization & Market Consistency Checklist** (localized metadata, content cues, legal disclaimers, policy differences, in-language schema fields).
- Method: hreflang and market targeting review; market structure and localization standards; hreflang templates + QA checklist; market-level reporting. GEO: market clarity review; locale-based sampling.
- Tools: GSC, Screaming Frog hreflang checks.

**Z. Local SEO (GBP, location pages, NAP).** For: Both. No frequency given; the GEO deliverable cell is empty in the Masterlist.
- Why: Drive local visibility and leads. GEO: reduce local confusion in AI answers about service areas and availability.
- Deliverables: (1) **Google Business Profile Optimization**: fields (name, categories, description, services, attributes), NAP consistency, visual optimization, review management setup + response templates, local posts strategy, UTM tracking for GBP actions. (2) **Website & Location Page Optimization**: location page templates (schema, metadata, headings, modules), localized cues (service areas, hours, team, regional variants), NAP audit across site and structured data, internal linking to local hubs. (3) **Local Citation Audit, Cleanup & New Opportunities**: NAP audit across directories, cleanup of inconsistent/duplicate/outdated citations, new citation opportunities.
- GEO method: local fact consistency review across key sources; priority fixes; sampling for local misattribution.
- Tools: Google Business Profile, local rank tracking, GA4. GEO: light-touch AI sampling, listings tracker.

### 2.12 Delivery Assurance & Change Management

**AA. Migration / Replatforming (Optional, when applicable).** For: Both.
- Why: Protect traffic and conversions during major site/platform changes. GEO: keep key pages accessible and consistent after launch.
- Deliverable: **Migration Strategy**, a continuity and risk-mitigation plan: redirect mapping requirements, pre/post-launch QA, monitoring steps, incident response.
- Tools: Screaming Frog/Sitebulb, GSC, GA4. GEO: light-touch AI sampling, change log/freshness tracker.

### 2.13 Ecommerce additions (15 activities, all "Both"; two are "Both (GEO primary)")

Only the PLP row has a named deliverable and frequency (one time). For the others, the deliverable is the method text below.

| # | Activity | SEO why → deliverables | GEO why → deliverables | Tools |
|---|---|---|---|---|
| E1 | **Commerce Measurement & KPI Framework** | Make category/product performance measurable and tied to revenue → commerce KPI definitions (page-1 impressions/clicks, rankings, revenue/conversion events) by category and template; baseline; cadence and exec summary format | Make AI-driven discovery and shopping influence measurable → GEO commerce KPIs (SOV, mentions, citations, sentiment rubric) by category + sampling method; baseline across prompt set; periodic sampling report | GSC, GA4, Looker/Power BI, rank tracker; prompt log + rubric |
| E2 | **Commerce Data Structure Foundations** (machine-readable catalog + multi-region signals) | Structured data coverage plan by template (PDP/PLP/collections); schema set for Product, Offer, AggregateRating, Review, Brand, ItemList, FAQ; dynamic fields checklist (price, availability, color, size, SKU, GTIN, dateModified); ItemList grouping spec; multi-region standards (inLanguage, priceCurrency); validation report + recheck | Machine-readable catalog checklist (templates, required fields, consistency rules); market clarity checklist; periodic spot-check summary | Rich Results Test, Schema Validator, GSC Enhancements, Screaming Frog extraction |
| E3 | **Real-time Synchronization & Consistency (Feed ↔ Site ↔ Schema)** | Reduce mismatches causing disapprovals → consistency requirements (feed = on-page = schema for price, availability, variants, identifiers); promotions spec (explicit start/end dates); rendered consistency validation; periodic mismatch audit | Commerce "facts consistency" standard (what must match, how often, which templates); sampling plan on price/availability/promo accuracy | Merchant Center feed exports, Screaming Frog rendered crawl, DevTools, diagnostics tracker |
| E4 | **Google Merchant Center Program (Feed + Diagnostics)** | Merchant Center health review (diagnostics, disapprovals, missing attributes); feed improvement plan (GTIN, titles, price/availability consistency, promotions, shipping/returns); diagnostics trend + resolution tracking | Feed quality governance standard (freshness cadence, mismatch prevention, escalation); sampling on top categories/products | Merchant Center, feed tooling (API/FTP/Sheets), diagnostics tracker |
| E5 | **ChatGPT Instant Checkout Feed Readiness (ACP)** (GEO primary) | Be prepared for in-chat checkout without overpromising → readiness checklist (catalog hygiene, policy pages, fulfillment basics, update governance); integration pathway options by stack and eligibility | ACP readiness plan (feed/data alignment + operational prerequisites) | Feed exports, policy page QA, platform review |
| E6 | **Open Commerce Protocol Readiness (Google "Open protocol")** (GEO primary) | Practical readiness posture → readiness assessment (feeds, data quality, policies, checkout/fulfillment prerequisites); next-steps plan (monitor, align, pilot when applicable) | Readiness and monitoring plan tied to feed quality, policy clarity, catalog consistency | Merchant feeds, platform review; monitoring checklist |
| E7 | **Taxonomy & Faceted Navigation Audit** | Improve category findability while controlling index bloat → taxonomy + facet indexation framework (what indexes vs what doesn't); priority PLP structure improvements (hierarchy, naming, crawl paths, pagination) | Category/attribute clarity recommendations so AI doesn't mix adjacent categories or variants | Screaming Frog/Sitebulb, GSC, analytics, taxonomy exports |
| E8 | **New Category / Collection Page Opportunities** | New PLP/collection recommendations list (target theme/attribute set, intent, example filters, priority) | Category coverage expansion plan mapped to prompt clusters + fan-outs ("shopping question space") | Ahrefs/Semrush, GSC, SERP review, site search |
| E9 | **Category Page (PLP) On-page Enhancements**. One time. Deliverable: **PLP on-page standards document** (title/meta, heading structure, intro copy, product copy, merchandising rules, internal link placement, FAQs, CTAs) + updates for priority PLPs | Improve rankings/CTR for category terms | PLP "answer modules" standards (use-case fit, key attributes, comparison points, FAQ blocks) | GSC, Screaming Frog, rank tracker, content templates |
| E10 | **Product Detail Page (PDP) Content Standards** | PDP standard: descriptive titles (product + key differentiator), front-loaded benefits, specs as key/value pairs + feature lists, variant clarity, FAQ/Q&A blocks; updates for priority PDPs | PDP clarity standard (modular, citable sections; clear constraints; update markers); priority fixes for unclear/missing product facts | CMS template review, GSC, analytics |
| E11 | **Intent-driven Product Information** (use-cases, comparisons, bundles) | Enhancement standards: use-case context, headings mirroring real queries, comparison tables, "goes well with"/bundles | Standards for modular, citable sections for "which should I pick?"; priority list where comparisons are missing | Content templates, SERP review, internal search insights |
| E12 | **Multi-modal Signals** (images, video, accessibility) | Media optimization spec (image requirements, naming, alt rules, video); alt + media metadata set; video transcript set; cross-device validation | Multi-modal readiness pack (alt coverage, transcript coverage, media consistency); priority fixes; mobile/desktop spot-check | CMS/media exports, Screaming Frog (images + mobile crawl), GSC, DevTools |
| E13 | **Verified Social Proof** (reviews & ratings) | Reviews integration requirements (policy/compliance); Review/AggregateRating enablement; standards for review volume and verified-purchase indicators | Review trust checklist; spot-check for review-related misconceptions | Reviews platform, schema validators, policy checks |
| E14 | **Authoritative Brand Identity** (IDs, links, certifications) | Brand identity standards for structured data and site (identifiers, official social/retailer links); certification/partnership presentation guidance; external reference plan | Brand identity clarity checklist | Brand asset registry, CMS templates, structured data validators |
| E15 | **Content Integrity & Help Resources** (Marketplace) | **Category standards guide**; **Quality improvement plan** (most common data/content issues + prioritized fix list by category/seller/listing); **Marketplace page essentials** (key specs, compatibility/fit, what's included, links to shipping/returns/warranty/help) | "A scalable program to improve marketplace catalog clarity and trust by defining category standards, strengthening page templates, validating feed/on-page consistency, and maintaining buyer-critical help resources" | Content QA checklist, stakeholder approval workflow |

Sheet pitches (A1 of the GEO + Ecom and SEO + Ecom sheets), summarised:
- **GEO + Ecom:** win AI-driven shopping journeys, from discovery to checkout. Expect: (1) AI commerce measurement by category/theme (SOV, mentions, citations, sentiment); (2) product data clarity at scale; (3) feed readiness and governance (Merchant Center health, feed-to-site consistency, freshness monitoring); (4) "AI shopping-ready" PLP/PDP standards; (5) pathway planning for ChatGPT checkout feeds and open commerce protocols.
- **SEO + Ecom:** "enterprise SEO program engineered for predictable growth". Expect: (1) business-led measurement; (2) technical foundation upgrades with release QA; (3) sitewide content modernization (topical mapping, audit/pruning, internal linking, IA); (4) a repeatable on-page and new-content engine.

### 2.14 AA New Elements (proposed service lines)

| Pillar | Activity | Deliverables |
|---|---|---|
| CRO | Landing page optimization | a) Heatmap analysis b) Competition & industry page-type-wise design analysis c) Recommendation doc |
| CRO | Funnel optimization | a) Conversion funnel visualization report b) User drop analysis c) Cart abandonment recovery strategy document d) Recommendations doc |
| CRO | Conversion Form Analysis | a) Form audit report b) Form-design and element wireframes |
| CRO | A/B testing | a) Test plan b) Execution framework c) Evaluation report d) Recommendation doc |
| CRO | Conversion Rate Optimization for Mobile | a) Mobile site audit report b) Mobile-first optimization recommendations c) Performance improvement analysis (mobile vs desktop) |
| Brand Positioning | Community engagement | a) Strategy across Reddit, Medium, Quora, TikTok, Instagram b) Engagement performance tracking (interactions, follower growth) c) Influencer engagement strategy per platform d) Content calendar with platform best practices |
| Brand Positioning | Category influencer identification and plan | a) Top influencers in the niche (macro, micro, nano) b) Outreach and engagement strategy c) Content collaboration plan d) Campaign KPIs and measurement plan |
| Brand Positioning | Partnerships and collaborations opportunity | a) Research on aligned partners (businesses, nonprofits) b) Partnership proposal template (co-marketing) c) Outreach and collaboration plan d) Impact analysis (SEO benefit and brand visibility) |
| Brand Positioning | PR activities recommendations | a) PR campaign strategy for awareness and backlinks b) Media outreach plan (interviews, features, backlinks) c) Press release drafting and distribution plan d) Monitoring of PR impact on SEO metrics |
| Brand Positioning | Directory & Listicle Outreach | a) Target lists b) Outreach management |
| Reputation Management | Review capture program | a) Review capture flow b) Review incentive ideas and best practices c) Review automation recommendations |
| Reputation Management | Crisis & Response | a) Response templates b) Sourcing checklist c) Monitoring alerts |
| Community Building | Newsletter & subscription funnel | a) Newsletter content calendar b) Signup flows c) Gated asset recommendations |
| Community Building | Community hub setup | a) Plan & strategy doc b) Implementation guidelines |

Action item in the sheet: "Create actionable SOW for new elements discussed". Candidate pillars listed: YouTube, Reddit, Quora, LinkedIn, Medium, Business Review Platforms, App Store Optimization (SEO + Paid), Local optimization, Marketplace Optimization, Market Research, Data Analysis, Analytics Setup, Migration support, Customer Experience, Asset development (tools, calculators etc.), Programmatic SEO, SEO Assessment.

### 2.15 Content Integrity Example: the method in full

**Premise.** On a marketplace you do not "edit content". Product pages are assembled from (a) seller feeds and catalog systems (title, attributes, images, price, availability), (b) templates (where specs show, which modules exist, how variants are handled) and (c) policy and help pages (returns, shipping, warranty). Content integrity therefore means: **make the system produce pages that are accurate, consistent and easy to understand, without manual editing.**

**Scenario (generic).** A large marketplace has about 50,000 listings in one category (wireless earbuds). Sellers submit misleading titles (a model generation that does not exist), false attributes ("Noise cancelling: Yes"), over-broad compatibility ("works with all devices"), generic or wrong images, and inconsistent returns/shipping. SEO effect: Google sees messy, duplicate data, ranks fewer pages, and users bounce or return items. GEO effect: AI assistants recommend the wrong item or state wrong features. You cannot fix this by rewriting 50,000 PDPs.

**Step 1: a "truth standard" per category** (a spreadsheet plus rules, not theory).
- Required fields (for earbuds: brand, model, connectivity type, battery life, noise-cancelling type, microphone, compatibility, warranty).
- Allowed values, as a controlled vocabulary (noise cancelling ∈ {None, Passive, ANC}; connectivity ∈ {Bluetooth 5.0, 5.2, 5.3}; compatibility ∈ {iOS, Android, Windows, Multi-device}).
- Claim rules: no "Best", "#1" or generation names unless backed by recognised model identifiers; "works with all devices" must be replaced by an explicit compatibility list.
- **Deliverable #1: "Category Integrity Spec – <category>"** (required attributes, allowed values, claim rules).

**Step 2: turn the standard into gates and fix queues.**
- Automated gates, each one flags a listing: GTIN missing; title has a forbidden phrase; "Noise cancelling: Yes" with no ANC field; images below minimum resolution; compatibility missing.
- Fix queue, prioritised by: top sellers generating the most bad listings; top categories by revenue; top listings by impressions/clicks.
- **Deliverables: "Integrity Rules & QA Checklist"** (rule definitions + thresholds), **"Top Offenders Report"** (categories/sellers/attributes causing most issues), **"Fix Queue"** (what to correct first and why). Run monthly/quarterly with the client's data team.

**Step 3: improve templates so even average data produces better pages** ("the biggest leverage").
- A specs table always shows key attributes and hides empty values; a Compatibility module ("Works with: iOS/Android/Windows"); a What's-included module; consistent policy links (returns/shipping/warranty); an FAQ block driven by category, not written SKU by SKU.
- **Deliverables: "PDP/PLP Template Requirements Pack"** (modules + placements + examples) and **"Implementation QA checklist"** (how to confirm it is live and correct).

**Where GEO fits.** AI tools answer "best earbuds under $X", "does this work with Android?", "what's the return policy?", "is this noise cancelling?". Without clean, explicit modules AI will mix models, infer compatibility, misstate policies and pick random sources. GEO work: test a **fixed prompt set** on priority categories, record recurring errors (e.g., a brand's earbuds called Android-compatible; battery life of two models mixed up; a 90-day return policy stated when it is 30). Then "don't fight the AI": fix the site so the correct answer is easy to extract (compatibility module, model identifiers, policy clarity + links on PDPs, consistent spec table).
- **Deliverables: "AI Shopping Misconceptions Report"** (top recurring wrong answers + likely origin), **"Fix Recommendations"** mapped to templates/data standards (not SKU edits), **"Re-test report"** after changes.

**Timeline.**
- *Weeks 1–2, Diagnose:* sample PDP/PLP URLs + feed exports for 1–3 categories; audit attribute completeness and claim patterns; run AI prompt sampling. Deliver: Category Integrity Spec v1, Top Offenders Report, AI Misconceptions Report (category level).
- *Weeks 3–6, Fix the system:* template/module requirements; feed rule recommendations + seller guidance; Merchant Center diagnostics improvements. Deliver: Template Requirements Pack, Integrity Rules & QA Checklist, Fix Queue.
- *Monthly, Operate:* review new offenders and improvements; re-sample AI prompts for fixed categories; expand to the next categories. Deliver: **Monthly integrity & AI accuracy report**, **Next-category rollout plan**.

---

## 3. Coverage matrix: SOW activity → app

Legend: **COVERED** = an existing module/card produces the substance of the deliverable today. **PARTLY** = the data or analysis exists, but the named deliverable, an input or a step is missing. **NOT** = nothing in the app produces it. Module names come from `00-APP_CONTEXT.md`. Spot checks in `src/modules` (geo/technical.py, geo/readiness.py, geo/sources.py, linkaudit, analytics, research) back several judgements.

| SOW activity / deliverable | Status | App today | What is missing |
|---|---|---|---|
| A. Baseline Performance Report (SEO) | PARTLY | Research (GSC, Semrush rankings), Analytics (GA4 landing pages), card 18 Executive Competitive Briefing (KPI scorecard) | No KPI framework object (agreed KPI set, segmentation by theme/market, targets); no "baseline" snapshot frozen at campaign start; no dashboard spec / Looker export; page-1 impressions as a KPI is not computed explicitly (inference). |
| A. Baseline Performance Report (GEO) | PARTLY | AI answers (GEO) module: tracker import, citations/mentions, holdout and baseline per prompt group (geo/technical.py) | Depends on an external prompt tracker; no own sampling; SOV/sentiment rubric not formalised as a KPI sheet; no AI-referral conversions tied in (Analytics has AI referrals, but they are not joined to the GEO baseline). |
| B. Tracking Baseline Report (GA4/GTM audit) | NOT | Analytics *reads* GA4 data only | No GA4 configuration audit (events, key events, attribution, data streams, filters), no GTM container audit, no tag validation, no tagging spec. Needs GA4 Admin API + GTM API. |
| B. GEO measurement process (prompt log versioning, scoring QA) | PARTLY | GEO module keeps tracker imports and compares with the previous import | No prompt-set versioning, rubric, or scoring-consistency check. |
| C. Governance RACI / SOP pack / cadence | NOT | Content Auditor holds rulebooks (which could seed SOP checklists) | Document generation from templates; no agent. Mostly a manual template. |
| D. Monthly Performance Report / QBR | PARTLY | Monitoring (changes, regressions, ranking moves, alerts), Research, Analytics, card 18 | No monthly/quarterly report assembled in the agency's format (KPI trend vs baseline, insight by theme/page type/market, next-cycle actions, annotation log); no release annotation log. |
| E. Competitive Analysis & Growth Opportunity Report (SEO) | COVERED | Research (competitors by overlap, SERPs), Gaps, cards 7, 8, 9, 16, 18 | SERP evidence pack format; the quarterly cadence is not scheduled. |
| E. Competitive Analysis (GEO: AI answer competitor scan, source patterns) | PARTLY | GEO module: brands named, cited third-party sources by topic, client absence (geo/technical.py off-site) | Own controlled sampling; a "source pattern" summary written as a deliverable; quarterly recheck. |
| F. ICP & Intent Definition Framework | PARTLY | Themes (funnel stage per page), card 6 Customer Journey Funnel Audit, research/intent.py | No ICP/persona object (stakeholder-workshop inputs); no AI intent map (question types → expected answer format). Analyst-assisted. |
| G. Keyword Intelligence & Page-Type Mapping | COVERED | Topical map, Research, cards 9, 10, 11 | Maintenance rules for cannibalisation are implicit in card 11; AlsoAsked/AnswerThePublic-style question data is missing. |
| G. Prompt Research and Mapping (fan-outs) | PARTLY | GEO module maps imported prompts to pages (geo/match.py) | No prompt-universe generation or fan-out expansion (follow-ups, objections, constraints, edge cases); no fan-out worksheet. |
| H. Technical Optimization & Indexation Governance Report | PARTLY | SEO inventory (~40 issue codes), card 3 Technical SEO/GEO Hygiene, GEO technical (robots for AI bots, cited-URL status checks), technical-fixes module (built on a branch, not merged) | No indexation data from GSC (coverage/URL Inspection) joined in; no redirect-chain/loop report or rendered-vs-raw comparison as a section; no log-file AI-bot crawl evidence; the monthly cadence is not scheduled. |
| I. CWV & Page Speed Optimization Report | PARTLY | Core Web Vitals module (PSI per page) | No template-level aggregation (group by page type/template) or impact/effort ranking; field (CrUX) vs lab separation and post-fix verification not packaged; no analyst card. |
| J. AI Readiness Audit / AI-ready page checklist | COVERED | card 4 AI Answer Readiness (GEO) Audit, geo/readiness.py (eight checks on every page) | Template-level roll-up; "attribution" and "freshness markers" checks could be richer (inference). |
| K. Information Architecture & Navigation Blueprint | PARTLY | card 5 Topic Cluster & Pillar Map, Themes, Link audit (orphans, PageRank, chrome vs body links) | No navigation extraction/redesign (primary/secondary nav), URL-pattern review, or taxonomy proposal as a blueprint. |
| L. Topical Coverage Map (entity-based) | COVERED | Themes, Topical map, card 5 | Explicit entities and relationships (entity graph) rather than themes; half-yearly refresh not scheduled. |
| M. Content Inventory, Audit & Pruning Strategy + redirect/merge map | PARTLY | Content Scraper (duplicates, near-duplicates, contradictions), cards 2, 11, 15, Analytics (decays), Research (stuck pages) | One unified URL-level action table (update/merge/consolidate/redirect/retire) across all signals; the redirect/merge map as an export; the GEO "pages most likely reused in AI answers" ranking. |
| N. Semantic Internal Linking & Search Authority Framework | PARTLY | Link audit (orphans, near-orphans, internal PageRank), Research link suggestions, card 5 | No theme-level linking blueprint card (hub/spoke modules, anchor standards, insertion rules, validation); no GSC/GA4 hub performance review. |
| O. Content Structure & Template Standardization Framework | NOT | Page type is stamped in the Knowledge base; Content Auditor can check pages against a rulebook | No per-page-type module/section blueprint derived from the client's and competitors' winning pages. |
| P. New Topic Ideas | COVERED | Gaps, Topical map (missing pages), cards 7, 9 | GEO fan-out angle (see G). |
| P. Content Briefs & Templates | COVERED | card 17 Winning Content Brief Generator, GEO briefs | Brief does not yet carry the agency's "clarity/attribution rules" block (inference). |
| P. New Content Creation | PARTLY | card 13 AI Answer Content Draft (GEO) for GEO actions | No general SEO page writer from an approved brief; editorial workflow/QA checklist. |
| Q. On-Page Optimizations (titles, meta, H tags, links, alt) | PARTLY | SEO inventory issues, card 3, card 10 (on-page upgrades per keyword), Research CTR opportunities | A page-by-page recommendation sheet with the *rewritten* title/meta/H1 per prioritized URL; post-update tracking plan. |
| Q. Content Enhancement considering E-E-A-T | COVERED | cards 1, 15, 16, 4 | SME review step is human. |
| R. Existing Structured Data Audit & Enhancement | PARTLY | SEO inventory (schema errors), page stamps (schema types) | Completeness against Google/Schema.org required and recommended properties by type; entity-clarity properties (sameAs, @id graph); GSC Enhancements import. |
| R. New Schema Opportunity (JSON-LD specs) | NOT | none (skills outside the app do schema gap work) | Type-per-page-type recommendations and JSON-LD generation from verified page facts; validation. |
| S. Site-wide E-E-A-T Compliance Audit | COVERED | card 1 E-E-A-T & Trust Proof Audit, Content Auditor | Editorial policy pack template. |
| T. Brand Risk & Misinformation Governance Document | PARTLY | Scraper contradictions + claims extraction, Content Auditor, GEO compliance checks | Governance document and rapid-correction playbook; AI misconception log from sampling. |
| U. Non-Brand Digital PR Strategy | PARTLY | Backlinks (link intersect), card 12, GEO off-site sources (cited sources + angle per source kind, media-mention import with sentiment) | Storyline/campaign pipeline generator (data-led stories from client data); coverage tracker; placements reporting. |
| V. Community Participation (Reddit/Quora) | NOT | GEO notes when forums are cited sources (inference from classify.py) | Question opportunity map from Reddit/Quora; answer framework; engagement calendar. Needs Reddit API / SERP `site:` queries. |
| W. Third-party / Paid Backlink Acquisition Plan | PARTLY | card 12 (link intersect, pitch), GEO off-site (domains AI cites, client absent there) | Prioritised list scoring topical relevance + AI-citation frequency + DR together; placement tracker; negotiation is manual. |
| X. Reputation Management & Compliance Strategy | NOT | Media-mention import carries sentiment only | Review/social platform ingestion, sentiment themes, response playbook. Needs a listening tool or review APIs. |
| Y. International SEO (structure, enablement, localization checklist) | PARTLY | SEO inventory hreflang issue codes | Market-structure recommendation, hreflang return-tag matrix, localization checklist, locale-based AI sampling; specialist enablement is people, not software. |
| Z. Local SEO (GBP, location pages, NAP, citations) | NOT | LocalBusiness schema is read in page stamps (inference) | GBP data, NAP audit across site/schema/directories, citation cleanup, location-page template check, local rank tracking. |
| AA. Migration Strategy | PARTLY | Monitoring (changes between scrapes, SEO regressions), redirect status in capture | Old→new URL redirect map (semantic matching between two crawls), pre/post-launch QA checklist, post-launch incident monitoring. |
| E1 Commerce KPI framework | PARTLY | as A, plus Analytics | Revenue/ecommerce events by category; category-level grouping of GSC/GA4. |
| E2 Commerce Data Structure Foundations | PARTLY | SEO inventory schema checks; GTIN appears in the knowledge inventory (inference) | Product/Offer/ItemList completeness by template, dynamic-field checklist, multi-region currency/language checks. |
| E3 Feed ↔ Site ↔ Schema consistency | NOT | Scraper has the rendered page facts | Feed ingestion and a three-way diff (feed / visible text / JSON-LD) on price, availability, variants, identifiers, promo dates. |
| E4 Merchant Center Program | NOT | none | Merchant Center (Content API / Merchant API) diagnostics, disapprovals, missing attributes, trend tracking. |
| E5 ACP readiness | NOT | none | Readiness checklist agent (catalog hygiene, policy pages, fulfillment). |
| E6 Open commerce protocol readiness | NOT | none | Same as E5, plus monitoring of standard changes. |
| E7 Taxonomy & Faceted Navigation Audit | PARTLY | SEO inventory (canonicals, parameters), Themes | Facet URL classification (index/noindex/canonical/robots), index-bloat estimate with GSC, PLP hierarchy recommendations. |
| E8 New Category / Collection Page Opportunities | PARTLY | Topical map missing pages, Gaps, card 9 | Attribute-combination demand (e.g., "<attribute> + <category>" keywords) and site-search data. |
| E9 PLP on-page standards | PARTLY | cards 10, 16, 17 work per page | A standards document for the PLP template; PLP answer modules. |
| E10 PDP content standards | NOT | Content Auditor could apply a rulebook | PDP standard generator + spec-table/variant/FAQ checks per PDP template. |
| E11 Intent-driven product info (comparisons, bundles) | PARTLY | card 16 head-to-head, card 17 briefs | Comparison-table and "which should I pick" module standards for commerce templates. |
| E12 Multi-modal signals | PARTLY | SEO inventory (alt text, images) | Image resolution/naming, video presence + transcripts, mobile vs desktop parity. |
| E13 Verified social proof | PARTLY | card 1 (ratings as trust proof), schema read | Review/AggregateRating eligibility checks against Google review-snippet policy; reviews platform integration. |
| E14 Authoritative brand identity | PARTLY | card 1, page stamps (Organization schema) | sameAs/identifier consistency audit across site, schema and official profiles. |
| E15 Content Integrity & Help Resources | PARTLY | Content Auditor (rulebook checks), contradictions, claims extraction, GEO compliance | Category truth standard (required fields, controlled vocabulary, claim rules) as data; gates over feeds/listings; Top Offenders Report; Fix Queue; misconception report from fixed prompt sampling. |
| CRO (5 activities) | NOT | Analytics "leaky pages" is a start; Vitals gives mobile vs desktop performance | Heatmaps (Clarity/Hotjar), funnel and drop-off from GA4 explorations, form audit, A/B test plan/evaluation, mobile CRO audit. |
| Brand Positioning (community, influencers, partnerships, PR, directory/listicle outreach) | NOT (PR, listicles PARTLY) | Backlinks/GEO off-site give listicle and directory targets where AI cites them | Social platform data; influencer discovery; partnership research. Largely manual. |
| Reputation Mgmt (review capture, crisis & response) | NOT | none | Review capture flow templates; monitoring alerts (Monitoring module could host alerts). |
| Community Building (newsletter, hub) | NOT | none | Manual templates. |

Summary: of the 26 core Masterlist activities, about **6 are COVERED** (Competitive SEO, Keyword mapping, AI readiness, Topical map, New topic ideas/briefs, E-E-A-T), **about 14 are PARTLY**, and **about 6 are NOT** (Tracking audit, Governance, Template standards, Community, Reputation, Local). Of the 15 ecommerce activities, none is fully covered. The feed/Merchant Center/checkout-readiness cluster (E3–E6) and the PDP standards (E10) are NOT covered at all. The AA New Elements are almost entirely outside the app.

The most repeated gap: **"light-touch AI sampling" / "prompt log + rubric" is named as a tool in about 30 GEO rows**, and the app only imports a third-party tracker.

---

## 4. Proposed new modules and analyst cards / agents

Priority: **P1** = unlocks many activities or a monthly deliverable; **P2** = one-time but sold to every client, or unlocks several rows; **P3** = optional or niche (woven-in services, ecom-only); **P4** = new service lines (AA New Elements). Automation: **full** (data → deliverable without an analyst), **analyst-assisted** (agent drafts, analyst decides/edits), **manual template** (agent fills a template from interview inputs).

| # | New module / card (agent) | Produces | Serves SOW activities | Data / integrations | Automation | Priority |
|---|---|---|---|---|---|---|
| 1 | **AI Sampling Lab** (module) + card **"AI Visibility Baseline & Misconception Report"** | Versioned prompt set; controlled sampling across engines; rubric scoring (mention, citation, position, sentiment, accuracy vs site facts); misconception log; re-test report | A, B (GEO), D, E (GEO), G (GEO), M/T (confusion patterns), every GEO "light-touch sampling" row, E1, E15 misconceptions | Engine APIs or tracker APIs (SE Ranking AI search, Ahrefs Brand Radar, Semrush AIO tracking); the app's knowledge base as ground truth; cost caps | full (sampling, scoring), analyst-assisted (misconception verdicts) | **P1** |
| 2 | **Prompt Fan-out Planner** (card) | Prompt universe per theme with fan-outs (follow-ups, objections, constraints, edge cases, implementation), mapped to owned pages/modules | G (GEO "Prompt Research and Mapping"), P (GEO ideas), E8 GEO | Research keywords + PAA/questions, GSC queries, Sampling Lab answers | analyst-assisted | **P1** |
| 3 | **Measurement & Reporting Hub** (module) + cards **"Baseline Performance Report"**, **"Monthly Performance Report"**, **"Quarterly Business Review"** | KPI framework (KPI set, segmentation by theme/market/page type, targets); frozen baseline; monthly and QBR reports with trend vs baseline, insights, next-cycle actions; release annotation log; Looker/Sheets export | A, D, E1, plus the reporting half of most rows | GSC, GA4 (incl. ecommerce revenue), rank tracker (Semrush/SE Ranking), Sampling Lab, Monitoring; Looker Studio via Sheets/BigQuery export | full (numbers), analyst-assisted (insights) | **P1** |
| 4 | **Technical & Indexation Governance** (extend card 3, merge the technical-fixes branch) → card **"Monthly Technical & Indexation Report"** | Crawl + index issues with URL examples; GSC indexing/URL Inspection joined in; redirect chains/loops; rendered vs raw content parity; AI-bot access (robots, status, CDN blocks); validation checklist; month-on-month delta | H (SEO + GEO), AA post-launch checks, E7 partly | Scraper, SEO inventory, GSC URL Inspection + Page indexing, optional server logs, GEO robots check | full | **P1** |
| 5 | **Content Inventory & Pruning Planner** (card, unifies cards 2, 11, 15) | One URL-level action table (keep/update/merge/consolidate/redirect/retire) with reason; redirect/merge map export; GEO "most reused in AI answers" ranking; consistency-risk summary | M (SEO + GEO), T partly | Scraper (dupes, contradictions), GSC, GA4, backlinks, Sampling Lab citations | analyst-assisted | **P1** |
| 6 | **Schema Coverage & Opportunity** (card) | Existing schema audit vs required/recommended properties per type; entity graph check (@id, sameAs); new schema types per page type with JSON-LD built from verified page facts; validation checklist | R, E2, E13, E14, J partly | SEO inventory schema, page stamps, Schema.org vocab, Google rich-result requirements, GSC Enhancements | full (audit), analyst-assisted (JSON-LD) | **P1** (one-time, every client) |
| 7 | **Commerce Integrity & Feed** (module) + cards **"Category Integrity Spec"**, **"Top Offenders & Fix Queue"**, **"Feed ↔ Site ↔ Schema Mismatch Audit"**, **"Merchant Center Health"** | Category truth standard (required fields, controlled vocabulary, claim rules); automated gates; top offenders by seller/category/attribute; fix queue ranked by revenue/impressions; three-way consistency diff; Merchant Center diagnostics trend; promotions date checks | E2, E3, E4, E15, E10 partly; the whole Content Integrity Example method | Merchant Center API / feed file (CSV/XML/Sheets), scraped PDPs (rendered), JSON-LD, GSC/GA4 by category, optional seller IDs | full (gates, diff), analyst-assisted (spec) | **P2** (P1 for ecom clients) |
| 8 | **Template & Page-Type Standards** (card) | Per page type (PLP, PDP, article, location, service): required modules, section order, naming, content rules; derived from the client's best pages and the competitor pages that win SERPs and AI citations; compliance % per page | O, E9, E10, E11, E12, K partly, J roll-up | Knowledge base page types, Gaps, GEO cited passages (geo/sources.py), Content Auditor to enforce | analyst-assisted | **P2** |
| 9 | **Internal Linking Program** (card) | Theme-level hub/spoke blueprint; exact link insertions (source passage, anchor, target); anchor standards; validation of inserted links on next scrape; hub performance | N, K partly | Link audit, Research link suggestions, Themes, GSC/GA4 | full (insertions), analyst-assisted (blueprint) | **P2** |
| 10 | **IA & Navigation Blueprint** (extend card 5) | Current nav/taxonomy extracted; URL-pattern review; target taxonomy and hub/spoke with competitor comparison | K, E7 | Scraper chrome links, Themes, competitors' nav | analyst-assisted | **P2** |
| 11 | **CWV Template Report** (card over the Vitals module) | CWV by template/page type, field vs lab, impact/effort fixes, post-fix verification; mobile vs desktop | I, CRO mobile | PSI/CrUX API (CrUX History), page types | full | **P2** |
| 12 | **Tracking & Measurement Audit** (card) | Tracking Baseline Report: GA4 streams, key events, conversions, attribution settings, consent, GTM tags/triggers, data-quality anomalies; tagging spec + validation checklist | B, E1 | GA4 Admin API, GA4 Data API, GTM API (read-only), optional BigQuery | analyst-assisted | **P2** |
| 13 | **ICP & Intent Framework** (card) | ICP/persona set from interview inputs + site and search evidence; intent map by journey stage and page type; AI intent map (question types → answer formats) | F, G | Workshop notes (upload), Themes funnel stages, GSC queries, Sampling Lab | manual template + analyst-assisted | **P2** |
| 14 | **Off-site Authority Planner** (cards **"Digital PR Storylines"**, **"Third-Party Source Target List"**) | Data-led story ideas from client data; prioritised third-party sites scored by topical fit × AI-citation frequency × DR × client absence; coverage/placement tracker | U, W, AA-elements PR + directory/listicle outreach | Backlinks (Ahrefs), GEO off-site sources, Sampling Lab citations, media mentions | analyst-assisted | **P2** |
| 15 | **Community Opportunity Mapper** (card) | Reddit/Quora topic & question opportunity map; answer framework (from approved site facts); engagement calendar | V, AA community engagement | Reddit API / SERP `site:` queries via Semrush/SE Ranking, GEO cited forum threads | analyst-assisted | **P2** |
| 16 | **Migration Guard** (module) | Old→new redirect map by semantic matching between pre- and post-launch crawls; pre-launch QA (staging crawl diff); post-launch monitoring of lost URLs, status, rankings, AI citations | AA, M (redirect map), H | Two crawls (Scraper), GSC, Monitoring, Sampling Lab | full (map, QA), analyst-assisted (sign-off) | **P3** (optional but high value when sold) |
| 17 | **Local Presence** (module) | GBP field audit, NAP consistency across site, schema and directories, location-page template check, citation cleanup list, local AI misattribution sampling | Z, E14 partly | GBP API / Places API, SE Ranking Local, directory checks | full (audit), analyst-assisted | **P3** |
| 18 | **International & Market Clarity** (card) | hreflang matrix (return tags, x-default, canonical conflicts); market structure recommendation; localization checklist; locale-based AI sampling | Y | SEO inventory hreflang, GSC by country, Sampling Lab by locale | full (hreflang), analyst-assisted | **P3** |
| 19 | **Reputation & Reviews Analyst** (card) | Review/social sentiment themes, recurring issues → site content fixes, response playbook | X, AA review capture / crisis | Review platforms (GBP, Trustpilot), listening tool (high cost), media-mention import | analyst-assisted | **P3** |
| 20 | **Agentic Commerce Readiness** (card) | ACP and open-protocol readiness checklist: catalog hygiene, policy pages, fulfillment basics, feed alignment; next-steps plan | E5, E6 | Commerce Integrity module, scraped policy pages | analyst-assisted | **P3** |
| 21 | **Governance Pack Generator** (card) | Operating Model RACI, Governance SOP Pack, Governance Cadence Framework, Brand Risk & Misinformation Governance Document, rapid-correction playbook | C, T | Templates + intake form; Content Auditor rules as SOP seeds | manual template | **P3** |
| 22 | **CRO Analyst** (module) | Landing-page heatmap analysis, funnel visualisation and drop-off, form audit, A/B test plan + evaluation, mobile vs desktop CRO audit | AA CRO (5 activities) | GA4 funnels/explorations, Microsoft Clarity/Hotjar API, Vitals, screenshots | analyst-assisted | **P4** |
| 23 | **Brand Positioning & Community Building templates** | Influencer list/plan, partnership research, newsletter calendar, community hub plan | AA Brand Positioning, Community Building | Social APIs (optional) | manual template | **P4** |

Build order (inference, by activities unlocked × frequency): **1 Sampling Lab → 3 Reporting Hub → 4 Technical monthly → 5 Pruning planner → 6 Schema → 2 Fan-outs**. Items 1 and 3 alone feed every monthly deliverable and roughly 30 GEO rows. For ecommerce clients, **7 Commerce Integrity** comes right after 1 and 3, because it carries nine of the 15 ecom rows and the whole Content Integrity method.

---

## 5. Deliverable formats the agents should produce

1. **House structure.** Every deliverable should be organised as **Plan → Assessment → Recommendations & Action Plan → Implementation Guidance & QA → Monitoring & Reporting**, since that is how every SOW row is written. Not every deliverable uses all five parts; the agent should include the parts the row lists. This sits alongside the existing analyst report style (Summary, Logic used, verdict + reason per row).
2. **Use the agency's deliverable names verbatim** as report titles, so outputs drop into client decks: Baseline Performance Report; Tracking Baseline Report; Operating Model RACI / Governance SOP Pack / Governance Cadence Framework; Competitive Analysis & Growth Opportunity Report; ICP & Intent Definition Framework; Keyword Intelligence & Page-Type Mapping; Prompt Research and Mapping; In-depth Technical Optimization & Indexation Governance Report; CWV & Page Speed Optimization Report; AI readiness report + AI-ready page checklist; Information Architecture & Navigation Blueprint; Topical Coverage Map; Sitewide Content Inventory, Audit & Pruning Strategy; Semantic Internal Linking & Search Authority Framework; Content Structure & Template Standardization Framework; New Topic Ideas / Content Briefs & Templates / New Content Creation; On-Page Optimizations / Content Enhancement considering E-E-A-T; Existing Structured Data Audit & Enhancement / New Schema Opportunity; Site-wide E-E-A-T Compliance Audit; Brand Risk & Misinformation Governance Document; Non-Brand Enterprise Digital PR Strategy; Community Participation Reddit and Quora; Industry-Relevant Paid Backlink Acquisition Plan; Monthly Performance Report / Quarterly Performance Report (QBR); Enterprise Reputation Management & Compliance Strategy; Migration Strategy; PLP on-page standards document; Category Integrity Spec; Integrity Rules & QA Checklist; Top Offenders Report; Fix Queue; PDP/PLP Template Requirements Pack; Implementation QA checklist; AI Shopping Misconceptions Report; Re-test report; Monthly integrity & AI accuracy report; Next-category rollout plan.
3. **Cadences to schedule** (recurring agent runs):
   - Once at start: Baseline Performance Report, Tracking Baseline Report.
   - Monthly: Technical report, Demand research/prompt mapping, New content (ideas → briefs → drafts), On-page optimizations, Digital PR, Community, Third-party placements, Monthly Performance Report, integrity & AI accuracy report (ecom).
   - Quarterly: Competitive Analysis, CWV report, Internal linking review, QBR.
   - Half-yearly: Topical Coverage Map, Reputation strategy.
   - One time: Governance pack, ICP framework, IA blueprint, Content inventory & pruning, Template standards, Structured data, E-E-A-T audit, Brand risk document, PLP standards.
   - On demand / woven in: International, Local, Migration, ACP/open-protocol readiness.
4. **SEO and GEO in one document.** The SOW sells most deliverables as one document with an SEO and a GEO lens (same title in both columns). Agents should write one report with a GEO section or columns, not two reports. The GEO lens adds: AI-bot access, prompt/fan-out coverage, citation/source patterns, misconceptions, clarity/attribution/freshness.
5. **Fixed artefacts the GEO rows name repeatedly:** *prompt log* (versioned prompt set), *rubric* (scoring rules), *fan-out worksheet*, *clarity checklist*, *freshness tracker / change log*, *coverage/source tracker (source-type tags)*, *review theme tracker*, *listings tracker*. Each should be a downloadable sheet the app maintains, not something rebuilt per report.
6. **Evidence and QA.** Rows ask for "URL examples", an "evidence pack (sample SERPs/URLs)", "validation checklist" and "re-test report". Every recommendation should carry its example URLs and evidence (the app already stores evidence), and each fix-type deliverable should come with a post-fix validation step the next scrape can run automatically.
7. **Prioritisation language.** The sheet uses "prioritized fixes", "impact/effort", "priority themes", "agreed scope" and "fix queue (what to correct first and why)". Agents should always rank, state the reason, and scope to the client's agreed priority themes, templates or categories, not the whole site, unless asked.
8. **Template-level, not page-level, where the SOW says so.** CWV, schema, PLP/PDP, multi-modal and integrity work is explicitly template-level ("not SKU edits"). Agents should group findings by template/page type and recommend module changes, with page lists as appendices.
9. **Safe wording for readiness work.** ACP and open-protocol rows say "without overpromising availability" and "without committing to unsupported delivery assumptions". Readiness agents must word outputs as readiness and eligibility steps, not guaranteed launches.
10. **Workbook + narrative.** Most deliverables are sheets (maps, matrices, queues, calendars) with an exec summary. Agents should emit an Excel/Sheets workbook (Summary, Logic used, the table) plus a short narrative for decks (inference, consistent with existing client report style).
