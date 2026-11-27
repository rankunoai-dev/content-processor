# Statement contradiction audit

Status: **built 2026-11-27** on `feat/statement-audit` (`src/modules/content_processor/analysis/statements.py`, `analysis/nli_local.py`). Part of the project report bundle: `<project>_statement_contradictions.xlsx` (+ `.json` for the Downloads module, report key `statement_contradictions`). Phase 2 of `INVESTIGATION_DUPLICATES_CONTRADICTIONS_SEMANTIC.md` §5.3.

## Why a second contradiction report

The topic report (`<project>_contradictions_by_topic.xlsx`, `analysis/topics.py`) compares **values**: times, amounts, percentages, ages, phone numbers, emails. A statement without a number ("the disease ends through Covaxin" against "ends through XYZ"; "covered" against "not covered") is invisible to it. The old R4 pair report could not help either: its claim extractor keeps only sentences with a number, date, negation or condition, it pairs by shared words, and its judge needs a chat model on Ollama (off: `disabled(no_local_provider)` on John Hancock).

**Meaning search alone cannot decide.** Two sentences that contradict each other about the same subject sit close together in embedding space, exactly like two that agree. So the knowledge base's embeddings are used to **pair** statements about the same subject, and judges decide.

## How it works

| Step | What happens |
|---|---|
| Statements | Every sentence of each client page's own content (main content, site furniture removed by the semantic module's rule). Set aside and counted: fragments (< 6 words), run-ons (> 70), questions, calls to action ("Learn", "Call", "Tune in"...), worked examples and hypotheticals, statements about the page's own item ("this episode", "the sixth episode", "issue 12"), placeholder pages |
| Pairs by meaning | Each statement's nearest statements on other pages, cosine >= `CP_STATEMENT_MIN_SIMILARITY` (0.80), up to 5 each, `CP_STATEMENT_MAX_PAIRS` (20,000) in all. Vectors from the knowledge base's model (bge-m3 on a model server, else the CPU model), cached in the semantic cache |
| Rule signals | Different figures for the same thing (the topic report's reader: ranges, "business days"; "up to / as little as / from / at least" checked as ranges); a negation flip; opposite words (required / optional, included / excluded, always / never...); one answer swapped in the same sentence |
| Ruled out before any judge | The same statement in other words (agreement); a range and a figure inside it; a swap in the sentence's subject, before its main verb ("Fund A pays" / "Fund B pays"); a swap naming each page's own subject (found in its address or title: each episode page names its own guest) |
| Dates first | Different years in the sentences, different "as of" dates, pages published 31+ days apart, or both news/press pages -> **Superseded by date** (kept only with a rule signal) |
| Conditions | Different websites of the client, product or fund codes (US state postal abbreviations are not codes), places (countries, US states, Canadian provinces), audiences -> **Differs by condition** (kept only with a rule signal) |
| Outdated but still live | An undated page disagreeing with a dated one: the evergreen page probably still says what has since changed |
| Judge | `cross-encoder/nli-deberta-v3-xsmall` (Apache-2.0, 87 MB 8-bit ONNX, CPU, downloaded once into `CP_MODEL_CACHE_DIR`), both ways round. It reads only pairs that can still become contradictions: no date or condition reason, and a rule signal or meaning >= 0.88; at most 3,000 (strongest first; the report says when the cap is hit) |
| Verdict | Rule signal + model contradiction >= 0.5 -> **Contradiction**; model alone >= 0.85, or a rule with no model -> **Probable (check)**; a rule signal the model reads as agreement (entailment >= 0.6) -> dropped and counted |
| Softeners | Hedged wording ("typically", "may", "up to") and statements attributed to a person (quotes, "said") are kept, marked in Why, never High |

The model does not understand dates: it scores two fund notices from different years as a 1.00 contradiction. That is why dates and conditions are decided **before** it, never after.

## Workbook

Contradictions, Probable (check), Outdated but still live, Superseded by date, Differs by condition (columns: Topic, Statement A / Page A / URL A, Statement B / Page B / URL B, Why, Rule signals, Model: contradiction, Model: agreement, Meaning similarity, Severity, Dated A / B, Recommended action, Approved answer, Pair ID), **Breaking points** (every rule that set a sentence or a pair aside, how often, with an example), How to read, Websites used. Contradictions are grouped into topics (statements linked through contradicting pairs). `Pair ID` is stable across rebuilds.

## Settings

`CP_STATEMENT_AUDIT_ENABLED` (true), `CP_STATEMENT_MIN_SIMILARITY` (0.80), `CP_STATEMENT_MAX_PAIRS` (20,000), `CP_STATEMENT_MAX` (60,000 sentences), `CP_NLI_LOCAL` (true; false = rules only), `CP_NLI_MODEL`, `CP_NLI_THREADS` (2). Memory: the model takes about 300 MB while it runs; sentence vectors are cached on disk. Tests never load the model (`tests/conftest.py`).

## Measured on John Hancock (27 Oct scrape, 303 pages, mostly press releases)

| Run | Contradictions | Why it changed |
|---|---|---|
| First rules | 9 + 8 probable | all podcast pages saying which episode they are ("In the sixth episode of Longer.") |
| + page's own item | 3 | podcast pages naming their own guest ("Tune in to hear Josh / Katie and David") |
| + page's own subject, "Tune in" as a call to action | 0 | |
| + dates before conditions | 0 | "BOSTON, MA" was read as a fund code and filed dated press releases under conditions |

2,764 statements, 4 s with cached vectors (the first run embeds every sentence on the CPU), 3 to 19 pairs read by the model. The real test is the scrape of 27 Nov with the help-center and life-insurance pages (see the lane log).

## Measured on John Hancock's full scrape (27 Nov, 670 web pages, 15,976 statements)

First run: 23 contradictions, 7 probable, 61 outdated but still live. Read by hand:
- **Real:** the issuing company's address in the legal footer, "200 Berkeley Street" on some pages and "197 Clarendon Street" on others (the old headquarters); the Longevity Preparedness Index sample, "1,307 Americans" on some pages and "1,340" on the index page; the disclosures' web address, "JohnHancockInsurance.com" against "JohnHancock.com"; contact hours that differ between Contact us and the life-insurance help center.
- **Noise, now ruled out:** typography ("Grail’s" / "Grail's", "FDIC- insured"), spelling or grammar ("corresponds" / "correspond"; most of the 61 outdated rows), synonyms the model confirmed ("submit for processing" / "for review", "rider" / "policy"), and phone numbers of different departments listed as contradictions.
- **Rules added:** statements equal in letters and digits are agreement; a one-word swap within two letters is spelling (never for anything with a digit); a negating prefix (in-, un-, non-, dis-, im-, ir-, il-) is an opposite; a swapped ordinary word ("different wording") or a different phone or email ("different contact details") is at most Probable; a swapped number or capitalised name stays a contradiction; a figure, contact or negation signal wins over the subject rule, which needs a known verb.

## Not done yet

- Languages other than English for the judge (the model is English-only; pairs still come from the multilingual embeddings, rule signals still work).
- A reviewer decision column carried forward by `Pair ID` (as R4 has).
- Competitor-side audits (a competitor contradicting the client is never a contradiction; a competitor's own internal contradictions could be offered as a sales insight).
