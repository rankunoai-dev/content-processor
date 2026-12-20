# 02 — SEO Starter Guide, crawling and indexing (Google Search Central)

Research for the specialist agents (see `00-APP_CONTEXT.md`). Read on 2026-12-20 with WebFetch. Every rule below cites the page it came from. My own conclusions are marked **(inference)**. Helpful content, spam, E-E-A-T, structured data and search appearance belong to other agents: they are listed as links only.

Note on wording: quotes are short extracts from the pages as fetched. Google edits these pages without notice; two facts differ from common SEO folklore and are worth re-checking before they go into client reports: the Googlebot fetch limit is now stated as **2 MB per file (64 MB for PDFs)**, not 15 MB, and the redirect-hop limit differs by document (**10 hops** for pages, **at least 5** for robots.txt).

---

## 1. Sources read

Core (fully read):
1. https://developers.google.com/search/docs/fundamentals/seo-starter-guide
2. https://developers.google.com/search/docs/fundamentals/how-search-works
3. https://developers.google.com/search/docs/essentials
4. https://developers.google.com/search/docs/essentials/technical
5. https://developers.google.com/search/docs/fundamentals/do-i-need-seo
6. https://developers.google.com/search/docs/fundamentals/get-started
7. https://developers.google.com/search/docs/monitor-debug/search-console-start
8. https://developers.google.com/search/blog/2014/05/understanding-web-pages-better

Crawling and indexing:
9. https://developers.google.com/search/docs/crawling-indexing/googlebot
10. https://developers.google.com/search/docs/crawling-indexing/overview-google-crawlers
11. https://developers.google.com/search/docs/crawling-indexing/robots/intro
12. https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt (robots.txt specification as Google interprets it)
13. https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview
14. https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
15. https://developers.google.com/search/docs/crawling-indexing/canonicalization
16. https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
17. https://developers.google.com/search/docs/crawling-indexing/canonicalization-troubleshooting
18. https://developers.google.com/search/docs/crawling-indexing/url-structure
19. https://developers.google.com/search/docs/crawling-indexing/links-crawlable
20. https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links
21. https://developers.google.com/search/docs/crawling-indexing/301-redirects
22. https://developers.google.com/search/docs/crawling-indexing/http-network-errors
23. https://developers.google.com/crawling/docs/troubleshooting/dns-network-errors
24. https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors (soft 404, overcrawling)
25. https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget
26. https://developers.google.com/search/docs/crawling-indexing/crawling-managing-faceted-navigation
27. https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading
28. https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure
29. https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics
30. https://developers.google.com/search/docs/crawling-indexing/javascript/fix-search-javascript
31. https://developers.google.com/search/docs/crawling-indexing/javascript/lazy-loading
32. https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing
33. https://developers.google.com/search/docs/crawling-indexing/block-indexing
34. https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag
35. https://developers.google.com/search/docs/crawling-indexing/control-what-you-share
36. https://developers.google.com/search/docs/crawling-indexing/remove-information
37. https://support.google.com/webmasters/answer/7440203 (Page Indexing report reasons)
38. https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes

International:
39. https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites
40. https://developers.google.com/search/docs/specialty/international/localized-versions
41. https://developers.google.com/search/docs/specialty/international/locale-adaptive-pages

Page experience (and starter-guide links in the appearance area that matter to a crawler):
42. https://developers.google.com/search/docs/appearance/page-experience
43. https://developers.google.com/search/docs/appearance/core-web-vitals
44. https://developers.google.com/search/docs/appearance/avoid-intrusive-interstitials
45. https://developers.google.com/search/docs/appearance/title-link
46. https://developers.google.com/search/docs/appearance/snippet
47. https://developers.google.com/search/docs/appearance/google-images

Linked from the starter guide but left to other agents (not covered in depth here): spam policies (`/essentials/spam-policies`), creating helpful content and E-E-A-T (`/fundamentals/creating-helpful-content`), ranking systems guide (`/ranking/ranking-systems-guide`), structured data intro, search gallery and breadcrumb (`/appearance/structured-data/...`), visual elements gallery (`/appearance/visual-elements-gallery`), video (`/appearance/video`), the 2009 meta-keywords blog post.

---

## 2. Core principles and guidelines

### 2.1 How Search works (the pipeline a crawler-auditor imitates)

1. Three stages, not every page passes all of them: crawling, indexing, serving. "Google doesn't guarantee that it will crawl, index, or serve your page." — [2]
2. Discovery is by revisiting known pages, following links and reading sitemaps; there is no central registry. — [2]
3. Crawl rate follows the site's responses: "HTTP 500 errors mean 'slow down'." — [2]
4. Google renders pages and "runs any JavaScript it finds" with a recent Chrome; without rendering it can miss JS content. — [2]
5. Canonical selection: Google clusters same/similar pages and picks the most representative; "The canonical is the page that may be shown in search results." Signals collected on the canonical include language, the country the content is local to, and usability. — [2]
6. Common indexing blockers: low-quality content, robots meta rules, designs that make indexing difficult. A page can be indexed yet not served (irrelevant, low quality, or robots rules). — [2]
7. Minimum technical requirements (all three for eligibility): Googlebot not blocked; page returns **HTTP 200**; page has indexable content in a supported file type that doesn't violate spam policies. "Client and server error pages are not indexed." — [4]
8. To keep a page out of the index: `noindex` **and allow crawling**; robots.txt alone may still let the URL appear. — [4], [33]
9. Search Essentials best practices for crawlable sites: put words people search for in prominent places (title, main heading, alt text, link text); make links crawlable; follow specific best practices for images, video, structured data, JavaScript. — [3]

### 2.2 Starter-guide essentials (on-page and structure)

10. Check indexation first (`site:`), then technical requirements; mostly "You usually don't need to do anything except publish your site on the web." — [1]
11. Google must see the page as users do: "Google needs to be able to access the same resources as the user's browser." Don't block CSS/JS. For location-dependent content check what Google sees from its usual crawl location (US). — [1], [8]
12. Descriptive URLs with meaningful words (e.g. `/pets/cats.html`); avoid random identifiers. — [1]
13. Group topically similar pages in directories; matters most "If you have more than a few thousand URLs on your site", because it helps Google learn change frequency per directory. — [1]
14. Reduce duplicate content: one URL per piece of content where possible; redirect non-preferred URLs, else `rel="canonical"`. Duplication "is inefficient, but it's not something that will cause a manual action." — [1]
15. Content: readable (paragraphs, headings), unique, fresh (update or remove stale), helpful and reliable (cite experts). Anticipate novice vs expert vocabulary. — [1]
16. Avoid distracting ads and interstitials that block content. — [1], [44]
17. Links: descriptive anchor text; link only to trusted sources, otherwise `nofollow` or similar; CMS must add `nofollow`/`ugc` to user-posted links. — [1], [20]
18. Title links: unique, clear, concise, accurate `<title>` per page; may include brand/location. — [1], [45]
19. Snippets: mostly from page body; meta description is short, unique, key points. — [1], [46]
20. Images: high quality, near relevant text, descriptive `alt`. Videos: standalone page near relevant text, descriptive title/description. — [1], [47]
21. Things not to focus on: meta keywords (not used); keyword stuffing (spam); keywords in domain/path (little effect); TLD (only for country targeting); content length (no min/max); subdomain vs subfolder (business choice); PageRank (one signal of many); heading count/order (no effect on Search, but semantic order helps screen readers); E-E-A-T is not a ranking factor ("No, it's not."). — [1]

### 2.3 Googlebot and crawlers

22. Two crawlers (Smartphone and Desktop) share one robots.txt token; most crawling is from the smartphone agent. — [9]
23. Rate: generally not more than once every few seconds on average per site. — [9]
24. **Fetch limit: first 2 MB of each supported file (uncompressed), first 64 MB of a PDF**; each CSS/JS resource is fetched separately under the same limit; content past the limit is not indexed. — [9]
25. Hiding a site by not linking to it is ineffective; crawling ≠ indexing; robots.txt to stop crawling, `noindex` to stop indexing, password to block both. — [9]
26. Verify Googlebot by reverse DNS or published IP ranges; the user-agent is often spoofed. — [9]
27. Protocols HTTP/1.1 (default) and HTTP/2; compression gzip, deflate, br; caching via ETag/If-None-Match and Last-Modified/If-Modified-Since, ETag preferred; other caching directives not supported. Crawls mainly from US IPs. — [10]
28. Common crawlers "always respect robots.txt rules for automatic crawls"; AdsBot ignores the `*` group. — [10]

### 2.4 robots.txt

29. Purpose: manage crawler traffic; "it is not a mechanism for keeping a web page out of Google." A blocked URL can still appear "but the search result won't have a description." — [11]
30. Don't block resources needed to understand the page (CSS/JS/images). — [11], [8]
31. Location: top-level directory of the host; applies only to that **protocol + host + port**; subdomains and non-standard ports need their own file; subdirectory robots.txt files are invalid; URL is case-sensitive. — [12]
32. Format: UTF-8 plain text; **500 KiB size limit**, content beyond is ignored; invalid lines ignored (incl. a leading BOM); non-UTF-8 characters may be dropped. — [12]
33. Supported fields only: `user-agent`, `allow`, `disallow`, `sitemap`. **`crawl-delay` is not supported**; `noindex` in robots.txt is not supported. — [12], [33]
34. Field names case-insensitive; values (paths) case-sensitive; user-agent values case-insensitive. Paths must start with `/`. — [12]
35. Groups: only the **most specific matching user-agent group** applies; groups with the same specific UA are merged; a specific group is not merged with `*`; group order is irrelevant; `sitemap` lines do not end a group. — [12]
36. Precedence: **longest matching path wins**; on a tie, "Google uses the least restrictive rule." — [12]
37. Wildcards: `*` = zero or more characters (trailing `*` ignored); `$` = end of URL; matching is case-sensitive; paths compared percent-encoded. — [12]
38. `sitemap:` must be an absolute URL, may be on another host, multiple allowed, not tied to a user-agent. — [12]
39. Status handling: **2xx** parsed; **3xx** followed for at least 5 hops, then treated as 404 (meta/JS redirects not followed); **4xx (except 429)** = no robots.txt, crawl everything; **5xx/429**: crawling stops for 12 h, then last good copy used up to 30 days, after ~30 days treated as no robots.txt if the site is otherwise available; DNS/timeouts: crawling stops. Don't use 401/403 to limit crawl rate. — [12]
40. Cache: normally up to 24 h; may follow `Cache-Control: max-age`. — [12]
41. Block state-changing URLs (cart actions, account creation) with robots.txt. — [6]

### 2.5 Sitemaps

42. Needed when the site is large, new with few external links, or media/news heavy; probably not needed for ~**500 pages or fewer** that are comprehensively linked. — [13]
43. A sitemap doesn't guarantee crawling/indexing; omission doesn't prevent indexing. — [13]
44. Formats: XML, RSS 2.0/Atom 1.0 (incl. mRSS), plain text (`.txt`, one URL per line); HTML sitemaps can't be submitted. — [14]
45. **Limits: 50 MB uncompressed or 50,000 URLs per sitemap**; split larger sets; index files optional. — [14]
46. **UTF-8**; entity-escape values; **fully qualified absolute URLs**; only URLs you want in results, preferably canonical. — [14]
47. Scope: unless submitted in Search Console, a sitemap only affects URLs in its parent directory and below; host at the root. — [14]
48. `<priority>` and `<changefreq>` are **ignored**; `<lastmod>` used only if "consistently and verifiably accurate", W3C Datetime, time requires a timezone; change only for significant updates (not copyright year). — [14]
49. Submit via Search Console, API, or `Sitemap:` line in robots.txt; cross-site sitemaps require verified ownership of every site. — [14]
50. Remove removed URLs from sitemaps; don't resubmit unchanged sitemaps several times a day. — [24]
51. Avoid HTTP URLs in sitemaps (use HTTPS). Sitemap canonical must not conflict with `rel=canonical`. — [16]

### 2.6 Canonicalization and duplicates

52. Duplicates arise from region variants, device variants, HTTP/HTTPS, sorting/filtering, accidental demo sites; normal and not spam. — [15]
53. Signals: HTTPS vs HTTP, redirects, sitemap inclusion, `rel=canonical`. Declared canonical is "a hint, not a rule". — [15]
54. Strength: **redirects (strong) > rel=canonical (strong) > sitemap (weak)**; combining methods strengthens the signal. — [16]
55. `rel=canonical` element: in `<head>` only (ignored elsewhere); absolute URLs (relative discouraged); on every duplicate and self-referential on the canonical; **one** canonical tag; put it in raw HTML and don't let JS change it; if JS-only, leave it out of raw HTML. — [16], [29]
56. HTTP `Link: <...>; rel="canonical"` header for non-HTML (PDFs); don't mix header and HTML element. — [16]
57. Annotations with `hreflang`, `lang`, `media`, `type` attributes are not used for canonicalization. — [16]
58. Don'ts: robots.txt for canonicalization; URL removal tool for canonicalization; different canonicals across methods (sitemap vs tag); fragments as canonical; `noindex` to choose a canonical. — [16]
59. Do: link internally to canonical URLs; keep hreflang pages in the same language as their canonical. — [16]
60. HTTPS preferred unless: invalid certificate, insecure non-image resources on HTTPS, HTTPS redirecting via HTTP, HTTPS page canonical to HTTP. Certificate must match the hostname. — [16]
61. Google prefers URLs inside reciprocal hreflang clusters. — [16]
62. Different languages are duplicates only if the primary content is the same language; translating only boilerplate doesn't make pages distinct. — [15]
63. Wrong-canonical causes: content too similar, missing hreflang on same-language regional sites, CMS/plugin canonical errors, server misconfiguration, identical soft-404 pages, hacking (injected redirect or cross-domain canonical), syndication (partners should `noindex`), copycat sites. — [17]
64. Paginated pages: give each page its own canonical; **don't canonicalize page 2+ to page 1**. — [27]

### 2.7 URL structure

65. Follow IETF STD 66; percent-encode reserved characters and non-ASCII in links. — [18]
66. Don't use fragments (`#`) to change content; use the History API. — [18], [29], [30]
67. Parameters: `key=value` joined by `&`; multiple values with a non-conflicting char such as comma; avoid colons, brackets, double commas. — [18], [26]
68. Descriptive words, audience language, **hyphens not underscores**, as few parameters as possible, remove parameters that don't change content. — [18]
69. URLs are case-sensitive; if the server treats cases the same, normalise to one case. — [18]
70. Excess-URL causes: additive filtering, referral/sorting/session-ID parameters (use cookies for sessions), infinite calendars (`nofollow` future dates), parent-relative links (`../../`) that create endless bogus URLs → use root-relative. Fix by blocking such patterns in robots.txt. — [18]

### 2.8 Links

71. Google reliably crawls only `<a>` elements **with `href`**; not recommended: `<a routerLink>`, `<span href>`, `<a onclick>` without href, `javascript:` URLs. — [19]
72. JS-injected links are fine if they use `<a href>` markup; Googlebot parses hrefs both in the crawl phase and in rendered HTML. — [29]
73. Google doesn't click buttons or trigger user-action JS: "load more"/infinite scroll content must also be reachable via crawlable links. — [27]
74. Anchor text: present, descriptive, concise, relevant; generic ("click here", "read more") is poor; no keyword stuffing; empty `<a>` may fall back to `title`; image links use `alt` as anchor; empty alt + no text = bad; avoid chained adjacent links. — [19]
75. Internal: every page you care about needs **at least one internal link**; link in context; no ideal number of links, but too many is too many. — [19]
76. External: link when useful; `nofollow` only for untrusted sources; `sponsored` (or nofollow) for paid; `ugc` (or nofollow) for user content; values combinable (`ugc nofollow`). These are hints; the target may still be crawled. Use robots.txt rather than `nofollow` for own-site URLs you don't want crawled. — [19], [20]
77. Ecommerce: every indexable product reachable through navigation links; categories link directly to all products; search-box-only products may never be found; link best sellers from the home page because internal link counts signal relative importance; Google doesn't infer structure from URLs but from links. — [28]

### 2.9 Status codes, redirects, soft 404s, network errors

78. **200**: passed to indexing (not guaranteed). **201/202**: waits briefly. **204**: nothing to index. — [22]
79. Redirects: up to **10 hops** followed for web content; content of the redirecting URL ignored. **301/308** = strong signal target is canonical; **302/303/307** = weak signal. **304** = unchanged. — [22]
80. Redirect types in order of reliability: server-side 301/308 > instant (0 s) meta/HTTP refresh (= permanent) > JS `location` (permanent, but only if rendering succeeds) > crypto redirect (link). Delayed meta refresh (>0 s) = temporary. Use permanent only when the move won't be reverted. — [21]
81. **4xx** (400, 401, 403, 404, 410, 411) are treated alike: content ignored, indexed URLs removed, crawl frequency decays. 410 generally leads to less frequent crawling than 404. **429** is treated as a server error. — [22], [24]
82. **5xx (500/502/503)**: crawl slows proportionally; persistently erroring URLs eventually dropped. — [22]
83. Network errors (timeouts, resets, DNS) are treated like 5xx; "already indexed URLs that are unreachable will be removed from Google's index within days." — [23]
84. Emergency overcrawl: return 503/429 temporarily; Googlebot retries ~2 days; **more than 2 days drops those URLs**. — [24]
85. **Soft 404** = "not found" message or empty/near-empty page with 200. Fix: 404/410 if gone; 301 to a real replacement; never redirect removed pages to the home page or unrelated pages; don't block 404 URLs in robots.txt; custom 404 pages must still return 404. — [24], [6]
86. SPAs: redirect to a URL that returns 404 or inject `noindex` on error views. — [29], [30]
87. Page Indexing "Redirect error" causes: chain too long, loop, URL longer than max length, bad/empty URL in chain. — [37]
88. Site moves: map every old URL; server-side 301/308; redirect directly to final destination, chains "ideally no more than 3 and fewer than 5"; no mass redirects to an irrelevant page; keep redirects "generally at least 1 year"; self-canonicals and hreflang updated to new URLs; update internal links immediately; remove migration-only `noindex`; 404/410 deleted content; Change of Address only for domain/subdomain moves. — [38]

### 2.10 Crawl budget, faceted navigation, pagination

89. Relevant for ~**1M+ pages changing weekly**, **10k+ pages changing daily**, or many "Discovered – currently not indexed" URLs (rough estimates). Budget is per hostname. — [25]
90. Capacity falls with high latency/TTFB, 5xx, 429. Demand depends on perceived inventory, popularity, staleness. — [25]
91. Best practices: consolidate duplicates; robots.txt-block unimportant URLs (sorted variants, infinite-scroll duplicates); 404/410 removed pages; fix soft 404s; current sitemaps with `<lastmod>`; avoid long redirect chains; fast responses; support `304`. — [25]
92. Don'ts: don't use `noindex` to save budget (Google still fetches); don't use robots.txt to "reallocate" budget temporarily. — [25]
93. Faceted nav, option A (not needed in Search): robots.txt-disallow filter parameters (keep item pages and unfiltered listing), or use fragments for filters; canonical/nofollow are weaker long term (nofollow must be on every link). — [26]
94. Faceted nav, option B (indexable facets): use `&` separator; consistent filter order, no repeated filters; **return 404** for empty/nonsensical combinations and nonexistent pagination at that URL (no redirect to a generic error page). — [26]
95. Pagination: `<a href>` from each page to the next; link every page back to page 1; unique URL per page (`?page=n`); own canonical per page; no fragments; `rel=next/prev` not used; titles may repeat; `noindex` or robots-block sorted/filtered variants. — [27]
96. Infinite scroll: persistent unique URL per chunk with stable content, absolute page numbers (`?page=12`, not `?date=yesterday`), sequential links, update URL via History API. — [31]

### 2.11 JavaScript rendering

97. Three phases: crawl, render, index; all 200 pages are queued for rendering unless robots meta/header says noindex; non-200 may skip rendering; **noindex in the original HTML may prevent rendering, so JS removing it may not work**. — [29]
98. robots.txt-blocked JS files and pages are not rendered. — [29]
99. JS may set title/description; canonical set by JS must match raw HTML (or be absent from it). — [29]
100. Rendering engine is evergreen Chromium; some APIs unsupported (WebGL); no WebSockets/WebRTC; permission requests declined; **no state persistence** (cookies, localStorage, sessionStorage cleared); aggressive caching may ignore cache headers → fingerprint file names. — [29], [30]
101. Shadow DOM is flattened; only content in rendered HTML is seen; use `<slot>`. — [29], [30]
102. Lazy-load: load content when it enters the viewport (IntersectionObserver, native lazy loading), never on scroll/click; don't lazy-load above-the-fold content; image/video URLs must be in `src` of `<img>`/`<video>` in rendered HTML. — [31]
103. JS paywalls that ship full content and hide it with JS don't restrict access. — [30]
104. Server-side rendering/pre-rendering remains a good idea since "not all bots can run JavaScript." Design to degrade gracefully. — [29], [8]

### 2.12 Mobile-first indexing

105. Google indexes the mobile version (smartphone agent); responsive design recommended. — [32]
106. Parity: same primary content (tabs/accordions OK), same headings, same title and meta description, same robots meta, same structured data (mobile URLs inside it), same alt/captions/filenames; images high quality, stable URLs, supported tags (not `<image>` inside inline SVG); videos in `<video>/<embed>/<object>` with stable URLs. — [32]
107. Don't lazy-load primary content behind swipe/click/typing; don't robots-block mobile-only resources. — [32]
108. Separate m-dot URLs: mobile page canonical → desktop; desktop self-canonical + `rel="alternate" media="only screen and (max-width: 640px)"` → mobile; error status parity; no fragment URLs; no many-to-one redirect to the mobile home; hreflang mobile→mobile, desktop→desktop. — [32]
109. Ads: follow Better Ads Standard on mobile. — [32]

### 2.13 Indexing controls (robots meta, X-Robots-Tag, removals)

110. Rules: `all`, `noindex`, `nofollow`, `none`, `nosnippet` (also blocks use as direct input to AI Overviews/AI Mode), `indexifembedded` (with noindex), `max-snippet:n`, `max-image-preview:none|standard|large`, `max-video-preview:n`, `notranslate`, `noimageindex`, `unavailable_after:<date>`. Ignored: `noarchive`, `nocache`, `nositelinkssearchbox`. — [34]
111. Meta names: `robots`, `googlebot`, `googlebot-news`; conflicts resolve to the **more restrictive** rule; negative rules across generic + googlebot tags combine. Google also honours robots meta in `<body>`. — [34]
112. `X-Robots-Tag` header: any meta rule, optional UA prefix, for PDFs/images/video. — [34], [33]
113. `data-nosnippet` only on `span`, `div`, `section`; boolean; unclosed tags extend exclusion; don't toggle it with JS on existing nodes. — [34]
114. Rules are only seen if the URL is crawlable: "URLs with indexing or serving rules must not be disallowed from crawling." — [34], [33]
115. Recrawl to see a new noindex may take months. — [33]
116. Blocking options ranked: remove content > password-protect > noindex > robots.txt (media only); also Search-generative-AI control in Search Console (site-wide). UGC may be low quality; on huge sites blocking unimportant duplicates helps focus. — [35]
117. Removals tool lasts "about 6 months"; permanent removal = delete/update, password, or noindex; don't rely on robots.txt; block all URL variants. — [36], [7]

### 2.14 Page Indexing report reasons (what a crawler can predict)

118. Not indexed: Server error (5xx); Redirect error; URL blocked by robots.txt; URL marked noindex; Soft 404; Blocked due to unauthorized request (401); Not found (404); Blocked due to access forbidden (403, "Googlebot never sends credentials"); Other 4xx; Crawled – currently not indexed; Discovered – currently not indexed; Alternate page with proper canonical tag; Duplicate without user-selected canonical; Duplicate, Google chose different canonical than user ("A declared canonical must be similar to the page"); Page with redirect. Warnings: Indexed, though blocked by robots.txt; Page indexed without content. — [37]

### 2.15 International

119. URL structures: ccTLD (strongest geo signal) > subdomain / subdirectory on gTLD; URL parameters (`?loc=de`) not recommended. — [39]
120. Geo signals: ccTLD, hreflang, server location (weak), local addresses/phones/currency/links, Business Profile. Google **ignores** geo meta tags (`geo.position`) and geotargeting HTML attributes. — [39]
121. Language is detected from visible content, **not from `lang` attributes or URL**; one language per page for content and navigation; no side-by-side translations. — [39], [40]
122. Separate URL per language; no cookie/Accept-Language-only switching; Googlebot usually crawls from the US **without Accept-Language**; **don't auto-redirect by guessed language/IP**; visible links to other language versions on every page. — [39], [41]
123. Locale-adaptive serving risks content not being crawled for all locales; use separate URLs + hreflang; treat Googlebot from a country like users from it; robots rules must be the same in each locale. — [41]
124. hreflang: three equivalent methods (HTML `<link>`, HTTP `Link` header, sitemap `xhtml:link`); each version lists itself and every other version; **fully qualified URLs** with protocol; **return links required**; ISO 639-1 language + optional ISO 3166-1 alpha-2 region; region alone not allowed (`be` = Belarusian); `en-UK` invalid → `en-GB`; `es-419` unsupported; script via ISO 15924 (`zh-Hant`); `x-default` for selectors/fallback; tags inside a well-formed `<head>`; don't combine hreflang with `media` in one link; sitemap version can only list URLs under its own directory. — [40]
125. Same-language regional duplicates: pick a preferred version, use canonical + hreflang. — [39], [15]
126. Generic TLDs include .com, .org, .eu, .asia, and ccTLDs like .tv, .me. — [39]

### 2.16 Page experience and Core Web Vitals

127. Self-assessment: good CWV? served securely (HTTPS)? displays well on mobile? no excessive ads? no intrusive interstitials? main content easy to distinguish? — [42]
128. Only Core Web Vitals are said to be used by ranking systems; "There is no single signal"; relevance still wins over page experience; assessment is mostly page-level with some site-wide signals. — [42]
129. "Good" thresholds: **LCP within 2.5 s, INP < 200 ms, CLS < 0.1**; measured on real-user data (Search Console CWV report). Needs-improvement/poor bands (LCP 4 s, INP 500 ms, CLS 0.25) and the 75th-percentile rule are on web.dev, not on the page read **(inference / not verified here)**. — [43]
130. Interstitials: no full-page overlays; don't redirect users to a separate page for consent or input ("Redirecting all URLs to a single page will remove all but that one page"); legally required gates should overlay content, and age gates should let verified Googlebot through. — [44]

### 2.17 Title, description, images (crawler-checkable appearance rules)

131. Every page has a `<title>`; no length limit (truncated by device width); unique; no keyword repetition; brand concisely with a separator; main title prominent (first visible `<h1>`); same language/script as content. Rewrite triggers: half-empty, obsolete dates, inaccurate, micro-boilerplate across pages, no clear main title, language mismatch. — [45]
132. Meta description: no length limit; unique per page; facts (price, author, date); programmatic generation fine; no keyword lists; very short descriptions are poor. — [46]
133. "Read more" deep links: keep content visible without expanding, don't force scroll position with JS on load. — [46]
134. Images: `<img src>` (also inside `<picture>`); **CSS background images are not indexed**; always a fallback `src` with `srcset`; formats BMP, GIF, JPEG, PNG, WebP, SVG, AVIF; extension matches type; descriptive filenames; same URL for reused images; alt text "most important metadata"; `<title>` inside inline SVG. — [47]

---

## 3. What a machine can check vs what needs LLM judgement

Coverage column legend: **Yes** = in the SEO inventory issue codes or `src/modules/analyst/technical.py` CHECKS today; **Partial**; **No**. Coverage was read from the code in `content-processor-research/src` (inventory codes such as `title_missing`, `canonical_multiple`, `hreflang_without_self`, `links_need_scripts`; technical checks `http_errors`, `soft_404`, `redirect_chains`, `parameter_urls`, `robots_meta`, `hreflang`, etc.).

### 3.1 Deterministic checks

| # | Check | Rule (source) | How to detect | Data needed | Covered today |
|---|---|---|---|---|---|
| C1 | robots.txt fetch status | 4xx = no rules; 5xx/429 = crawl stops then cached up to 30 d; redirects ≤5 hops [12] | GET `/robots.txt` per protocol+host+port, record status, redirect hops | raw response per host | Partial (governor reads it for our own crawl; not reported as an audit finding) |
| C2 | robots.txt size and encoding | ≤500 KiB, UTF-8, BOM/invalid lines ignored [12] | byte length, UTF-8 decode, count invalid lines | raw body | No |
| C3 | robots.txt unsupported directives | `crawl-delay`, `noindex`, `host` ignored by Google [12] | parse fields | body | No |
| C4 | Important URLs disallowed for Googlebot | blocked pages can't be indexed with content [4][11] | evaluate every scraped/sitemap URL with **Google semantics** (most specific UA group, longest match, least restrictive tie, `*`/`$`) | body + URL list | No (see note N1) |
| C5 | CSS/JS/image resources disallowed | Google must see the page as users do [1][8][11] | evaluate resource URLs from rendered page against robots | resource list per page | No |
| C6 | noindex + robots.txt disallow on same URL | rules unseen if crawl blocked [33][34] | join C4 with robots meta / X-Robots-Tag | both | No |
| C7 | Sitemap discovery | `Sitemap:` lines; root `/sitemap.xml` [12][14] | parse robots, probe defaults | robots body | Partial (sitemaps read for lite scan/monitoring) |
| C8 | Sitemap limits/format | ≤50,000 URLs, ≤50 MB uncompressed, UTF-8, absolute URLs, entity escaped, W3C lastmod with tz [14] | parse each sitemap and index | sitemap files | No |
| C9 | Sitemap hygiene | only 200, indexable, canonical, HTTPS URLs; no removed URLs [14][16][24] | join sitemap URLs with crawl status, canonical, robots | sitemap + crawl | No |
| C10 | Sitemap scope | URLs outside the sitemap's directory/host not covered unless submitted in GSC [14] | compare path prefixes/hosts | sitemap URL + entries | No |
| C11 | lastmod accuracy | must be "verifiably accurate" [14] | compare lastmod with observed content change between scrapes; all-identical or always-today lastmods | sitemap + Monitoring diffs | No |
| C12 | Orphan / unlinked indexable pages | every page needs ≥1 internal link [19] | pages in sitemap or scrape without inbound internal `<a href>` | link graph + sitemap | Partial (Topic Cluster card talks of orphan spokes; no graph check) |
| C13 | Non-crawlable links | only `<a href>` reliably crawled; no `javascript:`, `routerLink`, `onclick`-only [19] | DOM parse raw + rendered | HTML | Yes (`links_need_scripts`, `links_behind_clicks`) |
| C14 | Links only in rendered DOM | JS-injected `<a href>` OK but render-dependent [29] | diff raw vs rendered link sets | raw + rendered HTML | Partial |
| C15 | Anchor text quality (mechanical) | empty, generic ("click here", "read more"), image link with empty alt [19] | text/alt of each link | links | Yes (`links_without_text`, `links_generic_text`) |
| C16 | Internal links to non-canonical / redirecting / erroring URLs | link to canonicals [16] | join link targets with status and canonical | link graph + status | Partial (`broken_internal_links`; not "links to redirects" or "links to canonicalised") |
| C17 | `nofollow` on internal links | use robots.txt for own URLs instead [20] | rel on internal links | links | Yes (`internal_links_nofollow`) |
| C18 | UGC/paid link qualification | ugc/sponsored [20] | comment/forum zones without rel | links + page region | No (LLM assist for "is this paid") |
| C19 | Status code distribution | only 200 indexed; 4xx removed; 5xx slows crawl [4][22] | record status per URL | crawl records | Yes (`http_errors`) |
| C20 | Redirect type and chain | 301/308 permanent; 302/303/307 temporary; ≤10 hops; chains ideally ≤3 [21][22][38] | record each hop's status and Location; detect loops, mixed temp/perm, meta refresh delay, JS redirects | hops | Yes for chains/loops (`redirect_chains`); type classification Partial |
| C21 | Temporary redirects that look permanent | use 301 when the move won't be reverted [21] | 302/307 unchanged across N scrapes | Monitoring history | No |
| C22 | Soft 404 | 200 + not-found text or near-empty page [24][37] | text patterns, word count, title "not found", identical template across random URLs | page text | Yes (`soft_404`) |
| C23 | Random-URL 404 test | server must return 404 for nonexistent URLs; parent-relative links can create infinite URLs [18][24] | request `/{random-string}` per host and per directory | 2 requests/host | No |
| C24 | Redirects of removed pages to home | treated as soft 404 [24] | many distinct old URLs → `/` | redirect targets | No |
| C25 | Canonical presence, count, location | one, in `<head>`, absolute [16] | parse head | HTML | Yes (`canonical_missing`, `canonical_multiple`); "in body" and "relative" No |
| C26 | Canonical target health | target must be 200, indexable, not redirecting, not blocked [16][37] | resolve canonical targets | status + robots | Partial (`canonical_other_page/other_site`) |
| C27 | Canonical changed by JS | JS must not change it [29] | raw vs rendered | both | Yes (`canonical_changed_by_scripts`) |
| C28 | Canonical conflicts across methods | HTML vs HTTP header vs sitemap vs hreflang vs redirect [16] | compare all sources | headers, sitemap, HTML | No |
| C29 | Canonical to HTTP / fragments / paginated page 1 | [16][27] | URL pattern checks | canonical values | No |
| C30 | Duplicate clusters vs declared canonical | Google picks representative; declared canonical must be similar [15][37] | near-duplicate clusters (Content Scraper) vs canonical declarations | similarity + canonical | Partial (duplicates found; not joined to canonicals) |
| C31 | Host/protocol variants | one canonical host; HTTP→HTTPS redirect; www/non-www; trailing slash; case [16][18] | request the 4 host/protocol combinations + case and slash variants of sample URLs | ~6 requests/host | No |
| C32 | HTTPS hygiene | valid cert matching host; no insecure non-image resources; no HTTPS→HTTP hop [16][42] | TLS check, mixed content scan | TLS + resources | Partial (`insecure_links`, `links_insecure`) |
| C33 | Parameter URLs | session IDs, sort, ref params, non-`&` separators [18][26] | parse query strings across crawl and links | URLs | Yes (`parameter_urls`); separator/session-ID classification No |
| C34 | URL hygiene | underscores, uppercase, unencoded non-ASCII, fragments used as routes (`#/`), long IDs [18] | regex on URLs | URLs | No |
| C35 | Infinite spaces | calendars, additive facets, repeated path segments [18][26] | path-depth growth, repeated segments, combinatorial params | URL frontier | No (our crawler caps, but no finding) |
| C36 | Faceted empty results return 200 | should be 404 [26] | facet URL with zero products + 200 | page text + status | No |
| C37 | Pagination | `<a href>` next, link to page 1, unique `?page=n`, self-canonical, no fragments [27] | parse paginated series | HTML | No |
| C38 | Robots meta / X-Robots-Tag | rule list, UA names, conflicts → most restrictive, unknown rules [34] | parse meta (head and body) + headers | HTML + headers | Partial (`robots_meta`; X-Robots-Tag and `unavailable_after` past dates No) |
| C39 | noindex in raw HTML removed by JS | JS removal may not work [29] | raw vs rendered | both | No |
| C40 | noindex on pages in sitemap / linked from nav / canonical targets | contradictory signals [16][33] | join | all | No |
| C41 | data-nosnippet misuse | only span/div/section [34] | DOM | HTML | No |
| C42 | Fetch-size limit | 2 MB HTML/resource, 64 MB PDF; beyond not indexed [9] | uncompressed bytes per HTML/CSS/JS; position of main content offset | raw sizes | No |
| C43 | Rendering dependence | content only after JS; app shell [29] | text in raw vs rendered; % of main text that is JS-only | both | Partial (`title_changed_by_scripts`) |
| C44 | Content behind interaction | lazy-load on scroll/click, tabs not in DOM [31][32] | compare DOM before/after our interaction pass (the scraper already opens tabs/accordions) | interaction log | Partial (capture exists; no finding) |
| C45 | Fragment routing | `#/` or `#!` routes [18][30] | link targets and SPA router config | links | No |
| C46 | State dependence | content needs cookies/localStorage/permissions [30] | render with clean profile, deny permissions, compare | second render | No |
| C47 | Images indexability | `<img src>`, fallback src with srcset, CSS-background images, supported formats, extension matches MIME, generic filenames [47] | DOM + HEAD/Content-Type | images | Partial (`images_alt_*`, `images_alt_file_name`, `images_without_dimensions`); CSS-bg, format/mime No |
| C48 | Lazy-loaded images with no `src` in rendered HTML | src must appear [31] | rendered `<img>` without src (only data-src) | rendered HTML | No (inventory knows `data-src`) |
| C49 | hreflang validity | ISO codes, no region-only, `en-UK`, `es-419` invalid, absolute URLs, return links, self reference, x-default, in `<head>`, no media attr, targets 200 & canonical [40][16] | parse all three methods; build cluster graph | HTML, headers, sitemap | Partial (`hreflang_without_self`, return-link check); codes/absolute/targets No |
| C50 | hreflang vs canonical | hreflang URLs must be canonical, same language as canonical [16] | join | both | No |
| C51 | Language consistency | one language per page; content language vs hreflang declared; translated boilerplate only [39][15] | language detection on main text vs nav vs hreflang | text | Partial (`description_other_language`, `lang_missing`) |
| C52 | Geo/language auto-redirects | don't redirect by IP/Accept-Language [39][41] | fetch with/without Accept-Language, different egress if available | 2-3 fetches | No |
| C53 | Locale-adaptive content | same URL, different content by locale [41] | compare responses across Accept-Language | fetches | No |
| C54 | Mobile parity (dynamic serving / m-dot) | same content, headings, title, description, robots, structured data, alt [32] | fetch with smartphone and desktop Googlebot-like UAs; diff | 2 renders | No |
| C55 | m-dot annotations | mobile canonical→desktop; desktop alternate with media [32] | parse | HTML | No |
| C56 | Viewport | content displays well on mobile [42] | meta viewport | HTML | Partial (`viewport` parsed) |
| C57 | Intrusive interstitials (mechanical) | full-screen overlays, redirect to consent page [44] | render, measure fixed overlay covering >X% of viewport at load; redirects to one consent URL | rendered screenshot/DOM | No |
| C58 | Core Web Vitals | LCP ≤2.5 s, INP <200 ms, CLS <0.1 [43] | PSI/CrUX field data per URL/origin | PSI API | Yes (Core Web Vitals module) |
| C59 | Server speed / TTFB | latency lowers crawl capacity [25] | TTFB per fetch | crawl timing | No (timing likely recorded; not reported) |
| C60 | Conditional GET support | 304, ETag, Last-Modified [10][25] | repeat request with validators | 1 request/sample | No |
| C61 | Compression | gzip/deflate/br supported [10] | Content-Encoding | headers | No |
| C62 | Title rules | present, unique, not boilerplate, language match, not stuffed, brand separator [45] | inventory | HTML | Yes (`title_missing`, `title_too_long/short`, `duplicate_titles`, `title_equals_h1`) |
| C63 | Title "obsolete" dates | outdated year in title vs visible title [45] | year regex vs scrape date and H1 | HTML | No |
| C64 | Meta description | unique, not keyword list, not tiny [46] | inventory + duplicate grouping + keyword-list heuristic | HTML | Partial (missing/too long/too short; duplicates & keyword-list No) |
| C65 | Meta keywords present | not used by Google [1] | presence (informational only) | HTML | No |
| C66 | Pages > ~500 without sitemap | sitemap advised for large/new sites [13] | count indexable URLs; sitemap absence | crawl + robots | No |
| C67 | State-changing URLs crawlable | block cart/account actions [6] | URL patterns (`add-to-cart`, `?action=`) not disallowed | URLs + robots | No |
| C68 | Error page status parity mobile/desktop | mismatch removes page [32] | status per UA | 2 fetches | No |
| C69 | Site-move audit | old URL → final in one hop, relevant target, ≥1 year, internal links updated, new self canonicals, hreflang updated, no leftover noindex [38] | old URL list (GSC/Ahrefs/old scrape) vs new crawl | Monitoring + backlinks | No |
| C70 | Backlinked URLs that 404/redirect | external links to dead URLs waste equity (inference from [38], [24]) | Ahrefs broken backlinks × crawl status | Backlinks module | No |
| C71 | Directory grouping | topical directories for sites > few thousand URLs [1] | path-depth taxonomy vs Themes clusters | URLs + Themes | No |

**N1 (important finding about our own code):** `src/modules/content_processor/governor/robots.py` and `src/modules/geo/technical.py` use Python's `urllib.robotparser.RobotFileParser`. That parser applies rules in file order (first match), does not implement `*`/`$` wildcards and does not follow Google's "most specific group / longest path / least restrictive tie" logic [12] **(inference from Python stdlib behaviour, verify with a test)**. For the crawler's own politeness this is acceptable; for *audit findings* about Googlebot ("this page is blocked for Google") it can give wrong answers. An audit check should use a Google-compatible matcher (Google publishes an open-source C++ parser; Python ports exist, e.g. `protego`, which implements RFC 9309 semantics) **(inference)**. Note also that the governor honours `crawl-delay`, which Google ignores [12]: fine for us, but the report must not tell clients that Google honours it.

### 3.2 LLM-judgement checks (rubric questions)

| # | Judgement | Rubric question(s) | Source |
|---|---|---|---|
| J1 | Soft-404 ambiguity | Is this 200 page actually useful content, or a placeholder / "no results" / out-of-stock shell that Google would treat as not found? | [24] |
| J2 | Redirect relevance | Is each redirect target a genuine replacement for the old URL's content, or an irrelevant catch-all (home, category)? | [24][38] |
| J3 | Canonical correctness | Is the declared canonical "similar" enough to the page (same primary content)? Are the clustered pages "sufficiently different" if they should both rank? | [17][37] |
| J4 | Duplicate intent | Are near-duplicates region variants, sort/filter variants, print versions, or real separate topics? Which one is the most complete and useful? | [15] |
| J5 | Facet indexation strategy | Which facet combinations have search demand and unique value (index) vs which are crawl waste (block)? | [26] |
| J6 | Anchor text descriptiveness | Does the anchor make sense out of context, describe the target, avoid stuffing? | [19] |
| J7 | Title quality | Is the title accurate, descriptive, distinct, not boilerplate, the main visual title, same language as content? Would Google likely rewrite it, and why (half-empty, obsolete, inaccurate, micro-boilerplate)? | [45] |
| J8 | Meta description quality | Does it summarise the whole page with useful facts, human-readable, not a keyword list? | [46] |
| J9 | Alt text quality | Does alt describe the image in context, without stuffing? | [47][1] |
| J10 | Mobile content parity | Is the mobile primary content equivalent (not intentionally thinner)? | [32] |
| J11 | Main content distinguishable / ad intrusiveness | Can a visitor easily tell main content from ads and boilerplate? Are ads excessive? | [42] |
| J12 | Interstitial necessity | Is this overlay legally required (age, cookie law) or promotional? Does it obscure the whole page? | [44] |
| J13 | Language/one-language-per-page | Is the page mixing languages, or only boilerplate translated? | [39][15] |
| J14 | Directory/URL descriptiveness | Are URLs descriptive words in the audience's language rather than IDs? | [1][18] |
| J15 | Blocking strategy fit | For each blocked section, is the right tool used (robots vs noindex vs password vs remove)? Is anything sensitive exposed (metadata in files)? | [35][36] |
| J16 | Indexing-risk explanation | For "Crawled – currently not indexed" style pages, is the likely cause quality/duplication rather than technical? (hands off to content agents) | [37][2] |
| J17 | Site-move plan quality | Is the URL mapping complete and one-to-one where content exists? | [38] |
| J18 | Prioritisation | Which defects affect pages that matter (traffic, revenue, backlinks) vs low-value pages? | (inference) |

---

## 4. Mapping to the 18 cards and modules

| Card / module | Guidelines to embed | What it misses today |
|---|---|---|
| **3 Technical SEO / GEO Hygiene** (main owner) | All of §2.3–2.16: status codes, redirect types and hops, soft 404, robots.txt semantics, sitemap limits, canonical rules and conflicts, URL hygiene, crawlable links, pagination, facets, JS rendering, mobile parity, robots meta/X-Robots-Tag, hreflang, HTTPS, CWV | robots.txt audit (C1–C6), sitemap audit (C7–C11, C66), host/protocol variant tests (C31), random-404 test (C23), canonical conflict matrix (C28–C30), X-Robots-Tag (C38), noindex+disallow (C6), raw-vs-rendered noindex (C39), 2 MB limit (C42), mobile parity (C54), hreflang code validation (C49), pagination/facets (C36–C37), Google-compatible robots matching (N1). Today it is mostly head-tag hygiene. |
| **2 Page Cannibalization Diagnostic** / **11 Keyword Cannibalisation & Consolidation** | Redirect > canonical > sitemap strength [16]; 301/308 only when permanent [21]; never redirect to irrelevant pages [24]; don't use noindex/robots/removal tool to pick canonicals [16]; update internal links to the survivor [16][38]; keep redirects ≥1 year [38]; don't canonicalize paginated pages to page 1 [27] | Check that merge plans validate the target is 200/indexable/self-canonical, that no chain is created (redirect directly to final), and that internal links and sitemap are updated. |
| **4 AI Answer Readiness (GEO)** | `nosnippet` and `max-snippet` also limit AI Overviews/AI Mode input [34]; Search-generative-AI site control [35]; robots per crawler [12]; content must be in rendered HTML [29]; `data-nosnippet` [34] | Flag pages with `nosnippet`/`max-snippet:0`/`data-nosnippet` on answer passages; Googlebot allow (not only AI bots) in robots with correct semantics (N1). |
| **5 Topic Cluster & Pillar Map** | ≥1 internal link per page [19]; internal link counts signal importance, link key pages from home [28]; descriptive anchors [19]; directory grouping for large sites [1]; Google infers structure from links, not URLs [28] | Real link-graph orphan detection (C12), click depth from home, anchors into pillars. |
| **10 Keyword-to-Page Mapping** | Owner URL must be 200, indexable, self-canonical, in sitemap, internally linked [4][16][19] | Indexability gate on every proposed owner URL. |
| **8 SERP Feature Opportunity** | Snippet controls [34][46]; title-link sources [45]; image indexability [47] | Check blocking rules (`nosnippet`, `max-image-preview`) before promising features. |
| **13 AI Answer Content Draft (GEO)** | Text not images; content visible without interaction; one language per page [6][31][39] | Draft output guidance: answer text in HTML, not in tabs loaded on click. |
| **14 Competitor Strategy Radar** | Site-move signals: mass 301s, new hreflang sets, robots changes, sitemap growth [38][12][14] | Watch competitor robots.txt / sitemap diffs. |
| **15 Content Decay & Refresh** | Freshness: update or remove [1]; `<lastmod>` only for significant changes [14]; obsolete dates in titles [45]; 404/410 removed pages, not soft 404 [24] | Remove-vs-refresh verdict with correct status code; lastmod truthfulness. |
| **16 Head-to-Head Gap** / **17 Content Brief** | Mobile parity, crawlable links, alt text, title/description rules [32][19][45][46][47] | Brief should include technical acceptance criteria (self-canonical, crawlable links, no JS-only content). |
| **12 Backlink Outreach** | Redirect old backlinked URLs [38]; external dead URLs (C70) | "Reclaim" list: backlinked URLs that 404 or chain. |
| **18 Executive Briefing** | Technical risk = indexability blockers, not cosmetic tags (inference) | Needs a single "indexability health" KPI (share of important URLs that are 200 + indexable + self-canonical + linked + in sitemap). |
| **1 E-E-A-T**, **6**, **7**, **9** | Little crawl-level content; E-E-A-T not a ranking factor per starter guide [1] | — |
| **SEO inventory** module | Head tags rules [16][34][40][45][46][47] | X-Robots-Tag, HTTP Link headers (canonical/hreflang), robots meta in body, `unavailable_after`, `data-nosnippet` validity, hreflang code validation, canonical-in-body/relative, meta keywords, fetch size. |
| **Content Scraper** | Rendering, interaction capture, duplicates [29][31][15] | Store raw HTML **and** rendered HTML per page with diffs; random-URL 404 probe; per-host robots/sitemap capture as artefacts. |
| **Monitoring** | Regressions in robots.txt, sitemaps, status, canonicals, noindex [12][14][33] | robots.txt and sitemap diffs; "noindex appeared on N pages"; 302 persisting; lastmod vs real change. |
| **Core Web Vitals** | Good thresholds [43]; page-level vs site-wide [42] | TTFB from crawl as crawl-capacity indicator [25]. |
| **Research (GSC)** | Page Indexing report reasons [37]; URL Inspection | Pull GSC Page Indexing / URL Inspection API to compare crawler predictions with Google's verdict. |

---

## 5. Proposed new modules, checks and cards/agents

| Priority | Name | What it produces | Data it needs | Why it matters |
|---|---|---|---|---|
| P1 | **Indexability Gate** (shared check used by every card) | Per URL: `indexable` yes/no with reason codes aligned to the Page Indexing report names (5xx, redirect, blocked by robots, noindex, soft 404, 401/403/404, alternate with canonical, duplicate…) | status, hops, robots verdict (Google semantics), robots meta/X-Robots-Tag, canonical, soft-404 flag | Every recommendation (keyword owner, merge target, GEO answer page) is worthless if the URL can't be indexed [4][37]. Speaks the same language as Search Console. |
| P1 | **robots.txt Auditor** | Per host: status, size, encoding, groups, unsupported lines, which important URLs/resources Googlebot can't fetch, noindex+disallow conflicts, diffs over time | robots body per protocol/host/port, URL list, resource list | Single biggest blast radius; current parser isn't Google-compatible (N1) [12]. |
| P1 | **Sitemap Auditor** | Limits, format, scope, URL status/indexability/canonical join, lastmod truthfulness, orphans in sitemap only, missing important pages | sitemaps, crawl, Monitoring diffs | Sitemaps are a canonical signal and discovery path [14][16]; dirty sitemaps are common. |
| P1 | **Canonical & Duplicate Resolver** | Clusters (from near-duplicate engine) × declared canonicals × redirects × sitemap × hreflang × internal links; conflicts and predicted Google choice | Content Scraper similarity + inventory + headers | Joins two things the app already has; directly feeds cards 2/11 [15][16][17]. |
| P1 | **Raw vs Rendered Diff** | Per page: text, links, title, canonical, robots meta, structured data present only after JS; content hidden behind interaction; bytes vs 2 MB limit | store raw HTML + rendered DOM | Google may skip rendering or render late; noindex in raw HTML blocks rendering [29][9]. |
| P2 | **Host & URL Normalisation Probe** | http/https, www/non-www, trailing slash, case, random-404, parameter stripping results per host | ~10 extra requests per host | Duplicate-host and soft-404 site-wide defects are cheap to find and high impact [16][18][24]. |
| P2 | **Redirect & Migration Auditor** (new card: "Site Migration / Redirect Map QA") | Old→new map validation: one hop, permanent type, relevant target (LLM), internal links updated, new self canonicals, hreflang updated, leftover noindex, backlinked URLs not redirected | old URL sources (previous scrape, GSC, Ahrefs), new crawl | Migrations are where traffic is lost; Google's checklist is concrete [38]. |
| P2 | **International / hreflang Auditor** (new card) | Cluster graph, invalid codes, missing returns, non-canonical targets, language mismatch, auto-redirect by locale, x-default | HTML/headers/sitemap hreflang, language detection, Accept-Language fetches | Many rules are deterministic and commonly broken [40][39][41]. |
| P2 | **Crawl Efficiency / Faceted Navigation** (new card for large sites) | Infinite spaces, parameter families, facet combos returning 200 with no results, pagination checks, sort/session params, crawl-waste share | URL frontier stats, page text, robots | For ecommerce clients crawl waste delays discovery [25][26][27]. |
| P2 | **Mobile Parity Check** | Diff of smartphone vs desktop fetch: text, headings, title, description, robots, structured data, images | second render with mobile UA/viewport | Mobile-first indexing uses only mobile content [32]. |
| P3 | **Interstitial & Ad Load detector** | Overlay coverage at load, consent redirects, ad density | rendered screenshot/DOM | Page experience self-assessment [42][44]. |
| P3 | **Server Health for Crawling** | TTFB distribution, 5xx/429/timeouts rate, compression, 304/ETag support | crawl timings, headers | Crawl capacity falls with latency and errors [25][10]. |
| P3 | **GSC Indexing Reconciliation** | Our predicted reason vs Google's Page Indexing / URL Inspection verdict per URL | GSC API (URL Inspection quota-limited) | Validates the crawler's model; finds "Crawled – currently not indexed" quality cases for content agents [37]. |

---

## 6. Agent design: "Technical SEO / Crawlability" specialist

### 6.1 System prompt essentials

- Role: technical SEO auditor reasoning like Googlebot's pipeline: **crawl → render → index → serve**. Every finding names the stage it breaks [2].
- Ground truth: only Google Search Central documentation (URLs in §1). Cite a URL for every rule. Never state folklore as Google policy (e.g. "Google honours crawl-delay", "rel=prev/next helps", "meta keywords", "title must be ≤60 chars" — Google states no length limit [45], ignores crawl-delay [12], no longer uses rel=next/prev [27], ignores meta keywords [1]).
- Separate **blockers** (page can't be indexed or Google picks the wrong URL) from **hygiene** (cosmetic) from **opportunities**. Rank by blast radius × importance of affected pages (traffic, backlinks, keyword ownership).
- Evidence rule: each finding lists affected URLs, the observed value (status, header, tag, robots line, hop chain), the scrape date, and whether it was seen in raw HTML, rendered HTML or HTTP headers.
- Honesty about limits: the app is not Googlebot; it crawls from its own IP, may be blocked or served differently; field data (CWV, GSC) beats lab predictions; "Crawled – currently not indexed" is usually quality, not technical [37]. Say "predicted" vs "confirmed by Search Console".
- Respect scope: content quality, E-E-A-T, spam and structured-data eligibility are handed to the other agents by name.
- Use the robots.txt semantics exactly: most specific UA group, longest path, least restrictive on tie, `*` and `$`, case-sensitive paths, 500 KiB, 4xx = allow all, 5xx = disallow all temporarily [12].
- Prescriptions must be concrete: exact robots line, exact redirect rule (from → to, 301), exact tag text, which method (redirect vs canonical vs noindex vs robots vs 404/410) and why per Google's ranking of methods [16][35].

### 6.2 Checklist (run in this order)

1. **Host level**: robots.txt per host/protocol/port (C1–C3); host/protocol/www/slash/case variants converge in one 301 hop to one canonical host (C31); HTTPS certificate and mixed content (C32); random URL returns 404 (C23); compression and conditional GET (C60–C61); TTFB/5xx/429 rate (C59).
2. **Discovery**: sitemaps found, valid, within limits, scoped, clean (C7–C11); orphans and click depth (C12); crawlable links only (C13–C14); pagination and load-more reachability (C37, C44); infinite spaces and parameters (C33–C36).
3. **Fetch**: status distribution (C19); redirect types, hops, loops, irrelevant targets, temporary-for-permanent (C20–C21, C24, J2); soft 404s (C22, J1); size limits (C42); network errors.
4. **Render**: raw vs rendered diff for text, links, title, canonical, robots (C39, C43); blocked resources (C5); state/permission/fragments dependence (C45–C46); lazy-loaded images and content (C44, C48); mobile parity (C54–C55, C68).
5. **Index controls**: robots meta/X-Robots-Tag including conflicts and noindex+disallow (C6, C38, C40); canonical presence, target health, conflicts across methods, JS changes (C25–C30); duplicate clusters (C30, J3–J4).
6. **International**: hreflang validity and reciprocity, canonical alignment, language detection, no locale auto-redirect (C49–C53).
7. **Serve/appearance basics**: titles, descriptions, images, snippet controls (C47, C62–C64, J7–J9); page experience: CWV field data, interstitials, ads (C57–C58, J11–J12).
8. **Reconcile** with GSC Page Indexing / URL Inspection where connected; flag disagreements.
9. **Prioritise**: P0 site-wide blockers (robots blocks all, noindex on templates, host not resolving, all pages soft 404) → P1 important-URL blockers → P2 signal conflicts/waste → P3 hygiene.

### 6.3 Output format

```
# Technical SEO / Crawlability Audit — <site> — <scrape date>
## Summary
- Indexability health: X% of important URLs are 200 + indexable + self-canonical + internally linked + in sitemap
- P0 blockers: n | P1: n | P2: n | P3: n
- Confirmed by Search Console: yes/no (which reports)
## Logic used
Pipeline stages checked, data sources (raw HTML, rendered DOM, headers, robots, sitemaps, GSC), known limits.
## Findings (one row per finding)
| ID | Priority | Stage (crawl/render/index/serve) | Rule (Google wording, short) | Source URL | Evidence (observed value) | Affected URLs (count + top 10) | Fix (exact change) | Verdict + reason | Confidence (confirmed/predicted) |
## Fix plan
Ordered list, grouped by owner (dev / CMS / content), with the exact robots lines, redirect map rows, tag text.
## Hand-offs
Items for Content, E-E-A-T, Structured-data, GEO agents.
```

Follows the analysts' client report style (Summary, Logic used, verdict + reason per row) **(inference: matching the existing report convention noted in project memory)**.
