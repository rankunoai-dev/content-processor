# RFC 0008: GEO content module (from prompt-tracker gaps to content and off-site actions)

**Status**: Built (steps 0-7) on `feat/geo-content`, 1-2 December 2026; see `docs/app/MODULE_GEO.md` · **Date**: 2026-12-01

## 1. The question

We track prompts (for each prompt and AI platform, run twice: is the client cited, is it mentioned, are competitors, which URLs are cited, the answers themselves). We also hold the client's whole website as a scrape and knowledge base, plus Semrush, Search Console, GA4, Ahrefs and our own analysis modules. Can we build a module that turns every prompt where the client is **not mentioned, not cited, cited but not mentioned, or mentioned but not cited** into the right action: a new page, a change to an existing page, a fix, or an off-site action, with drafts written by the best model available and checked against the site?

The short answer is yes. We are better placed than the market tools for one reason: they see the AI answers but not the client's site in depth, and we see both. Section 4 explains why that matters.

## 2. What the prompt-tracker data looks like

The tracker report the team produces (sample: `manulife-hongkong-REPORT (1).xlsx`) has one row per prompt × platform with these columns:

- Section (topic), Prompt, Platform.
- Client cited / citation rate (n of 2), client mentioned / mention rate.
- The same four for competitors.
- Cited URLs per run, the URLs cited in both runs, and the citation overlap %.
- Mention snippets per run.
- The full answer per run.
- Media outlet cited / which outlet, and a note.

Manulife Hong Kong, 104 prompts in 8 topics on 4 platforms (416 rows):

| Client state | Rows | Share |
|---|---|---|
| Neither cited nor mentioned | 255 | 61% |
| Cited and mentioned | 74 | 18% |
| Mentioned, not cited | 60 | 14% |
| Cited, not mentioned | 27 | 6% |

| Platform | Neither | Cited + mentioned | Mentioned only | Cited only |
|---|---|---|---|---|
| ChatGPT Search | 86 | 12 | 6 | 0 |
| Google AI Mode | 69 | 9 | 25 | 1 |
| Copilot | 50 | 22 | 18 | 14 |
| Google AI Overview | 50 | 31 | 11 | 12 |

What the sample shows:

- **The winners are mostly other owned sites and aggregators.** The most cited domains are hsbc.com.hk (144), aia.com.hk (130), axa.com.hk (125), the regulator ia.org.hk (101), bowtie.com.hk (97) and manulife.com.hk (85). Comparison and aggregator sites (10life, alea.care, endowus, moneyhero) and YouTube follow.
- **When Manulife is mentioned but not cited**, the links go to axa.com.hk, 10life.com, hsbc.com.hk, aia.com.hk and alea.care. The engines know the brand but link a competitor's or an aggregator's page.
- **Only 49 Manulife pages are ever cited**, and two product pages take most of them (critical illness 52 citations, savings 32). One cited URL ends `retirement.html.html`: a broken address the engines still send people to.
- **Answers are volatile.** Mean citation overlap between the two runs is 47%; 165 of 407 rows are under 30%. A low overlap means the engine has no settled source yet: an open slot.
- **The answers are multilingual.** 58 of the 416 answers are in Chinese, which bge-m3 handles.
- **Data quality:** every competitor cited/mentioned value in this file is "No", and `google.com` appears as a cited domain (AI Mode links back to Google). The importer must flag the first and drop the second.

There is no tracker for John Hancock yet. The workbook `John_Hancock_semantic_similarity_final.xlsx` is the similarity report of the 670-page scrape with Search Console clicks joined in; it is one of this module's inputs, not the tracker.

## 3. What the market does (researched 2026-12-01)

Every vendor below documents its own product. No vendor publishes a validated link between its recommendations and citation lift: all figures are claims.

| Tool | What it turns tracking data into | How it prioritises |
|---|---|---|
| Profound (Actions) | Briefs: topics, outline, "stats and facts AI already cites" | Not disclosed |
| Peec AI (Actions, Agent) | Owned actions (listicle, comparison, how-to, product page) and earned actions (editorial, Reddit/UGC, reference/wiki); an agent drafts briefs and page edits for approval | How often models cite that source type × your gap to competitors |
| AthenaHQ | Write, Optimize, "Snipe" a competitor page, "Slice" a page; flags factual errors on live pages; picks subreddits | Starts from topics with a large mention gap |
| Writesonic (Action Center) | Six action types: outreach with an email draft, community, new content, refresh, broken pages, AI-bot robots.txt fixes | Effort × impact, thresholds such as DR > 70 |
| Conductor | Cards per signal ("low/no mentions", "low/no citations", competitor gains) with the prompts and pages to update | Not disclosed |
| BrightEdge (AI Catalyst) | For a URL or folder: which AI answers cite it, and what it lacks to win a citation | "By impact" |
| AirOps (Page360) | Refresh drafts from GSC + GA4 + citations, human review, publish | Decay plus citations |
| Ahrefs Brand Radar | Data, not advice: citation gap, mention gap, formats cited per platform | Left to the user |
| Semrush, seoClarity, Otterly, Goodie, Evertune, Bluefish, Scrunch | Prioritised recommendation lists, page readiness scores, drafts (Scrunch also serves AI-only page versions, which carries a cloaking risk) | Not disclosed |
| Surfer, Clearscope, MarketMuse, Frase | Content editors and briefs, now fed with tracked prompts; MarketMuse plans create-vs-update from a whole-site crawl | Topic authority, decay, heuristic GEO scores |

What actually moves AI answers, by strength of evidence:

- **Peer-reviewed (GEO paper, KDD 2024, simulated engine):** adding quotations (+41%), statistics (+31%), fluency (+28%) and cited sources (+27.5%) raised visibility; keyword stuffing cost 8%. Gains go mostly to lower-ranked sources and can hurt the top one. https://arxiv.org/abs/2311.09735
- **Peer-reviewed counterweight (C-SEO Bench, NeurIPS 2025):** most rewrite tactics were largely ineffective; **ranking in the retrieved results matters far more**, and gains shrink as everyone applies them. https://arxiv.org/abs/2506.11097
- **Off-site mentions beat links (Ahrefs, 75k brands):** branded web mentions correlate with AI Overview visibility at ρ 0.66, against 0.22 for backlinks. https://ahrefs.com/blog/ai-overview-brand-correlation/
- **Cited is not mentioned (Ahrefs experiment, 9,886 answers):** 43% of answers citing an Ahrefs page never named the product; self-promotion only works when the brand fits the existing consensus. https://ahrefs.com/blog/self-promotional-content-ai-seo-experiment/ This is the mechanism behind "cited, not mentioned".
- **Position in the page and in retrieval:** 44% of ChatGPT citations come from the first 30% of a page; the top retrieved result has a 58% chance of citation against 14% at position 10; query-matching headings help (41% vs 29%). https://searchengineland.com/chatgpt-citations-content-study-469483 , https://www.airops.com/research/the-fan-out-effect-what-happens-between-a-query-and-a-citation
- **Freshness:** AI-cited URLs are 25.7% fresher than organic results, most of all in ChatGPT. https://ahrefs.com/blog/do-ai-assistants-prefer-to-cite-fresh-content/
- **Platforms differ:** AI Mode and AI Overviews cite the same URL only 13.7% of the time; 45.5% of AI Overview citations change on update; AI Overviews overlap Google's top 10 far less than in 2025 (query fan-out); Copilot is grounded in Bing (IndexNow and question-shaped headings matter). https://ahrefs.com/blog/ai-overviews-vs-ai-mode , https://ahrefs.com/blog/ai-overview-citations-top-10/
- **Weak or no effect:** schema (Ahrefs matched test: no significant lift; Google says no special schema is needed) and llms.txt (no correlation across about 300k domains). https://ahrefs.com/blog/schema-ai-citations/ , https://seranking.com/blog/llms-txt/
- **Which sources win shifts often** (Wikipedia, Reddit, LinkedIn, listicles); there is no universal top source. https://searchengineland.com/ai-citation-data-no-universal-top-source-brands-471285

## 4. Where we can beat the market

The research found seven things no tool does well. We can do all of them because we hold the site, the search data and repeated runs:

1. **Each state gets its own cause, not a generic "low visibility" card** (section 5).
2. **Prompt-to-page matching against the real site.** We search the knowledge base for the page that already answers a prompt, so we update before we create, and never create a page that competes with an existing one (the semantic, cannibalisation and duplication modules check this).
3. **Persistence from the two runs.** A gap in both runs is real; a gap in one is noise or an open slot. No vendor documents this.
4. **Retrieval diagnosis.** We map each prompt to its search queries (Semrush keywords, Search Console queries) and see whether the client page ranks for them. That decides between "fix the content" and "fix the ranking", which C-SEO Bench says is the bigger lever.
5. **Per-platform actions.** Copilot depends on Bing indexing; AI Mode and AI Overviews need separate analysis.
6. **Claims checked against the site.** Drafts may only state what the client's own pages state, cited passage by passage (the analyst module's citation check), and they pass the contradiction and statement audits before anyone sees them.
7. **Measured outcomes.** A holdout of prompts with no action, re-tracked against the treated ones, plus AI-assistant visits in GA4.

## 5. The diagnosis: one cause tree per state

Each prompt × platform is read with the evidence of both runs, then sorted into one of the four states and checked for causes in order. The first cause found decides the main action; the others are listed with it.

**Neither cited nor mentioned** (61% in the sample). The engine does not see the client as a source or an answer.
1. *No client page answers it* (knowledge base search below a threshold, theme map shows the topic missing) → **create**: a page matched to the prompt's intent and buying stage, placed in the theme map.
2. *A page answers it but does not rank* for the prompt's queries (Search Console, Semrush) → **fix ranking first**: internal links (page report), the cannibalising pages (cannibalisation plan), titles and headings that match the queries.
3. *A page ranks but is not extractable*: the answer is buried below the first third, there is no direct answer under a question-shaped heading, it is thin, or it is noindex, canonicalised away, slow (Core Web Vitals) or blocked to AI crawlers → **update**, with the exact block to rewrite.
4. *The answer is owned by third parties* (the cited sources are the regulator, aggregators, publishers, video) → **off-site**: the outlets and aggregators to approach, from the cited sources and the brand-intelligence media lists.

**Mentioned, not cited** (14%). The engine knows the brand but links someone else.
1. *The cited page is broken or redirected* (the `retirement.html.html` case) → **fix** the URL or redirect it.
2. *No owned page fits*: the brand comes up but there is no page answering this angle → **create**, the strongest create case because the brand is already in the consensus.
3. *A page fits but loses retrieval* → as "neither" causes 2–3.
4. *The engine prefers a neutral source for this kind of question* (comparisons, "best of" lists) → **off-site**: get listed on the aggregator or comparison page being cited.

**Cited, not mentioned** (6%). The client's page is used as evidence, but the brand is not named in the answer.
1. *The cited passage is generic*: it explains the topic without naming the product or the proof → **update**: put the named product, its distinguishing facts and the proof in the cited passage itself (we know which passage from the answer and the scrape).
2. *The brand is outside the third-party consensus* (Ahrefs experiment) → **off-site**: earned media and comparison listings for this topic, prioritised by the outlets the engines cite.

**Cited and mentioned** (18%). **Defend.**
1. Keep the page fresh (dates, figures); watch it in Monitoring.
2. Keep it the only page for the topic: no new near-duplicates, and no contradictions with other pages.
3. Flag it when a later tracker run loses it.

Two layers apply to every state:

- **Persistence.** Both runs → persistent; one run → volatile. Low overlap with the client absent → open slot, easier to win.
- **Competitor present.** A competitor cited or mentioned where the client is not → higher priority, and the competitor's cited passage is fetched (live read, or a focused scan) and compared with the client's best page.

## 6. Which modules play which part

| Module | Role in this module |
|---|---|
| Content scraper + knowledge base | The client's pages, passages, facts and evidence; prompt-to-page matching by meaning (bge-m3, multilingual) |
| Live read + focused scan (built 26 Nov) | Read the competitor and third-party pages the engines cite, without a full scrape; passage-level comparison |
| Theming | Topic and buying stage of each prompt; where a new page belongs; the pillar to link from |
| Research (Semrush, Search Console) | The queries behind a prompt, the client's rank for them, demand (volume, impressions); the cannibalisation plan |
| Page report | Internal links, stuck pages, CTR, orphans: the ranking fixes |
| Analytics (GA4) | Business value of a topic or page (conversions); AI-assistant visits for measuring results |
| Backlinks (Ahrefs) | Domain authority of the outlets to approach; link intersect |
| Gaps | Theme, funnel, keyword and offering gaps that back a "create" |
| Semantic, duplication, cannibalisation | No new page competes with an existing one; survivor pages to update rather than duplicate |
| Contradictions, statement audit | Drafts never contradict the site; outdated statements found on pages the engines cite |
| Core Web Vitals, link audit, monitoring | Technical blockers on cited or candidate pages; watching defended pages |
| Brand intelligence reports (the team's media-mention workbooks, not yet in the app; imported) | The outlets that already mention the brand or competitors: the off-site target list |
| Analyst cards + Claude, MCP | Briefs and drafts, citation-checked; the same in Claude Desktop |

Missing pieces to build:

- **A tracker importer** for this column layout.
- **A source-type classifier** for cited domains: own, competitor, regulator/government, aggregator/comparison, publisher, UGC/video, search engine.
- **An AI-crawler access check:** robots.txt rules for GPTBot, OAI-SearchBot, ChatGPT-User, PerplexityBot, ClaudeBot, Google-Extended, Bingbot. Today the app does not check this.
- **A Bing indexing check** for Copilot.
- **A compliance rules library.**

## 7. The model and its guard rails

- **Model:** Claude Opus 5.5 (`claude-opus-5-5`, adaptive thinking), through the analyst module's existing Claude backend: budget caps, per-run cost, confidential projects blocked, the citation and quote check.
- **Default:** until Claude is switched on for a project's data, the module writes a context pack at $0 (the brief plus the evidence), as the analyst cards do today.
- **The model writes from evidence only:**
  - the client's own passages (with references);
  - the cited competitor or third-party passages, labelled as theirs and never copied;
  - the prompt's answers.

  Every statement in a draft must cite a client passage. Anything without one is marked "needs a source from the client" rather than invented. This answers the GEO paper's pitfall that its best tactics, statistics and quotes, invite made-up figures.
- **Compliance step for regulated industries.**
  - Insurance and annuity content falls under state advertising rules based on NAIC Model 570.
  - John Hancock's broker-dealer content falls under FINRA Rule 2210.
  - Hong Kong content falls under the Insurance Authority.

  Drafts carry no superlatives or comparisons without substantiation. A named reviewer approves every draft before it leaves the app. The rules library starts from the client's approved claims. These references need checking against the primary sources before the first client delivery.
- **What the module will not recommend:**
  - AI-only page versions (cloaking);
  - fake or undisclosed reviews and forum posts;
  - schema or llms.txt as a main lever (no evidence);
  - scaled generic pages (Google's scaled content abuse policy).

## 8. Priority

Each action gets a score:

```
priority = demand × value × severity × persistence × winnability ÷ effort
```

| Factor | What it measures |
|---|---|
| demand | Search Console impressions and Semrush volume of the prompt's queries; else the topic's |
| value | GA4 conversions and engagement of the topic or buying stage (decide > compare > learn) |
| severity | neither 1.0, mentioned-only 0.9, cited-only 0.7, defend 0.4; +0.3 when a competitor is present |
| persistence | both runs 1.0, one run 0.6 |
| winnability | how much of the answer is still open (100% − citation overlap); owned sources winning is easier than a regulator |
| effort | fix 1, update 2, create 3, off-site 3–4 |

Every factor is shown next to the score, so the order can be checked and changed.

## 9. The output

One workbook per tracker run, plus briefs and drafts:

1. **Summary:**
   - mention and citation rates per platform and topic;
   - share of voice against competitors;
   - the state counts;
   - the top 20 actions.
2. **Prompt diagnosis:** one row per prompt × platform, with:
   - the state, persistence and competitor presence;
   - the matched client page and its match score;
   - the rank for the prompt's queries;
   - the first cause and the main action.
3. **Action plan:** one row per action (an action may cover several prompts):
   - its type (create / update / fix / ranking / off-site / defend);
   - its target URL, or the proposed URL and its place in the theme map;
   - the prompts and platforms it serves;
   - the priority score and each factor;
   - its owner and status.
4. **Page updates:** for each page:
   - the passage to rewrite;
   - why (which prompts, what the cited competitor passage has that this one lacks);
   - the draft, with every statement referenced to a client passage.
5. **New pages:** briefs (intent, buying stage, headings as questions, the answer in the first lines, facts with their sources, internal links in and out, the pages not to compete with) and drafts.
6. **Off-site:** the outlets, aggregators and communities the engines cite for each topic, with their authority (Ahrefs) and whether they mention the client or competitors (brand intelligence), plus an outreach angle. No drafts that pretend to be users.
7. **Technical:** broken cited URLs, AI-crawler blocks, noindex or canonicalised candidates, Bing indexing, Core Web Vitals on cited pages.
8. **Cited sources:** every cited domain and URL by type, platform and topic.
9. **Measurement plan:** the treated and holdout prompts, the next tracker run date, GA4 AI-assistant visits by landing page.
10. **How to read:** method, evidence and limits.

## 10. Building it

| Step | What | Size |
|---|---|---|
| 1 | Tracker importer (this layout and the Canada layout), source-type classifier, state and persistence per row; Summary, Prompt diagnosis and Cited sources sheets | 2–3 days |
| 2 | Prompt-to-page matching (knowledge base search per prompt, theme map placement), query mapping to Search Console and Semrush, ranking diagnosis | 3 days |
| 3 | Cause trees and the action plan with the priority score; technical sheet (broken cited URLs, AI-crawler robots check, indexability) | 3 days |
| 4 | Competitor and third-party cited passages through the live reader; passage comparison with the client's best page | 2 days |
| 5 | Briefs and drafts: a "GEO content" analyst card per action type on Claude Opus 5.5, citation-checked; context pack at $0; contradiction and statement audit on drafts; compliance flags | 4 days |
| 6 | Off-site sheet (cited outlets × Ahrefs authority × brand-intelligence mentions); measurement plan with holdout; UI tab; Claude Desktop tools | 3 days |
| 0 (with step 1) | The setup form (section 11): saved per project, prefilled from the project and the tracker, with suggested competitors from the cited domains | 2 days |
| 7 | In-app capture (section 12): providers behind the paid-module safety rules, a stand-in, raw responses in the evidence store, alias detection, capture rows in the tracker layout, scheduled re-runs | 4–5 days |

Step 1 alone already gives a useful report on a tracker file. Each later step adds a sheet. Capture (step 7) comes last, because the tracker report is the main input.

## 11. The setup form

The setup form opens before the first report of a project and can be edited afterwards; each report records the setup it used. Everything that can be prefilled is, from the project and from the uploaded tracker, so the person mostly confirms and adds. Fields marked * are required.

**A. Brand and market**

| Field | Prefilled from | Used for |
|---|---|---|
| Client brand name* and aliases, in every language (Manulife, 宏利, Manulife HK) | project client name | mention detection in answers |
| Product and programme names that count as a mention (Vitality, MyHealth) | offering catalog (theming) | mention detection; what to name in a cited passage |
| Owned domains* (every client website and brand) | project websites | "is the client cited" |
| Market*, country and answer languages (HK; English, Traditional Chinese) | tracker answers | matching, drafts, capture locale |
| Industry and compliance profile (life insurance US, annuities, HK insurance, none) | — | compliance rules for drafts |

**B. Competitors**

| Field | Prefilled from | Used for |
|---|---|---|
| Competitors: name, domains, aliases | project competitors | competitor cited / mentioned, share of voice |
| **Suggested from the tracker**: the domains cited most often that are not the client's (for Manulife HK: hsbc.com.hk, aia.com.hk, axa.com.hk, sunlife.com.hk, prudential.com.hk), each marked competitor / aggregator / regulator / publisher / ignore | the tracker's cited URLs | adding competitors the team did not list; the source-type classifier |
| Per competitor: track only, or also read its cited pages (live read) or scrape its key pages (focused scan) | — | passage comparison |

**C. Prompts**

| Field | Used for |
|---|---|
| Source*: upload a tracker report, or capture answers in the app (section 12), or both (upload now, capture to re-check later) | the input |
| Upload: the file; the column mapping, detected for known layouts (Hong Kong, Canada) and shown for confirmation, set by hand for others | importing any tracker |
| Capture: the prompt list (paste or upload, each with its topic), platforms, runs per prompt, schedule, spending caps, shown with the cost before anything runs | section 12 |

**D. Platforms to analyse**

Each platform ticked or unticked: ChatGPT Search, Google AI Overview, Google AI Mode, Copilot, Perplexity, Gemini, Claude. A ticked platform gets its own figures and its own checks: Bing indexing for Copilot; Search Console and Semrush ranks for the Google surfaces. An unticked platform is left out of the scores but kept in the data.

**E. Content scope and rules**

| Field | Used for |
|---|---|
| Topics to focus on (the tracker's sections, mapped to theme-map themes) and priority products | priority |
| Buying stages to favour (learn, compare, decide) | priority, page type of new pages |
| Pages never to change (legal, rates, disclosures) and where new pages may go (URL folders) | action plan |
| Content types allowed (FAQ answers, guides, comparisons, product page updates, calculators) | action plan |
| Brand and tone guidelines (upload) | drafts |
| Approved claims list (upload) and claims never to make | drafts, compliance check |
| Compliance reviewer (name, email) | approval step |

**F. Off-site**

| Field | Used for |
|---|---|
| Include off-site actions (yes/no) | the off-site sheet |
| Media-mention reports to use (upload the brand-intelligence workbooks) | outlets already mentioning the client or competitors |
| Outlets or communities never to approach | off-site sheet |

**G. Output**

| Field | Default |
|---|---|
| What to produce: diagnosis only / plus briefs / plus briefs and drafts | plus briefs |
| Writer: Claude Opus 5.5, or a context pack ($0) | context pack until Claude is allowed for the project |
| Highest cost for one report | $10 (refused before any call if it would be passed) |
| Draft language(s) | the market's languages |
| Holdout: share of prompts left without action to measure results | 20% |

The form checks what it can before saving:

- every owned and competitor domain is a valid web address;
- aliases do not collide (a competitor alias that is also a client alias);
- the tracker's columns map completely;
- a capture never starts without caps.

## 12. Capturing answers in the app (a backup to the imported tracker)

Most reports will come from the team's tracker. The app can also capture answers itself, to re-check a topic between tracker runs or to track a project that has no tracker. A capture writes rows in the tracker's own layout, so everything downstream is the same, and it can export them as a tracker workbook.

**How each surface can be captured** (researched 2026-12-01; every price may have changed and is checked again before building):

| Surface | Way in | Matches what users see | Price (order of size) |
|---|---|---|---|
| Google AI Overviews | A search-results service: DataForSEO organic SERP (the overview is one of its items), Oxylabs; Bright Data, which we already use under caps | High: the real results page, logged out | from about $0.0006 per search (DataForSEO) |
| Google AI Mode | DataForSEO AI Mode, SerpApi `google_ai_mode`, Oxylabs, Bright Data | High | about $0.0012–0.004 per page (DataForSEO) |
| Microsoft Copilot | No API (the Bing Search APIs were retired on 11 Aug 2025; "Grounding with Bing" is not Copilot's answer). Scrapers: SerpApi `bing_copilot`, Bright Data, Apify | Medium to high | about $3–13 per 1,000 (Apify); others not verified |
| ChatGPT Search | Either the OpenAI Responses API `web_search` tool (allowed; only about 26–28% of the pages and 49–50% of the sites chatgpt.com cites), or a scraper of chatgpt.com (Bright Data, DataForSEO LLM Scraper), which matches users but conflicts with OpenAI's terms against automated extraction | API low, scraper high | API about $10 per 1,000 searches plus tokens; scraper about $0.0012–0.004 (DataForSEO) |
| Perplexity | Agent API `web_search` (Sonar chat completions ended 27 Sep 2026) | Not verified | about $2.50 per 1,000 searches plus tokens |
| Gemini | Gemini API grounding with Google Search (returns the cited URLs) | Not verified | 5,000 free a month, then about $14 per 1,000 |
| Claude | Messages API `web_search` tool | Not verified | about $10 per 1,000 searches plus tokens |

**Decided (2026-12-01):** Bright Data for every captured surface, chatgpt.com included (see section 13, items 6–8). The options as researched:

- **Google AI Overviews and AI Mode:** a search-results service (DataForSEO, or Bright Data since we already have it under caps). These are the closest to what users see, and among the cheapest.
- **Copilot:** a scraper (Bright Data or SerpApi).
- **ChatGPT, your decision:**
  - The API is permitted but differs from what users see, so it is labelled "API view".
  - A scraper matches users but conflicts with OpenAI's terms.
  - The established trackers (Peec, Otterly, Profound, Ahrefs Brand Radar) capture consumer interfaces; Conductor argues for APIs.
- **Perplexity, Gemini and Claude:** their official APIs, labelled "API view".
- **Never mixed:** every row records how it was captured, and an API view and a consumer view are never mixed in one trend or rate.

**Why the capture is reliable:**

| Practice | How |
|---|---|
| Several runs per prompt | Default 3 (at least 2, as the tracker does). Rates such as "mentioned in 2 of 3", never a single yes or no. In a 20-run study, about 41–45% of a question's cited pages appeared once only. |
| Scored at three levels | Exact URL, site and brand. Site-level agreement between runs is about twice the URL-level one, so persistence is judged on sites. |
| Fresh and local | Logged-out, stateless sessions; the market's country, city and language set on every request; the locale actually used stored with the row; AI Mode's unsupported countries refused up front. |
| Everything kept | The raw response (JSON or HTML) goes to the evidence store with its time, the model the surface reports and the provider, so citations can be parsed again later. |
| Citations parsed carefully | Inline citations kept apart from the "sources consulted" list. URLs normalised (tracking parameters stripped, redirects resolved, hosts lower-cased). `google.com` self-links dropped. |
| Brand found carefully | Client and competitor names, aliases, product names and common misspellings. Word boundaries for Latin scripts; exact substrings for Chinese and other scripts without spaces. Checked in the answer text and in the cited domains. |
| Same safety rules as the other paid modules | Off until a key and a monthly cap are set; the worst-case cost priced before each call and reserved under a file lock; a pacer and retries on rate limits; requests only to the real provider or a stand-in on this computer; a stand-in server with dummy answers for testing at $0. |

**Cost example** (Manulife HK size: 104 prompts, 4 surfaces, 3 runs = 1,248 captures):

- Google AI Overviews and AI Mode through DataForSEO: roughly $3–5.
- Copilot through a scraper: roughly $2–8.
- ChatGPT through the API (312 captures): roughly $3–6 with tokens.

That is about $10–20 a run, below a typical monthly cap. The exact figure is shown and capped before anything runs.

## 13. Questions before building

1. **John Hancock tracker:** is there one, or should the first build use the Manulife Hong Kong tracker, in which case we need a scrape of manulife.com.hk?
2. **Competitor columns:** they are empty in the Hong Kong file. Is that a tracker bug, or were competitors not configured?
3. ~~Re-running prompts~~ **Decided 2026-12-01:** the tracker report stays the main input; the app also gets a robust capture of its own (section 12), off until keys and caps are set.
4. **Compliance:** who reviews drafts for each client, and is there an approved-claims list?
5. **Claude:** which projects' data may go to Claude? Until then the module produces $0 context packs.
6. ~~ChatGPT capture~~ **Decided 2026-12-01:** capture chatgpt.com as users see it, through Bright Data's ChatGPT scraper. This matches what most GEO trackers do; it conflicts with OpenAI's terms against automated extraction, a risk the product owner accepted.
7. ~~Capture provider~~ **Decided 2026-12-01:** Bright Data for every captured surface (Google AI Overviews, AI Mode, Copilot, ChatGPT), as it is already set up under spending caps.
8. **Decided 2026-12-01: what paid calls are for.**
   - In most cases the analyst uploads the whole tracker report, so the module makes **no capture calls**.
   - Paid calls are used to read the content of cited URLs:
     - the live reader first, free;
     - Bright Data for pages that block it, under the existing caps;
     - Ahrefs for the authority of cited outlets.
   - Capture runs only when someone starts it.
   - The keys for every platform are added by the operator; each module stays off until its key and cap are set.
