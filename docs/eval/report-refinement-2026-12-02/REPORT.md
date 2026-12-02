# John Hancock reports, rebuilt the way the analysts refined them

2 December 2026 · bundle `20261202-115516` (in the app, John Hancock project, Reports) · scrape of 27 Nov 2026, 670 pages · the same meaning model as the 1 Dec reports (CPU MiniLM) · Search Console clicks and impressions for 3 months from the analysts' export (577 pages; the project's own GSC import covers 40).

Inputs: the engine's reports of 29 Nov to 1 Dec and the analysts' refined versions (`John_Hancock_semantic_similarity_final.xlsx`, `John_Hancock_duplication_Final.xlsx`, `John_Hancock_statement_contradictions_Final.xlsx`). The three SharePoint links need a RankUno sign-in and could not be opened here. The Downloads copies with the same names were used; if the SharePoint versions are newer, send them and the comparison is re-run.

Workbooks: [similarity](John_Hancock_semantic_similarity.xlsx), [duplication](John_Hancock_duplication.xlsx), [statement contradictions](John_Hancock_statement_contradictions.xlsx).

## What the analysts changed, and what the engine now does by itself

| Analysts' change | Engine now |
|---|---|
| Summary sheet in plain English, live counts | Summary first in every workbook: what was done, the important point, counts per sheet and verdict (COUNTIF formulas), what to do first, where to look |
| "Logic used" sheet with the false-positive rules | Logic used: method in order, sheet by sheet, the review rules in the order they apply |
| "Worth working?" + Reason on every row, green / grey rows | The same columns, filled by rules; four values: Worth working (green), **Needs analyst review (yellow)**, Low priority (blue), False positive (grey). Drop-down; colours follow the cell |
| A note on each header and a description line | A note on every header and a grey description row under it |
| Technical columns removed (run id, badges, evidence ids, pair basis, website columns, funnel, keywords ...) | Left out of the Excel file (still in the JSON copy for tools) |
| Sheets removed (Topic hubs, Recurring series, Repeated blocks, Flags, Websites used, How to read, Breaking points) | Left out of the Excel file; their key counts are on the Summary |
| GSC clicks and impressions added (All pages, Similar content-GSC) | GSC (3 months) columns on All pages and on Similar content when the project has them (one sheet, not two) |
| Identical and Copy rows marked pink on Similar content | Pairs with the same wording are no longer in the similarity report: they are in the duplication report |

## Edge cases found and fixed

1. **Standing text paired unrelated pages.** Disclaimers ("not intended to provide advice"), issuer statements ("Insurance products are issued by ..."), the "One of the largest life insurers ..." and "John Hancock Retirement is the U.S. retirement business ..." paragraphs of press releases, the "Stay Connected" consent text, the docuseries sign-up form, program small print (Vitality, Apple Watch, Galleri), "Already have an agent" prompts, related-article link cards. They were dropped only when repeated word for word on 15+ pages, so their many versions ("ten million" / "10 million", a year, one sentence added) stayed in. Now every version is grouped into one family (358 families on John Hancock) by words, by the scrape's "legal" marking, or by heading, and left out of the similarity and duplication checks.
2. **The same wording in the similarity report.** Identical and copy-level pairs (40 on John Hancock) are listed only in the duplication report; any pair already in the duplication report is never repeated in the similarity report; a same-wording pair the five-word check missed is added to the duplication report (1: `ltc-rider-claims` and `long-term-care/claims`).
3. **Same-intent disclaimers that contradict each other** stay in the contradiction check and are named: "The same issuer statement on both pages gives a different detail (02210 vs 02116). Keep one version everywhere" (28 rows: 12 on Contradictions, 18 on Outdated).
4. **Help pages built from one template** (the 33 e-signature form pages) were mistaken for fund notices (a form title contains "electronic *fund* transfer"): recurring-notice rule now news pages only; the pairs are worth working as templated siblings, as the analysts marked them.
5. **One release at two addresses**: hyphen variants (`john-hancock--governor-healey--`), letter-by-letter slugs (`c-o-r-r-e-c-t-i-o-n`), HTML entities (`and-x14c-ura` for "ŌURA", accents folded before comparing).
6. **Error and placeholder pages**: /errors and /jhvnewsletter (lorem ipsum), /errors/404 and /errors/500. Two such pages: worth working. A normal page showing the error page's text: needs analyst review (a soft 404, or content the scrape did not capture).
7. **Contradiction look-alikes**: a compliance approval code (`10595.MLINY...`), a footnote number, the same offer in other words ($25 Apple Watch) are false positives; different business hours (9:00-5:00 vs 8-6), a scope swap (all / certain products) and a different web address (JohnHancock.com vs JohnHancockInsurance.com) are real conflicts; different phone numbers need an analyst (often another service line).
8. **Same-topic pairs with no shared paragraph** (156) are counted on the Summary, not listed.

## Compared with the analysts' marks (pairs matched by URL)

| Sheet | Analysts | Now | Rows in both | Same verdict |
|---|---|---|---|---|
| Duplicate pages (80%+) | 926 | 356 | 355 | **355 of 355** |
| Partial overlap (50-80%) | 8,043 | 7,287 | 5,542 | 5,542 of 5,542 |
| Contained pages | 9 | 109 | 0 | - |
| Contradictions | 12 | 12 | 12 | 12 of 12 |
| Probable (check) | 29 | 29 | 29 | 13 of 29 (see below) |
| Outdated but still live | 21 | 21 | 21 | 21 of 21 |
| Superseded by date | 1,445 | 1,445 | 1,445 | see below |
| Differs by condition | 2 | 2 | 2 | see below |
| Similar content | 518 | 147 | 138 | analysts did not mark rows |

Why rows left:
- **Duplicate pages, 571 gone**: all fund notices the analysts marked false positive. With the issuer statement and the "About Manulife Investment Management" paragraph left out, they no longer reach 80% (1,725 of them are now on the 50-80% sheet, still false positive).
- **Partial overlap, 15 docuseries pairs and 1 contact pair gone**: their only shared text was the sign-up form and "talk to a professional" prompts, now standing text. The analysts kept them "to check if we can add more unique content": the docuseries episode pages have 20 to 80 words of their own; they are listed as thin on All pages.
- **Contained pages, 109 new**: short fund notices inside longer ones once the boilerplate is out, all false positive.
- **Similar content, 380 gone**: 57 Identical and 18 copy-level pairs (now in the duplication report); 17 High pairs that no longer score high once the company boilerplate is out (for example the retirement press releases sharing "John Hancock Retirement is the U.S. retirement business ..."); 288 same-topic pairs that no longer share a paragraph or reach 0.70 once disclaimers and other standing text are out.

Where the first review differs from the analysts' cells:
- **Superseded by date (1,438) and Differs by condition (2)**: the analysts' cells say Worth working ("not necessarily a concern but worth a double check", "changed to Worth Working just to be sure"), while their Logic sheet says dated figures and different conditions are false positives. The engine follows the Logic sheet; 7 dated pairs on ordinary pages (not fund notices or news) are yellow.
- **Probable (16)**: 9 the analysts marked worth working with a reason that says "wording only" or "same offer" (false positive by their own rules); 7 phone-number or dated-promotion rows are yellow, as the analysts' notes call them a judgement call.

## Needs analyst review (yellow)

- Similarity: 8. Two Copy pairs on a tier edge (the December 2024 correction and the 2023 Apple Watch release), one High pair on a tier edge, a Copy pair with different buying stages, and 4 same-topic pairs that target the same title (group vs individual annuities FAQ and forms; the Longevity Preparedness Index page and its two score pages).
- Contradictions: 14. 6 different phone numbers, 1 model-only, 7 dated statements on ordinary pages.
- Duplication: none on John Hancock (the rules decide every row).

## Worth working

- Duplication: 317 pairs on the 80%+ sheet (e-signature templated siblings, one release on two addresses, corrections, error pages), 1 partial.
- Similarity: 2 High pairs (two investment-management releases saying the same; the docuseries premiere release and the docuseries hub).
- Contradictions: 12 + 6 + 21 = 39 (issuer address and ZIP, survey sample size, Galleri age, contact web address, eligibility wording, business hours, all vs certain products).
