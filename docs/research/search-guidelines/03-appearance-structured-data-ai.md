# 03. Search appearance, structured data and AI features (Google)

Research date: 2026-12-20. Scope: how pages appear in Google Search and in its generative AI features (AI Overviews, AI Mode), title links, snippets, favicons, site names, sitelinks, images, video, Discover, dates, structured data, ecommerce and local business details. Helpful content, spam and crawling are covered by other agents and appear here only where an appearance rule depends on them.

**Important context found during research.**
- On **2026-12-02** Google removed the page "AI features and your website": `/search/docs/appearance/ai-features` now redirects to the **AI optimization guide** (`/search/docs/fundamentals/ai-optimization-guide`). The changelog says the old page "was largely outdated and duplicated the guide". Both were read. Citations below point to the guide.
- **FAQ rich results are gone**: deprecated on 2026-05-08 ("This feature will no longer appear in Google Search starting May 7, 2026") and the documentation was removed on 2026-06-15. The FAQPage URL now redirects to the changelog.
- **HowTo rich results are gone**: removed from mobile in Aug 2023 and from desktop on 2023-09-13. The HowTo URL also redirects to the changelog.
- The app's own code still treats FAQPage and HowTo as live rich-result types (see section 4).

---

## 1. Sources read

| # | URL | What it is |
|---|---|---|
| S1 | https://developers.google.com/search/docs/appearance/ai-features | AI features and your website (now redirects to S2, 2026-12-02) |
| S2 | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | AI optimization guide (current home of AI Overviews/AI Mode guidance) |
| S3 | https://developers.google.com/search/docs/fundamentals/gen-ai-controls | Controls for generative AI (grounding, training, nosnippet, Google-Extended) |
| S4 | https://developers.google.com/search/docs/fundamentals/gen-ai-attribution-factuality | Attribution and factuality in generative AI features |
| S5 | https://support.google.com/webmasters/answer/16908024 | Search Console: Search generative AI control (Include/Exclude) |
| S6 | https://support.google.com/webmasters/answer/16984139 | Search Console: Generative AI performance report |
| S7 | https://support.google.com/webmasters/answer/16308503 | Search Console: Insights report (AI query groups, impression share) |
| S8 | https://developers.google.com/search/docs/monitor-debug/identify-google-search-traffic | Identifying Google traffic, incl. `googsrc=ai-uk` |
| S9 | https://web.dev/articles/ai-agent-site-ux | Agent-friendly websites (browser agents) |
| S10 | https://developers.google.com/search/docs/appearance/establish-business-details | Establish business details with Google |
| S11 | https://developers.google.com/search/docs/appearance/title-link | Title links |
| S12 | https://developers.google.com/search/docs/appearance/snippet | Snippets and meta descriptions (incl. "read more" deep links) |
| S13 | https://developers.google.com/search/docs/appearance/favicon-in-search | Favicons |
| S14 | https://developers.google.com/search/docs/appearance/site-names | Site names |
| S15 | https://developers.google.com/search/docs/appearance/sitelinks | Sitelinks |
| S16 | https://developers.google.com/search/docs/appearance/google-images | Image SEO best practices |
| S17 | https://developers.google.com/search/docs/appearance/video | Video SEO best practices |
| S18 | https://developers.google.com/search/docs/appearance/google-discover | Google Discover |
| S19 | https://developers.google.com/search/docs/appearance/publication-dates | Byline / publication dates |
| S20 | https://developers.google.com/search/docs/appearance/favorites | Favorites (formerly Preferred sources) |
| S21 | https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag | Robots meta tag, data-nosnippet, preview controls |
| S22 | https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data | Intro to structured data |
| S23 | https://developers.google.com/search/docs/appearance/structured-data/sd-policies | General structured data guidelines |
| S24 | https://developers.google.com/search/docs/appearance/structured-data/search-gallery | Search gallery (list of supported features) |
| S25 | https://developers.google.com/search/updates | Search Central changelog (deprecations, new properties) |
| S26 | https://developers.google.com/search/blog/2023/08/howto-faq-changes | Changes to HowTo and FAQ rich results (2023) |
| S27 | https://developers.google.com/search/docs/appearance/structured-data/faqpage | FAQPage (now redirects to changelog; docs removed 2026-06-15) |
| S28 | https://developers.google.com/search/docs/appearance/structured-data/how-to | HowTo (now redirects to changelog) |
| S29 | https://developers.google.com/search/docs/appearance/structured-data/article | Article |
| S30 | https://developers.google.com/search/docs/appearance/structured-data/breadcrumb | Breadcrumb |
| S31 | https://developers.google.com/search/docs/appearance/structured-data/product | Product (intro: snippets vs merchant listings) |
| S32 | https://developers.google.com/search/docs/appearance/structured-data/merchant-listing | Merchant listing |
| S33 | https://developers.google.com/search/docs/appearance/structured-data/product-variants | Product variants (ProductGroup) |
| S34 | https://developers.google.com/search/docs/appearance/structured-data/return-policy | Organization-level return policy |
| S35 | https://developers.google.com/search/docs/appearance/structured-data/review-snippet | Review snippet |
| S36 | https://developers.google.com/search/docs/appearance/structured-data/organization | Organization |
| S37 | https://developers.google.com/search/docs/appearance/structured-data/local-business | Local business |
| S38 | https://developers.google.com/search/docs/appearance/structured-data/event | Event |
| S39 | https://developers.google.com/search/docs/appearance/structured-data/video | Video (VideoObject) |
| S40 | https://developers.google.com/search/docs/appearance/structured-data/software-app | Software app |
| S41 | https://developers.google.com/search/docs/appearance/structured-data/qapage | Q&A page |
| S42 | https://developers.google.com/search/docs/appearance/structured-data/dataset | Dataset |
| S43 | https://developers.google.com/search/docs/appearance/structured-data/profile-page | Profile page |
| S44 | https://developers.google.com/search/docs/appearance/structured-data/discussion-forum | Discussion forum |
| S45 | https://developers.google.com/search/docs/specialty/ecommerce | Ecommerce section index |
| S46 | https://developers.google.com/search/docs/specialty/ecommerce/where-ecommerce-data-can-appear-on-google | Where ecommerce data can appear |
| S47 | https://developers.google.com/search/docs/specialty/ecommerce/share-your-product-data-with-google | Share product data (structured data vs Merchant Center) |
| S48 | https://developers.google.com/search/docs/specialty/ecommerce/include-structured-data-relevant-to-ecommerce | Structured data relevant to ecommerce |
| S49 | https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites | Ecommerce URL structure |
| S50 | https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure | Ecommerce site structure |
| S51 | https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading | Pagination and incremental loading |
| S52 | https://developers.google.com/search/docs/specialty/ecommerce/write-high-quality-reviews | Write high-quality reviews |

Not separately fetched (linked, summarised from the pages above): Merchant Center help, Business Profile help, UCP (ucp.dev), shipping policy and loyalty (MemberProgram) pages; their status comes from the changelog S25.

---

## 2. Core principles and guidelines

### 2A. AI Overviews and AI Mode (generative AI features in Search)

**How it works**
1. AI features are "rooted in our core Search ranking and quality systems" and use retrieval-augmented generation ("grounding"): pages are retrieved from the Search index and shown as "prominent, clickable links to relevant web pages that support the information in the response". (S1, S2)
2. **Query fan-out**: "A set of concurrent, related queries generated by the model to request more information and fetch additional relevant search results." A page can be cited for a sub-question it answers, not only for the user's literal query. (S1, S4)
3. **Corroboration**: the model "cites and links to the pages that support the information in the response". Links balance "relevance and quality signals from Search ranking" with "a diverse set of helpful sources". (S4)
4. Automated checks test whether claims are supported (web results, data feeds, Knowledge Graph); responses may be withheld when the system "lack[s] reliable consensus" or for sensitive topics. (S4)

**Eligibility (all machine-checkable except the last)**
5. The page must be "indexed and eligible to be shown in Google Search with a snippet, fulfilling the Search technical requirements". (S2)
6. The site must be "included in Search generative AI features in Search Console" (Settings > Search generative AI: Include / Exclude / Inherit; Include is the default; rolled out worldwide by 2026-08-31). (S2, S5)
7. "Indexing and serving aren't guaranteed." (S2)

**Content principles (LLM-judgement)**
8. Unique point of view: avoid content that would "simply restate information already available elsewhere". (S2)
9. Non-commodity content: commodity content "is often based on common knowledge" and "adds little unique insight"; don't "recycle what others on the internet have already said, or could easily be produced by a generative AI model". (S2)
10. Accuracy and currency: "Check your pages for factual errors, and update them when information changes." (S2, S4)
11. Only change a page's date "when the content has substantially changed". (S4)
12. Keep key information in text; show sourcing and author or site background (e.g. an About page). (S4)
13. Organise with clear paragraphs, sections and headings, written "for your human audience". (S2)
14. Support text with "high-quality, relevant images and videos". (S2)
15. Do not mass-produce pages for query variations: doing so "primarily to manipulate rankings or generative AI responses in Google Search violates" the scaled content abuse policy; "a high quantity of pages doesn't make a website higher quality". (S1, S2)
16. Core test: "Is this content that my visitors would find satisfying?" (S2)

**Technical principles**
17. Content must be crawlable; AI models use "publicly accessible, crawlable content". (S2)
18. Semantic HTML helps but perfect code is not required. JavaScript is fine "as long as it isn't blocked". (S2)
19. Good page experience: works on all devices, low latency, main content clearly separated. (S2)
20. Reduce duplicate content. (S2)
21. Verify the site in Search Console; manage crawl budget on very large sites. (S1, S2)

**Business and commerce**
22. "Merchant Center feeds and Google Business Profiles can help your products and services to be visible" in AI responses. Consider Business Agent. (S2)
23. The aggregator and supplier units and the ecosystem carousel now appear in AI Mode / AI Overviews (changelog 2026-12-03 and 2026-12-04). (S25)

**What Google says is NOT needed (mythbusting)**
24. "You don't need to create new machine readable files, AI text files, markup, or Markdown to appear in Google Search." Google Search "doesn't use" llms.txt; it "will neither harm nor help" (also changelog 2026-06-15). (S2, S25)
25. "There's no requirement to break your content into tiny pieces"; "no ideal page length". (S2)
26. "You don't need to write in a specific way just for generative AI search"; no need to chase long-tail variants (systems understand synonyms). (S2)
27. Seeking inauthentic mentions "isn't as helpful as it might seem". (S2)
28. "Structured data isn't required for generative AI search, and there's no special schema.org markup you need to add." Keep using it for rich-result eligibility. (S1, S2)
29. "optimizing for generative AI search is optimizing for the search experience, and thus still SEO"; prioritise foundational SEO over "AEO/GEO hacks". (S2)

**Controls**
30. `nosnippet` and `max-snippet` "prevent your content from being used as a direct input for AI Overviews and AI Mode" (max-snippet limits how much). `max-snippet:0` = nosnippet. (S3, S21)
31. `data-nosnippet` (only on `span`, `div`, `section`) excludes a passage from snippets and from grounding. (S3, S21)
32. `noindex` removes the page from Search "including Search generative AI features". (S3)
33. `Google-Extended` limits training and grounding for other Google generative AI products; it "is not used as a ranking signal in Search and doesn't affect a site's inclusion in Search" and does not remove a site from AI Overviews/AI Mode (that is the Search Console control). (S3, S5)
34. Search Console control: Exclude removes links and content from AI Overviews, AI Mode and generative AI in Discover; it is not a ranking signal and does not stop training. (S3, S5)
35. Google intends to support a shared training-preference signal `user-agent: __usage_ai-training` in early 2027. (S3)

**Measurement**
36. Generative AI performance report: clicks, impressions, CTR by page, country, date, device; search types "Web: text-based" and "Web: multimodal"; excludes Gemini app; 1,000-row limit. (S6)
37. Insights report: AI query groups with impression share in five bands (0-20% ... 80-100%), only for groups with at least 100 impressions; "If share is low for core business topics, review and update content or create new content." (S2, S7)
38. UK only: Google appends `googsrc=ai-uk` to landing URLs from AI features; redirects that drop the query string remove it. Organic only. (S8)
39. Favorites (formerly Preferred sources): favorited sites are "more likely to appear" in Top Stories and as supporting links in AI Mode/AI Overviews with a "Favorite" badge; only domain/subdomain sites; requires inclusion in Search generative AI features. Buttons/deeplinks are optional. (S20, S25)

**Agentic experiences**
40. Browser agents read pages via screenshots, DOM and the accessibility tree. Recommended: semantic `<button>`/`<a>`, `role`+`tabindex` when not possible, `<label for>` on form fields, `cursor: pointer`, interactive targets "larger than 8 square pixels", "Ensure stable layout", no transparent overlays ("ghost elements"), all actions visible in the UI, confirmation dialogs for sensitive actions, WebMCP (in development). UCP is emerging for commerce. (S2, S9)

### 2B. Title links (S11)
41. Every page has a `<title>`. "Make sure every page on your site has a title specified in the `<title>` element."
42. Descriptive and concise; avoid vague ("Home", "Profile") and unnecessarily long titles (truncated to device width; Google gives no character limit).
43. No keyword stuffing ("Foobar, foo bar, foobars, foo bars" doesn't help).
44. Avoid boilerplate; each page distinct.
45. Branding: site name at start or end with a delimiter (hyphen, colon, pipe).
46. Main visible title distinctive and most prominent (e.g. first visible `<h1>`).
47. Title in the same language and script as the main content.
48. No fast-changing prices (flights) in titles.
49. Rewrite triggers: half-empty titles ("| Site Name"), obsolete dates vs visible title, inaccurate titles, micro-boilerplate (identical titles across a set), no clear main title, language/script mismatch, site name duplication.
50. Sources Google may use: `<title>`, main visual title, headings, `og:title`, large styled text, anchor text of inbound links, `WebSite` structured data.

### 2C. Snippets and meta descriptions (S12, S21)
51. Snippets come primarily from page content; meta description used when it describes the page better. Snippets vary by query.
52. Unique per page: "Identical or similar descriptions on every page of a site aren't helpful." Prioritise critical URLs.
53. Summarise the whole page; no keyword lists; include key facts (byline, date, price, manufacturer).
54. Programmatic generation is fine: "Good descriptions are human-readable and diverse."
55. "There's no limit on how long a meta description can be"; truncation is by device width. Very short ones (e.g. only a product name) are poor examples.
56. "Read more" deep links: keep content visible without interaction (not hidden in tabs/accordions), don't force scroll position on load, preserve the hash fragment with history API changes (added 2026-04-20, S25).

### 2D. Favicons (S13)
57. `<link rel="icon">` (or `shortcut icon`, `apple-touch-icon`, `apple-touch-icon-precomposed`) on the home page.
58. Square 1:1, at least 8x8px; recommended larger than 48x48px.
59. Googlebot must crawl the home page; Googlebot-Image must crawl the favicon; not blocked by robots.txt.
60. One favicon per hostname; stable URL; formats BMP, GIF, ICO, PNG, JPEG, PPM, TIFF (also SVG not listed on this page); visually represents the brand; no inappropriate content.

### 2E. Site names (S14)
61. `WebSite` structured data on the home page (domain or subdomain root only, not `/de/index.html`): `name` (required), `url` (required, canonical home page), `alternateName` (recommended, in order of preference).
62. Not supported at subdirectory level; `www` and `m` subdomains are treated as equivalent; subdomains fall back to domain name.
63. Use the name consistently on the home page: `og:site_name`, `<title>`, headings; same across HTTP/HTTPS and duplicate home pages; avoid multiple `WebSite` blocks.
64. Home page must be crawlable and redirects must work.

### 2F. Sitelinks (S15, S25)
65. Automated; no direct control. Influence via informative, compact titles and headings, logical structure, concise relevant internal anchor text, avoiding repetition. Remove a sitelink with `noindex` or page removal.
66. **Sitelinks search box removed** 2024-11-29: "no longer available in Google Search results" (S25). `WebSite`+`SearchAction` markup for it is obsolete (inference: harmless but useless).

### 2G. Images (S16, S18, S21)
67. Use `<img src>`; "Google doesn't index CSS images."
68. Responsive images: `srcset`/`<picture>` with a fallback `src`.
69. Formats: BMP, GIF, JPEG, PNG, WebP, SVG, AVIF; file extension must match type.
70. Short descriptive filenames (not `image1.jpg`).
71. Useful alt text; "Avoid filling `alt` attributes with keywords"; inline SVG uses `<title>`.
72. Place images near relevant text; Google extracts image meaning from page context.
73. Reference each image with one consistent URL; image sitemaps may list CDN URLs.
74. Preferred page image: `primaryImageOfPage`, image on the main entity, or `og:image`; relevant and representative, not a logo, no extreme aspect ratio, high resolution.
75. Discover: images at least 1200px wide, more than 300,000 pixels, 16:9, enabled by `max-image-preview:large`. (S18)

### 2H. Video (S17, S39, S25)
76. A dedicated watch page per video whose main purpose is that video; video not hidden behind other elements; watch page must be indexed and "performing well in Search".
77. Embed via `<video>`, `<embed>`, `<iframe>` or `<object>`; no fragment-loaded or user-action-loaded videos.
78. Thumbnails: supported formats, minimum 60x30px, stable unique URL, crawlable.
79. Unique title, description and `name`/`thumbnailUrl` per video; structured data consistent with the video.
80. Allow fetching of video files (including M3U8); stable video URLs. Sites hosting explicit video that block fetching may be demoted across all explicit pages (changelog 2026-12-09).
81. Key moments via `Clip` or `SeekToAction` (video at least 30 s); LIVE badge via `BroadcastEvent`; regional limits via `regionsAllowed` or `ineligibleRegion` (not both).

### 2I. Google Discover (S18)
82. Indexed + Discover content policies; "No special tags or structured data are required."
83. No clickbait; titles "capture the essence of the content".
84. Timely, story-driven or unique-insight content; strong page experience; large images (rule 75).
85. Follow feature removed from Discover 2025-11-19 (S25). Generative AI in Discover is controlled by the Search Console AI control (S5).

### 2J. Publication dates and bylines (S19, S29, S4)
86. Visible date, featured prominently, labelled ("Published", "Last updated").
87. Structured data `datePublished` / `dateModified` on a `CreativeWork` subtype, with timezone.
88. Visible and structured dates must match.
89. No future dates, no date of the described event as publication date; minimise other dates on the page.
90. Only change the date when content substantially changed (S4).
91. Author: `author.name` only the name (no "posted by", job titles); one `author` entry per author; `author.url` to a page that uniquely identifies the author (mark it up as ProfilePage) or `sameAs`. (S29)

### 2K. General structured data guidelines (S22, S23)
92. JSON-LD recommended; Microdata and RDFa supported.
93. Do not block structured-data pages with robots.txt or `noindex`.
94. "Don't mark up content that is not visible to readers of the page."
95. "Your structured data must be a true representation of the page content"; no irrelevant or misleading markup (e.g. fake reviews).
96. Missing required properties = ineligible; recommended properties improve quality.
97. Mark up all visible items of a kind (e.g. every review shown), not a selection.
98. Markup belongs on the page it describes; duplicates (non-canonical) carry the same markup as the canonical.
99. Use the most specific type; include the type that matches the main focus of the page; link items with `@id`.
100. Images in markup must be relevant, crawlable and indexable.
101. Violations can cause a manual action that removes rich-result eligibility, but "it doesn't affect how the page ranks in Google web search".
102. "Using structured data enables a feature to be present, it does not guarantee that it will be present."
103. Google docs, not schema.org, are definitive for Search; schema.org has many types Google doesn't use. (S22)
104. Monitor with Rich Results Test, URL Inspection and rich result reports, since markup "might break after deployment due to templating or serving issues". (S22)
105. Unused markup "does not cause problems for Search, but also has no visible effects"; "no need to proactively remove it" (said of HowTo/FAQ). (S26)

### 2L. Structured data type table

Status as of 2026-12-20. "Rec." = recommended.

| Type | Required | Recommended (main) | Eligibility notes | Status |
|---|---|---|---|---|
| **Article / NewsArticle / BlogPosting** (S29) | None | `author` (+`name`, `url`), `datePublished`, `dateModified` (ISO 8601 with timezone), `headline` (concise; 110-char limit removed 2023-01-03), `image` (16x9, 4x3, 1x1; each ≥50K pixels; not logos) | One author entry per author; author.name = name only | Active |
| **BreadcrumbList** (S30) | `itemListElement` with ≥2 `ListItem`; each `name`, `position`; `item` (URL) except on last item | none listed | Represent a typical user path, not the URL structure | Active, **desktop only since 2025-01-22** |
| **FAQPage** (S26, S27) | (docs removed) | n/a | Aug 2023: restricted to "well-known, authoritative government and health websites" | **Deprecated 2026-05-08, gone from Search 2026-05-07, docs removed 2026-06-15** |
| **HowTo** (S26, S28) | (docs removed) | n/a | n/a | **Removed** mobile Aug 2023, desktop 2023-09-13 |
| **Product (product snippets)** (S31, S35) | `name`; one of `review`, `aggregateRating`, `offers` | `pros`/`cons` (positiveNotes/negativeNotes in editorial reviews), identifiers, image | Pages about a single product (not category/list) | Active |
| **Product (merchant listings)** (S32) | `name`, `image` (≥50K px), `offers` (`Offer`, not `AggregateOffer`), `price` > 0 (or `priceSpecification.price`), `priceCurrency` (ISO 4217) | `availability`, `itemCondition`, `brand`, `gtin*`/`isbn` (numeric, no URL form), `mpn`, `sku`, `priceValidUntil` (not past), `hasMerchantReturnPolicy`, `shippingDetails`, `aggregateRating`, `review`, `color`, `size`, `material`, `pattern`, `audience`, `category` (added 2026-07-07), `hasCertification` (≤10), `subjectOf` (3D), `hasAdultConsideration` (added 2026-05-20) | Only pages where the shopper can buy from this merchant; single product or variants; one URL per currency; sale = `StrikethroughPrice`; member price = `validForMemberTier`; put markup in initial HTML | Active |
| **ProductGroup (variants)** (S33) | `name` | `productGroupID`, `variesBy` (schema.org URLs), `hasVariant`; variants use `isVariantOf` / `inProductGroupWithID`; `url` only on single-page sites | Each variant unique ID and preselectable by a distinct URL; multi-page: repeat full ProductGroup on each variant page | Active (since 2024-02-20) |
| **MerchantReturnPolicy (org-level)** (S34) | `applicableCountry` + `returnPolicyCategory` (+ `merchantReturnDays` for finite) OR `merchantReturnLink` | `returnFees`, `returnMethod`, `returnShippingFeesAmount`, `refundType`, `restockingFee`, seasonal overrides, etc. | Nested under Organization (`hasMerchantReturnPolicy`); precedence: Content API > Merchant Center/Search Console > offer markup > org markup | Active (2024-06-11); shipping policy markup at merchant level 2025-11-12; loyalty `MemberProgram` 2025-06-10 |
| **Review / AggregateRating** (S35) | Review: `author` (valid name, <100 chars), `itemReviewed`+`name`, `reviewRating.ratingValue`. Aggregate: `itemReviewed`+`name`, `ratingCount` or `reviewCount`, `ratingValue` | `datePublished`, `bestRating`, `worstRating` | **Self-serving reviews ineligible** for LocalBusiness/Organization ("If the entity that's being reviewed controls the reviews about itself" ... "ineligible"); no reviews aggregated from other sites; specific item not category; reviews visible | Active (restricted) |
| **Organization** (S36, S10) | None | `name`, `alternateName`, `legalName`, `url`, `logo` (≥112x112, crawlable, OK on white), `sameAs`, `description`, `address`, `contactPoint`, `email`, `telephone`, `foundingDate`, `iso6523Code`, `taxID`, `vatID`, `duns`, `leiCode`, `naics`, `numberOfEmployees`, `hasMerchantReturnPolicy`, `hasMemberProgram` | Home page or one "about" page; not needed on every page; feeds logo and knowledge panel | Active (merged with Logo 2023-11-29) |
| **LocalBusiness** (S37) | `name`, `address` | `geo` (≥5 decimals), `openingHoursSpecification` (standard enumerations; 00:00-23:59 for 24h), `telephone` (with country code), `url` (location page), `priceRange` (<100 chars), `department`, `menu`, `servesCuisine`; `aggregateRating`/`review` only for third-party review sites | Most specific subtype; one LocalBusiness per location; `additionalType` not supported | Active |
| **Event** (S38) | `name` (event title only), `startDate` (ISO 8601), `location` (`Place` + full `address`) | `description`, `endDate`, `eventStatus` (keep startDate when cancelled), `image`, `location.name`, `offers`, `organizer`, `performer`, `previousStartDate` | Bookable by the public; not coupons, sales, business hours; one URL per event; "Virtual experiences that have no real-world component aren't supported" (online event properties removed 2025-06-05) | Active (restricted to physical events) |
| **VideoObject** (S39) | `name` (unique), `thumbnailUrl`, `uploadDate` (with timezone) | `contentUrl`, `description` (no longer required since 2023-05-04), `duration`, `embedUrl`, `expires`, `hasPart` (Clip), `interactionStatistic`, `regionsAllowed`/`ineligibleRegion`, `publication` (BroadcastEvent for LIVE), `creator` (added 2026-09-24), `potentialAction` (SeekToAction) | On a page where users can watch the video | Active |
| **SoftwareApplication** (S40) | `name`, `offers.price` (0 if free), one of `aggregateRating` or `review` | `applicationCategory` (supported values), `operatingSystem` | `MobileApplication`/`WebApplication` supported; `VideoGame` must be co-typed | Active |
| **QAPage** (S41) | `mainEntity` (Question), `Question.answerCount`, `Question.name`, `acceptedAnswer` or `suggestedAnswer`, `Answer.text`, `Comment.text` | `author`, `author.url`, `upvoteCount`, `datePublished`, `dateModified`, `digitalSourceType`, `comment`, `commentCount`, `image`, `video` | Only pages with one question where users can submit answers; **not for site-written FAQs**; one QAPage per page | Active (properties added 2026-03-24; creator profile pages optional 2026-12-11) |
| **DiscussionForumPosting** (S44) | `author`, `author.name`, `datePublished`, one of `text`/`image`/`video` | `author.url`, `comment`, `commentCount`, `creativeWorkStatus`, `dateModified`, `digitalSourceType`, `headline`, `interactionStatistic`, `isPartOf`, `sharedContent`, `url` | User-generated posts only; not publisher-authored articles, not product reviews | Active |
| **ProfilePage** (S43) | `mainEntity` (Person/Organization), `mainEntity.name` (or `alternateName`) | `dateCreated`, `dateModified`, `alternateName`, `identifier`, `interactionStatistic`, `agentInteractionStatistic`, `description`, `image` (no placeholders), `sameAs` | Page focused on one person/org affiliated with the site (author pages, employee pages); not a store home page | Active (since 2023-11-27) |
| **Dataset** (S42, S25) | `name`, `description` (50-5000 chars); `distribution.contentUrl` if DataDownload | `creator`, `license` (versioned URL), `identifier`, `temporalCoverage`, `spatialCoverage`, `variableMeasured`, etc. | Canonical landing page | **Phased out of Google Search 2025-11-05; used only by Dataset Search** |
| **WebSite** (site names) (S14) | `name`, `url` | `alternateName` | Home page of domain/subdomain only | Active; **SearchAction (sitelinks search box) removed 2024-11-29** |
| Other retired features (S25) | | | | Book actions, Course info, Claim review, Estimated salary, Learning video, Special announcement, Vehicle listing: retirement announced 2025-06-12; course info, estimated salary, learning video, special announcement, vehicle listing docs removed 2025-09-09. Practice problems removed from Search (2026-01-06). Home activities (2024-06-11), Page annotations (2025-03-07), Follow in Discover (2025-11-19), data-vocabulary.org (2020) gone. |

### 2M. Ecommerce (S45-S52, S31-S34)
106. Product snippets vs merchant listings: snippets for pages where "people can't directly purchase"; merchant listings where "customers can purchase products from you". (S31)
107. Use both structured data and Merchant Center: "maximizes your eligibility to experiences"; Merchant Center is mandatory for the Shopping tab, Lens product listings and Maps inventory. (S31, S46, S47)
108. Keep feed and page consistent (price, stock); use automatic item updates. (S47)
109. URLs: descriptive paths; no fragments for variants ("Google does not use fragment identifiers in indexing"); `?key=value`; no session/tracking params in internal links; each variant its own URL; parameterless URL as canonical; consistent case and form across links, sitemaps, canonicals. (S49)
110. Self-referencing canonical on indexable pages; variants canonicalise to the product URL (variant docs allow distinct variant URLs; inference: choose one policy and be consistent with ProductGroup markup). (S49, S33)
111. Site structure: menus → categories → sub-categories → products; category pages "link to all products that you wish indexed"; `<a href>` links, no JS-event navigation; Googlebot doesn't use site search; sitemaps or Merchant Center feed for unlinked products. (S50)
112. Pagination: unique URL per page; link sequentially with `<a href>`; "Don't use the first page of a paginated sequence as the canonical page"; no fragments; rel next/prev unused; noindex/robots for filtered and sorted variants; load-more/infinite scroll must have crawlable links. (S51)
113. Reviews: user perspective, demonstrated expertise, own evidence (photos, measurements), pros/cons from own research, comparisons and alternatives, why a pick is "best", links to multiple sellers, quality over length. (S52)
114. Return policy and shipping: share shipping costs ("especially free shipping") and returns; org-level policy nested under Organization; Search Console settings override markup. (S31, S34)

### 2N. Local business information (S10, S37, S2)
115. Claim and verify the Google Business Profile (address, contact, type, photos); GBP feeds Maps, Search and AI responses. (S10, S2)
116. Verify the website in Search Console; official representatives can update the knowledge panel. (S10)
117. Organization markup sets the preferred logo; LocalBusiness markup per location; customer support contact methods documented. (S10, S36, S37)

---

## 3. Machine-checkable vs LLM-judgement checks

Legend for "In app": **Yes** = the SEO inventory or GEO readiness already does it; **Partial**; **No**. Based on `src/modules/content_processor/knowledge/inventory.py` (`_RULES` and issue codes) and `src/modules/geo/readiness.py` (8 checks).

### 3A. Machine-checkable

| # | Rule | How to detect | Data needed | In app |
|---|---|---|---|---|
| M1 | Page indexable with a snippet (AI eligibility) | No `noindex`, no `nosnippet`, no `max-snippet:0`, not robots-blocked, 200 status, self or no canonical | Head tags, X-Robots-Tag header, robots.txt | Partial (noindex, canonical codes; no nosnippet/max-snippet flag; header not confirmed) |
| M2 | `data-nosnippet` use and placement | Count elements with attribute; flag if on invalid tags (only span/div/section) or wrapping key answer text | Rendered DOM | No |
| M3 | Site included in Search generative AI features | Search Console setting (not exposed via API; inference) or presence of data in Generative AI report | GSC | No |
| M4 | Google-Extended rule awareness | Parse robots.txt for `Google-Extended`, `GoogleOther`, future `__usage_ai-training`; explain it does not affect AI Overviews | robots.txt | No (robots module may parse; not explained) |
| M5 | llms.txt present | Fetch `/llms.txt`; report "neither harm nor help" for Google; never recommend as Google tactic | HTTP | No |
| M6 | Title present, unique, not boilerplate | Missing, duplicate across site, shared prefix/suffix only, "Home" | Titles | Partial (missing/short/long; duplicates via near-dup module?) |
| M7 | Half-empty title | Title starts with delimiter or equals site name only | Titles | No |
| M8 | Title vs H1 mismatch / multiple equal H1s | Similarity title↔first H1; count H1s of same style | Headings | No |
| M9 | Title language/script = body language | Language detect both | Text | No (description_other_language exists only for descriptions) |
| M10 | Obsolete year in title | Title year < visible date year | Title, dates | No |
| M11 | Keyword stuffing in title/alt | Repeated tokens/variants ratio | Title, alt | No |
| M12 | Meta description unique, not keyword list | Duplicates; comma-separated token lists; very short | Descriptions | Partial (missing/short/long/other language) |
| M13 | Description "too long" | Google: no limit. Re-label as truncation notice, not error | Descriptions | Partial (conflict: treated as issue) |
| M14 | Favicon valid | `rel=icon` on home; square; ≥8px (rec. >48px); allowed format; crawlable; one per host | Home head, fetch image | No |
| M15 | Site name markup | `WebSite` with `name`, `url` on root home page only; single block; `og:site_name`, title consistent | Home JSON-LD | Partial (WebSite name/url treated as recommended, not required) |
| M16 | Obsolete SearchAction | `WebSite.potentialAction` SearchAction present → info "no effect since 2024-11-29" | JSON-LD | No |
| M17 | Images: `<img>` not CSS backgrounds for content images | CSS `background-image` in main content | Rendered DOM/CSS | No |
| M18 | Images: alt present, not file name, not stuffed | Inventory codes | Images | Yes (images_alt_missing/empty/file_name) |
| M19 | Image filename descriptive, extension matches type | `image1.jpg`, hash names; Content-Type vs extension | Image URLs, HEAD | No |
| M20 | `srcset` without `src` fallback | Parse | Images | Partial (srcset captured) |
| M21 | Preferred image: `og:image`/`primaryImageOfPage` exists, not logo, aspect ratio sane, ≥1200 px for Discover | Fetch image dimensions | og tags, image | Partial (open_graph_incomplete) |
| M22 | `max-image-preview:large` set (Discover) | Robots meta | Head | No |
| M23 | Video watch page: one prominent video, standard embed element, not fragment/click loaded | Count videos, check embed type, position | Rendered DOM | Partial (videos inventoried, providers known) |
| M24 | VideoObject unique `name`/`thumbnailUrl` site-wide; thumbnail ≥60x30 | Cross-page compare, fetch | JSON-LD | Partial (required props only) |
| M25 | Visible date present, labelled, matches structured dates; no future dates | Extract visible date near H1/byline; compare to `datePublished`/`dateModified` | Text, JSON-LD | Partial (structured_data_dates; stamp has dates) |
| M26 | Date bumped without substantive change | Monitoring: `dateModified` changed but text diff < threshold | Two scrapes | No (monitoring has diffs; not linked) |
| M27 | Author markup hygiene | `author.name` contains "by", titles, multiple names in one field; `author.url` present; ProfilePage on author page | JSON-LD | No |
| M28 | Structured data required/recommended per Google table | `_RULES` per type | JSON-LD | Partial (table outdated: see 4) |
| M29 | Markup for deprecated features | FAQPage, HowTo, Dataset (Search), Course, ClaimReview, SpecialAnnouncement, EstimatedSalary, Vehicle listing, SearchAction | JSON-LD | No (FAQ/HowTo still validated as live) |
| M30 | Marked-up content not visible | Compare JSON-LD text values (Q&A, review bodies, prices, names) with rendered visible text | JSON-LD, rendered text | No |
| M31 | Self-serving reviews | `aggregateRating`/`review` on Organization/LocalBusiness of the site's own brand | JSON-LD + brand name | No |
| M32 | Product markup on category/list pages | Multiple Product items or page type = category | JSON-LD, page type | No (page type exists) |
| M33 | Merchant listing completeness | Offer not AggregateOffer on buyable page; price>0; ISO 4217; image; GTIN numeric; priceValidUntil not past; StrikethroughPrice usage; returns/shipping | JSON-LD | Partial |
| M34 | Price in markup = visible price | Parse visible price; compare | Text, JSON-LD | No |
| M35 | ProductGroup consistency | Variant IDs unique; productGroupID matches inProductGroupWithID; variant URLs distinct; `url` only single-page | JSON-LD, URLs | Partial (ProductGroup required/recommended only) |
| M36 | Organization completeness | Logo ≥112px crawlable; sameAs; contactPoint; on home/about only; name = site name | JSON-LD, image fetch | Partial |
| M37 | LocalBusiness hygiene | Subtype specificity; geo 5 decimals; hours standard; telephone with country code; priceRange <100; one per location URL | JSON-LD | Partial |
| M38 | Breadcrumb validity | ≥2 ListItems; positions sequential from 1; name; item except last; matches visible breadcrumb | JSON-LD, DOM | Partial (itemListElement only) |
| M39 | Event validity | Physical location with full address; not coupon/sale; eventStatus; past events | JSON-LD, dates | Partial |
| M40 | SoftwareApplication | `offers.price` and one of rating/review required | JSON-LD | Partial (rating listed as recommended; should be required) |
| M41 | QAPage misuse | QAPage on site-authored FAQ (no answer form, single author = site); more than one Question | JSON-LD, DOM | No |
| M42 | DiscussionForumPosting misuse | On publisher articles | JSON-LD, page type | No |
| M43 | Structured data on non-canonical duplicates matches canonical | Compare markup across canonical clusters | JSON-LD, canonicals | No |
| M44 | JS-injected markup | Markup absent in raw HTML, present in rendered | Raw + rendered HTML | Partial (title/canonical_changed_by_scripts exist) |
| M45 | "Read more" deep-link friendliness | Key text hidden in collapsed tabs/accordions at load; forced scroll; hash stripped | Rendered DOM | Partial (hidden content captured, not flagged for this) |
| M46 | Ecommerce URL hygiene | Fragment-only variants; `?value` params; session/tracking params in internal links; mixed case duplicates | Links | Partial (links module) |
| M47 | Pagination | Paginated pages canonical to page 1; fragment pagination; no `<a href>` next link; rel next/prev reliance (info) | Links, canonicals | No |
| M48 | Category pages link all products; product depth from home | Link graph | Links | Partial (link data exists) |
| M49 | Agent-friendliness | `div` with click handlers without role; inputs without labels; tiny targets; overlays; layout shift (CLS) | Rendered DOM, PSI | Partial (links_need_scripts; CWV CLS) |
| M50 | AI traffic measurement | GSC Generative AI report; Insights impression share; GA4 `googsrc=ai-uk`; redirects that strip query strings | GSC, GA4, redirects | Partial (GA4 AI referrals; GSC import) |
| M51 | Favorites button / deeplink present (publishers) | Detect `google-favorites-btn` or deeplink | DOM | No |

### 3B. LLM-judgement checks

| # | Rule | How to judge | Data needed | In app |
|---|---|---|---|---|
| L1 | Non-commodity / unique point of view (S2) | Compare the page's claims with competitor passages and general knowledge; mark passages that add first-hand data, original analysis, experience | KB passages client + competitors (semantic similarity) | Partial (similarity exists; no "commodity" verdict) |
| L2 | Accuracy and currency (S2, S4) | Find facts with dates, prices, figures that look stale or contradict other pages | KB, contradictions module | Partial (contradictions) |
| L3 | Clear organisation for humans (S2) | Sections and headings answer distinct sub-questions | Headings, passages | Partial (Easy to scan) |
| L4 | Answers fan-out sub-questions (S1, S4) (inference: model the fan-out) | Generate likely fan-out queries for a topic; check which have a passage on the site | Keyword/SERP data, KB | No |
| L5 | Sourcing and background visible (S4) | Page shows sources, author, About page; claims cite sources | Page text, site pages | Partial (E-E-A-T card) |
| L6 | Scaled/variant pages (S2) | Many near-identical pages targeting query variants | Near-dup clusters | Partial (near-dup) |
| L7 | Title descriptive, accurate, not clickbait (S11, S18) | Title vs content summary | Title, text | No |
| L8 | Meta description summarises the page, human-readable (S12) | Description vs page summary | Description, text | No |
| L9 | Alt text useful (S16) | Alt vs image context | Alt, nearby text | No |
| L10 | Structured data is a true representation (S23) | Main type vs page purpose (e.g. Product on a blog post) | JSON-LD, page type | No |
| L11 | Review content quality (S52) | Evidence, measurements, pros/cons, comparisons | Review pages | No |
| L12 | Image/video supports the text (S2) | Relevant media near key sections | Images, captions | No |
| L13 | Discover suitability (S18) | Timely, story-led, non-sensational | Text, titles | No |

---

## 4. Mapping to existing cards and modules, and what they miss

**Bugs/conflicts in today's code (high priority, factual):**
- `src/modules/geo/readiness.py` check **"FAQ markup"** tells users to "Add a short FAQ and mark it up as FAQPage." FAQ rich results no longer exist (2026-05-07) and Google says AI search needs no special schema (S2, S25). The check scores a non-factor and recommends useless work. Replace with "Questions answered on the page" (visible Q&A text), with no markup requirement.
- `readiness.py` **"Content markup"** ("Structured data says what the page is") is framed as an AI-readiness factor. Google: "Structured data isn't required for generative AI search" (S2). Keep it, but report it under rich-result eligibility, not AI readiness.
- `readiness.py` **"Fresh"** (updated in the last 18 months) risks encouraging date bumps; Google says change the date only on substantial change (S4). Pair with M26.
- `readiness.py` **"Question headings"** and **"Direct answer"**: Google says no special AI writing or chunking is needed (S2). Keep only as reader-clarity heuristics; do not claim Google rewards them (inference).
- `inventory.py` `_RULES` still validates **FAQPage, HowTo, Course** as live rich results; lacks **deprecated** flags; `SoftwareApplication` treats rating/review as recommended (Google: required); `WebSite` name/url as recommended (required for site names); `Offer` allows AggregateOffer for merchant listings; Breadcrumb lacks ≥2 items and position checks; Event lacks `location.address`; no merchant-listing image/price>0 rules; no ProfilePage, DiscussionForumPosting, QAPage, MerchantReturnPolicy rules.
- Inventory treats `description_too_long` as an issue; Google states no length limit (S12). Downgrade to a notice about truncation.

| Card / module | Uses today | Misses (from this research) |
|---|---|---|
| **3 Technical SEO / GEO Hygiene** | Inventory issue codes | M1-M2 snippet controls; M14 favicon; M15-M16 site name and SearchAction; M29 deprecated markup; M30 invisible markup; M31 self-serving reviews; M38 breadcrumb validity; M44 JS markup; M47 pagination; deprecation-aware severity; manual-action risk wording (affects rich results, not ranking) |
| **4 AI Answer Readiness (GEO)** | 8 heuristic checks | Eligibility gate (indexed + snippet allowed + Search Console AI control included); remove FAQ markup check; non-commodity (L1); accuracy (L2); fan-out coverage (L4); sourcing (L5); "what is not needed" disclaimers; GSC Generative AI report and Insights impression share as outcome data |
| **13 AI Answer Content Draft (GEO)** | Writes drafts from client pages | Must not add FAQPage markup or llms.txt as GEO tactics; must add unique evidence (data, experience) rather than restating; must not produce query-variant pages (scaled content) |
| **GEO module** (prompt tracker, citations) | Third-party AI answers | Google's own data: Generative AI performance report (S6), Insights query groups and impression share (S7), `googsrc=ai-uk` segment (S8), Favorites badge (S20); map AI query groups to pages |
| **10 Keyword-to-Page Mapping** | Rankings, owner URL | Title link rewrite risks for the owner page (M6-M10); snippet controls blocking AI use; fan-out sub-questions as secondary targets |
| **17 Winning Content Brief** | Competitor outlines, FAQs | Brief prescribes FAQPage markup? (should not); add: visible date and author block, original evidence section, image/video plan per S16/S17, title and meta per S11/S12, structured data only per Google-supported type |
| **8 SERP Feature Opportunity** | SERP features per keyword | Must not score FAQ, HowTo, sitelinks search box, course info etc. as winnable; add AI Overview presence/citation, merchant listings, video key moments, Discover |
| **1 E-E-A-T & Trust** | Credentials, proof | Author markup (author.url, ProfilePage), Organization identifiers (vatID, iso6523Code), visible sourcing (S4) |
| **15 Content Decay & Refresh** | Stale dates | M26 fake freshness; date consistency (M25); "update when information changes" facts (L2) |
| **14 Competitor Radar** | Scrape diffs | Competitor markup changes (new Product/Org/LocalBusiness), Favorites button adoption |
| **16 Head-to-Head Gap** | Coverage diff | Rich-result eligibility diff (merchant listing, video, review snippet) between the two pages |
| **Core Web Vitals** | PSI | Agent-friendliness (CLS, tap targets) and page experience as an AI-feature input (S2, S9) |
| **Analytics (GA4)** | AI referrals | `googsrc=ai-uk` dimension; redirects stripping query strings |

---

## 5. Proposed new modules, checks and analyst cards

| Priority | Name | Output | Data needed | Why |
|---|---|---|---|---|
| P0 | **Structured data rules refresh** (fix, not a card) | Updated `_RULES` with status (active / restricted / deprecated + date), Google required vs recommended per section 2L, merchant-listing vs product-snippet split, new types (ProfilePage, DiscussionForumPosting, QAPage, MerchantReturnPolicy, ProductGroup rules) | JSON-LD from inventory | Current table gives wrong advice (FAQ, HowTo, SoftwareApplication, WebSite) |
| P0 | **GEO readiness v2** (fix) | Replace FAQ markup check; add eligibility gate (M1, M3); add non-commodity (L1) and fan-out coverage (L4); label heuristics vs Google statements | Inventory, KB, GSC | Aligns the scorecard with Google's own statements (S2) |
| P1 | **AI eligibility and controls audit** (check set) | Per page: indexable, snippet allowed, data-nosnippet passages, max-snippet; site: Search Console AI control, Google-Extended, llms.txt (informational) | Head tags, headers, robots.txt, GSC | Most common silent cause of zero AI citations (inference) |
| P1 | **Search appearance card** (new card #19, "SERP Appearance & Rich Result Eligibility") | Per template/page type: title link risk, snippet quality, favicon, site name, breadcrumbs, preferred image, rich-result eligibility matrix (eligible / missing required / deprecated / policy risk) vs competitors | Inventory, rendered DOM, image fetch, GSC search appearance | No card owns appearance today; card 3 is a generic fix list |
| P1 | **Google AI visibility report** (module extension of GEO) | Generative AI report clicks/impressions/CTR by page; Insights AI query groups with impression share band; pages never cited; `googsrc=ai-uk` traffic | GSC API/exports, GA4 | Google's own AI metrics, complementary to third-party trackers |
| P1 | **Markup truthfulness check** | Pages where markup values (prices, ratings, Q&A text, dates, author) are not visible or differ from the page; self-serving reviews; Product on category pages | JSON-LD + rendered text | Policy violations lead to manual actions (S23) |
| P2 | **Ecommerce listing readiness** (card #20) | Merchant listing completeness, variants (ProductGroup) consistency, returns/shipping (markup vs Search Console precedence), price/stock consistency page vs feed, URL/pagination/category linking | JSON-LD, links, Merchant Center feed (optional) | Merchant listings and Merchant Center feed AI responses (S2, S32, S47) |
| P2 | **Entity & business details check** | Organization (logo, sameAs, identifiers), WebSite site name consistency, LocalBusiness per location, GBP link, knowledge panel facts vs site | Home/about JSON-LD, location pages, GBP (SE Ranking local tools) | Feeds knowledge panel and AI business answers (S10, S2) |
| P2 | **Date integrity monitor** | Visible vs structured dates, future dates, date bumps without content change | Monitoring diffs | S4, S19 |
| P2 | **Media for search** check | Image SEO (filenames, formats, CSS images, og:image size, max-image-preview:large); video watch pages, VideoObject, thumbnails, key moments | Images, videos inventory | S16, S17, S18, and AI guide asks for images/video (S2) |
| P3 | **Agent-readiness audit** | Unlabelled inputs, div buttons, tiny targets, overlays, CLS on key flows | Rendered DOM, PSI | S9; emerging agentic experiences |
| P3 | **Discover & Favorites** (publishers) | Discover image/title checks; Favorites button presence | DOM, GSC Discover report | S18, S20 |

---

## 6. Agent design notes

### 6A. "Search appearance & structured data" agent

- **Mission**: for a site or page set, say what Google can show (title link, snippet, favicon, site name, breadcrumbs, image, rich results), what blocks it, and the exact fix.
- **Knowledge pack**: sections 2B-2N and the type table 2L, stored as versioned data (type, required, recommended, status, status date, source URL). Refresh by diffing S25 (changelog) monthly (inference: a scheduled job).
- **Tools**: inventory (head tags, JSON-LD parsed and raw vs rendered), rendered text, image fetch (dimensions, type), page type, canonical clusters, GSC search appearance and rich result report exports, competitor inventory.
- **Rubric**: severity = eligibility loss (missing required, policy violation, blocked) > quality (recommended missing, title rewrite risk) > notice (deprecated markup present: "no effect; no need to remove", S26). Never call a recommended property "required". Never promise a rich result ("does not guarantee", S23). Manual actions affect rich results, not ranking (S23).
- **Hard rules**: do not recommend FAQPage, HowTo, SearchAction, Course info, Dataset (for Search) or other retired features; do not recommend self-serving review markup; do not recommend marking up invisible content; markup values must match visible text; JSON-LD preferred.
- **Output**: per page type: eligibility matrix (feature x status x reason x fix x source URL), then ready-to-paste JSON-LD built only from facts on the page (inference: same constraint as the Semrush schema skill), then a template-level fix list.
- **Self-check**: every finding cites a Google URL; every JSON-LD block validated against the type table.

### 6B. "GEO / AI answer" agent (Google AI Overviews and AI Mode)

- **Mission**: explain why the client is or is not cited in Google's AI features and what to change, using Google's own statements as the ground truth and marking anything else as inference.
- **Step 1, eligibility gate** (machine): indexed, snippet allowed (no nosnippet/max-snippet:0; data-nosnippet not covering key passages), crawlable, Search Console AI control = Include. If the gate fails, stop and report that first.
- **Step 2, outcomes** (data): Generative AI performance report (pages, clicks, impressions, CTR), Insights AI query groups and impression share bands, third-party prompt tracker citations, GA4 `googsrc=ai-uk`. Find core business query groups with low share (S2: "review and update content or create new content").
- **Step 3, content judgement** (LLM, per query group): fan-out sub-questions (inference), which page answers each, whether the passage is non-commodity (unique data, experience, analysis vs restating competitors), accurate and current, sourced, with author/site background, supported by images/video.
- **Step 4, business data**: Merchant Center feed and Google Business Profile presence and consistency for commerce/local queries (S2).
- **Guardrails (from S2 mythbusting)**: never recommend llms.txt, special AI markup, Markdown copies, chunking pages, writing "for AI", long-tail variant pages, or buying mentions as Google tactics. Structured data is recommended only for rich results. Do not bump dates. Label any tactic from third-party GEO advice as "not from Google" (S2 points to its third-party SEO advice page).
- **Scoring** (inference): Eligibility (gate) x Outcome (impression share band) x Content value (non-commodity, accuracy, coverage of fan-out) x Entity data (Organization/GBP/Merchant Center). Report each part separately rather than one opaque score, matching the client report style (verdict + reason per row).
- **Controls advice**: explain the difference between Search Console AI control (AI Overviews/AI Mode/Discover), Google-Extended (other Gemini products' training and grounding), nosnippet/max-snippet/data-nosnippet (per page/passage) and noindex (everything), before any client decides to opt out.
- **Handoff**: drafts go to card 13 with the brief "add what only the client can say" (data, experience, proof), not "restructure for AI".
