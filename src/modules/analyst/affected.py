"""Every page behind a card's findings.

A card cites a problem by reference ("809 pages have no H1 [fact:issue-...]") because no
answer can hold 809 addresses. The pages are in the project's own data, so code lists them:
an SEO issue from the inventory, a technical check from the scrape, a theme from the theme
map, an offering from the catalog. Nothing is asked of a model and nothing is fetched.

The inventory of a large website is over a gigabyte, so it is read line by line, once, and
the result is kept in the run's folder (`affected.json`; a saved version of a Claude Desktop
answer has its own `affected.<file>.json`, since each version cites its own problems).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Final

from src.modules.analyst.playground import LedgerEntry, Playground, SiteData
from src.modules.analyst.technical import CHECKS, technical_checks
from src.modules.content_processor.export.commands import iter_records
from src.modules.content_processor.knowledge.inventory import late_issues
from src.modules.content_processor.knowledge.inventory_models import PageInventory

__all__ = ["Problem", "affected_pages", "load_ledger", "read_affected"]

FILE: Final = "affected.json"
EXPANDS: Final = frozenset({"issue", "theme", "offering"})
"""Ledger entries that stand for a list of pages, not for one page."""


@dataclass
class Page:
    """One page with the problem."""

    url: str
    title: str = ""
    items: int = 1
    detail: str = ""
    """What on the page: the links, images or fields concerned."""


@dataclass
class Problem:
    """One cited finding and every page it concerns."""

    ref: str
    website: str
    label: str
    pages: list[Page] = field(default_factory=list)


def load_ledger(path: Path) -> dict[str, LedgerEntry]:
    """A run's evidence, by reference."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {ref: LedgerEntry(**entry) for ref, entry in data.items()}


def _inventory_lines(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def _site(play: Playground, website: str) -> SiteData | None:
    try:
        return play.site_data(play.website(website))
    except Exception:  # noqa: BLE001 - a website that left the project: nothing to list
        return None


def _from_inventory(site: SiteData, wanted: Mapping[str, Problem]) -> None:
    """Fill the problems named by their inventory issue code."""
    path = site.file(".inventory.jsonl")
    if path is None:
        return
    seen: dict[str, set[str]] = {code: set() for code in wanted}
    for page in _inventory_lines(path):
        url = str(page.get("url", ""))
        head = page.get("head") or {}
        issues = list(page.get("issues") or [])
        # checks added after this scrape was read
        present = {i["code"] for i in issues}
        issues += [i for i in late_issues(page) if i["code"] not in present]
        for issue in issues:
            problem = wanted.get(str(issue["code"]))
            if problem is None or url in seen[str(issue["code"])]:
                continue
            seen[str(issue["code"])].add(url)
            problem.pages.append(
                Page(
                    url=url,
                    title=str(head.get("title") or ""),
                    items=int(issue.get("count") or 1),
                    detail="\n".join(str(e) for e in issue.get("examples") or []),
                )
            )


def _from_checks(play: Playground, site: SiteData, wanted: Mapping[str, Problem]) -> None:
    """Fill the problems named by a technical check."""
    records, inventory = site.file(".records.jsonl"), site.file(".inventory.jsonl")
    if records is None or inventory is None:
        return
    pages = [PageInventory.model_validate(p) for p in _inventory_lines(inventory)]
    stamps = list({s.url: s for s in play.stamps(site).values()}.values())
    report = technical_checks(list(iter_records(records)), stamps, pages)
    for name, problem in wanted.items():
        problem.pages = [Page(url=f.url, detail=f.detail) for f in report.findings[name]]


def _from_themes(play: Playground, problems: list[tuple[LedgerEntry, Problem]]) -> None:
    from src.modules.theming.service import theme_store

    for project_id in play.project_ids:
        theme_map = theme_store(play.store).latest(project_id)
        if theme_map is None:
            continue
        for entry, problem in problems:
            # a long name is cut in the ledger
            name = entry.title.removeprefix("theme: ").rstrip("…").strip()
            labels = {t.theme_id: t.label.rstrip("…").strip() for t in theme_map.themes}
            ids = {k for k, v in labels.items() if v == name} or {
                k for k, v in labels.items() if v.startswith(name)
            }
            if len(ids) > 1:  # two themes with one name: the one that holds the cited page
                ids &= {p.theme_id for p in theme_map.pages if p.url == entry.url and p.theme_id}
            if problem.pages or len(ids) != 1:
                continue
            problem.pages = [
                Page(url=p.url, title=p.title or "")
                for p in theme_map.pages
                if p.theme_id in ids and p.website == entry.website
            ]


def _from_catalog(site: SiteData, problems: list[tuple[LedgerEntry, Problem]]) -> None:
    path = site.file(".catalog.json")
    if path is None:
        return
    offerings = json.loads(path.read_text(encoding="utf-8")).get("offerings") or []
    by_name: dict[str, list[dict[str, Any]]] = {}
    for offering in offerings:
        by_name.setdefault(str(offering.get("name", "")), []).append(offering)
    for entry, problem in problems:
        pages = [p for o in by_name.get(entry.title, []) for p in o.get("pages") or []]
        urls = dict.fromkeys(str(p.get("url", "")) for p in pages if p.get("url"))
        problem.pages = [Page(url=u) for u in urls]


def affected_pages(entries: Iterable[LedgerEntry], play: Playground) -> dict[str, Problem]:
    """Reference -> the problem and its pages, for every entry that stands for several pages."""
    found: dict[str, Problem] = {}
    issues: dict[str, dict[str, Problem]] = {}
    checks: dict[str, dict[str, Problem]] = {}
    themes: list[tuple[LedgerEntry, Problem]] = []
    offerings: dict[str, list[tuple[LedgerEntry, Problem]]] = {}
    for entry in entries:
        if entry.kind not in EXPANDS:
            continue
        code, _, meaning = entry.title.partition(": ")
        problem = Problem(entry.ref, entry.website, meaning or entry.title)
        found[entry.ref] = problem
        if entry.kind == "theme":
            themes.append((entry, problem))
        elif entry.kind == "offering":
            problem.label = entry.title
            offerings.setdefault(entry.website, []).append((entry, problem))
        elif code in CHECKS:
            checks.setdefault(entry.website, {})[code] = problem
        else:
            issues.setdefault(entry.website, {})[code] = problem
    for website, wanted in issues.items():
        if (site := _site(play, website)) is not None:
            _from_inventory(site, wanted)
    for website, wanted in checks.items():
        if (site := _site(play, website)) is not None:
            _from_checks(play, site, wanted)
    for website, listed in offerings.items():
        if (site := _site(play, website)) is not None:
            _from_catalog(site, listed)
    if themes:
        _from_themes(play, themes)
    return {ref: p for ref, p in found.items() if p.pages}


def read_affected(
    folder: Path, entries: Iterable[LedgerEntry], play: Playground, *, source: str | None = None
) -> dict[str, Problem]:
    """The run's affected pages: worked out once, then read from its folder.

    Args:
        folder: The run's folder.
        entries: The cited ledger entries.
        play: The run's playground, for the project's data.
        source: The result file the entries come from, when a run has several (saved
            versions): each file then keeps its own pages.

    Returns:
        The problems with their pages, by reference.
    """
    path = folder / (FILE if source is None else f"affected.{Path(source).stem}.json")
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return {
            ref: Problem(p["ref"], p["website"], p["label"], [Page(**x) for x in p["pages"]])
            for ref, p in data.items()
        }
    found = affected_pages(entries, play)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps({ref: asdict(p) for ref, p in found.items()}, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp.replace(path)
    return found
