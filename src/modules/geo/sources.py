"""Step 4 (RFC 0008): the pages that win the answers, read live and compared with the client's.

For the top new-content, rewrite and ranking actions, the competitor and third-party
pages the engines cite for their prompts are read with the live reader (public pages,
robots.txt respected, cached; at most `CP_GEO_MAX_LIVE_READS` pages per build). From each,
the passage that answers the prompt best is kept with what makes it citable: where it
sits on the page, its figures, its question headings, the brands it names. These are
the evidence the briefs compare the client's page with; they are never copied.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Final

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.geo.classify import kind_of, names_found
from src.modules.geo.diagnose import Action
from src.modules.geo.match import PromptMatch, content_words
from src.modules.geo.models import GeoSetup, TrackerImport

__all__ = ["CitedPassage", "Reader", "read_winning_pages", "compare"]

_FIGURE = re.compile(
    r"(?<![\w.])(?:[$€£¥]\s?)?\d[\d,]*(?:\.\d+)?\s?(?:%|percent|years?|months?|days?|HK\$|USD)?"
)
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_FOR_ACTIONS: Final = frozenset({"create", "update", "ranking"})

Reader = Callable[[str], tuple[str, str, list[str], str]]
"""url -> (title, main text, headings, final url); raises on failure."""


class CitedPassage(StrictModel):
    """The passage of a winning page that answers the prompt, and what makes it citable."""

    action_id: str
    prompt: str
    url: str
    domain: str
    kind: str
    title: str = ""
    passage: str = ""
    position_share: float | None = Field(default=None, description="0 = top of the page")
    figures: int = 0
    question_headings: int = 0
    words: int = 0
    names: list[str] = Field(default_factory=list, description="Brands it names")
    dated: bool = False
    error: str = ""


def _paragraphs(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return parts or [text.strip()]


def _best_passage(text: str, prompt: str) -> tuple[str, float | None]:
    words = content_words(prompt)
    paragraphs = _paragraphs(text)
    if not paragraphs:
        return "", None
    best, best_i, best_score = paragraphs[0], 0, -1.0
    for i, p in enumerate(paragraphs):
        pw = content_words(p)
        score = len(words & pw) / (len(words) or 1) + min(len(p), 600) / 6000
        if score > best_score:
            best, best_i, best_score = p, i, score
    return best[:900], round(best_i / max(len(paragraphs), 1), 2)


def _candidates(action: Action, imported: TrackerImport, setup: GeoSetup) -> list[tuple[str, str]]:
    """(prompt, url) of the action's cited non-client pages, best positions first."""
    prompts = set(action.prompts)
    picked: dict[str, tuple[int, str]] = {}
    for row in imported.rows:
        if row.prompt not in prompts:
            continue
        for run in row.citations:
            for c in run:
                kind = kind_of(c.domain, setup)
                if kind in ("own", "search_engine"):
                    continue
                pos = c.position or 99
                if c.url not in picked or picked[c.url][0] > pos:
                    picked[c.url] = (pos, row.prompt)
    ordered = sorted(picked.items(), key=lambda kv: kv[1][0])
    seen_domains: set[str] = set()
    out: list[tuple[str, str]] = []
    for url, (_pos, prompt) in ordered:
        domain = url.split("/")[2].lower().removeprefix("www.") if "//" in url else url
        if domain in seen_domains:
            continue
        seen_domains.add(domain)
        out.append((prompt, url))
        if len(out) >= 3:
            break
    return out


def read_winning_pages(
    actions: Sequence[Action],
    imported: TrackerImport,
    setup: GeoSetup,
    reader: Reader | None,
    *,
    limit: int,
) -> list[CitedPassage]:
    """The winning pages of the top actions, read live (at most `limit` pages)."""
    out: list[CitedPassage] = []
    if reader is None or limit <= 0:
        return out
    names = [*setup.brand_names, *(n for c in setup.competitors for n in c.names())]
    done: dict[str, tuple[str, str, list[str], str] | str] = {}
    for action in actions:
        if action.type not in _FOR_ACTIONS:
            continue
        for prompt, url in _candidates(action, imported, setup):
            action.competitor_urls.append(url)
            domain = url.split("/")[2].lower().removeprefix("www.")
            if url not in done:
                if sum(1 for v in done.values() if not isinstance(v, str)) >= limit:
                    return out
                try:
                    done[url] = reader(url)
                except Exception as exc:  # noqa: BLE001 - a page that cannot be read is reported
                    done[url] = str(exc)[:200] or type(exc).__name__
            page = done[url]
            if isinstance(page, str):
                out.append(
                    CitedPassage(
                        action_id=action.action_id,
                        prompt=prompt,
                        url=url,
                        domain=domain,
                        kind=kind_of(domain, setup),
                        error=page,
                    )
                )
                continue
            title, text, headings, _final = page
            passage, share = _best_passage(text, prompt)
            out.append(
                CitedPassage(
                    action_id=action.action_id,
                    prompt=prompt,
                    url=url,
                    domain=domain,
                    kind=kind_of(domain, setup),
                    title=title,
                    passage=passage,
                    position_share=share,
                    figures=len(_FIGURE.findall(passage)),
                    question_headings=sum(1 for h in headings if h.rstrip().endswith("?")),
                    words=len(text.split()),
                    names=names_found(text, names)[:8],
                    dated=bool(_YEAR.search(passage)),
                )
            )
    return out


def compare(match: PromptMatch | None, winners: Sequence[CitedPassage]) -> list[str]:
    """What the winning passages have that the client's best passage lacks, in plain words."""
    ok = [w for w in winners if not w.error]
    if not ok:
        return []
    notes: list[str] = []
    early = sum(1 for w in ok if (w.position_share or 0) < 0.3)
    client = match.best if match else None
    if early and (client is None or client.early is False):
        notes.append(
            f"{early} of {len(ok)} winning pages answer in their first third; the client's answer "
            "is further down or missing"
        )
    figures = max(w.figures for w in ok)
    client_figures = len(_FIGURE.findall(client.passage)) if client else 0
    if figures > client_figures:
        notes.append(
            f"the winning passages give up to {figures} figures; the client's gives "
            f"{client_figures} "
            "(add sourced figures)"
        )
    if any(w.question_headings for w in ok) and not (
        client and any(h.rstrip().endswith("?") for h in client.headings)
    ):
        notes.append("the winning pages use question-shaped headings; the client's answer has none")
    if any(w.dated for w in ok) and not (client and _YEAR.search(client.passage)):
        notes.append(
            "the winning passages are dated; the client's is not (show when it was checked)"
        )
    named = sorted({n for w in ok for n in w.names})
    if named:
        notes.append("the winning pages name: " + ", ".join(named[:6]))
    return notes


def with_fallback(free: Reader, paid: Reader | None) -> Reader:
    """The free reader, then the paid one (Bright Data) for pages that refuse it."""
    if paid is None:
        return free

    def read(url: str) -> tuple[str, str, list[str], str]:
        try:
            return free(url)
        except Exception as first:  # noqa: BLE001 - the paid reader gets its turn
            try:
                return paid(url)
            except Exception as second:  # noqa: BLE001 - both reasons are reported
                msg = f"{first}; Bright Data: {second}"
                raise RuntimeError(msg) from None

    return read


def live_reader_for() -> Reader:
    """The app's live reader as a `Reader`."""
    from src.modules.content_processor.live import live_reader

    reader = live_reader()

    def read(url: str) -> tuple[str, str, list[str], str]:
        page = reader.read(url)
        return page.title, page.text, page.headings, page.final_url

    return read
