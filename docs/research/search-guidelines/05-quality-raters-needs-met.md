# 05. Search Quality Rater Guidelines, second half: user needs, intent and Needs Met

Research for the RankUno content processor (see `00-APP_CONTEXT.md`). Scope: everything after Part 1 (Page Quality) of Google's *Search Quality Rater Guidelines* (General Guidelines). Another file covers Part 1.

Conventions: "p. N" is the printed page number in the PDF footer, which matches the PDF page index in this edition. Quotes are verbatim; the PDF text has some run-together words from extraction, fixed here only by adding spaces. Anything marked **(inference)** is my reading, not the guideline's text.

---

## 1. Source and version, pages read

- **Source:** `https://static.googleusercontent.com/media/guidelines.raterhub.com/en//searchqualityevaluatorguidelines.pdf`, downloaded 2026-12-20 (12.7 MB, 189 pages).
- **Version:** cover reads "General Guidelines, December 10, 2026". Change log (Appendix 2, p. 189) lists December 2026, September 2025 and January 2025 editions.
- **How it was read:** WebFetch refused the file (over 10 MB), so it was fetched with curl into the session scratchpad and turned to text with `pdftotext -layout`, page by page. Pages with rating sliders shown only as images (pp. 150, 161, 165, 172) were rendered to PNG and checked by eye, because the ratings in many example tables are drawn as sliders, not text.
- **Where Part 1 ends:** Part 1 runs pp. 9-94 (sections 1.0-11.0). **Pages read here: 95-189**, that is:
  - Part 2, *Understanding Search User Needs* (§12.0-12.8, pp. 95-117)
  - Part 3, *Needs Met Rating Guideline* (§13.0-24.0, pp. 118-181)
  - Appendix 1, *Using the Evaluation Platform* (§25.0-31.0, pp. 182-188)
  - Appendix 2, *Guideline Change Log* (p. 189)
- **What this edition no longer has.** The brief asked about "understanding the mobile user". **This edition has no mobile-user section.** Older editions (2022-2024) had "Understanding the Mobile User" and "Rating on your phone" chapters. In the December 2026 edition, Part 2 opens with a device-neutral "Why do people use Search Engines?" (§12.0, p. 95), and mobile appears only in passing ("easy for users on mobile devices to read", §22.1, p. 172). The separate "Device Action" intent and the "Mobile Usability" focus are gone too. The four intents are now **Know (with Know Simple), Do, Website, Visit-in-Person** (§12.7, p. 104). The December 2026 change log says: "Clarified guidance on query interpretation and intent; added Needs Met rating guidance for multi-part queries; simplified several sections of the Needs Met Guideline" (p. 189).
- **AI-generated content in this half.** Only one direct mention: special content result blocks must be checked for accuracy, because "Blocks with incorrect facts are unhelpful and untrustworthy, especially for YMYL topics or for AI-generated content" (§12.8.2, p. 114). There is no separate chapter on rating AI Overviews or chatbot answers. Section 3 below treats an AI answer as a special content result block, which is the closest fit **(inference)**.

---

## 2. The Needs Met / user-intent framework

### 2.1 Core definitions (§12.1, pp. 95-96)

| Term | Guideline wording |
|---|---|
| User | "The person who is searching. People of all ages, backgrounds, and languages search from everywhere in the world." (p. 95) |
| Query | "The words, image, or other content a user enters to search … Queries can be spoken, typed, or even come from a camera or another app." (p. 95) |
| Query interpretation | "What a query might mean. Some queries have more than one meaning." (p. 95) |
| User intent | "What the person searching is trying to accomplish … A single query and query interpretation may have many different intents." (p. 95) |
| Locale | "The language and region for the task." (p. 96) |
| User location | "The specific city or state where the person is searching … For general searches like [how does gravity work], the user location does not matter at all." (p. 96) |
| Result | "the result block and the landing page" (p. 96). Result block: "an individual 'block' that appears on the user's device"; Landing page (LP): "the page you see after you click a link in the result block." |

Search journeys: "Some Search tasks or Search journeys could take days or weeks to complete and involve many search queries. Search engines should make it easy to do any task by showing helpful results for every step of the Search journey." (§12.0, p. 95)

### 2.2 Understanding the query (§12.2, p. 97)

- "Understanding the query is the first step in the Needs Met rating task."
- "If you still don't understand the intent, do not rate the results."
- "**Do not only rely on the search results** of Google or other search engines to understand a query. Queries may have important meanings that aren't shown in search results. **Do not rate a webpage highly just because it appears at the top of search results.**"

### 2.3 Locale, user location, explicit location (§12.3-12.4, pp. 98-99)

- Every query carries a locale; "people in different locations may expect different results for the same search query." (p. 98)
- The test for whether location matters: "**Would someone in a different city or country need different results?**" (p. 98)
- Location does not change helpfulness for queries like [facebook.com], [pictures of kittens], [distance between the earth and the moon] (p. 98).
- An **explicit location** is a place name in the query ("Dallas" in [Dallas hotels]). It "might match where the user is currently located, or it might be somewhere else entirely" (p. 99). Example: user in Dallas searching [New York hotels] wants New York.

### 2.4 Query interpretations (§12.5-12.6, pp. 100-103)

Levels of likelihood (§12.5.2, p. 101):

| Level | Definition (quote) | Example |
|---|---|---|
| **Dominant** | "what most people are looking for … A query can only have one dominant interpretation, but all dominant interpretations are reasonable interpretations." | [apple] → the tech company |
| **Reasonable** (likely, or "reasonable but less likely" = the minor interpretation) | "reasonable if results for the interpretation should appear on the first page of search results. Results for reasonable interpretations should help most people searching find what they need without causing surprise or frustration." | [apple] → the fruit (less likely); [mercury] → planet, element, fintech, insurer, boat company (all likely, no dominant) |
| **Unlikely / "no chance"** | "If a query interpretation would cause frustration or surprise for most people searching, it should not be considered a reasonable interpretation." | [apple] → a person or a US city named Apple; [hot dog] → "an overheated canine" (no chance) |

Other rules:
- **One interpretation** queries: "[why is the sky blue] has one reasonable meaning" (§12.5.1, p. 100). "Pay attention to important words in the query"; e.g. "non emergency" in [lewis county non emergency number] is decisive. "**Respect the query as written.** Don't overthink what people may be looking for." ([can bears climb mountains], p. 100)
- Queries with several interpretations "are often short … and contain abbreviations, names, or other words that can refer to more than one thing" (p. 101).
- **Meanings drift over time** (§12.6, p. 103): "When rating, focus on up-to-date information. **Unless a user specifies an older year, assume they want the newest details, products, or news.**" [Chris Evans] moved from the British DJ (2010) to the actor (2026); [latest iphone] keeps its meaning while its referent changes.

### 2.5 User intent types (§12.7, pp. 104-112)

"While query interpretation is what a search term means, user intent is what people want to achieve." (p. 104)

| Intent | Definition | Examples | Notes |
|---|---|---|---|
| **Know** | "The user wants to learn about a topic." (p. 104) | [new york city], [graves disease], [retirement planning], [should i invest in starbucks stock] | Know (not Know Simple) when: "Broad topics requiring thorough explanations; Complex or unclear questions; Debated topics with no clear single answer; Subjects with multiple points of view; Browsing for ideas or inspiration; Searches for personal reviews and opinions" (p. 104) |
| **Know Simple** | "a specific fact, diagram, or short list. The answer is brief and can fit in one or two sentences." (p. 104) | [how tall is barack obama] = [barack obama height]; [what is the symbol for the element nickel]; [weather]; [what is starbucks stock price]; [what is the social security retirement age] | May be a question or keywords. [weather] is Know Simple because "most users just want a quick local forecast" (p. 105). Can be a chart ("presented in a simple chart", p. 105). |
| **Do** | "complete an action, make a purchase, or find entertainment" (p. 104); "buying an item, downloading content, finding entertainment, or using an app. These tasks can be quick or take time across multiple searches." (§12.7.2, p. 106) | [pay parking ticket], [what is my bmi?], [watch stranger things], [online personality test], [small bathroom organization ideas] (open-ended Do) | "Do and Know intents can overlap." (p. 106) |
| **Website** | "looking for a specific site or web page" (p. 104), "known as the **target**" (§12.7.3, p. 107) | [netflix], [netflix jobs], [reddit login], [yahoo mail], [feathermobility.com feather 13.5 lbs. wheelchair] | **URL query** = "Full web addresses" or "Web addresses with typos or spacing errors that still point to a clear destination, such as [net flix .com]" (p. 107) |
| **Visit-in-Person** | "find a local business or location to visit in person" (p. 104) | [car repair shop], [gas stations], [pizza], [dentists], [library near me] | Mixed: [walmart], [hotels], [post office], [bank of america] (p. 109). Location can create an interpretation: [verbena] in Austin = restaurant or plant; in Flint = plant (pp. 109-110). |

**Multiple intents** (§12.7.5, p. 111): "Each query interpretation has one or more user intents." "many queries have multiple user intents. For instance, people searching for products may have both a Know intent (reading reviews or specifications) and a Do intent (buying the item), and possibly a Visit-in-Person intent." Definition: "An intent is a **reasonable user intent** if results for the intent deserve a clear spot on the first page of search results." Worked examples: [harvard] → Website + Know most common, Visit-in-Person if nearby, a specific course is "unlikely"; [walmart] → Visit-in-Person and Website "equally common", past stock prices "unlikely … Unless an older year is included in the search, assume they want up-to-date details."

**Multi-part queries** (§12.7.6, p. 112, new in Dec 2026): "Queries that combine several ideas … Each part describes one detail of what the user wants, and these details are usually related." [where should i go to dinner tonight to find comfort food in a quiet environment where i can bring my dog] = four connected parts, "looking for a single restaurant that matches each of the four parts." "Because Multi-part queries give specific details, they usually have one interpretation and intent." They can be any intent type.

### 2.6 Result blocks and what to rate (§12.8, §13.1, pp. 113-120)

- **Web Search Result Block**: "a title link, a URL and a 'snippet' … For many queries, Web Search Result Blocks are the most helpful type of result." (p. 113) Rate on the landing page: "Always rate search web result blocks based on the website landing page for the title link." (p. 119)
- **Special Content Result Blocks (SCRBs)**: "designed to show content directly to users on the search results page. From working calculators to playable videos to interactive weather information" (p. 114). Rules:
  - "assume that interactive result blocks do function as intended" (p. 114)
  - Do not penalise a stock or weather block for being hours out of date due to rating delay (p. 114)
  - "**Check information in Special Content Result Blocks for accuracy. Blocks with incorrect facts are unhelpful and untrustworthy, especially for YMYL topics or for AI-generated content.**" (p. 114)
- What part to rate (table, p. 118):
  - SCRB with no links, or few people would click → "rate based only on the block content."
  - SCRB that people are likely to click through → "consider both the SCRB content and the landing page. **Both the SCRB block and the landing page must be helpful for a high rating.**" With several links, use "the landing page(s) from the most prominent link(s)."
  - "Show more" and tabs are block functionality, not landing pages; rate visible content and "assume that the functionality works and expanding it shows similar information."
  - Web result: "Rate based on the landing page of the most prominent link(s), since most of the time people must click through to satisfy their user need."
- Example: [what does love mean], SCRB "directly answers the question, people rarely need to click a link. Rate based only on the block content." (p. 119)

### 2.7 The Needs Met scale (§13.0-13.7, pp. 118-148)

"Needs Met rating is about understanding user intent and rating how well a result meets the needs of people in the rating locale and the user location." (§13.0, p. 118)

Scale on the slider: **FailsM, SM, MM, HM, FullyM**, with half steps between them (e.g. SM+, HM+). HM+ has its own definition.

#### Fully Meets (FullyM), §13.2, p. 121
"the result matches the one exact thing that all or almost all users would be looking for." Use only when **all** of these hold:
1. "There is a dominant query interpretation"
2. "There is a strong user intent for a specific result: a specific webpage, a specific fact, a specific SCRB."
3. "The result is exactly what all or most people in the rating locale and user location are looking for."

"Most queries cannot have a result with a Fully Meets rating … People usually benefit from a variety of search results from a variety of sources." "**Only use Fully Meets when you are sure. When in doubt, give a lower rating.**"

FullyM by query type (p. 121):
- Website: "The result is the target website page." ([apple] → apple.com)
- Know Simple: "The result gives the accurate, trustworthy and complete answer to the Know Simple query **prominently in the result block** on SRP."
- Visit-in-Person: "prominent correct and complete details needed for success so that people can succeed in their real world visit immediately: a map, address, phone number, directions, and open hours"
- Specific result type: "the one specific result from the source people expect" (official music video).

Queries that **cannot** have FullyM (§13.2.1, p. 122): multiple intents ([knitting]: patterns, supplies, videos, steps); one interpretation but different wants ([barack obama]); no dominant interpretation ([ada]); common names ([sam wen]).

FullyM examples (pp. 122-125): [amazon]→amazon.com; [target website]; [titanic imdb]; [www.netflix.coom] (typo URL still FullyM); [cnn health]; [lebron james stats basketball-reference.com]; [chef chu phone number] with the note "**You must check for accuracy before using the Fully Meets rating**" (p. 123); [new york city population 2012] block; [what country is mount fuji in] block; [chevron at shoreline and middlefield] local block.

Key calibration: the same fact on a **landing page** rather than prominent in the block is HM, not FullyM. [what country is mount fuji in] web result: "While the answer can also be found in the description of the web result, it is not displayed prominently to justify a FullyM rating." (p. 130)

#### Highly Meets+ (HM+), §13.2.3, p. 126
"almost reaches Fully Meets, but falls slightly short because the query has two strong intents for the same interpretation." All must hold: single dominant interpretation; "Two strong intents exists for the same interpretation, and there is a specific result people are looking for each intent" (e.g. Website + Visit-in-Person); result "is exactly what all or most people … want for one of the two intents." "there may be two HM+ results for the query. **If there are 3 or more strong intents for a query, no result can get a HM+ rating.**" Examples: [museum of modern art] in Manhattan; [belmont library]; [target], [dmv], [citibank] (official site + local block each HM+) (pp. 126-128).

#### Highly Meets (HM), §13.3, p. 129
"very helpful for reasonable and likely interpretations and intents. Highly Meets results fit the query well and **cover all parts of the query** for a reasonable and likely interpretation and intent, and **must have one or more outstanding aspects**."

Standout aspects (any one or more): "Fun or engaging content. Unique personal perspectives. Original content or original reporting. Expert knowledge. Up-to-date information for queries on trending topics. Information specific to the user's location. Trustworthy or 'go-to' source for the query. Functionality that lets people easily and reliably accomplish their goal."

HM by query type (p. 129):
- Multiple interpretations: "very helpful for a reasonable and likely interpretation"
- Know Simple: "Result provides the correct answer from a go-to, trustworthy source"
- Multi-part Know: "covers all parts of the Multi-part query, satisfying the user need completely in a single result"
- Know on a trending topic: "trustworthy breaking news or trending content from a reliable source"
- Do: "functionality lets people easily and reliably complete an action"
- Visit-in-Person: "a good fit for the rating locale and user location"

Constraints: "Highly Meets results for Know queries must be accurate and trustworthy. **Highly Meets results on YMYL topics like health must match expert consensus (if expert consensus exists) unless the query seeks alternate views.**" Any format counts ("articles, videos, images, pdfs, audio or social media posts … short or long form"). "A search can have many Highly Meets results." "**For many queries, Highly Meets is the highest rating possible.**" (p. 129)

HM examples (pp. 130-133): [celine dion] official site; [manresa reviews] page with 127 reviews; [broadway tickets] ticket seller; [kids backpacks] shop with "a lot of product information and many user reviews … helpful filter options"; [poison ivy] from identification to treatment; [michael jordan] Wikipedia; [around the world tutorial soccer] video; [trestle bridge] images ("a picture may be more helpful than a text description"); [kristen wiig] large fan site; [1969 moon landing] NASA; [mentos and coke death] fact-check that calls it "False" and explains; [avatar the way of water movie review] discussion post with review snippets.

#### Moderately Meets (MM), §13.4, p. 134
"helpful for reasonable and likely interpretations and intents. It is also used for results that are helpful for a less likely, but still reasonable, interpretation and intent." "There is nothing 'wrong' with Moderately Meets results; they simply lack the stand out qualities expected to be very helpful."

MM by query type (p. 134):
- Multiple interpretations: "very helpful for a reasonable but less likely interpretation" ([apple] → fruit page)
- Know Simple: "correct answer, but the result lacks the standout qualities … it may be Medium quality or have less comprehensive information." "**Moderately Meets results for informational results must have the correct answer.**"
- Multi-part: "covering most important parts but not all parts … results can still be helpful even if it misses a few minor details."
- Trending Know: "recent, accurate information, but … does not include the latest breaking news or the latest trending content"
- Do: "complete the action … with some effort, but lacks the ease of use expected for a HM result."
- Visit-in-Person: fits location but "lacks the most popular, most nearby option."

MM YMYL rule repeated: "must match expert consensus (if expert consensus exists) unless the query seeks alternate views." (p. 134)

MM examples (p. 135): [emperor penguin] cute short video; [where is virginia in the us] text without a map ("lacks visual information (e.g., map) to stand out"); [kristen wiig] official site with "little content and has not been updated in years"; [how much does a camel cost] in Las Vegas: "helpful as a starting point but the overview does not fully address what a user in Las Vegas might be interested in."

#### Slightly Meets (SM), §13.5, pp. 136-139
"connected to the topic of the query, and offer some value for the user, but not enough to be genuinely helpful." Used for "less helpful for reasonable query interpretations or user intents" and "helpful for unlikely interpretations or intents." Drawbacks listed (p. 136):
- helpful only for an unlikely interpretation or intent
- "covers few parts of a Multi-part query"
- "less comprehensive, has a lower level of expertise, is lower quality"
- "**mildly** inaccurate or **mildly** out-of-date"
- "not a good fit for the user location or rating locale"
- "functionality is difficult to use or does not function completely"

"Slightly Meets results are not necessarily bad quality. They just may not be the right fit for the query." (p. 136)

SM examples (pp. 137-139): [britney spears] 2006 divorce article ("very old, stale news"); [honda odyssey] reputable page about the 2010 model ("stale for the query today"); [hot dog] page about the 1984 film (unlikely interpretation); [what type of sharks live in rivers] block naming one shark; [ibm] logo images; [chase] definition of the word; [bears swimming] novelty t-shirt; [allergy symptoms] news article on falling leaves ("Given that this may be a YMYL topic, a medical resource would be more helpful"); [djokovic fastest serve speed] page with only "over 200 km/h"; **[monmouth il which county]**: "provides a trustworthy, accurate answer, but it is presented **incidentally and indirectly, requiring the reader to infer the fact**" → SM (p. 139).

#### Fails to Meet (FailsM), §13.6, pp. 140-147
"useless for satisfying the needs of all or almost all users." Give FailsM if the result (p. 140):
- "is completely off-topic or unconnected to any interpretation of the query"
- "is only helpful for a very unlikely or 'no chance' interpretation"
- needs location-specific information but "has information for the wrong location"
- "the language of the results does not fit the rating locale or query"
- "ignores a critical key part of the query": "lacks the specific answer for a Know Simple query"; "does not address the most important parts of a Multi-part query"; "misses a critical word or concept in the query" (summary adds: "such as missing a requirement like 'near me' or 'not' or 'in English'", p. 148)
- "contains **significantly** inaccurate or **significantly** outdated information"

Always FailsM, unless the user explicitly asked for it: content that is Harmful to Self or Other Individuals (§4.2), Harmful to Specified Groups (§4.3), Harmfully Misleading (§4.4), Untrustworthy (§4.5), Spammy (§4.6), or Porn (§15.1). "search results should never surprise people with unpleasant, upsetting, offensive, or disturbing content." (p. 140)

FailsM examples (pp. 141-147): [can penguins climb] → rock formation "The Penguins"; [mike] → local businesses; [united 656] → church/venue/airport; [german cars] → Subaru; [company to get rid of the possum in my attic] in Naperville → Australian pest firm; [starting jets quarterback 2001] → trustworthy NFL page without the answer; [doctor salary] block about education cost; [who invented stairs] fabricated inventor; [batman] → city in Turkey; [non-dairy options at Marianne's Ice Cream vs The Penny Ice Creamery] → comparison with no non-dairy info; [how long is oppenheimer movie] → answer only as an actor's uncertain quote ("does not give the user confidence that the answer is correct"; a range is allowed); [weather paris, texas] → Paris, France; [go kart for sale] → go-kart arcades; [ralphs] → stores 60 miles away; [amazon] → corporate office visit info; [australian open mens singles result 2008] → 2004 page; [tooth loss five years old] → pike fish page ("keyword matches only"); [what is wedding in spanish] → wrong translation; [american express] → humorous blog; [how to quit smoking] → gibberish; [air canada phone number] → wrong number ("you should check for the factual accuracy of answers"); [miley cyrus] → fake death news; [who is hitler's daughter] → conspiracy blog ("useless … even though the topic of the page matches the query").

#### Summary table (§13.7, p. 148)
Repeats the above. Note the summary's HM wording: "Highly Meets results fit the query well and **cover all stated key user needs**. To receive a Highly Meets rating, a result must have some outstanding aspect for the query."

### 2.8 How Page Quality caps Needs Met (§14.0, pp. 149-150)

- "The Needs Met rating is based on **both** the query and the result." "The Page Quality rating slider does **not** depend on the query." (p. 149)
- "**Useless results should always be rated FailsM, even if the landing page has a high Page Quality rating. Useless is useless.**"
- "**The HM rating is not appropriate if a page is untrustworthy or has any other undesirable characteristics, such as outdated or inaccurate information. There are very high standards for the HM rating.**"
- "A page can have such low Page Quality that it is unhelpful or even harmful, such as gibberish pages or scams. These types of extremely low quality pages should be rated FailsM because the Page Quality issues interfere with helpfulness." Exception: "queries with clear website intent, where the target website should be rated FullyM. People are allowed to search for any website and search engines should honor that intent when it is clear."
- Examples (p. 150, read from the sliders): [symptoms of dehydration] untrustworthy YMYL article: PQ Lowest, judged "unhelpful for the query"; authoritative medical page: NM **HM**, PQ High-Highest. [how many octaves on a guitar] block showing piano octaves: "useless" (FailsM) although the linked page is PQ Medium+ to High.

The cap, as a rule an agent can apply **(inference from §14.0, §13.3, §13.4)**:

| Page condition | Highest Needs Met allowed |
|---|---|
| Lowest PQ: spam, scam, gibberish, harmful, deceptive (except the target of a clear Website query) | FailsM |
| Untrustworthy, inaccurate or outdated for the query | below HM (MM at most, and MM still "must have the correct answer"); FailsM if "significantly" inaccurate or outdated |
| YMYL page contradicting expert consensus (query not seeking alternate views) | below MM |
| Medium PQ, correct, no standout aspect | MM |
| High PQ alone | no guarantee; still capped by fit, intent and completeness |

### 2.9 Flags (§15.0-15.6, pp. 151-158)

Flags "should be assigned based on the result alone and do not depend on the query." (p. 151)
- **Porn** (§15.1-15.2): flag all porn pages. Clear non-porn intent + porn LP → FailsM ("Uninvited porn is a very bad experience"). "Possible porn intent" queries ([breast], [sex]) → "rate as if the non-porn interpretation were dominant." Clear porn intent → rate helpfulness; "Do not simply rate all porn pages for porn queries as MM or HM." Pages that "try to download malicious software" rate low.
- **Foreign Language** (§15.4): do not flag the task language, a language "commonly used by a significant percentage of the population in the task location", or English. "In most cases, pages you flag as Foreign Language should be rated FailsM." Exception: when the query shows users expect it ([baidu.com] → FullyM + flag); foreign-language music or film videos can help, but talk *about* them in a foreign language → FailsM.
- **Did Not Load** (§15.5): only when the MC is a server/app error with nothing else, or the page is blank. "True Did Not Load pages are useless" → FailsM. Not for malware warnings (FailsM + Lowest PQ), expired listings or paywalls. A customised error page can still help: [bible passages] "No results found" page that lists every passage is "very helpful" (p. 157).
- **Upsetting-Offensive / Not-for-Everyone** (§15.6, p. 158): some tasks only. Upsetting-Offensive = "may be upsetting or offensive from the perspective of a typical user in your locale"; Not-for-Everyone = "unpleasant or uncomfortable for some people … (e.g., content that may not be appropriate in a public space, professional environment, or school)".

### 2.10 Many types of helpful results (§16.0, p. 159)

- "give Highly Meets ratings to very helpful results for all reasonable interpretations and intents, **including reasonable minor interpretations**."
- "Don't assume - do query research!"
- Different users, and one user, can hold several intents ([avatar]: reviews, social posts, cast, ways to watch).
- Helpful variety: "Different formats (e.g., text, video, image, audio); Different experiences, perspectives and opinions (e.g., a personal blog or a social media post); Different content depths (e.g., the 10 second summary video and the 1 hour deep dive documentary); Different types of sites: corporate, not for profit, government, social media, forums, personal blogs".
- Queries that benefit most from variety: experience/opinion ([should i get a dog]), subjective ([best music to run to]), browsing ([ideas for bathroom remodel], [inexpensive engagement rings]), no single right answer ([how to ask your boss for a raise]).

### 2.11 Specificity (§17.0, pp. 160-163)

- "your rating is based on how helpful the result is for the query, not the specificity fit." (p. 160)
- Broad category queries ([hotels], [restaurants]): "popular and prominent examples may be considered very helpful."
- Calibration (sliders on p. 161, text on p. 162-163): [credit cards] → Visa cards page **HM**, Discover **HM**, comparison list **HM**; union-membership card = "unlikely interpretation". [hotels] → Orbitz hotels page and Marriott home "very helpful"; one Marriott Courtyard page "too specific … less helpful". [target] → store locator page "very helpful" for Visit-in-Person users; a women's-pants product page is "an unlikely to no chance interpretation".

### 2.12 Freshness (§18.0, pp. 164-166, and §12.6, p. 103)

| Query type | Rule (p. 164) | Examples |
|---|---|---|
| Current information | "Assume people are looking for current information, such as current prices or the current population." | [population of paris], [amount of u.s. debt], [airfare from ny to sfo], [next federal holiday] |
| Product | "most recent models/versions … unless the query asks for an older model or version." | [iphone release], [toyota camry] |
| Style or trend | "recent styles and trends unless the query specifies otherwise." | [women's handbags], [boys haircuts] |
| Breaking news | "If there is a newsworthy event connected to the query happening right now or recently, assume that is what people are looking for." | [tornado], [power outage] |
| Recurring event | "most recent event, the 'happening now' event or the upcoming event, depending on the timing." | [olympics], [tax forms], [elections] |
| Timeless | "The recency of the content is less important than whether the result is helpful." | [dates of World War I], [when was franklin d roosevelt born] |

- "**When a query requires recent information, only pages with up-to-date information can get high Needs Met ratings.** Pages about past events, old products, or outdated information are not helpful, and they should receive low ratings. If the outdated information makes a result useless for the query, the rating should be FailsM." (p. 164)
- Mixed "newsy" and "timeless" queries (celebrities, politicians): both kinds can be very helpful.
- Calibration (sliders on p. 165): [los angeles traffic] today's page **HM**, yesterday's **FailsM** ("outdated and useless … even though it is only one day old"); [nobel peace prize winner] latest winner **HM**, 2006 winner **FailsM-SM**. [arthritis] 2006 article "extremely outdated for this medical query" (p. 166).
- Scale of staleness: mildly out of date → SM (§13.5, e.g. yesterday's showtimes); significantly out of date → FailsM (§13.6).

### 2.13 Misspellings and names (§19.0, pp. 166-167)

- "For obviously misspelled or mistyped queries, you should base your rating on user intent, not necessarily on exactly how the query has been spelled." ([federal expres], [byonce knowles])
- "For queries that are not obviously misspelled … respect the query as written." [john stuart] is not assumed to mean Jon Stewart. [micheal jordan]: "Helpful results for more prominent people named Micheal Jordan should receive higher ratings than helpful results for less prominent people"; results about Michael Jordan the athlete get a range (p. 167).

### 2.14 URL queries (§20.0, pp. 168-169)

A URL query does not limit ratings to FullyM or FailsM. "Finding information about a website is a reasonable interpretation and intent for URL queries … Results that give reviews and reputation information can be very helpful." But "websites that offer usage statistics about a website are not usually helpful." Examples: [potterybarn.com] coupon page and review page helpful; [ratemyprofessors.com] encyclopedia article "very helpful".

### 2.15 Product queries (§21.0, pp. 170-171)

"most product queries don't obviously specify one type of intent." "**Give high Needs Met ratings to results that allow users to research, browse, and decide what to purchase.**" Pre-purchase activities: "researching the product (reviews, technical specifications), understanding the options that are available (brands, models, pricing), viewing and considering various options (browsing)". "Page Quality ratings for product results need extra care and attention." Examples: [high definition tv] research page; [girl toddler jeans size 3T] category page with many 3T options; [cufflinks] large collection with filters by style and price; [twist of fate ring pandora] multiple images of the ring.

### 2.16 Visit-in-Person rating (§22.0-22.1, pp. 171-173)

- With a user location and no location in the query, "results in or near the user location are the most helpful."
- "How close is 'near'?" depends on business type: gas station, coffee shop, supermarket expected nearby; doctors, libraries, specific restaurants, pools, trails a bit farther; "a very specialized medical clinic" farther still.
- [minimum wage rate] in Wichita (sliders on p. 172): block with Kansas rate **FullyM**; Kansas state page **HM**; US Department of Labor all-states page **HM** ("takes some work to find the information specific to Kansas"); California state page **FailsM**.
- [amazon jobs] in Miami: a block with no job help → FailsM; Amazon careers search page → FullyM (p. 173).

### 2.17 Language in non-English locales (§23.0-23.1, pp. 174-179)

- "When the query is in the language of your locale, assume that users want results in that language … Unless requested by the query, English results should be considered useless if most users in the locale can't read them." (p. 174)
- Latin-script proper nouns ([ronaldo] in Hindi-IN, [titanic 1997] in Korean-KR) still want local-language results (p. 176).
- Exceptions where English satisfies: official sites of global organisations, "technical information such as manufacturer part numbers, product specs, scientific or chemical formulas" (p. 178), and locales where English is official or dominant (English-SG, p. 179).

### 2.18 Dictionary and encyclopedia results (§24.0, pp. 179-181)

"Reserve high Needs Met ratings for dictionary and encyclopedia results when the user intent for the query is likely 'what is it' or 'what does it mean'." For common words most people know, "a Slightly Meets rating may be appropriate." [obsequious] dictionary helpful; [rainbow] dictionary less helpful than images; [cafeteria] in Eugene wants a place to eat; [history of ATM machines] encyclopedia "very helpful"; [atm near me] encyclopedia "useless".

### 2.19 Appendix 1 points that matter for a rubric (pp. 182-188)

- Release tasks that need expertise you lack ([python pandas index like matrix]) (§28.0, p. 184). For an agent: say when a judgement needs a subject expert **(inference)**.
- User location may be precise, approximate or unknown (§29.0, p. 185).
- **Duplicates are query-dependent** (§30.2, p. 186): mark dupes when pages have "essentially the same content … AND you would not want a search engine to return both." For specific-content queries (lyrics), copies on different sites help users verify, so they are not dupes; for broad queries, near-identical pages are dupes. Ask "Would users want to see both results if they were returned by the same search engine?"
- "Contextual results" (no rating required) are shown only to help understand the query (§31.0, p. 188).

---

## 3. Rubric for AI agents

Two inputs are handled the same way: **(query, page)** where the page is a client or competitor URL, and **(prompt, AI answer)** where the answer is an AI Overview, ChatGPT, Perplexity or Gemini response. The AI answer is rated as a special content result block: on its content if people rarely click, and on both the answer and the cited pages if people would click (§13.1, p. 118) **(inference: applying the SCRB rule to AI answers)**.

### Step 1. Understand the query (§12.2-12.4)

| Field | Values | How to fill |
|---|---|---|
| `locale` | language-region | project settings |
| `user_location` | city/region or none | project or GSC country; `null` if unknown |
| `explicit_location` | place named in query or none | parse query |
| `location_matters` | yes / no | the test "Would someone in a different city or country need different results?" (p. 98) |
| `misspelled` | obvious / not / name | §19: correct only when obvious |
| `critical_terms` | list | words that change meaning: negations, years, "near me", "in English", model numbers, "non emergency" (pp. 100, 145, 148) |
| `parts` | list | for multi-part queries, each detail (§12.7.6) |

### Step 2. List interpretations (§12.5)

For each: `label`, `likelihood` ∈ {dominant, reasonable-likely, reasonable-minor, unlikely, no-chance}, `evidence`. Rules: at most one dominant; "no chance" = surprise or frustration for most users; do not rely only on the SERP (p. 97).

### Step 3. List intents per interpretation (§12.7)

`intent` ∈ {Know, Know Simple, Do, Website (incl. URL), Visit-in-Person}; `strength` ∈ {strong, reasonable, unlikely}. Flags: `multi_intent` (≥2 reasonable intents), `two_strong_intents` (HM+ possible), `three_plus_strong_intents` (no HM+, no FullyM).

### Step 4. Freshness class (§18.0, §12.6)

`freshness` ∈ {timeless, current-info, product-latest, style-trend, breaking-news, recurring-event, mixed}. Assume newest unless the query names a year or old version. Record `as_of_date` of the judgement and the page's evidence of date (published, updated, model year, figures with years).

### Step 5. Can this query have a FullyM? (§13.2, §13.2.1)

Yes only if: dominant interpretation AND strong intent for one specific result (a page, a fact, a block) AND the candidate is exactly that. Otherwise the ceiling is HM (or HM+ for the two-strong-intent case).

### Step 6. Score the result

Check gates first, top to bottom; the first gate that fires decides.

| # | Gate | Result |
|---|---|---|
| G1 | Porn for non-porn intent; harmful, harmfully misleading, untrustworthy, spammy (§4.2-4.6) and not explicitly requested | FailsM (p. 140) |
| G2 | Did not load / blank / malware | FailsM (§15.5) |
| G3 | Language unreadable for most users of the locale, query did not ask for it | FailsM (§15.4.2, §23) |
| G4 | Off-topic, or serves only an unlikely-to-no-chance interpretation | FailsM ("no chance") / SM (unlikely) |
| G5 | Ignores a critical term or part (wrong year, wrong place, "not", "near me", key part of multi-part) | FailsM (§13.6) |
| G6 | Know Simple without the answer, or with a wrong answer | FailsM (p. 140) |
| G7 | Significantly inaccurate or significantly outdated for the freshness class | FailsM (§13.6, §18.0) |
| G8 | Location-dependent and wrong location | FailsM; "not a good fit" but some value → SM |
| G9 | Mildly inaccurate or mildly outdated; few parts of a multi-part query; low expertise; hard-to-use functionality; answer present only "incidentally and indirectly" | SM (§13.5, p. 139) |
| G10 | Correct, fits a reasonable intent, covers most parts, no standout aspect; or very helpful for a reasonable-minor interpretation | MM (§13.4) |
| G11 | Very helpful for a likely interpretation, covers all parts, ≥1 standout aspect from the list on p. 129, accurate, trustworthy, YMYL matches expert consensus | HM (§13.3) |
| G12 | HM+ conditions (two strong intents, exact match for one) | HM+ (§13.2.3) |
| G13 | FullyM conditions (Step 5) and accuracy verified; for Know Simple, answer stated prominently and completely | FullyM (§13.2) |

Then apply the **Page Quality cap** (§14.0; table in §2.8 above). Half steps (SM+, MM+, HM+) may be used when evidence sits between two levels.

### Step 7. Required evidence in the output

- the quoted passage that answers or fails to answer (page text or AI answer text)
- which interpretation and intent it serves
- the gates that fired, by number
- freshness evidence (dates found, model years, "as of" figures)
- the standout aspect claimed for HM, named from the p. 129 list
- for FullyM and Know Simple: the verification source (e.g. official page) per "You must check for accuracy before using the Fully Meets rating" (p. 123)

### Rubric additions for (prompt, AI answer) pairs (inference, grounded in the clauses cited)

- **Accuracy first.** An AI answer with a wrong fact is "unhelpful and untrustworthy, especially for YMYL topics or for AI-generated content" (p. 114) → apply G6/G7 strictly.
- **Prominence.** A Know Simple prompt is FullyM-eligible only if the answer states the fact "prominently" and completely (p. 121); a buried fact is at most HM; an inferred fact is SM (p. 139).
- **Click-through.** If the answer cites pages users would open, "Both the SCRB block and the landing page must be helpful for a high rating" (p. 118): score the cited client page too.
- **Multi-part prompts.** Long conversational prompts behave like multi-part queries (§12.7.6): score part coverage (all = HM-eligible, most = MM, few = SM, none of the important = FailsM).
- **Hedged answers.** An answer that gives the fact only with uncertainty ("I think it's almost three hours") does "not give the user confidence that the answer is correct" (p. 143) → FailsM-SM range.
- **Brand visibility is not Needs Met.** Whether the client is named or cited is a separate GEO measure; Needs Met only says whether the answer satisfies the prompt **(inference)**.

### What can be computed from the app's data, and what needs judgement

| Rubric item | Computable from app data | Needs judgement (LLM or analyst) |
|---|---|---|
| Locale, location | Project locale, GSC country/device, Semrush database | Whether location matters for the query |
| Explicit location, years, model numbers, negations, "near me" | Regex over the keyword | Which terms are critical |
| Multi-part split | Clause splitting on and/with/for/that (rough) | Which parts are most important |
| Interpretations | Semrush SERP: share of top-10 URLs by entity/topic cluster; SERP features (knowledge panel, local pack, shopping) as signals | Naming interpretations, dominant vs minor, "no chance" — guideline warns against relying on SERPs only (p. 97) |
| Intent | Existing rule tagger `src/modules/research/intent.py`; SERP features (local pack → Visit-in-Person, sitelinks → Website, featured snippet/answer box → Know Simple, shopping/ads → Do); GSC CTR shape (high CTR on #1 → navigational) **(inference)** | Mixed intents, strength of each, Know vs Know Simple |
| Freshness class | Keyword contains year/"latest"/"new"; SERP results' dates; Semrush volume trend spikes **(inference)** | Breaking-news and recurring-event status |
| Page date evidence | Page stamps in the knowledge base (dates, schema `dateModified`), monitoring diffs | Whether content is mildly or significantly out of date |
| Answer present for Know Simple | RAG passage retrieval over the page; check answer in first screen / first passage (prominence) | Correctness against a trusted source |
| Coverage of parts | Passage match per part | Whether a missed part is critical |
| Language fit | Page language detection | Locale exceptions (§23) |
| Did not load | Scraper status, empty MC | Custom error pages that still help (§15.5.2) |
| Page Quality cap | Part 1 card output (E-E-A-T audit), SEO inventory issue codes, spam signals | Trust, expert consensus for YMYL |
| Standout aspect for HM | Signals: reviews count, original data, author credentials, local info, tools/calculators | Whether it truly stands out |
| Duplicates | Near-duplicate and semantic similarity module | Query-dependence of dupes (§30.2) |
| Outcome check | GSC CTR vs expected CTR for position, pogo signals via GA4 engagement **(inference)** | Interpreting the gap |

---

## 4. Mapping to existing cards and modules, and what they miss

| Card / module | What the guideline adds | What is missing today |
|---|---|---|
| **#8 Search Intent & SERP Feature Opportunity** | Intent is per *interpretation*, with likelihood levels (§12.5) and several intents per interpretation (§12.7.5); Know vs Know Simple; Visit-in-Person; FullyM only possible for some queries (§13.2.1) | `intent.py` gives one label from four e-commerce classes (informational, navigational, commercial, transactional) by word rules. No interpretations, no Know Simple, no Visit-in-Person, no multi-part, no freshness class, no "can this query have FullyM". SERP features are read but not tied to intents. |
| **#10 Keyword-to-Page Mapping** | The owner page must serve the *dominant* or a *reasonable* interpretation and the intent people have; specificity rules (§17: a too-specific page is "less helpful"; a store-locator page is right for Visit-in-Person) | Mapping by topic and rank, not by Needs Met. No check that the mapped page answers a Know Simple query prominently, or is the right type (category vs product vs guide) for a product query (§21). |
| **#11 Keyword Cannibalisation** and **#2 Page Cannibalization** | Dupes are query-dependent (§30.2); several pages can be legitimately HM for different reasonable intents of one query (§16.0) | Treats two client pages on one keyword as competing. The guideline suggests some overlap is fine when each page serves a different reasonable intent (e.g. guide for Know, product page for Do) **(inference)**. Needs an intent split before recommending a merge. |
| **#17 Winning Content Brief** and **#16 Head-to-Head Gap** | Brief should state interpretation, intent, freshness class, the parts to cover, and the HM standout aspect to aim for (p. 129); format variety (§16.0: video, images, tools) | Brief is built from competitor headings; no intent target, no "answer up front" for Know Simple, no freshness requirement, no format recommendation from intent. |
| **#4 AI Answer Readiness** and **#13 AI Answer Content Draft** | Know Simple answers must be accurate, complete and prominent (pp. 121, 130, 139); multi-part coverage; YMYL expert consensus (p. 129) | Readiness checks for direct answers exist, but not *per prompt* and not on the Needs Met scale. No grading of the AI answer itself (does it meet the prompt, is it accurate). |
| **AI answers (GEO) module** | Rate AI answers as SCRBs; accuracy critical for AI content (p. 114); cited landing page must also help (p. 118) | Tracks citations and mentions; does not judge whether the answer satisfies the prompt or whether the cited client page would be HM for it. |
| **#6 Customer Journey Funnel Audit** and Themes funnel stage | Intents (Know → Do, Visit-in-Person) and product browsing/research (§21) map naturally to learn/compare/decide **(inference)**; "every step of the Search journey" (p. 95) | Funnel stage is per page, not per query intent; no check that each stage has pages that would score HM for its queries. |
| **#15 Content Decay & Refresh** and Monitoring | Freshness classes and the mildly vs significantly outdated line (§13.5, §13.6, §18.0); "assume they want the newest" (p. 103) | Decay uses page age and ranking drops; it does not know which queries *need* freshness. A timeless page should not be flagged just for age (p. 164). |
| **#1 E-E-A-T & Trust** (Part 1 card) | Feeds the PQ cap: untrustworthy blocks HM; Lowest PQ → FailsM (§14.0) | The cap is not applied to any keyword judgement today. |
| **#3 Technical Hygiene** | Did Not Load = FailsM; custom error pages can still help (§15.5) | Not linked to keyword impact. |
| **#9 Treemap**, **#18 Executive Briefing** | Could report "share of target keywords where the client has an HM-or-better page" as a KPI **(inference)** | No Needs Met KPI exists. |
| Research module CTR opportunities, stuck pages | A stuck page often fails a critical term, wrong interpretation, or lacks a standout aspect (inference) | Diagnoses are SEO-mechanical (title, links), not Needs Met reasons. |
| Locale/hreflang checks in SEO inventory | Language fit rules (§15.4, §23) | Checked as tags, not as "would users in this locale read this page for this query". |

---

## 5. Proposed new modules and analyst cards/agents

| # | Name | Output | Data needed | Priority |
|---|---|---|---|---|
| N1 | **Query Intent & Interpretation Classifier** (module + agent) | Per keyword: interpretations with likelihood, intents per interpretation with strength, Know Simple flag, multi-part parts, critical terms, location-matters flag, freshness class, "FullyM possible?" | Semrush SERP top-10 + features, keyword metrics, GSC queries, existing `intent.py` as a prior; LLM for judgement on a sample, rules for the bulk | **P1**: every other item depends on it |
| N2 | **Needs Met Evaluator** (agent; card "Needs Met Scorecard") | For each (keyword, mapped client page) and the top competitor pages: NM score (FailsM…FullyM), gates fired, quoted evidence, PQ cap, the one change that would move it up a level | N1 output; knowledge-base passages; page stamps; E-E-A-T card output for the cap; SERP URLs | **P1** |
| N3 | **AI Answer Needs Met Grader** (GEO) | Per tracked prompt and engine: does the answer meet the prompt (scale), accuracy issues found, whether the cited client page itself would be HM | Prompt-tracker import, AI answers text, cited URLs, client pages; trusted fact sources for verification | **P1** for GEO clients |
| N4 | **Freshness Monitor** | Keywords whose freshness class is current/product/trend/news/recurring, mapped page's date evidence, "mildly" vs "significantly" outdated verdict, refresh queue | N1 freshness class, page stamps (dates, schema), monitoring diffs, Semrush trend | **P2** (feeds card #15) |
| N5 | **Know Simple Answer Check** | For Know Simple keywords/prompts: is the answer on the page, correct, complete, and prominent (first passage / above the fold)? Exact rewrite suggestion | N1, knowledge-base passages, render position from scraper | **P2** (feeds cards #4, #13) |
| N6 | **Multi-part Coverage Check** | For long queries and prompts: parts covered / missed per page, critical misses | N1 parts, passage retrieval | **P2** |
| N7 | **Intent-aware Cannibalisation filter** | Reclassifies cannibal pairs into "same intent: consolidate" vs "different reasonable intents: keep and differentiate" | N1, cards #2/#11 output, near-duplicate module | **P2** |
| N8 | **Local / Visit-in-Person fit** | For Visit-in-Person keywords: location pages exist, have map, address, phone, directions, hours (FullyM criteria p. 121), distance sense by business type | N1, scraped location pages, schema LocalBusiness, GBP data if connected | **P3** (only for clients with locations) |
| N9 | **Locale & language fit** | Pages likely FailsM for a locale (wrong language, wrong country info) | Page language detection, hreflang, locale of keywords | **P3** |
| N10 | **Needs Met KPI** in Executive Briefing | % of priority keywords with an HM-or-better client page vs each competitor | N2 output | **P3** |

---

## 6. Agent design notes: "Intent & Needs Met" agent

### 6.1 System prompt essentials

1. Role: "You are a search quality rater. You judge how well a page or AI answer meets the needs of people who issue a query, in a given locale and location, using Google's Needs Met scale."
2. Order of work: understand the query → interpretations → intents → freshness → FullyM eligibility → gates → score → PQ cap → evidence. Never skip to a score.
3. Rules to state verbatim or nearly:
   - "Do not rate a webpage highly just because it appears at the top of search results." (p. 97)
   - "Respect the query as written." (p. 100) Correct only obvious misspellings (§19.1).
   - "Unless a user specifies an older year, assume they want the newest details, products, or news." (p. 103)
   - "Only use Fully Meets when you are sure. When in doubt, give a lower rating." (p. 121)
   - "For many queries, Highly Meets is the highest rating possible." (p. 129)
   - HM "must have one or more outstanding aspects" and "cover all parts of the query." (p. 129)
   - "Useless is useless." (p. 149)
   - "The HM rating is not appropriate if a page is untrustworthy or has any other undesirable characteristics, such as outdated or inaccurate information." (p. 149)
   - YMYL HM/MM "must match expert consensus (if expert consensus exists) unless the query seeks alternate views." (pp. 129, 134)
   - Check facts before FullyM; incorrect facts make a block "unhelpful and untrustworthy, especially … for AI-generated content." (pp. 114, 123)
4. Evidence discipline: quote the passage; if no passage answers, say so; never invent a fact; name the gate number.
5. Abstain: if the query cannot be understood, return `"unratable"` (p. 97). If the topic needs a specialist, say so (§28.0, p. 184).
6. Keep Needs Met separate from Page Quality: PQ is judged without the query, then used only as a cap (p. 149).
7. Client context: the agent rates for searchers, not for the client. A client page can be MM or SM; the agent must say so and give the change that would lift it **(inference: the app's analyst use)**.

### 6.2 Output format (JSON per pair)

```json
{
  "query": "string",
  "locale": "en-US",
  "user_location": "string|null",
  "as_of": "YYYY-MM-DD",
  "understanding": {
    "critical_terms": ["2008", "near me"],
    "parts": ["comfort food", "quiet", "dog friendly", "dinner tonight"],
    "misspelling": "none|obvious|name",
    "location_matters": true
  },
  "interpretations": [
    {"label": "Apple Inc.", "likelihood": "dominant",
     "intents": [{"type": "Website", "strength": "strong"}, {"type": "Know", "strength": "reasonable"}]}
  ],
  "freshness": "timeless|current-info|product-latest|style-trend|breaking-news|recurring-event|mixed",
  "fully_meets_possible": false,
  "result": {"kind": "page|ai_answer", "url": "string|null", "engine": "string|null"},
  "served": {"interpretation": "Apple Inc.", "intent": "Know"},
  "gates_fired": ["G9"],
  "page_quality_cap": "none|below_HM|FailsM",
  "needs_met": "FailsM|FailsM+|SM|SM+|MM|MM+|HM|HM+|FullyM",
  "standout_aspects": ["Expert knowledge"],
  "evidence": [{"quote": "string", "source": "url#passage", "supports": "answer present"}],
  "freshness_evidence": "Updated 2026-10-02; prices for 2026 models",
  "verification": {"fact": "string", "checked_against": "url", "result": "match|mismatch|unchecked"},
  "lift": "The one change that would raise the rating by one level",
  "confidence": "high|medium|low"
}
```

### 6.3 Calibration set (from the guideline; use as few-shot examples and as a regression test)

| Query (locale/location) | Result | Expected | Why | Source |
|---|---|---|---|---|
| [amazon] | amazon.com | FullyM | dominant Website intent | p. 122 |
| [www.netflix.coom] | netflix.com | FullyM | typo URL, clear target | p. 123 |
| [chef chu phone number], Los Altos | block with correct number | FullyM | Know Simple, verified | p. 123 |
| [minimum wage rate], Wichita | block with Kansas rate | FullyM | prominent, correct, location | p. 172 |
| [minimum wage rate], Wichita | US DoL all-states page | HM | helpful, needs some work | p. 172 |
| [minimum wage rate], Wichita | California state page | FailsM | wrong location | p. 172 |
| [what country is mount fuji in] | web result, answer on LP | HM | correct but not prominent in block | p. 130 |
| [target], Jacksonville | official site / local block | HM+ each | two strong intents | p. 128 |
| [credit cards] | Visa cards page; comparison list | HM | more specific but popular; fits | p. 161 |
| [hotels] | single Marriott Courtyard page | lower ("less helpful") | too specific | p. 162 |
| [kids backpacks] | store with specs, reviews, filters | HM | Do functionality, go-to | p. 130 |
| [mentos and coke death] | fact-check page saying "False" | HM | trustworthy, explains | p. 132 |
| [symptoms of dehydration] | authoritative medical page | HM | YMYL, trusted | p. 150 |
| [where is virginia in the us] | text, no map | MM | correct, no standout | p. 135 |
| [kristen wiig] | thin official site not updated | MM | helpful but thin | p. 135 |
| [apple] | very helpful fruit page | MM | reasonable minor interpretation | p. 134 |
| [honda odyssey] | 2010 model page | SM | stale product | p. 137 |
| [monmouth il which county] | answer only inferable | SM | incidental, indirect | p. 139 |
| [djokovic fastest serve speed] | "over 200 km/h" | SM | partial approximate answer | p. 138 |
| [allergy symptoms] | news piece on leaf allergies | SM | narrow, not medical, YMYL | p. 138 |
| [nobel peace prize winner] | 2006 winner page | FailsM-SM | outdated for a current-info query | p. 165 |
| [los angeles traffic] | yesterday's traffic | FailsM | one day old is useless | p. 165 |
| [australian open mens singles result 2008] | 2004 page | FailsM | misses critical year | p. 145 |
| [tooth loss five years old] | pike fish page | FailsM | keyword match only | p. 145 |
| [how long is oppenheimer movie] | actor's uncertain quote | FailsM (range) | no confidence in answer | p. 143 |
| [air canada phone number] | wrong number | FailsM | inaccurate Know Simple | p. 146 |
| [who is hitler's daughter] | conspiracy blog | FailsM | inaccurate though on topic | p. 147 |
| [how many octaves on a guitar] | block about piano, good LP | FailsM | useless is useless despite PQ | p. 150 |
| [baidu.com], en-US | baidu.com (Chinese) | FullyM + Foreign Language flag | query asks for it | p. 151 |
| [atm near me] | encyclopedia article on ATMs | FailsM | wrong intent | p. 181 |

### 6.4 Implementation notes (inference)

- Run N1 (classification) once per keyword and cache; run N2 per (keyword, page) only for priority keywords to keep Claude cost down, consistent with the app's caps on AI use.
- Use the rule tagger as a cheap prior and let the agent override it with a reason; log disagreements to improve the rules.
- Score competitors' top pages with the same rubric so the client's gap is expressed as "client MM vs competitor HM because competitor has original data and covers all parts".
- Re-score on monitoring change events (new scrape, ranking drop) and when the freshness class is time-sensitive.
- Calibrate the agent against the table in 6.3 before each prompt change; target exact or one-step agreement on every row.
