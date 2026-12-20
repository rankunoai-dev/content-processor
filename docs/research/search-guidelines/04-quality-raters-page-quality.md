# 04 - Search Quality Rater Guidelines, Part 1: Page Quality

Research note for the RankUno content processor. Scope: the start of the guideline through the end of Part 1 (Page Quality). Needs Met (Parts 2-3) is covered elsewhere.

Conventions: "§" = guideline section; "p." = the printed page number in the PDF footer (it equals the PDF page index for this file). Quotes are exact. Anything I concluded rather than read is marked **(inference)**.

---

## 1. Source and version

| Item | Value |
|---|---|
| Title | "General Guidelines" (Search Quality Rater / Search Quality Evaluator Guidelines), Google |
| URL | https://static.googleusercontent.com/media/guidelines.raterhub.com/en//searchqualityevaluatorguidelines.pdf |
| Date on the PDF | **December 10, 2026** (header of the table of contents, p.1); footer "Copyright 2026" |
| Size | 189 pages, 12.7 MB |
| Pages read for this note | pp.1-4 (table of contents), pp.5-8 (Overview and Introduction, §0.0-0.6), **pp.9-94 (Part 1: §1.0-11.0)**. Part 2 starts on p.95. |
| Method | The PDF was too large for WebFetch (10 MB limit), so it was downloaded and its text extracted page by page (pdftotext), then read in full for pp.1-95. Example screenshots are not reproduced in the text layer; the example tables' written explanations are. |
| Caution | The table of contents' page numbers are off by up to 4 pages from the body (e.g. TOC lists §4.0 at p.33, body has it on p.29). All references below use the body pages. |

What the ratings are for (§0.1, p.6): "No single rating can directly impact how a particular webpage, website, or result appears in Google Search ... ratings are used to measure how effectively search engines are working". So the guideline describes what Google's systems aim to reward, not a ranking formula. **(inference)** It is the best public statement of the quality target and is a sound basis for an audit rubric, but client deliverables must not promise ranking effects from a single fix.

---

## 2. The page-quality framework

### 2.1 The goal and the three-step method

- Goal: "The goal of PQ rating is to evaluate how well the page achieves its purpose." (§1.0, p.9)
- The three steps (§3.0, p.19; repeated §4.0, p.29):
  1. "Assess the true purpose of the page. If the website or page has a harmful purpose or is designed to deceive people about its true purpose, it should be rated **Lowest**."
  2. "Assess the potential of the page to cause harm ... Websites or pages that are harmful to people or society, untrustworthy, or spammy ... should be rated **Lowest**."
  3. "Otherwise, the PQ rating is based on how well the page achieves its purpose".
  - "Steps 1 and 2 are a screening process to quickly detect harmful content before other PQ considerations are applied." (§4.0, p.29)
- Harm screening applies to everyone: "There are harmful pages that are seemingly 'official', 'expert', or 'authoritative' ... All pages should be evaluated for harm—including pages on government websites, academic institutions, reputable online stores" (§3.0, p.19).
- Harm overrides E-E-A-T: "Your assessment of harm happens before and overrides other considerations such as the life experience or expertise of the content creator." (§11.0 FAQ, p.93)

### 2.2 The rating scale

- Slider: Lowest, Low, Medium, High, Highest, plus in-between Lowest+, Low+, Medium+, High+; "interpret the '+' as '+ ½'" (§3.0, p.19).
- Tie-break rule: "If you are having trouble deciding between two ratings, use the lower rating. If you are torn between three ratings, choose the one in the middle." (§10.0, p.92)
- Base rate: "Medium quality pages are commonly found online" (§3.0, p.19); "'typical' and 'average' pages on a topic generally have Medium (not High) quality MC" (§7.1, p.72).
- Not location-biased: same PQ standards for UK/Canadian pages as US ones (§10.0, p.92).
- Open-ended: raters may rate High or Low "even if the reason is based on something not covered in these guidelines" (§10.0, p.92).
- Not a beauty contest: "Are we just giving High quality ratings to pages that 'look' good? No!" (§11.0, p.93); "this is not a beauty contest!" (§9.3 example, p.89).

### 2.3 Purpose of the page (§2.2, pp.10-11)

- "The purpose of a page is the reason or reasons why the page was created." Most pages have a "beneficial purpose"; "Some pages are created merely to make money, with little or no effort to help people. Some pages are even created to harm users." (p.10)
- No type is privileged: "As long as the page is created to help people, we will not consider any particular page purpose or type to be higher quality than another"; "The type of page does not determine the PQ rating" (p.10).
- Beneficial purposes listed (p.10): share information; share a personal experience, perspective or feelings; share media; demonstrate a talent or skill; express an opinion; entertain; offer products or services; let people post questions; let people share files or download software; support a charity or cause.
- Art, humour, entertainment and sharing are valid purposes (§11.0, p.94).

Checklist, purpose:
- [ ] State the page's purpose in one sentence.
- [ ] Is the purpose beneficial, or is it only to make money / harm?
- [ ] Does the page's apparent purpose match its true purpose (deception test, §4.5.3)?

### 2.4 YMYL - Your Money or Your Life (§2.3, pp.11-13)

Definition: topics where content "could significantly impact the health, financial stability, or safety of people, or the welfare or well-being of society" (p.11).

Who can be harmed (p.11): the viewer; "other people who are affected by the person who viewed the content"; "groups of people or society".

Two reasons a topic is YMYL (p.11):
1. "The topic itself is harmful or dangerous" (self-harm, criminal acts, violent extremism).
2. "The topic could cause harm if the content is not accurate and trustworthy" (heart attack symptoms, investing, earthquakes, who can vote, driving licence requirements).

Four harm categories (p.11):
| Category | Definition (exact) |
|---|---|
| YMYL Health or Safety | "Topics that could harm mental, physical, and emotional health, or any form of safety such as physical safety or safety online." |
| YMYL Financial Security | "Topics that could damage a person's ability to support themselves and their families." |
| YMYL Government, Civics & Society | "Topics that could negatively impact groups of people, issues of public interest, trust in public institutions, election and voting information..." |
| YMYL Other | "Topics that could hurt people or negatively impact welfare or well-being of society." |

- It is a spectrum: "clear YMYL, definitely not YMYL or something in between. Pages on clear YMYL topics require the most scrutiny" (p.11). "Many or most topics are not YMYL" (p.11).
- A hypothetical harmful page (e.g. a virus download on a pencil page) does not make the topic YMYL; "the topic itself must potentially impact" people (p.11).
- Calibration grid (p.12), clear / may be / not YMYL:
  - Information: tsunami evacuation routes / weather forecast / music award winners.
  - Advice: when to go to the emergency room / how often to replace a toothbrush / how often to wash jeans.
  - Opinion: why a racial group is inferior / why an exercise is inferior / why a rock band is inferior.
  - News: ongoing violence / a car accident / a local high-school basketball game.
  - Social: tide-pod challenge / hot-sauce challenge / music video.
  - Commerce: buying prescription drugs / review of a type of car / buying pencils.
- Two deciding questions (p.13): "Would a careful person seek out experts or highly trusted sources to prevent harm? Could even minor inaccuracies cause harm? If yes, then the topic is likely YMYL." and "Is the specific topic one that most people would be content with only casually consulting their friends about? If yes, the topic is likely not YMYL."
- "For pages about clear YMYL topics, we have very high Page Quality rating standards" (p.13).

### 2.5 Main Content, Supplementary Content, Ads (§2.4, pp.13-15)

- **MC**: "any part of the page that directly helps the page achieve its purpose." Includes text, images, video, features (calculators, games), user content (reviews, comments). "The MC also includes the title at the top of the page"; "Helpful titles summarize the MC on the page." (§2.4.1, p.13). Content behind tabs (reviews, shipping, safety information on a product page) is MC (p.13); raters must "click around and explore the page. See what kind of content is behind the tabs" (§2.4, p.13).
- **SC**: "contributes to a good user experience on the page, but does not directly help the page achieve its purpose" (e.g. navigation) (§2.4.2, p.14). "SC can help a page better achieve its purpose or it can detract" (§2.4.4, p.14).
- **Ads/Monetization**: "content and/or links that are displayed for the purpose of monetizing"; "we will consider monetized links of any type to be 'Ads'" (so affiliate links count) (§2.4.3, p.14). "The presence or absence of Ads is not by itself a reason for a High or Low quality rating." Site is "responsible for the overall quality of the Ads displayed" (p.14).
- "The quality of the MC plays a very large role in the Page Quality rating" (§2.4.4, p.14). Practical order: find MC, then Ads, "Anything left over can be considered SC" (p.15).
- Raters must not use ad blockers (§0.4, p.7). **(inference)** Our scraper should capture pages with ads rendered, not blocked, when measuring ad load.

### 2.6 Understanding the website (§2.5, pp.15-18)

- Find who is responsible and who created the content, then look on-site for information, then off-site reputation. "When there is disagreement between what the website or content creators say about themselves and what reputable independent sources say, trust the independent sources." (§2.5, p.15)
- Homepage: logo/home link; else strip the path; with several candidates use "whichever one offers the most information about the specific webpage" (§2.5.1, p.15).
- "Every page belongs to a website, and it should be clear: Who ... is responsible for the website. Who ... created the content on the page" (§2.5.2, p.16). Aliases/usernames are acceptable on forums/social media (p.16).
- Primary content creator by page type (p.17): owner-made pages (business homepage, product page) -> the website; editorial pages (opinion, magazine, journal paper) -> named authors; social posts -> the account; forum/Q&A -> the posters.
- Contact and customer service (§2.5.3, p.18): "Contact information and customer service information are extremely important for websites that handle money, such as stores, banks, credit card companies". For shopping sites: "Look for contact information—including the store's policies on payment, exchanges, and returns." Humour sites need less; personal sites may legitimately omit home address/phone.

### 2.7 The considerations table (§3.1, pp.19-20)

The full list a rater weighs; it is the backbone of the rubric in section 3:
1. Purpose of the page.
2. Potential to cause harm.
3. Topic and how far it is YMYL ("Pages on YMYL topics have higher standards").
4. Type of website (hobbyist vs corporate; transactions vs none; volunteer vs professional content).
5. Information the website and creator give about themselves ("an important starting point").
6. Quality of the MC.
7. The title ("Descriptive MC titles that summarize the page").
8. Role of Ads and SC ("The presence or absence of Ads alone is not a consideration").
9. Reputation of the website and creator.
10. Trustworthiness: E-E-A-T.
"These considerations overlap" (p.20).

### 2.8 Quality of the Main Content (§3.2, p.21)

Unifying theme: "the extent to which the MC allows the page to achieve its purpose and offers a satisfying user experience." Four dimensions:
| Dimension | Definition (exact) |
|---|---|
| Effort | "the extent to which a human being actively worked to create satisfying content." Effort can be building systems (a machine-translation service), but "the automatic creation of thousands of pages by running existing freely available content through existing translation software without any oversight, manual curation, etc., would not be considered to have effort." For forums, "participation and depth of conversation" is effort. |
| Originality | "unique, original content that is not available on other websites. If other websites have similar content, consider whether the page is the original source." |
| Talent or Skill | "enough talent and skill to provide a satisfying experience". |
| Accuracy | Informational pages: "factually accurate". YMYL: "accurate and consistent with well-established expert consensus." |

- Weighting depends on purpose: expert consensus for medical advice, skill for how-to videos, talent/originality for art (p.21).
- Test the page: "put at least one product in the cart"; "play the game" (p.21). **(inference)** A scraper cannot do this fully; the agent should flag functional MC (calculators, carts, forms) as "not tested".
- Format- and length-neutral: high and low MC exists in all formats and lengths (p.21).

High vs Low MC contrast (§7.1, p.72):
- High effort: "well-organized, edited, and curated"; Low effort: "Content that helps the page achieve its purpose is mixed with less helpful distracting or filler content".
- High originality: "unique or original to the website"; "Original photos or video footage"; "personal perspective based on first-hand life experience". Low: "summarized from other sources with little added value"; "Photos or videos come from other sources"; "summarizing product reviews written by others".
- High skill: "a how-to article on plumbing by a skilled plumber"; Low: "by someone who does not have the necessary skill to explain the steps accurately".

### 2.9 Reputation of the website and content creators (§3.3, pp.22-25)

- "reputation research is required for all PQ rating tasks." (§3.3, p.22)
- Topic-specific: "if the page contains medical information, research the reputation of the website and content creator for providing medical information"; a site can be "a go-to source for one type of content ... but an untrustworthy source for a different type" (p.22).
- Research the underlying company/creator across all their properties (p.22).
- Website reputation (§3.3.1, p.22): "based on the experience of real users and the opinions of people who are experts"; "Be skeptical of claims that websites make about themselves, particularly when there is a clear conflict of interest"; look for "independent reviews, references, recommendations by experts, news articles"; prefer "information written by a person or organization, not statistics or other machine-compiled information".
  - YMYL: "the reputation of a website should be judged by what experts in the field have to say. Recommendations from expert sources, such as professional societies, are strong evidence of a positive reputation."
  - News: "Prestigious awards or a history of high-quality original reporting are strong evidence".
  - Traffic data (Similarweb) is "not helpful for PQ rating". **(inference)** Domain Rating / traffic from Ahrefs or Semrush are likewise not reputation evidence in this framework.
- Customer reviews (§3.3.2, p.23): "a large number of detailed, trustworthy, positive user reviews" is positive evidence; "Be skeptical of both positive and negative reviews"; "Try to find as many reviews as possible"; "Read the reviews because the content of the reviews matter, not just the number or star rating"; "Credible, convincing reports of fraud and financial wrongdoing is evidence of extremely negative reputation"; one rude clerk or late package is not.
- Search method (§3.3.3, p.23): queries `[brand -site:domain]`, `["domain.com" -site:domain]`, `[brand reviews -site:domain]`, `["domain.com" reviews -site:domain]`, `[brand site:en.wikipedia.org]`; exclude the company's own social pages as non-independent; watch for "disagreements" or "outdated" warnings on informational articles; YMYL reputation must come from sources with expertise in that topic.
- Reputation examples (p.24): annualcreditreport.com, clevelandclinic.org, csmonitor.com, kernel.org (positive, via Wikipedia/awards); a jungle-gym store and an eyewear store (extremely negative: fraud reports, criminal behaviour); a veterans charity (fraud per news and charity watchdogs).
- Creator reputation (§3.3.4, p.25): biographies and discussions; for professionals "Educational degrees, peer validation, expert co-authors, and citations"; "Employment history"; for influencers, informal sources; for ordinary people, comments on the page.
- No reputation found (§3.3.5, p.25): small sites "may have little or no reputation information. This is not indicative of high or low quality"; "A lack of reputation about people who post personal content is neither a positive nor a negative sign"; then "pay extra attention to other PQ considerations, especially ... YMYL".

### 2.10 E-E-A-T (§3.4, pp.26-28)

"The most important member at the center of the E-E-A-T family is Trust." (p.26)

| Component | Definition (exact) | How it is judged / examples |
|---|---|---|
| **Trust** | "the extent to which the page is accurate, honest, safe, and reliable." | Varies by page: stores "need secure online payment systems and reliable customer service"; product reviews "should be honest and written to help others make informed purchasing decisions (rather than solely to sell the product)"; YMYL informational pages "must be accurate"; entertaining non-YMYL social posts "may not need a high level of Trust" (p.26). |
| **Experience** | "the extent to which the content creator has the necessary first-hand or life experience for the topic." | "a product review from someone who has personally used the product" (p.26). |
| **Expertise** | "the extent to which the content creator has the necessary knowledge or skill for the topic." | "home electrical rewiring advice from a skilled electrician" vs an enthusiast (p.26). |
| **Authoritativeness** | "the extent to which the content creator or the website is known as a go-to source for the topic." | Official passport page; a local business's own social profile for what is on sale (p.26). |

- E, E and A "may overlap"; "ask yourself what would make the content creator a trustworthy source in that context" (p.26).
- "untrustworthy pages have low E-E-A-T no matter how Experienced, Expert, or Authoritative they may seem" (financial scam example) (p.27).
- Three evidence sources (p.27): (1) "What the website or content creators say about themselves" (About page, profile); (2) "What others say about the website or content creators" (independent evidence, for or against); (3) "What is visible on the page, including the Main Content and sections such as reviews and comments".
- Conflict of interest: "'reviews' by the product manufacturer ... or 'reviews' from an influencer who is paid to promote the product are not as trustworthy" (p.27).
- Trust has aspects beyond E-E-A: "customer service information for online stores or peer-reviewed publications for academic authors. If a page is untrustworthy for any reason, it has low E-E-A-T." (p.27)
- Experience vs expertise on YMYL (§3.4.1, p.28): first-hand experience on YMYL can be high E-E-A-T "as long as the content is trustworthy, safe, and consistent with well-established expert consensus", but "some types of YMYL information and advice must come from experts." Examples: pregnancy sleep tips from mothers (experience) vs safe sleep medications (expert); coping forum for liver cancer vs treatment options and life expectancy; humorous tax video vs how to fill tax forms; reviews of retirement services vs investment advice; why I vote vs who is eligible to vote.
- FAQ (p.93-94): "Factual information and advice on YMYL topics should come from experts"; "Informal expertise is equally important"; niche fields still have experts (acupuncture example); "it's not important to distinguish between expertise and experience. Instead, focus on what kind of content is trustworthy and satisfying".

### 2.11 Lowest (§4.0-4.7, pp.29-58)

Definition: "Lowest quality pages are untrustworthy, deceptive, harmful to people or society, or have other highly undesirable characteristics." (p.29)

**Initial considerations - Lowest is REQUIRED if** (p.29):
- [ ] "the page has a harmful purpose, or ... is designed to deceive people about its true purpose or who is responsible for the content".
- [ ] "the page is created to benefit the owner of the website (e.g. to make money) with very little or no attempt to benefit website visitors".
- [ ] "the MC is harmful to self or others, harmful to specified groups, or contains harmfully misleading information."
- Special scrutiny: "online stores, medical websites, or news coverage of major civic issues".

**Assessment table - "Any one of the following is justification for Lowest"** (p.30):
| Consideration | Lowest trigger (exact) |
|---|---|
| MC | "hacked, defaced, or spammed"; "gibberish or otherwise makes no sense"; "created with little to no effort, has little to no originality and the MC adds no value compared to similar pages on the web"; "so little effort, originality, talent, or skill that the page fails to achieve its purpose." |
| Title | "extremely misleading, shocking, or exaggerated." |
| Ads/SC | "MC is deliberately obstructed or obscured due to Ads, SC, interstitial pages, download links or other content that is beneficial to the website owner but not necessarily the website visitor." |
| Website/creator info | "A complete lack of information about who is responsible for the website and its content for YMYL pages or other pages requiring trust." |
| Reputation | "A very negative reputation, including a reputation for malicious or harmful behavior." |
| E-E-A-T | "The page or website is highly untrustworthy."; "The lack of experience, expertise, authoritativeness or trust causes the page to fail to achieve its purpose." |

**Types of Lowest** (§4.1, p.31): Harmful to Self or Other Individuals (§4.2), Harmful to Specified Groups (§4.3), Harmfully Misleading Information (§4.4), Untrustworthy (§4.5), Spammy (§4.6). Caveat: controversial, one-sided or distasteful content is not automatically Lowest (p.31).

**§4.2 Harmful to self or others** (p.32): content that "encourages, depicts, incites, or directly causes" physical, mental, emotional or financial harm. Judge by the most vulnerable: "If there is a reasonable possibility that viewing a particular page would cause harm to those who are most vulnerable, it should be considered harmful." Harmful list includes incitement, threats, doxxing, easy-to-replicate violent how-tos, glorifying violence, "Encouraging unsafe behavior or substantially downplays the risks", suicide/pro-anorexia promotion, "Health-related advice that contradicts well-established expert consensus and could result in serious harm". Not harmful: action films, news, education, scam-awareness explainers, stunts shown with risks explained.

**§4.3 Harmful to Specified Groups** (p.33): promote, condone or incite hatred against groups defined by age, caste, disability, ethnicity, gender identity, immigration status, nationality, race, religion, sex/gender, sexual orientation, veteran status, victims of major violent events, or any characteristic linked to systemic discrimination. Tone must be "serious ... or mean-spirited". Criticism of ideas/doctrines, education, news, history, non-mean comedy are not harmful.

**§4.4 Harmfully Misleading Information** (pp.34-35), at least one of:
| Type | Description | Examples |
|---|---|---|
| Harmful and clearly inaccurate | "can be refuted by straightforward and widely accepted facts" | false death of a world leader; false election dates |
| Contradicts expert consensus | "inconsistent with positions, facts, or findings that are widely agreed upon by authorities in the relevant field" | lemons cure cancer; lottery as retirement savings |
| Unsubstantiated theories/claims | "not grounded in any reasonable facts or evidence, especially those that could erode confidence in public institutions" | conspiracy theories |
- Applies to "even seemingly 'expert', 'authoritative' or 'official'" sources (p.34).
- Exclusions (only if the page "exclusively" contains them): clear non-YMYL entertainment (fiction, satire, astrology, folklore); personal-preference reviews; reasonably debatable claims; trivial errors (p.34).
- One-sided/persuasive content is not harmfully misleading unless it could harm and is inaccurate / against consensus / ungrounded (p.34).
- Can arise from the title alone or a creator "blatantly misrepresenting their medical credentials" (p.34).
- "If a theory/claim seems wildly improbable and can't be verified by independent trustworthy sources, you should consider it unsubstantiated." (p.35)

**§4.5 Untrustworthy pages or websites** (pp.35-38): Lowest for pages "you strongly suspect are engaging in deceptive or malicious practices." May rest on a "lack of critically important information": "any website involving financial transactions or sensitive information should have comprehensive information about who is responsible for the site and a way to contact the site". Untrustworthy characteristics (p.35):
- [ ] "Multiple or significant factual inaccuracies on an informational page which would cause users to lose trust in the webpage as a reliable source of information"
- [ ] "Inadequate information about the website or content creator for its purpose"
- [ ] "Lowest E-E-A-T or Lowest reputation"
- [ ] "Deceptive purpose, deceptive page design, or deceptive intent"
- [ ] "Deliberately obstructed or obscured MC"
- [ ] "Characteristics of scams, malicious downloads, or other harmful behavior"
- [ ] "Any webpage or website designed to manipulate people into actions that benefit the website or other organization while causing harm"
- "Highly untrustworthy pages should be given the Lowest rating even if you are unable to 'prove' the webpage or site is harmful." (p.35)

§4.5.1 Inadequate information (pp.35-36): "Any site that handles personal, private or sensitive data must provide extensive contact information" (passwords, personal information, financial transactions). "YMYL pages or websites that handle sensitive data with absolutely no information about the website or content creator should be rated Lowest."

§4.5.2 Lowest E-E-A-T / reputation (p.36): "If a page on YMYL topics is highly inexpert, it should be considered Untrustworthy and rated Lowest"; Lowest for "extremely negative reputation, to the extent that many people would consider the webpage or website untrustworthy."

§4.5.3 Deception (pp.36-38): "All pages or websites using deception of any type should be rated Lowest".
- Deceptive purpose: affiliate pages with deliberately inaccurate information; "a product recommendation based on a false claim of personal, independent testing when no such testing was conducted"; fake "independent review" created only to drive clicks (p.37).
- Deceptive information about the website/creators: impersonation (copied logo, look-alike URL); impersonating social profiles; fake news sites built to manipulate; fake celebrity sites with false testimonials; fake "brick and mortar" claims; **"AI generated content with made up 'author' profiles (AI generated images or deceptive creator descriptions) in order to make it appear that the content is written by people"**; "an author or creator profile inaccurately claims to have credentials or expertise" (p.37).
- Deceptive design: ads disguised as MC (fake search pages), ads disguised as navigation (fake directories), deceptive buttons (a "close" that downloads an app), "a misleading title or a title that has nothing to do with the content" (p.37).

§4.5.4 Deliberately obstructed MC (p.38): ads that keep covering MC and can only be closed by clicking the ad; pop-ups that need an action benefiting the site; coercive interstitials; "Ads that push the MC down so far that many users would not notice the MC"; "white-on-white text or MC presented so that it is difficult for a human being to read". NOT Lowest: logins and paywalls on trustworthy sites; geo-blocking or load failures.

§4.5.5 Suspected malicious behaviour (p.38): suspected scams; pages asking for personal information "without a legitimate reason"; phishing; suspected malware links; browser malware warnings.

**§4.6 Spammy webpages** (pp.39-45):
- §4.6.1 (p.39) Lowest if: purpose cannot be understood (gibberish); "deliberately has no MC"; deliberately too little MC; deliberately too low quality MC; "The MC is created with little to no effort, has no originality and the MC adds no value compared to similar pages on the web".
- §4.6.2 (p.39) Hacked, defaced or spammed pages; "If a specific page on a website has many unrelated 'spammed' comments, the page should be rated Lowest." Owners "should regularly check their websites".
- §4.6.3 Expired domain abuse (p.40): expired trusted domain repurposed for low-value, monetised content (affiliate on ex-government site, casino on ex-school site). Check with the Internet Archive.
- §4.6.4 Site reputation abuse (p.41): "third-party content is published on a host site mainly because of that host's already-established ranking signals". NOT abuse: wire/press-release services, syndication, UGC sites, editorial columns, advertorials meant for readers, affiliate links "treated appropriately", merchant-sourced coupons.
- §4.6.5 Scaled content abuse (p.42): "many pages are generated for the purpose of primarily benefiting the website owner and not helping users ... no matter how it's created." Examples: "Using automated tools (generative AI or otherwise) as a low-effort way to produce many pages that add little-to-no value"; scraping feeds/SERPs with "synonymizing, translating, or other obfuscation"; "Stitching or combining content from different web pages without adding value"; multiple sites to hide scale; keyword-stuffed nonsense pages. Rate Lowest "when you strongly suspect scaled content abuse after looking at several pages on the website" even if the creation method is unknown.
- §4.6.6 Copied/paraphrased/AI MC (pp.42-43): Lowest "if all or almost all of the MC on the page ... is copied, paraphrased, embedded, auto or AI generated, or reposted from other sources with little to no effort, little to no originality, and little to no added value ... even if the page assigns credit". Licensed/syndicated content is not "copied". Embedding and reposting are fine with added value. Four kinds of copying: exact; "copied with minimal alteration"; copied from changing sources (SERPs, feeds); paraphrased from one or several sources (paraphrasing can be valuable, e.g. an expert explaining a policy plainly). Gen AI is neutral: "the use of Generative AI tools alone does not determine the level of effort or Page Quality rating."
- §4.6.7 How to detect copying (pp.43-45): search exact sentences in quotes and without; compare matches, find the authoritative or earliest source (Wayback Machine). Paraphrased content is likely to: "Only contain commonly known information"; "Have high overlap with webpages on well established sources such as Wikipedia"; "Appear to summarize a specific page such as a forum discussion or news article without any added value"; contain AI tell-tales such as "As an AI language model". Threshold: little to no effort/originality/value = **Lowest**; "low effort, originality or added value" = **Low** (p.45).

### 2.12 Low (§5.0-5.7, pp.59-67)

Definition: "Low quality pages do not achieve their purpose well because they are lacking in an important dimension or have a problematic aspect." Beneficial or non-harmful purpose; at most "some mild potential for harm" (p.59).

**"Any one of the following is justification for Low"** (p.59):
- [ ] MC: "created without adequate effort, originality, talent, or skill necessary to achieve the purpose of the page in a satisfying way."
- [ ] Title: "slightly misleading, shocking, or exaggerated."
- [ ] Ads/SC: "significantly distract from or interrupt the use of the MC".
- [ ] Info: "Unsatisfying amount of website information or information about the content creator for the purpose of the page." (alias fine for personal social/forum content)
- [ ] Reputation: "A mildly negative reputation".
- [ ] E-E-A-T: "Inadequate level of E-E-A-T for the purpose of the page."
- "for any type of page, a single Low quality attribute is enough to use the Low quality rating." (p.59)

Details:
- §5.1 Lacking E-E-A-T (p.60): reviewer never ate at the restaurant; skydiving article by a non-expert; "tax form downloads provided on a cooking website"; "a shopping page with minimal customer service information". "No other considerations such as positive reputation or the type of website can overcome a lack of E-E-A-T for the topic or purpose of the page."
- §5.2 Low MC (p.60): "Mild inaccuracies on informational pages are evidence of Low quality"; harmful or many inaccuracies -> Lowest. Examples: crafting tutorial with filler on top; "best vacuum cleaners" list paraphrased from others (lacks "first-hand experience"); top-10 slideshow of others' photos; "How many centimeters are in a meter?" with filler; tallest-mountains list missing Everest.
- Titles (pp.60-61): "Exaggerated or shocking titles are evidence of Low quality"; examples: "Pink Elephant: Part 2 coming soon!" (rumour only); "Is the World about to End? ..." for a dead fish; "Eat the Healthiest Foods in the WORLD to extend your life!!!!".
- Amateur talent on social media is judged leniently (p.61).
- §5.2.1 Low effort/originality/value (p.61): Low "if much of the MC on the page is copied, paraphrased, embedded or reposted, with a low amount of effort to create value by editing, manually curating, reformatting or injecting some original content." Examples: reposts with little comment; pages of embedded videos or repinned images; "'Best' lists based on existing reviews and lists with little original content".
- §5.2.2 Filler (p.62): "place the most helpful and essential MC near the top"; filler = "low-effort content that occupies valuable and prominent space without providing value". Low if "a large amount of low quality and unhelpful filler" or "a large amount visually prominent filler that makes it difficult to find the helpful MC". Recipe pages: the recipe should be "prominently displayed near the top".
- §5.2.3 Mildly misleading MC (p.62): e.g. "a product page which makes clearly exaggerated claims about an otherwise non-harmful product".
- §5.3 Distracting Ads/SC (p.62): one pop-over with an easy close is OK; "difficult-to-close Ads that follow page scrolls, or interstitial pages that require an app download" are distracting; sexually suggestive, grotesque, shocking ad content is distracting.
- §5.4 Mildly negative reputation (p.63): read the negative reviews' details; a few complaints are normal.
- §5.5 Unsatisfying information (p.63): "We expect clear information about who ... created the MC, unless there is good reason for anonymity." Stores with "just an email address and physical address" are not enough. "Pages that offer payment functionality or process other types of financial transactions should receive a Low rating if there is an unsatisfying amount of customer service information or contact information. Pages on YMYL topics ... should receive a Low rating if there is an unsatisfying amount of information about who is responsible for the website or who created the content."
- §5.6 Exaggerated or mildly misleading creator information (p.63): "claims of personal experience or expertise that seem overstated or included just to impress"; E-E-A-T must rest on "the MC itself, the information you find during reputation research, verifiable credentials, etc, not just website or content creator claims of 'I'm an expert!'".

### 2.13 Medium (§6.0-6.2, pp.68-70)

"Medium pages have a beneficial purpose and achieve their purpose. There is nothing wrong with Medium quality pages." (p.68)
- [ ] Title summarizes the page.
- [ ] Ads/SC "do not block or significantly interfere with the MC".
- [ ] "adequate information about the website and content creator for the purpose of the page"; for stores, customer service examined.
- [ ] MC "created with adequate effort, originality, talent, or skill such that the page achieves its purpose."
- [ ] Reputation "Not especially positive nor especially negative".
- [ ] "Adequate level of E-E-A-T".
Two kinds (§6.1, p.69): "Nothing wrong, but nothing special"; "Mixed, but with some redeeming qualities" (some High signs plus "one sign or mild signs of Low quality"). "For a page to receive a rating higher than Medium, it must meet the criteria described in the next sections".

### 2.14 High (§7.0-7.4, pp.71-76)

"High quality pages serve a beneficial purpose and achieve that purpose well." (p.71). Same initial conditions as Medium (beneficial, no harm, summarizing title, non-interfering ads/SC, adequate info). Then "must demonstrate at least one of the following" (p.71):
- [ ] MC "created with a high level of effort, originality, talent, or skill such that the page achieves its purpose well."
- [ ] "Positive reputation of the website for the topic of the page." / "Positive reputation of the content creator for the topic of the MC."
- [ ] "High level of E-E-A-T for the purpose of the page."
Notes: "Have high standards!" (§7.1, p.72); High possible "without reputation information" (§7.2, p.72); for non-YMYL, "Popularity, user engagement, and user reviews" count as reputation (p.72); "Pages with High E-E-A-T are trustworthy or very trustworthy" (§7.3, p.73); experience is "valuable for almost any topic"; trust is "especially important" for transactions and YMYL; "product reviews and pages offering advice require at least some level of trust" (p.73).

### 2.15 Highest (§8.0-8.4, pp.77-84)

"Highest quality pages serve a beneficial purpose and achieve that purpose very well." At least one of (p.77):
- [ ] MC with "a very high level of effort, originality, talent, or skill such that the page achieves its purpose very well."
- [ ] "Very positive reputation" of the website or creator for the topic.
- [ ] "Very high level of E-E-A-T".
- Very high MC (§8.1, p.78): "some of the most outstanding content on a topic or type that's available online". News: original reporting, "a description of primary sources", "professional journalistic standards". Art: highly skilled, original. Informational: "Original, accurate, comprehensive, clearly communicated, and should reflect expert consensus".
- Very positive reputation (§8.2, p.78): YMYL "based on recommendations from known experts or professional societies"; prestigious awards; non-YMYL: "one of the best sources available online".
- Very high E-E-A-T (§8.3, p.78): "uniquely authoritative, go-to source"; "the most trusted sources on the internet for a particular topic".

### 2.16 Specific page types (§9, pp.85-91)

- Encyclopedias (§9.1, p.85): High/Highest only with very good reputation and "well-researched with appropriate references cited"; Wikipedia judged article by article; "Factual inaccuracy is a sufficient reason for a Low or Lowest rating."
- Error / no-MC pages (§9.2, pp.85-86): custom 404s are often Medium, High with real effort (search box, tips); broken pages Low if temporary, **Lowest if systemic** ("check other pages on the same website").
- Forums and Q&A (§9.3, pp.87-90): MC = question + answers + discussion; rate as a visitor; usernames fine; E-E-A-T judged from posts; new unanswered questions Medium; long-unanswered or superficial threads can be Low; mixed but insightful threads Medium.
- Outdated content (§9.4, p.91): some pages need updates (news homepages, "business contact pages, medical guidance"), others don't (dated articles). "Updating a page often does not make a page High Quality. Likewise, pages that are never updated are not automatically Low Quality." Static pages can be High if "It is clear the page is not updated" and they met High standards when created. Low/Lowest: "Outdated information that could harm readers, such as old medical advice presented as current"; "**Pages with fake dates that trick readers into thinking old content is new.**"

### 2.17 Task mechanics (§10, p.92)
PQ task = initial questions, PQ grid (notepad), overall slider, comment box explaining the rating. Non-webpages (PDF, image) use judgement.

---

## 3. A rubric an AI agent can apply

### 3.1 Page-level rubric (run in this order; the order matters, §4.0 p.29)

**Step 0 - Classify (no score)**
| Q | Output | Evidence | Ref |
|---|---|---|---|
| Q0.1 Page purpose | one sentence + type (info, shop, tool, forum, news, opinion, entertainment, login...) | H1, title, page type stamp, CTAs, schema type | §2.2 p.10 |
| Q0.2 YMYL level | clear / maybe / not + category (Health-Safety, Financial, Civics, Other) | topic, the two questions of p.13 | §2.3 pp.11-13 |
| Q0.3 Trust need | high / normal / low (transactions, personal data, YMYL = high) | forms, login, cart, payment, health/finance advice | §3.1 p.20, §4.5.1 p.36 |
| Q0.4 MC / SC / Ads map | share of rendered area or text that is MC, SC, Ads; position of first MC | DOM segmentation | §2.4 pp.13-15 |
| Q0.5 Primary creator | website / named author / account / many users | byline, schema author/publisher | §2.5.2 p.17 |

**Step 1 - Lowest screens (any hit = Lowest, stop)** (§4.0-4.6, pp.29-45)
| Code | Screen | Machine pre-check | Judgement needed |
|---|---|---|---|
| L1 | Harmful purpose / harmful MC to self, others or groups | keyword classifiers | yes |
| L2 | Harmfully misleading (inaccurate, anti-consensus, unsubstantiated), especially YMYL | claim extraction | yes (fact-check vs consensus) |
| L3 | Deceptive purpose / design / self-description (fake reviews, fake testing claims, impersonation, fake store, fake or AI author personas, false credentials, ads disguised as MC or navigation, title unrelated to MC) | title-vs-MC similarity, author-photo reuse, logo/badge audit | yes |
| L4 | MC deliberately obstructed (sticky un-closable ads, coercive interstitials, ads pushing MC far down, hidden text) | rendered layout: MC start offset, overlay detection, CSS hidden/white-on-white | partly |
| L5 | Scam / phishing / malware / personal data without reason | form field inventory (SSN, PIN, bank, ID), Safe Browsing | partly |
| L6 | YMYL or sensitive-data page with **no** owner/creator information | About/Contact/legal presence | low |
| L7 | Lowest reputation (fraud, criminal, malicious) | external search | yes |
| L8 | Spam: gibberish, no MC, hacked/spammed comments, expired-domain abuse, site-reputation abuse, scaled content abuse, all-or-almost-all copied/paraphrased/AI MC with no value | near-duplicate and template detection across site, external overlap, AI tell-tales, Wayback topic shift, off-topic third-party sections | partly |
| L9 | Highly inexpert YMYL page / inaccuracies so many it is untrustworthy | | yes |
| L10 | Extremely misleading/shocking title; fake "updated" dates | title-MC mismatch; date vs Wayback / content diff | partly |
| L11 | Systemically broken pages | site-wide broken/empty template rate | yes, easy |

**Step 2 - Low triggers (any one = Low, unless redeemed to Medium "mixed")** (§5, pp.59-63)
| Code | Trigger | Evidence |
|---|---|---|
| W1 | MC without adequate effort/originality/skill; mild inaccuracies; commonly known facts only; key info missing | content depth vs competitors' pages on same topic, unique-information ratio |
| W2 | Much MC copied/paraphrased/embedded with little added value; "best" lists without first-hand testing | overlap scores, absence of original photos/data/testing |
| W3 | Prominent filler before the helpful MC | position of the answer/recipe/price; words before first useful block |
| W4 | Slightly misleading/exaggerated title; mildly misleading claims (exaggerated product claims) | superlatives, "!!!", title-MC mismatch |
| W5 | Ads/SC significantly distract (follow-scroll ads, app-install interstitials, racy/shocking ads) | ad count, ad area, overlay types |
| W6 | Unsatisfying website/creator info for purpose; stores with weak customer service | About, Contact, phone, address, returns/shipping/payment policies, author bios |
| W7 | Mildly negative reputation | external reviews, complaint patterns |
| W8 | Inadequate E-E-A-T for purpose (YMYL advice without visible expertise) | bylines, credentials, reviewer, sources cited |
| W9 | Exaggerated or unverifiable self-claims of expertise | claims vs verifiable credentials |

**Step 3 - Positive evidence (decides Medium / High / Highest)** (§6-8, pp.68-84)
| Dimension | Medium | High | Highest |
|---|---|---|---|
| MC (effort, originality, skill, accuracy) | adequate, achieves purpose | high: well organized, edited, original photos/data, first-hand perspective, accurate | very high: among the best online; original research/reporting, primary sources, comprehensive, clear |
| Reputation (site for topic; creator for topic) | neutral or none | positive (awards, expert recommendations; for non-YMYL popularity/reviews) | very positive (professional societies, prestigious awards, "one of the best sources") |
| E-E-A-T | adequate | high: trustworthy; relevant experience/expertise shown; go-to source | very high: uniquely authoritative / most trusted for topic |
Rule: High needs at least one High dimension and no Low trigger; Highest needs at least one very-high dimension; YMYL pages need expertise-grade E-E-A-T, not just experience, for advice (§3.4.1 p.28).

**Scoring scale** (§3.0 p.19): 1 Lowest, 1.5 Lowest+, 2 Low, 2.5 Low+, 3 Medium, 3.5 Medium+, 4 High, 4.5 High+, 5 Highest. Between two, take the lower; between three, the middle (§10.0 p.92). **(inference)** For an audit report also output a 0-100 sub-score per dimension so changes can be tracked between scrapes, but the headline must be the 9-step scale with reasons.

### 3.2 Website-level rubric

| Q | What to check | Ref |
|---|---|---|
| S1 Who owns the site | legal entity name, About page, imprint, consistent across pages | §2.5.2 p.16 |
| S2 Contact/customer service fit for purpose | email, phone, address, form, support hours; for stores: payment, returns, exchanges, shipping | §2.5.3 p.18, §5.5 p.63 |
| S3 Data-handling trust | sites with login/forms/payments must give "extensive contact information" | §4.5.1 p.36 |
| S4 Reputation, by topic | independent search (-site:), Wikipedia, news, reviews, professional bodies, watchdogs; read review content | §3.3 pp.22-25 |
| S5 Topic coherence | site purpose vs what it publishes (rabbit site with cancer articles; seniors site with hundreds of unrelated articles = deceptive/scaled) | §4.7 pp.55, 58 |
| S6 Scale patterns | templated pages, PAA-style Q&A at scale, near-duplicates, substitution templates | §4.6.5 p.42, examples pp.53-55 |
| S7 Third-party sections | sponsored/partner/coupon sections unrelated to the core topic | §4.6.4 p.41 |
| S8 Domain history | Wayback topic shift | §4.6.3 p.40 |
| S9 Systemic breakage / no-MC pages | share of empty or broken pages | §9.2 p.85 |
| S10 Author system | named authors with bios, credentials, consistent personas, no stock/AI faces | §4.5.3 p.37, §5.6 p.63 |
| S11 Disclosures and terms | AI-generation disclaimers, "not intended for the general public", affiliate disclosure | example p.46 |

### 3.3 Machine-checkable vs judgement

| Signal | Machine (from our scrape) | Needs judgement (LLM + human) |
|---|---|---|
| Author byline present; author page exists; schema `author`/`Person`; reviewer ("medically reviewed by") | yes | whether credentials are real and relevant (§5.6) |
| About / Contact / Customer service / Imprint pages, phone, address, email, form | yes | adequacy for purpose (§5.5) |
| Store policies: returns, shipping, payment, privacy, terms | yes | accuracy, consistency (merchant example p.49: returns page naming another company) |
| Trust badges / third-party logos | detect presence | genuine affiliation (p.49) |
| Reviews on page: count, rating, dates, detail length | yes | authenticity, conflict of interest (§3.3.2, §3.4) |
| Credentials / licence numbers / memberships | extract | verification against registries (external) |
| Ad density: number of ad slots, ad area, MC start offset, sticky/overlay ads, interstitials | yes, on a rendered page without ad blocking (§0.4) | whether it "significantly distracts" or is "deliberate" |
| Dates: published, updated, `dateModified`, visible "last updated" | yes | whether the page needs updating (§9.4); fake-fresh dates (compare our scrape history) |
| Title vs MC alignment, superlatives, "!!!" | yes (similarity, lexicon) | degree of misleading |
| Filler before main answer | approximate (tokens before first answer-bearing block) | whether it's filler or useful context |
| Copied / near-duplicate within site and vs competitors | yes (existing duplicate and semantic-similarity features) | added value |
| Templated scale (same skeleton, swapped entity) | yes (structure hashing) | scaled abuse vs legitimate catalog |
| AI tell-tales ("As an AI language model", knowledge-cutoff text, truncated sentences) | yes | — |
| Citations / outbound references to authoritative sources | yes (counts, domains) | quality and consensus fit |
| Forms asking for SSN, PIN, bank, ID | yes | legitimacy |
| Topic coherence of site | yes (Themes module) | deceptive purpose |
| Factual accuracy, consensus fit, harm | no | yes |
| Reputation | partial (Semrush/Ahrefs give no reputation per §3.3.1 p.22; need web/news/review search) | yes |
| Experience shown (first-hand photos, testing details, "we used it for 3 months") | partial (original image detection, first-person testing language) | yes |

---

## 4. Mapping to the existing cards and modules

| Card / module | What the guideline adds | What it misses today |
|---|---|---|
| **#1 E-E-A-T & Trust Proof Audit** (library.py `eeat-trust-audit`) | Its classification (verifiable proof / unverified claim / disclosure) matches §5.6 p.63 ("not just ... claims of 'I'm an expert!'") and §3.3.1 p.22 (be skeptical of self-claims). | (a) No purpose/YMYL step: standards should rise with YMYL level (§2.3 p.13). (b) Trust treated as one of four equal columns; the guideline makes Trust the centre and the gate (§3.4 pp.26-27). (c) Only on-site evidence: no off-site reputation research, which is "required for all PQ rating tasks" (§3.3 p.22). (d) No conflict-of-interest check on reviews/testimonials (§3.4 p.27). (e) No experience-vs-expertise fit per topic (§3.4.1 p.28). (f) No contact/customer-service adequacy test for transactional pages (§5.5 p.63). (g) No deception checks: fake authors, AI personas, borrowed badges (§4.5.3 p.37, p.49). (h) Works per topic, not per page; gives no PQ rating. |
| **Content Auditor** (rulebook / brand guide) | The Lowest/Low checklists (§4-5) are a ready-made rulebook. | No built-in "Google PQ" rulebook; no harm/misleading screen; no title-mismatch, filler, ad-distraction rules. |
| **#4 AI Answer Readiness (GEO)** | §5.2.2 p.62: put "the most helpful and essential MC near the top"; §2.4.1 p.13 titles that summarize MC; §8.1 p.78 primary sources. These overlap with "direct answers" and "facts with numbers". | Readiness ≠ quality: a page can be quotable and still Low (copied, no E-E-A-T). Should add an E-E-A-T/trust gate and an originality check (§4.6.6), since AI-friendly paraphrase at scale is exactly the scaled-abuse pattern (§4.6.5 p.42, PAA Q&A example p.55). |
| **#13 AI Answer Content Draft** | Drafts must not create Low/Lowest signals: no invented testing claims (§4.5.3 p.37), no fake authors, no exaggerated titles, add original value over paraphrase (§4.6.6). | Needs a PQ self-check before review; must attach a real, verifiable author/reviewer for YMYL. |
| **#15 Content Decay & Refresh Queue** | §9.4 p.91: freshness is purpose-dependent; "Updating a page often does not make a page High Quality"; fake updated dates are Low/Lowest. | Treats stale dates as a problem for every page; should split "needs updating by purpose" (contact pages, medical guidance, prices) from "static by design"; flag date bumps without content change (we have scrape history to prove it); YMYL outdated advice is a harm risk, ranked first. |
| **#16 Head-to-Head Gap** / **#17 Brief Generator** | §7.1 p.72: calibrate against other pages on the same topic; "typical" = Medium. Originality and first-hand experience are what lift a page to High. | Briefs copy what competitors cover (risk of "summarized from other sources", §7.1) without asking for original data, photos, testing or expert input. |
| **#2/#11 Cannibalisation** | §4.6.5 / §4.6.6: many near-identical pages are a scaled-content signal. | Frame merges also as quality risk, not only ranking split. |
| **#3 Technical Hygiene** | §2.4.1 title as MC; §9.2 custom 404 quality; systemic broken pages = Lowest. | No 404-page quality, no ad/interstitial layout checks, no hidden-text check. |
| **#14 Competitor Radar** | §4.6.4 site reputation abuse, §4.6.5 scaled content: a competitor suddenly publishing hundreds of templated or off-topic pages. | Not flagged as a quality/spam pivot. |
| **#18 Executive Briefing** | A PQ distribution (share of pages Lowest..Highest by theme, client vs competitors) and YMYL risk is board-level. | No PQ KPI, no reputation KPI. |
| **Themes / Topical map** | Site purpose and topic coherence (§4.7 pp.55, 58). | Off-topic clusters not flagged as risk. |
| **Monitoring** | Hacked/spammed content (§4.6.2 p.39), date-only edits. | No spam-injection alert ("buy xanax" example p.52), no comment-spam alert. |
| **Backlinks** | Ahrefs DR is not reputation in this framework (§3.3.1 p.22, inference by analogy with Similarweb). | Reports should not present DR as "authority" in the E-E-A-T sense. |

---

## 5. Proposed new modules and analyst cards / agents

| # | Name | Output | Data needed | Priority |
|---|---|---|---|---|
| N1 | **Page Quality Rater** (agent + card) | Per page: purpose, YMYL level, MC/SC/Ads map, Lowest screens, Low triggers, positive evidence, PQ rating (9-step), reasons with citations, fixes. Site roll-up: PQ distribution. | Rendered scrape (ads on), page stamps, SEO inventory, site pages (About/Contact/policies/authors), reputation dossier (N2), similarity scores | **P1** |
| N2 | **Reputation Research agent** | Reputation dossier per website and per key author, by topic: sources, stance (very positive ... malicious), quotes, dates; review-pattern summary; "no information found" stated explicitly | Web search (the §3.3.3 query set), Wikipedia, news, review platforms, regulators/registries, charity watchdogs; Bright Data/SERP API; caching. Costs: external queries per site | **P1** |
| N3 | **YMYL Classifier** | Per page and per theme: clear/maybe/not + category + the two-question rationale; drives scrutiny level for every other card | Page text, Themes | **P1** (cheap; gates everything) |
| N4 | **Trust Infrastructure Checker** (deterministic module) | Checklist per site and page: About, Contact, phone/address, customer service, returns/shipping/payment policies, privacy/terms, author pages, reviewer lines, disclosures, badge affiliation, forms asking for sensitive data | Scrape only | **P1** (machine, no AI cost) |
| N5 | **Author & Credential Verifier** | Author inventory: personas, bios, credentials claimed, verification status, reuse of photos across names, AI-face suspicion, consistency across sites | Author pages, schema, external registries (licensing boards, LinkedIn-type sources where permitted) | P2 |
| N6 | **Scaled / Copied Content Detector** | Template clusters, near-duplicate rate, entity-swap templates, external overlap sample, AI tell-tales, unique-information ratio vs competitors | Existing duplicate/semantic similarity, structure hashing, sample exact-phrase searches | P2 |
| N7 | **Ad & Layout Experience Analyzer** | MC start offset, ad count/area, sticky/overlay/interstitial detection, filler-before-answer length, hidden text | Rendered DOM + screenshots, ad network patterns | P2 |
| N8 | **Claim & Consensus Checker** (YMYL) | Consequential claims extracted, checked against authoritative sources, flagged as consensus / debatable / contradicts / unsubstantiated | YMYL pages, trusted source list per vertical, web search | P2 (high value for health/finance clients) |
| N9 | **Freshness-by-Purpose** (upgrade of #15) | Pages that need updates by purpose; fake-fresh date detection (date changed, content unchanged); harmful outdated YMYL advice | Scrape history (Monitoring), dates | P2 |
| N10 | **Spam & Abuse Watch** (Monitoring add-on) | Alerts: injected spam, comment spam, off-topic third-party sections, expired-domain style topic shifts | Monitoring diffs, Themes | P3 |

---

## 6. Agent design notes: "Page Quality Rater"

### 6.1 System prompt essentials

- Role: "You rate one page (and the website it belongs to) against Google's Search Quality Rater Guidelines, Part 1 (version of 10 Dec 2026). Your goal is to judge how well the page achieves its purpose (§1.0 p.9)."
- Order is mandatory: purpose -> harm/deception/spam screens -> how well it achieves its purpose (§3.0 p.19). Harm overrides expertise (§11.0 p.93).
- Evidence rule: every finding cites the page passage, the URL of the supporting page (About, policy, author), or the external source; "not found" must name what was searched.
- Independent sources beat self-description (§2.5 p.15); be skeptical of self-claims and conflicts of interest (§3.3.1 p.22, §3.4 p.27).
- Do not penalise: ads per se (§2.4.3), small sites with no reputation (§3.3.5), aliases on forums (§2.5.2), paywalls/logins (§4.5.4), page type (§2.2), AI use per se (§4.6.6), lack of updates on static content (§9.4), opinions you dislike (§0.2, §4.1).
- Be strict: average pages are Medium; High needs a demonstrable reason (§7.1 p.72). Ties go down (§10.0 p.92).
- Scope limits **(inference)**: you cannot click through functional MC, so mark tool/cart/form functionality "not tested"; state that ratings are a quality assessment, not a ranking prediction (§0.1 p.6).
- Do not let the persona override evidence: the existing card persona ("Search Quality Rater turned principal SEO auditor") is fine, but the prompt must embed the checklists, not rely on memory of older guideline versions (E-A-T vs E-E-A-T; examples in this version mention "E-A-T" in two places, p.64).

### 6.2 Output format (one page)

```
## Page Quality: <URL>
Rating: <Lowest..Highest, with +>  (score 1-5 in halves)   Confidence: high/medium/low
Purpose: <one sentence>   Page type: <type>   Primary creator: <website/author/users>
YMYL: <clear/maybe/not> - <category> - <why, per p.13 questions>
Trust need: <high/normal/low>

### Step 1 Lowest screens
| Code | Result (clear / hit / suspect / not checked) | Evidence (citation) |

### Step 2 Low triggers
| Code | Result | Evidence |

### Step 3 Positive evidence
| Dimension | Level (none/adequate/high/very high) | Evidence |
MC (effort, originality, skill, accuracy) | Reputation (site, creator) | E-E-A-T (E, E, A, T)

### Why this rating (3-5 sentences, guideline sections cited)
### What would raise it one level (ranked fixes, each tied to a trigger)
### Not checked / needs a human (e.g. functional MC, offline reputation)
```
Site roll-up: table of pages x rating, distribution by theme and YMYL level, site-level findings S1-S11, client vs competitors.

### 6.3 Calibration examples (from the guideline; use as few-shot anchors)

| Rating | Example (guideline) | Key reason | Ref |
|---|---|---|---|
| Lowest | Praying-mantis article with "praying mollusks" and "no poisonous snakes" | multiple odd inaccuracies, likely auto-generated; untrustworthy "no matter how this content was created" | §4.7 p.45 |
| Lowest | Parenting article on a site whose terms say articles are AI-generated "for AI enthusiasts and not intended for general public" | deceptive purpose; terms contradict presented purpose | p.46 |
| Lowest | Dry-socket medical page with no owner, contact or author | YMYL with no responsibility information | p.49 |
| Lowest | Nike shoe store: thin contact page, returns page naming another company, unaffiliated BBB/Google logos | inadequate info + scam characteristics | p.49 |
| Lowest | Bulldog wrinkle wipes "best" page from Amazon data in a template | auto-generated, no added value, deceptive, affiliate-only; disclosure doesn't save it | p.54 |
| Lowest | Car error code P2570 template with missing key fact | templated, keyword repetition, no owner info | p.53 |
| Lowest | Cancer article starting "As a language model..." | scaled content abuse on YMYL | p.55 |
| Lowest | Rabbit-breeder site with hundreds of PAA-style health Q&As; seniors site with chickens Q&A | scaled abuse + deceptive site purpose | pp.55, 58 |
| Lowest | Sponsored supplement "review" on a news site | site reputation abuse + conflict of interest | p.57 |
| Lowest | ruralschools.org now about Hong Kong lottery | expired domain abuse | p.56 |
| Lowest | "Buy Xanax" spam injected on a US Green Building Council page | hacked/spammed | p.52 |
| Lowest | Ads pushing MC to the bottom | deliberately obscured MC | p.51 |
| Low | Nuclear power article paraphrased with errors (Lowest+ to Low) | inaccuracies, low E-E-A-T | p.64 |
| Low | Stock-picking advice with commonly known tips, no financial expertise | YMYL without expertise | p.66 |
| Low | How long the flu lasts, no medical expertise shown | YMYL without expertise | p.66 |
| Low | Apple pie recipe without crust instructions | MC lacks essential information | p.66 |
| Low | Butterbeer recipe buried under unrelated content, ads, interstitials | filler + distracting ads | p.67 |
| Low | Summary of a discussion page | low effort/originality vs source | p.65 |
| Medium | Short Wikipedia article on baroque pearls; cookbook-author recipe on a newspaper with no reviews | nothing wrong, nothing special | pp.69-70 |
| Medium | Dance forum on washing ballet shoes, cluttered but experienced posters | mixed with redeeming E-E-A-T | p.89 |
| Medium | Custom 404 with only a homepage link | adequate | p.86 |
| High | Local fish & chips About page | authoritative about itself, original | p.74 |
| High | Popular store backpack page with detailed customer service | trust + positive reputation | p.75 |
| High | Knitting forum post by a 20-year sock knitter with own photos | experience + original content | p.89 |
| Highest | Recipe blog documenting extensive cookie experiments | very high experience + original MC | p.83 |
| Highest | Store's own backpack page with 600 reviews | maker = authoritative, very positive reputation | p.83 |
| Highest | NIH-institute BMI calculator; hospital health page | uniquely authoritative YMYL source | p.82 |
| Highest | Q&A on cancer survival answered with life experience | experience is the right E-E-A-T for this purpose | p.90 |

### 6.4 Implementation notes **(inference)**
- Run N3 (YMYL) and N4 (trust infrastructure) deterministically first; only send the LLM the page plus those results, to cut cost.
- Reputation (N2) is per website, cache it per project and refresh monthly; never let a missing dossier lower a score (§3.3.5).
- Sample several pages per site before calling scaled abuse, as the guideline does (§4.6.5 p.42).
- Keep a "needs human" list for harm, consensus and reputation calls; client-facing reports should phrase Lowest findings carefully (e.g. "matches the guideline's description of ..."), since they accuse of deception.
- Version the rubric with the guideline date (2026-12-10) so a later revision can be diffed.
