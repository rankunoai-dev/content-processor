"""Match planned pages to the client's addresses, decide what to do, and rank the work.

- One address serves one planned page. The pair with the strongest evidence wins; the
  other page is built, and its notes say which address ranks for it today.
- Extra visits = searches x (click rate at the position the page can reach - click rate
  now). The reachable position comes from the difficulty; unknown difficulty is neutral.
- Priority = extra visits x business fit x closeness to buying / effort. Every factor is
  kept, so anyone can recompute it.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Final, Literal
from urllib.parse import urlsplit

from src.modules.content_processor.analysis.semantic_report import join_key
from src.modules.content_processor.knowledge.numeric import np
from src.modules.research.build import estimated_visits
from src.modules.topical_map.collect import path_words
from src.modules.topical_map.learn import Embed, group_key, stems, text_vectors
from src.modules.topical_map.models import (
    FIT_WEIGHT,
    Action,
    ClientPage,
    Keyword,
    PageType,
    PlannedPage,
    SitePage,
    ThemeList,
)
from src.modules.topical_map.organise import SELLS, Group, PageGroup

__all__ = ["client_position", "plan_pages", "reachable"]

FUNNEL: Final[dict[PageType, Literal["TOFU", "MOFU", "BOFU"]]] = {
    "Service page": "BOFU",
    "Product page": "BOFU",
    "Comparison": "BOFU",
    "Industry page": "MOFU",
    "Local page": "MOFU",
    "How-to": "MOFU",
    "Template or tool": "MOFU",
    "Guide": "TOFU",
    "Definition": "TOFU",
}
FUNNEL_WEIGHT: Final = {"BOFU": 1.0, "MOFU": 0.7, "TOFU": 0.4}
EFFORT: Final[dict[str, float]] = {"Fix": 0.7, "Improve": 1.0, "Defend": 1.5, "Build": 2.0}
SAME_SUBJECT: Final = 0.50
"""An address is about a page's subject at this closeness, even when it does not rank."""
RANKS_AND_FITS: Final = 0.40
RANKS_LOOSE: Final = 0.25
WORDS_SHARED: Final = 0.65
"""Share of a search's words (rare ones weigh more) an address must use to be about it."""
_FAR: Final = 101
RANKS: Final = "ranks for it"
COVERS: Final = "about the subject (by its wording)"
_EVENT = re.compile(
    r"/(webcasts?|webinars?|podcasts?|news(room)?|press[^/]*|events?|bulletins?|research-reports?"
    r"|white-?papers?|case-stud(y|ies)|download|careers?)(/|$)"
)
_ARTICLE = re.compile(r"/(blogs?|articles?|insights?|resources?|glossary)(/|$)")
NARROWER: Final = 0.15
"""Taken off when all of an address's words are about something narrower."""
SAME_SUBTHEME: Final = 0.08
HARD: Final = 60
UNKNOWN_KD: Final = 50
"""Difficulty used in a page's score when no source gave one."""
NEAREST: Final = 25


def client_position(word: Keyword, domains: Sequence[str]) -> tuple[int, str] | None:
    """The client's place for a search: Search Console's when it has one, else the tools'."""
    if word.gsc_position and (word.gsc_impressions or 0) >= 10:
        return max(1, round(word.gsc_position)), word.gsc_url
    found = [word.positions[d] for d in domains if d in word.positions]
    return min(found) if found else None


def reachable(difficulty: float | None, now: int | None, seen: bool) -> int | None:
    """The position a good page can expect within a year; None when it is out of reach.

    `now`: the client's position; `seen`: someone in the project ranks for the search.
    """
    if difficulty is None:
        return 6 if seen else None
    if difficulty >= HARD:
        return 9 if now is not None and now <= 30 else None
    return 3 if difficulty < 25 else 4 if difficulty < 40 else 6


def _place(group: Group, domains: Sequence[str]) -> tuple[int, str] | None:
    places = [p for k in group.members if (p := client_position(k, domains)) is not None]
    return min(places) if places else None


def _difficulty(group: Group) -> float | None:
    return next((k.difficulty for k in group.members if k.difficulty is not None), None)


def _matches(
    pages: Sequence[PageGroup],
    known: Mapping[str, ClientPage],
    domains: Sequence[str],
    embed: Embed | None,
    topics: Mapping[str, SitePage],
) -> dict[int, tuple[ClientPage, str]]:
    """Page number -> (the client address that should serve it, why)."""
    addresses = [
        p
        for p in known.values()
        if urlsplit(p.url).path.strip("/") and not p.listing and p.canonical_key not in known
    ]
    ranks: list[dict[str, float]] = []
    best: dict[tuple[int, str], int] = {}
    for n, page in enumerate(pages):
        strength: dict[str, float] = {}
        for g in page.groups:
            place = _place(g, domains)
            if place is not None and place[1] and place[0] <= 50:
                key = _resolve(join_key(place[1]), known)
                best[n, key] = min(place[0], best.get((n, key), _FAR))
                strength[key] = strength.get(key, 0.0) + math.sqrt(g.weight + 1) / place[0]
        ranks.append(strength)
    if not addresses or not pages:
        return {}
    names = [f"{p.name} {p.groups[0].head.keyword}" for p in pages]
    # a page is also known by the names of the pages that point to it
    others: dict[str, list[str]] = {}
    for a in known.values():
        if a.canonical_key in known and len(others.setdefault(a.canonical_key, [])) < 2:
            others[a.canonical_key].append(path_words(a.url))
    texts = [
        " ".join([a.h1 or a.title, path_words(a.url), *others.get(a.key, [])]) for a in addresses
    ]
    # wording first: only addresses near some page, or ranking for one, are read by meaning
    plain = text_vectors([*names, *texts], None)
    rough = plain[: len(names)] @ plain[len(names) :].T
    near = {int(i) for row in rough for i in np.argsort(-row)[:NEAREST]}
    ranking = {key for strength in ranks for key in strength}
    kept = sorted(near | {i for i, a in enumerate(addresses) if a.key in ranking})
    addresses = [addresses[i] for i in kept]
    texts = [texts[i] for i in kept]
    vectors = text_vectors([*names, *texts], embed)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = vectors / np.where(norms == 0, 1, norms)
    close = vectors[: len(names)] @ vectors[len(names) :].T
    row_of = {a.key: i for i, a in enumerate(addresses)}
    used = [set(stems(t)) for t in texts]
    counts = Counter(w for words in used for w in words)
    options: list[tuple[float, int, int, str]] = []
    serves = Counter[str]()  # an address goes to the page whose searches it serves most
    for strength in ranks:
        serves.update(strength)
    for n, strength in enumerate(ranks):
        wanted = {w for g in pages[n].groups for w in stems(g.head.keyword)}
        # a little for size, so that of two equal claims the bigger page wins
        size = 0.03 * math.log10(1 + sum(g.weight for g in pages[n].groups))
        seen = set()
        for key, value in strength.items():
            i = row_of.get(key)
            place = _place(pages[n].groups[0], domains)
            main = place[0] if place and _resolve(join_key(place[1]), known) == key else _FAR
            if i is None or not _sells(pages[n], addresses[i], topics, main):
                continue
            alike = float(close[n, i])
            # on the first two result pages Google itself has judged that the page fits
            if alike >= (RANKS_LOOSE if best[n, key] <= 20 else RANKS_AND_FITS):
                seen.add(i)
                options.append((alike + value / serves[key] + size, n, i, RANKS))
        for i in np.argsort(-close[n])[:10]:
            alike = float(close[n, int(i)])
            shared = max(
                _words_shared(text, used[int(i)], counts)
                for text in (pages[n].name, pages[n].groups[0].head.keyword)
            )
            if int(i) in seen or alike < SAME_SUBJECT or shared < WORDS_SHARED:
                continue
            topic = topics.get(addresses[int(i)].key)
            if topics and (topic is None or topic.theme_id != pages[n].theme_id):
                continue  # the same words, but a page about another theme
            if _sells(pages[n], addresses[int(i)], topics, _FAR):
                slug = stems(path_words(addresses[int(i)].url))
                narrower = sum(w not in wanted for w in slug) / len(slug) if slug else 0.0
                score = size + alike - _unsuited(addresses[int(i)].url, pages[n].page_type)
                score -= NARROWER * narrower
                if topic is not None and topic.subtheme == pages[n].subtheme:
                    score += SAME_SUBTHEME
                options.append((score, n, int(i), COVERS))
    options.sort(key=lambda o: (-o[0], o[1], o[2]))
    out: dict[int, tuple[ClientPage, str]] = {}
    taken: set[int] = set()
    for _score, n, i, why in options:
        if n not in out and i not in taken:
            out[n] = (addresses[i], why)
            taken.add(i)
    for n, page in enumerate(pages):  # a free address that ranks for the main search
        place = _place(page.groups[0], domains)
        if n in out or place is None or place[0] > 20 or not place[1]:
            continue
        found = row_of.get(_resolve(join_key(place[1]), known))
        if (
            found is not None
            and found not in taken
            and _sells(page, addresses[found], topics, place[0])
        ):
            out[n] = (addresses[found], RANKS)
            taken.add(found)
    return out


def _sells(
    page: PageGroup, address: ClientPage, topics: Mapping[str, SitePage], place: int
) -> bool:
    """Whether the address suits: an article only sells while Google shows it on page one."""
    if page.page_type not in SELLS or place <= 10:
        return True
    topic = topics.get(address.key)
    return topic is None or topic.kind == "main"


def _unsuited(url: str, page_type: PageType) -> float:
    """How poor a kind of page this is to rank for a search (0 = fine)."""
    path = urlsplit(url).path
    if _EVENT.search(path):
        return 0.2
    return 0.1 if FUNNEL[page_type] == "BOFU" and _ARTICLE.search(path) else 0.0


def _words_shared(search: str, words: set[str], counts: Counter[str]) -> float:
    weight = {w: 1 / math.log(3 + counts[w]) for w in stems(search)}
    total = sum(weight.values())
    return sum(v for w, v in weight.items() if w in words) / total if total else 0.0


def _resolve(key: str, known: Mapping[str, ClientPage]) -> str:
    """The page an address stands for (its canonical page, when that one is known)."""
    page = known.get(key)
    return page.canonical_key if page is not None and page.canonical_key in known else key


def _slug(name: str) -> str:
    words = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    return "/" + words[:80].rstrip("-")


def _rival(
    page: PageGroup, competitors: Mapping[str, str]
) -> tuple[str, int | None, str, dict[str, int]]:
    """The competitor seen most on page one, its best place and URL, and page-one counts."""
    top: dict[str, int] = {}
    best: dict[str, tuple[int, str]] = {}
    for g in page.groups:
        for domain in competitors:
            places = [k.positions[domain] for k in g.members if domain in k.positions]
            if places:
                place = min(places)
                # the place for the page's leading search, unless that one is far down
                if domain not in best or (best[domain][0] > 10 and place < best[domain]):
                    best[domain] = place
                top[domain] = top.get(domain, 0) + (place[0] <= 10)
    if not best:
        return "", None, "", {}
    leader = min(best, key=lambda d: (-top[d], best[d][0], d))
    return (
        competitors[leader],
        best[leader][0],
        best[leader][1],
        {competitors[d]: n for d, n in top.items()},
    )


def _one_page(
    pages: Sequence[PageGroup],
    matched: Mapping[int, tuple[ClientPage, str]],
    known: Mapping[str, ClientPage],
    domains: Sequence[str],
) -> tuple[list[PageGroup], int]:
    """Join a page to build with the page whose address already ranks for it.

    When Google shows one address on page one for both, it is one page. Two pages of one
    name in a theme are one page as well.
    """
    owner = {a.key: n for n, (a, _) in matched.items()}
    into: dict[int, int] = {}
    named: dict[tuple[str, str], int] = {}
    for n, page in enumerate(pages):
        first = named.setdefault((page.theme_id, group_key(page.name)), n)
        place = _place(page.groups[0], domains)
        if first != n:
            into[n] = first
        elif n not in matched and place is not None and place[0] <= 10 and place[1]:
            other = owner.get(_resolve(join_key(place[1]), known))
            if other is not None and other != n:
                into[n] = other
    for n, other in into.items():
        while other in into and into[other] != n:
            other = into[other]
        if other != n and other not in into:
            pages[other].groups.extend(pages[n].groups)
    kept = [p for n, p in enumerate(pages) if n not in into]
    return kept, len(into)


def plan_pages(
    pages: Sequence[PageGroup],
    themes: ThemeList,
    known: Mapping[str, ClientPage],
    domains: Sequence[str],
    competitors: Mapping[str, str],
    embed: Embed | None,
    *,
    list_cut: bool = False,
    topics: Mapping[str, SitePage] | None = None,
) -> list[PlannedPage]:
    """Every planned page with its address, action and priority, most valuable first."""
    by_id = {t.theme_id: t for t in themes.themes}
    for page in pages:
        own = group_key(page.name)  # the search the page is named after leads, then the biggest
        page.groups.sort(key=lambda g: (g.key != own, -g.weight, g.key))
    matched = _matches(pages, known, domains, embed, topics or {})
    pages, merged = _one_page(pages, matched, known, domains)
    if merged:
        matched = _matches(pages, known, domains, embed, topics or {})
    owner = {a.key: n for n, (a, _) in matched.items()}
    out: list[PlannedPage] = []
    for n, page in enumerate(pages):
        head = page.groups[0]
        found = matched.get(n)
        places = [(g, _place(g, domains)) for g in page.groups]
        mine = _place(head, domains)
        target = found[0] if found else None
        action: Action = "Build"
        if target is not None:
            action = "Fix" if target.problem else "Improve"
            if action == "Improve" and mine is not None and mine[0] <= 3:
                action = "Defend"
        extra, weighted, volume, counted, out_of_reach = 0.0, 0.0, 0, 0, 0
        score = 0.0
        notes: list[str] = []
        for g, place in places:
            demand = g.demand
            if demand is None:
                continue
            kd = _difficulty(g)
            if kd is not None:
                weighted += kd * (demand + 1)
                volume += demand + 1
            if len(g.head.keyword) <= 2:
                notes.append(f'"{g.head.keyword}" has many meanings: its searches are not counted')
                continue
            counted += demand
            seen = place is not None or any(
                p[0] <= 20 for k in g.members for p in k.positions.values()
            )
            own_name = all(k.sources == ["client pages"] for k in g.members)
            goal = (
                None  # only the client's own page name: nobody here ranks for it
                if own_name and not seen
                else reachable(kd, place[0] if place else None, seen)
            )
            if goal is None:
                out_of_reach += demand
                continue
            score += demand * (100 - (UNKNOWN_KD if kd is None else kd)) / 100
            now = estimated_visits(demand, place[0] if place else _FAR)
            extra += max(0.0, estimated_visits(demand, goal) - now)
        if out_of_reach:
            notes.append(
                f"{out_of_reach:,} of its searches are too hard or too broad: no visits counted"
            )
        if target is None and mine is not None and mine[1]:
            other = owner.get(_resolve(join_key(mine[1]), known))
            used = f', which serves "{pages[other].name}"' if other is not None else ""
            notes.append(f"today {mine[1]} is at position {mine[0]}{used}")
        if target is not None and not target.read:
            notes.append(
                "this address has not been scraped: check that the page covers the subject"
            )
        if target is not None and target.problem:
            notes.append(f"the page is held back: {target.problem}")
        rival, rival_place, rival_url, rival_top = _rival(page, competitors)
        funnel = FUNNEL[page.page_type]
        words = [k for g in page.groups for k in g.members]
        ads = [k.ads_cost for k in words if k.ads_cost is not None]
        factors = {
            "Extra visits": round(extra, 1),
            "Business fit": FIT_WEIGHT[page.fit],
            "Closeness to buying": FUNNEL_WEIGHT[funnel],
            "Effort": EFFORT[action],
        }
        difficulty = round(weighted / volume, 1) if volume else None
        out.append(
            PlannedPage(
                page_id=f"p{n + 1}",
                theme_id=page.theme_id,
                theme=by_id[page.theme_id].name,
                suite=by_id[page.theme_id].suite,
                subtheme=page.subtheme or by_id[page.theme_id].name,
                h1=page.name,
                score=round(score, 1),
                tier="Tier 1" if score >= 1000 else "Tier 2" if score >= 250 else "Tier 3",
                name=page.name,
                page_type=page.page_type,
                funnel=funnel,
                fit=page.fit,
                action=action,
                url=target.url if target else "",
                url_basis=found[1] if found else "",
                url_read=bool(target and target.read),
                suggested_path="" if target else _slug(page.name),
                primary_keyword=head.head.keyword,
                also_targets=[g.head.keyword for g in page.groups[1:]],
                keywords=len(words),
                demand=counted,
                demand_unknown=sum(g.demand is None for g in page.groups),
                difficulty=difficulty,
                client_position=mine[0] if mine else None,
                client_top10=sum(1 for _, p in places if p is not None and p[0] <= 10),
                competitor=rival,
                competitor_position=rival_place,
                competitor_url=rival_url,
                competitors_top10=sum(rival_top.values()),
                rivals_top=rival_top,
                ads_cost=round(sum(ads), 2) if ads else None,
                extra_visits=round(extra, 1),
                priority=(extra * FIT_WEIGHT[page.fit] * FUNNEL_WEIGHT[funnel] / EFFORT[action]),
                factors=factors,
                notes=notes[:4],
            )
        )
        for k in words:
            k.page_id = f"p{n + 1}"
    _folders(out)
    out.sort(key=lambda p: (-p.priority, -p.demand, p.name))
    first, following = min(40, math.ceil(len(out) * 0.15)), math.ceil(len(out) * 0.5)
    for i, p in enumerate(out):
        p.priority, p.build = round(p.priority, 1), i + 1
        p.phase = (
            "Do first" if i < first and p.priority > 0 else "Next" if i < following else "Later"
        )
        p.why = _why(p, list_cut)
    return out


def _folders(pages: Sequence[PlannedPage]) -> None:
    """Put a page to build in the folder the client already uses for such pages."""
    used: dict[tuple[str, bool], Counter[str]] = {}
    for p in pages:
        parent = urlsplit(p.url).path.rstrip("/").rpartition("/")[0]
        if parent:
            for group in (p.subtheme, p.theme, ""):
                used.setdefault((group, p.page_type in SELLS), Counter())[parent] += 1
    for p in pages:
        if p.suggested_path:
            found = next(
                (
                    used[g, p.page_type in SELLS]
                    for g in (p.subtheme, p.theme, "")
                    if (g, p.page_type in SELLS) in used
                ),
                None,
            )
            if found:
                p.suggested_path = found.most_common(1)[0][0] + p.suggested_path


def _why(p: PlannedPage, list_cut: bool) -> str:
    what = {
        "Build": "No page covers this yet",
        "Improve": "A page exists but does not rank well enough",
        "Defend": "The page ranks in the top 3: keep it fresh",
        "Fix": "The page exists but search engines are told not to show it",
    }[p.action]
    if p.action == "Improve" and p.client_position is None:
        what = "A page covers the subject but " + (
            "is not among the rankings read" if list_cut else "does not rank"
        )
    elif p.action == "Improve":
        what = f"A page exists and is at position {p.client_position}"
    parts = [what]
    if p.competitor and p.competitor_position and p.competitor_position <= 10:
        parts.append(f"{p.competitor} is at position {p.competitor_position}")
    if p.extra_visits >= 1:
        parts.append(f"about {p.extra_visits:,.0f} more visits a month are in reach")
    return "; ".join(parts)
