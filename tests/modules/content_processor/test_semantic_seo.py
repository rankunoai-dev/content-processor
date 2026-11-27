"""SEO and cannibalisation columns on semantic pairs: canonicals, indexing, intent, survivor."""

from __future__ import annotations

from src.modules.content_processor.analysis.semantic import SemanticPage, SemanticPair
from src.modules.content_processor.analysis.semantic_report import (
    PageSeo,
    SeoContext,
    canonical_status,
    pair_seo,
)

H = "https://www.insurer.com"


def _page(path: str, **over: object) -> SemanticPage:
    base: dict[str, object] = {
        "url": f"{H}{path}",
        "website": "Insurer",
        "title": "Term life insurance | Insurer",
        "h1": "Term life insurance",
        "section": path.strip("/").split("/")[0],
        "page_type": "product",
        "published": "",
        "robots_meta": "",
        "canonical_self": True,
        "paragraphs": [],
        "captured_words": 500,
        "placeholder": False,
        "own_words": 500,
        "canonical": f"{H}{path}",
    }
    base.update(over)
    return SemanticPage(**base)  # type: ignore[arg-type]


def _pair(a: SemanticPage, b: SemanticPage, tier: str = "High") -> SemanticPair:
    return SemanticPair(
        a=a.url, b=b.url, meaning=0.9, overlap=0.5, same_text=None, tier=tier, why=""
    )  # type: ignore[arg-type]


def test_a_canonicalised_pair_is_already_consolidated() -> None:
    a = _page("/term-life-old", canonical=f"{H}/term-life")
    b = _page("/term-life")
    assert canonical_status(a, b) == "Canonicalised: A → B (already consolidated)"
    row = pair_seo(_pair(a, b), a, b, None)
    assert row["Survivor URL"] == b.url and row["SEO action"].startswith(
        "Keep: already consolidated"
    )
    assert canonical_status(_page("/x"), _page("/y")) == "Competing: both self-canonical"
    assert canonical_status(_page("/x", canonical=""), _page("/y")).startswith(
        "Competing: A no canonical"
    )


def test_noindex_and_different_intent_are_never_merged() -> None:
    a, b = _page("/a", robots_meta="noindex, follow"), _page("/b")
    row = pair_seo(_pair(a, b), a, b, None)
    assert row["Indexable"] == "A noindex" and row["Survivor URL"] == b.url
    guide = _page(
        "/learn/what-is-term-life", title="What is term life insurance?", h1="What is term life?"
    )
    quote = _page("/term-life-quotes", title="Term life insurance quotes", h1="Get a quote")
    seo = SeoContext(
        funnel={
            "insurer.com/learn/what-is-term-life": "learn",
            "insurer.com/term-life-quotes": "decide",
        }
    )
    row = pair_seo(_pair(guide, quote), guide, quote, seo)
    assert row["Intent check"].startswith("Different intent (learn | decide)")
    assert row["SEO action"].startswith("Differentiate, do not merge") and row["Survivor URL"] == ""


def test_the_survivor_is_chosen_by_conversions_then_content() -> None:
    a, b = _page("/a"), _page("/b")
    seo = SeoContext(
        pages={
            "insurer.com/a": PageSeo(ga_conversions=3, gsc_clicks=900),
            "insurer.com/b": PageSeo(ga_conversions=12, gsc_clicks=100),
        },
        source="test",
    )
    row = pair_seo(_pair(a, b, "Copy"), a, b, seo)
    assert (
        row["Survivor URL"] == b.url
        and row["Why this survivor"] == "more GA4 conversions (12 vs 3)"
    )
    assert (
        row["SEO action"] == "Urgent: both target the same title or H1. "
        f"301 redirect {a.url} to {b.url} (the same content)."
    )
    assert row["GA4 conversions A"] == 3 and row["GSC clicks B"] == 100
    long, short = (
        _page("/long", own_words=900, title="Annuities", h1="Annuities"),
        _page("/short", own_words=300, title="Whole life", h1="Whole life"),
    )
    row = pair_seo(_pair(long, short), long, short, None)
    assert (
        row["Survivor URL"] == long.url
        and "more own content (900 vs 300 words)" in row["Why this survivor"]
    )
    assert row["Same title or H1 target"] == "no" and "Keywords A" not in row


def test_error_pages_are_fixed_and_reused_templates_are_rewritten() -> None:
    err, news = (
        _page("/errors", title="Error", h1="Error"),
        _page("/jhvnewsletter", title="Error", h1="Error"),
    )
    row = pair_seo(_pair(err, news, "Identical"), err, news, None)
    assert row["SEO action"].startswith("Not a content duplicate") and row["Survivor URL"] == ""
    ach = _page("/forms/ach", title="ACH form", h1="ACH form")
    ben = _page("/forms/beneficiary", title="Change of beneficiary", h1="Change of beneficiary")
    row = pair_seo(_pair(ach, ben, "Identical"), ach, ben, None)
    assert row["SEO action"].startswith("Different items on one template")
    assert "do not redirect" in str(row["SEO action"]) and row["Survivor URL"] == ""


def test_titles_are_compared_without_accents_spacing_or_a_shared_template_h1() -> None:
    oura, plain = (
        _page("/oura-2", title="Collaboration with ŌURA"),
        _page("/oura", title="Collaboration with OURA"),
    )
    assert (
        pair_seo(_pair(oura, plain, "Identical"), oura, plain, None)["Same title or H1 target"]
        == "yes"
    )
    spaced, word = (
        _page("/c1", title="/C O R R E C T I O N -- Fund/"),
        _page("/c2", title="CORRECTION - Fund"),
    )
    assert pair_seo(_pair(spaced, word, "Identical"), spaced, word, None)["Title overlap"] == 1.0
    f1 = _page("/f1", title="Online submission form (ACHEFTFM)", h1="How to use eSignature")
    f2 = _page(
        "/f2",
        title="Online submission form (change of beneficiary form)",
        h1="How to use eSignature",
    )
    row = pair_seo(_pair(f1, f2, "Identical"), f1, f2, None)
    assert row["Same title or H1 target"] == "no" and row["SEO action"].startswith(
        "Different items on one template"
    )


def test_a_group_of_copies_shares_one_clean_survivor_and_corrections_are_reissues() -> None:
    """The John Hancock case: a release, its CORRECTION, and a letter-by-letter copy.

    The mangled copy has the most words but must not survive; all three share one survivor.
    """
    from src.modules.content_processor.analysis.semantic_report import survivor_groups

    original = _page(
        "/news/2024/11/apple-watch",
        title="Apple Watch Series 10 | Insurer",
        h1="Apple Watch Series 10",
        own_words=1032,
    )
    clean = _page(
        "/news/2024/12/correction-insurer",
        title="CORRECTION - Insurer | Insurer",
        h1="CORRECTION - Insurer",
        own_words=1086,
    )
    mangled = _page(
        "/news/2024/12/c-o-r-r-e-c-t-i-o-n-insurer",
        title="C O R R E C T I O N - Insurer",
        h1="/C O R R E C T I O N -- Insurer/",
        own_words=1095,
    )
    pairs = [
        _pair(original, clean, "Copy"),
        _pair(original, mangled, "Copy"),
        _pair(clean, mangled, "Identical"),
    ]
    pages = {p.url: p for p in (original, clean, mangled)}
    best = survivor_groups(pairs, pages, None)
    assert {best[u].url for u in pages} == {clean.url}, "one survivor, the clean address"
    rows = [pair_seo(p, pages[p.a], pages[p.b], None, best[p.a]) for p in pairs]
    assert all(r["Survivor URL"] == clean.url for r in rows)
    assert rows[0]["SEO action"].startswith("A re-issued release")
    assert str(rows[1]["SEO action"]).startswith(f"Both are copies of {clean.url}")
    assert f"301 redirect {mangled.url} to {clean.url}" in str(rows[2]["SEO action"])
    assert "re-issued" not in str(rows[2]["SEO action"]), "two copies of one correction"


def test_a_moderate_pair_never_gets_a_redirect_even_when_one_page_is_noindex() -> None:
    press = _page("/news/oura", title="Collaboration with OURA | Insurer", h1="OURA")
    podcast = _page(
        "/podcasts/healthspan", title="Healthspan | Insurer", h1="Healthspan", robots_meta="noindex"
    )
    row = pair_seo(_pair(press, podcast, "Moderate"), press, podcast, None)
    assert "301" not in str(row["SEO action"]) and "do not merge or redirect" in str(
        row["SEO action"]
    )
    assert "hidden from search (noindex)" in str(row["SEO action"]) and row["Survivor URL"] == ""
