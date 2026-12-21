"""Stamp every URL of a run with deterministic facts and build its chunks (RFC 0002, Stage A).

Input is a run's `UrlRecord`s plus the stored payload of each page (read back by
hash). Nothing here calls a model or the network.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import numpy as np
from selectolax.parser import HTMLParser

from src.modules.content_processor.adapters.html_source import (
    DiscoveredLink,
    SourceExtraction,
    block_channel,
    extract_html_source,
)
from src.modules.content_processor.analysis.claims import quantities_in, split_sentences
from src.modules.content_processor.analysis.overlap import (
    OverlapConfig,
    _signature,
    choose_bands,
    docs_from_records,
)
from src.modules.content_processor.contracts import ContentBlock, UrlRecord
from src.modules.content_processor.enums import GapType, UiRegion, UrlBadge
from src.modules.content_processor.knowledge.chunking import PageContext, chunk_blocks, main_corpus
from src.modules.content_processor.knowledge.html_facts import (
    ParsedMenu,
    dom_links,
    first_h1,
    is_asset_url,
    is_tracking_url,
    menu_id,
    merge_menus,
    page_ctas,
    parse_menus,
    schema_facts,
)
from src.modules.content_processor.knowledge.models import (
    Chunk,
    MenuRef,
    MetadataSource,
    PageFormat,
    PageStamp,
    SchemaFacts,
    SiteMenu,
    SiteStamp,
)
from src.modules.content_processor.verify.record import CORPUS_LAYERS

__all__ = [
    "NEAR_DUPLICATE_JACCARD",
    "PLACEHOLDER_SHARE",
    "PayloadLoader",
    "StampFiles",
    "StampResult",
    "Stamped",
    "page_key",
    "rendered_views",
    "stamp_page",
    "stamp_pages",
    "stamp_records",
    "write_stamped",
]

PayloadLoader = Callable[[str], bytes | None]
"""Returns the stored bytes for a payload hash, or None when they are not available."""

NEAR_DUPLICATE_JACCARD = 0.9
PLACEHOLDER_SHARE = 0.3
_MAX_NUMBERS = 100
_SUMMARY_CHARS = 300
_MIN_SUMMARY_WORDS = 8
_MIN_FLESCH_WORDS = 100
_OFFICE_MIME = ("msword", "officedocument", "ms-excel", "ms-powerpoint", "opendocument")
_ERROR_TITLE = re.compile(
    r"^\s*(errors?|404|410|500|page not found|not found|oops)\b", re.IGNORECASE
)
# The title of a bot-check page that was downloaded before the browser got through:
# not the page's title (the heading stands in for it).
_CHALLENGE_TITLE = re.compile(
    r"^\s*(just a moment|attention required|checking your browser|please wait|"
    r"one moment,? please|verifying you are human|ddos-guard)",
    re.IGNORECASE,
)
_PLACEHOLDER = re.compile(r"\b[lj]orem ipsum dolor\b|\bsed ut perspiciatis\b", re.IGNORECASE)
_VOWELS = re.compile(r"[aeiouy]+")
_WORD = re.compile(r"[A-Za-z]+")
_NOT_ELIGIBLE_BADGES = {
    UrlBadge.BLOCKED: "blocked",
    UrlBadge.FAILED: "failed",
    UrlBadge.EXCLUDED: "excluded_by_policy",
    UrlBadge.RUNNING: "not_finished",
}


@dataclass
class StampResult:
    """Stamps, chunks and run-level facts for one run."""

    stamps: list[PageStamp]
    chunks: list[Chunk]
    site: SiteStamp


@dataclass
class _Html:
    """What the server sent (head, JSON-LD) and what the browser showed (menus, links)."""

    extraction: SourceExtraction
    h1: str | None
    menus: list[ParsedMenu]
    schema: SchemaFacts
    links: list[DiscoveredLink]
    rendered_views: int = 0


@dataclass
class _Page:
    record: UrlRecord
    url: str
    html: _Html | None
    metadata_source: MetadataSource
    stamp: PageStamp | None = None


def _url_of(record: UrlRecord) -> str:
    return (record.final_url or record.requested_url).split("#", 1)[0]


def page_key(url: str) -> str:
    """Stable id of a page: the URL without fragment or trailing slash."""
    key = url.split("#", 1)[0].rstrip("/")
    return "pg-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def _format(mime: str | None) -> PageFormat:
    m = (mime or "").lower()
    if "html" in m:
        return "html"
    if m == "application/pdf":
        return "pdf"
    if any(x in m for x in _OFFICE_MIME):
        return "office"
    if m.startswith("image/"):
        return "image"
    return "other"


def _site_of(host: str) -> str:
    return host[4:] if host.startswith("www.") else host


def rendered_views(record: UrlRecord) -> list[tuple[str, str]]:
    """(channel, evidence hash) of the rendered views: base view first, then explored states."""
    by_channel: dict[str, str] = {}
    for block in record.blocks:
        channel = block_channel(block.state_id)
        if channel == "src" or channel in by_channel or not block.evidence_ids:
            continue
        by_channel[channel] = block.evidence_ids[0].removeprefix("evidence:")
    order = sorted(by_channel, key=lambda c: (c != "rendered", len(c), c))
    return [(c, by_channel[c]) for c in order]


def _parse_html(body: bytes, url: str, views: Sequence[bytes]) -> _Html:
    extraction = extract_html_source(body, base_url=url, evidence_id="stamp", resource_id="stamp")
    source = HTMLParser(body)
    trees = [HTMLParser(v) for v in views]
    menus = merge_menus(m for tree in [source, *trees] for m in parse_menus(tree, url))
    h1 = next((h for tree in [*trees[:1], source] if (h := first_h1(tree))), None)
    links = [link for tree in [*trees, source] for link in dom_links(tree, url)]
    return _Html(
        extraction=extraction,
        h1=h1,
        menus=menus,
        schema=schema_facts(extraction.structured_data),
        links=links,
        rendered_views=len(trees),
    )


def _syllables(word: str) -> int:
    w = word.lower()
    count = len(_VOWELS.findall(w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and count > 1:
        count -= 1
    return max(count, 1)


def reading_ease(text: str) -> float | None:
    """Flesch reading ease, or None for short texts."""
    words = _WORD.findall(text)
    if len(words) < _MIN_FLESCH_WORDS:
        return None
    sentences = max(len(split_sentences(text)), 1)
    syllables = sum(_syllables(w) for w in words)
    score = 206.835 - 1.015 * (len(words) / sentences) - 84.6 * (syllables / len(words))
    return round(score, 1)


def _first_sentence(blocks: Sequence[ContentBlock]) -> str | None:
    for block in blocks:
        text = block.normalized_text
        if block.ui_region == UiRegion.HEADER or text in block.heading_path:
            continue  # the page's own title or a heading, not a summary
        for start, end in split_sentences(text):
            sentence = text[start:end]
            if len(sentence.split()) >= _MIN_SUMMARY_WORDS:
                return sentence[:_SUMMARY_CHARS]
    return None


def _headings(blocks: Sequence[ContentBlock]) -> list[str]:
    seen: dict[str, None] = {}
    for block in blocks:
        for heading in block.heading_path:
            if heading:
                seen.setdefault(heading, None)
    return list(seen)


def _visible(blocks: Sequence[ContentBlock]) -> list[ContentBlock]:
    return [b for b in blocks if b.layer in CORPUS_LAYERS and b.dedupe_of is None]


def _words(blocks: Sequence[ContentBlock]) -> int:
    return sum(len(b.normalized_text.split()) for b in blocks)


def _numbers(blocks: Sequence[ContentBlock]) -> list[str]:
    found: dict[str, None] = {}
    for block in blocks:
        for q in quantities_in(block.normalized_text):
            found.setdefault(q.text, None)
            if len(found) >= _MAX_NUMBERS:
                return list(found)
    return list(found)


def _exclusion(
    page: _Page, mime: str | None, main: Sequence[ContentBlock], title: str | None
) -> str | None:
    record = page.record
    reason = _NOT_ELIGIBLE_BADGES.get(record.badge)
    if reason:
        return reason
    if is_tracking_url(page.url):
        return "tracking"
    if is_asset_url(page.url, mime):
        return "asset"
    if any(g.gap_type == GapType.SOFT_404_SUSPECTED for g in record.gaps):
        return "soft_404"
    if title and _ERROR_TITLE.match(title):
        return "error_page"
    placeholder = _words([b for b in main if _PLACEHOLDER.search(b.normalized_text)])
    if placeholder and placeholder >= PLACEHOLDER_SHARE * _words(main):
        return "placeholder_text"
    if not main:
        return "no_main_content"
    return None


def _breadcrumbs(html: _Html | None, blocks: Sequence[ContentBlock]) -> list[str]:
    if html is not None and html.schema.breadcrumbs:
        return html.schema.breadcrumbs
    for menu in html.menus if html is not None else []:
        if menu.kind == "breadcrumb":
            return [item.label for item in menu.items]
    crumbs = [b.normalized_text for b in blocks if b.ui_region == UiRegion.BREADCRUMB]
    return list(dict.fromkeys(c for c in crumbs if c))


def _stamp_page(page: _Page, run_id: str, now: datetime) -> PageStamp:
    record = page.record
    url = page.url
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    segments = [s for s in parts.path.split("/") if s]
    mime = record.sniffed_mime
    visible = _visible(record.blocks)
    main = main_corpus(record.blocks)
    html = page.html
    meta = html.extraction.metadata if html is not None else {}
    schema = html.schema if html is not None else SchemaFacts()
    main_text = "\n".join(b.normalized_text for b in main)
    lang = meta.get("lang") or next((b.language for b in main if b.language), None)
    page_title = meta.get("title") or None
    if page_title and _CHALLENGE_TITLE.match(page_title):
        page_title = None
    title = (page_title or "").casefold()
    summary = next(
        (
            text
            for text in (meta.get("description"), meta.get("og:description"))
            if text and text.casefold() not in title  # a description that only repeats the title
        ),
        None,
    ) or _first_sentence(main)
    exclusion = _exclusion(page, mime, main, page_title)
    return PageStamp(
        run_id=run_id,
        url=record.requested_url,
        final_url=record.final_url,
        page_key=page_key(url),
        site=_site_of(host),
        host=host,
        stamped_at=now,
        knowledge_eligible=exclusion is None,
        exclusion_reason=exclusion,
        is_asset=exclusion == "asset",
        is_tracking=exclusion == "tracking",
        media_type=mime,
        page_format=_format(mime),
        path_segments=segments,
        path_l1=segments[0] if segments else None,
        path_l2=segments[1] if len(segments) > 1 else None,
        path_l3=segments[2] if len(segments) > 2 else None,
        path_depth=len(segments),
        template_fingerprint=record.template_fingerprint,
        breadcrumbs=_breadcrumbs(html, visible),
        title=page_title,
        meta_description=meta.get("description"),
        h1=(html.h1 if html is not None else None)
        or next((b.heading_path[0] for b in main if b.heading_path), None),
        canonical=meta.get("canonical"),
        lang=lang,
        hreflang={k.split(":", 1)[1]: v for k, v in meta.items() if k.startswith("hreflang:")},
        og={k: v for k, v in meta.items() if k.startswith(("og:", "twitter:"))},
        # Google obeys both tags: a googlebot noindex or nosnippet counts as much
        robots_meta=", ".join(v for v in (meta.get("robots"), meta.get("googlebot")) if v) or None,
        schema_org=schema,
        metadata_source=page.metadata_source,
        headings=_headings(main),
        page_summary=(summary or "")[:_SUMMARY_CHARS] or None,
        word_count=_words(visible),
        main_word_count=_words(main),
        reading_ease=reading_ease(main_text) if (lang or "").lower().startswith("en") else None,
        components=dict(Counter(str(b.ui_region or "none") for b in visible)),
        ctas=page_ctas(html.links) if html is not None else [],
        numbers=_numbers(main),
        published_at=record.page_published_at,
        modified_at=record.page_modified_at,
        change_status=str(record.change_status) if record.change_status else None,
        badge=str(record.badge),
        gap_types=sorted({str(g.gap_type) for g in record.gaps}),
    )


def _load_page(record: UrlRecord, load_payload: PayloadLoader) -> _Page:
    url = _url_of(record)
    if _format(record.sniffed_mime) != "html":
        return _Page(record, url, None, "not_html")
    body = load_payload(record.payload_sha256) if record.payload_sha256 else None
    if body is None:
        return _Page(record, url, None, "missing_evidence")
    views = [v for _, sha in rendered_views(record) if (v := load_payload(sha)) is not None]
    return _Page(record, url, _parse_html(body, url, views), "stored_html")


SAME_PAGE_JACCARD = 0.75
"""Two pages with the same text are one page only when their H1s (or titles) share this
much of their words: the client and adviser copies of one form are one page, two different
forms built on the same instructions are two. The title is compared (templates often share
one H1, a chat widget's or a generic "Online submission form"); the H1 when there is none."""
_IDENTITY_WORD = re.compile(r"[a-z0-9]+")
_MAX_TITLE_GROUPS = 500
_MAX_NOTED = 20
"""Distinct titles compared within one group of identical pages (bounds the work)."""
_DUP_CONFIG = OverlapConfig(threshold=NEAR_DUPLICATE_JACCARD)
PROGRESS_EVERY = 500
"""Pages between two progress lines on stderr (the runner keeps the last lines in its log)."""


# -- Streaming ----------------------------------------------------------------------------
# A run is stamped in two passes over its records, never holding more than one page:
#   pass 1  each page is parsed and stamped on its own (in parallel when asked); its stamp
#           goes to a temporary file, its text fingerprints (shingles) to a binary file, and
#           only a few hundred bytes stay in memory: the facts duplicate detection, the site
#           name and the site menus need.
#   between duplicates are found from those facts: exact copies by a hash of the
#           fingerprints, near copies by MinHash bands, each candidate pair checked exactly
#           against the fingerprints read back from disk (memory-mapped).
#   pass 2  the records are read again with the temporary stamps, duplicate decisions
#           applied, chunks cut, and the final files written line by line.
# Memory is one page plus that small per-page summary, whatever the size of the site.


@dataclass
class Stamped:
    """One page after pass 1: its stamp and the few facts the site-wide steps need."""

    stamp: PageStamp
    menus: list[ParsedMenu]
    """The page's menus without breadcrumbs (merged into the site menus)."""
    site_name: str | None
    organization: str | None
    title: str
    html: bool
    shingles: bytes
    """Sorted unique 64-bit text fingerprints (empty when not searchable or no text)."""


def stamp_page(
    record: UrlRecord, load_payload: PayloadLoader, *, run_id: str, now: datetime
) -> Stamped:
    """Pass 1 for one record: parse its stored HTML, stamp it, take its fingerprints."""
    page = _load_page(record, load_payload)
    stamp = _stamp_page(page, run_id, now)
    menus: list[ParsedMenu] = []
    site_name = organization = None
    title = ""
    if page.html is not None:
        menus = [m for m in page.html.menus if m.kind != "breadcrumb"]
        refs: dict[str, MenuRef] = {}
        for menu in menus:  # breadcrumbs are per page, kept on the stamp
            refs.setdefault(menu_id(menu), MenuRef(menu_id=menu_id(menu), kind=menu.kind))
        stamp.menus = list(refs.values())
        meta = page.html.extraction.metadata
        site_name = meta.get("og:site_name") or None
        organization = page.html.schema.organization or None
        title = meta.get("title", "") or ""
    shingles = b""
    if stamp.knowledge_eligible:
        docs, _ = docs_from_records([record], _DUP_CONFIG)
        if docs:
            shingles = docs[0].shingles.values.tobytes()  # sorted, distinct
    return Stamped(
        stamp=stamp,
        menus=menus,
        site_name=site_name,
        organization=organization,
        title=title,
        html=page.html is not None,
        shingles=shingles,
    )


def stamp_pages(
    records: Iterable[UrlRecord],
    load_payload: PayloadLoader,
    *,
    run_id: str,
    now: datetime,
) -> Iterator[Stamped]:
    """Pass 1 in this process, one record at a time."""
    for record in records:
        yield stamp_page(record, load_payload, run_id=run_id, now=now)


@dataclass
class _Lite:
    """What stays in memory per page between the passes."""

    url: str
    requested_url: str
    canonical: str | None
    identity: frozenset[str]
    eligible: bool
    offset: int = 0
    count: int = 0
    rep: int = -1
    """Index of the first page with exactly the same text (itself when first; -1: no text)."""
    near: list[str] = field(default_factory=list)
    duplicate_of: str | None = None


def _identity_words(stamp: PageStamp) -> frozenset[str]:
    text = stamp.title or stamp.h1 or ""
    return frozenset(w for w in _IDENTITY_WORD.findall(text.casefold()) if len(w) > 1)


def _same_page(a: _Lite, b: _Lite) -> bool:
    """True when two same-text pages are one page under two addresses (see SAME_PAGE_JACCARD)."""
    ia, ib = a.identity, b.identity
    if not ia or not ib:
        return True
    shared = len(ia & ib)
    # short titles: one word apart on each side ("... client" / "... rep") is one page
    return shared / len(ia | ib) >= SAME_PAGE_JACCARD or (shared >= 3 and len(ia ^ ib) <= 2)


class _Pass1:
    """Collects pass 1: temporary stamps and fingerprints on disk, small facts in memory."""

    def __init__(self, workdir: Path) -> None:
        self.stamps_path = workdir / "stamps.pass1.jsonl"
        self.shingles_path = workdir / "shingles.u64"
        self._stamps = self.stamps_path.open("w", encoding="utf-8")
        self._shingles = self.shingles_path.open("wb")
        self._written = 0  # fingerprints written so far (uint64 count)
        self.lites: list[_Lite] = []
        self.sites: Counter[str] = Counter()
        self.hosts: set[str] = set()
        self.names: Counter[str] = Counter()
        self.orgs: Counter[str] = Counter()
        self.suffixes: Counter[str] = Counter()
        self.html_pages = 0
        self.menus: dict[tuple[str, str], ParsedMenu] = {}
        self.page_counts: Counter[str] = Counter()
        self._exact: dict[bytes, int] = {}
        self.bands, self.rows = choose_bands(_DUP_CONFIG.num_perm, _DUP_CONFIG.floor())
        self._band_rows = bytearray()  # one row of `bands` int64 band keys per text
        self.rep_pages: list[int] = []  # page index of each row

    def add(self, item: Stamped) -> None:
        index = len(self.lites)
        stamp = item.stamp
        self._stamps.write(stamp.model_dump_json() + "\n")
        self.sites[stamp.site] += 1
        if stamp.host:
            self.hosts.add(stamp.host)
        if item.html:
            self.html_pages += 1
            if item.site_name:
                self.names[item.site_name] += 1
            if item.organization:
                self.orgs[item.organization] += 1
            if " | " in item.title:
                self.suffixes[item.title.rsplit(" | ", 1)[1].strip()] += 1
            self.page_counts.update(ref.menu_id for ref in stamp.menus)
            if item.menus:
                merged = merge_menus([*self.menus.values(), *item.menus])
                self.menus = {(m.kind, m.label): m for m in merged}
        lite = _Lite(
            url=(stamp.final_url or stamp.url).split("#", 1)[0],
            requested_url=stamp.url,
            canonical=stamp.canonical,
            identity=_identity_words(stamp),
            eligible=stamp.knowledge_eligible,
        )
        if item.shingles:
            lite.offset, lite.count = self._written, len(item.shingles) // 8
            self._shingles.write(item.shingles)
            self._written += lite.count
            key = hashlib.sha256(item.shingles).digest()
            first = self._exact.setdefault(key, index)
            lite.rep = first
            if first == index:  # a new text: its MinHash bands go in the band table
                values = np.frombuffer(item.shingles, dtype=np.uint64).tolist()
                sig = _signature(set(values), _DUP_CONFIG.num_perm)
                keys = [
                    hash(tuple(sig[b * self.rows : (b + 1) * self.rows])) for b in range(self.bands)
                ]
                self._band_rows += np.array(keys, dtype=np.int64).tobytes()
                self.rep_pages.append(index)
        self.lites.append(lite)

    def close(self) -> None:
        self._stamps.close()
        self._shingles.close()
        self._exact.clear()

    def band_table(self) -> np.ndarray[Any, np.dtype[np.int64]]:
        table = np.frombuffer(bytes(self._band_rows), dtype=np.int64)
        self._band_rows = bytearray()
        return table.reshape(-1, self.bands) if len(table) else table.reshape(0, self.bands)


def _near_pairs(collected: _Pass1) -> list[tuple[float, int, int]]:
    """(jaccard, page, page) for distinct texts at NEAR_DUPLICATE_JACCARD or more."""
    table = collected.band_table()
    reps = collected.rep_pages
    if len(reps) < 2 or collected._written == 0:
        return []
    candidates: set[tuple[int, int]] = set()
    for band in range(table.shape[1]):
        column = table[:, band]
        order = np.argsort(column, kind="stable")
        values = column[order]
        start = 0
        for end in range(1, len(values) + 1):
            if end == len(values) or values[end] != values[start]:
                if end - start > 1:
                    members = sorted(int(order[k]) for k in range(start, end))
                    for x, first in enumerate(members):
                        for second in members[x + 1 :]:
                            candidates.add((first, second))
                start = end
    if not candidates:
        return []
    shingles = np.memmap(collected.shingles_path, dtype=np.uint64, mode="r")
    found: list[tuple[float, int, int]] = []
    lites = collected.lites
    for first, second in sorted(candidates):
        a, b = lites[reps[first]], lites[reps[second]]
        sa = shingles[a.offset : a.offset + a.count]
        sb = shingles[b.offset : b.offset + b.count]
        shared = int(np.intersect1d(sa, sb, assume_unique=True).size)
        union = a.count + b.count - shared
        jaccard = shared / union if union else 0.0
        if jaccard >= NEAR_DUPLICATE_JACCARD:
            found.append((jaccard, reps[first], reps[second]))
    del shingles
    return found


def _mark_duplicates(collected: _Pass1) -> None:
    """Copies of one page leave the knowledge base, one copy always stays; near ones are noted.

    A page whose canonical names another captured page, and pages with the same text and
    the same title (`_same_page`), are grouped (groups chain: A=B and B=C is one
    group). Each group keeps one page searchable: one whose canonical names no other page
    (the end of a canonical chain), the most named, else the shortest address; every
    other page points to it with `duplicate_of`.
    Same-text pages that are different pages (two forms with shared instructions) stay
    searchable and are noted as near duplicates.
    """
    lites = collected.lites
    eligible = [i for i, p in enumerate(lites) if p.eligible]
    by_url = {lites[i].url.rstrip("/"): i for i in eligible}
    parent: dict[int, int] = {i: i for i in eligible}

    def root(key: int) -> int:
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def join(a: int, b: int) -> None:
        ra, rb = root(a), root(b)
        if ra != rb:
            parent[rb] = ra

    named: Counter[int] = Counter()
    points: set[int] = set()  # pages whose canonical names another captured page
    for i in eligible:
        canonical = lites[i].canonical
        if not canonical:
            continue
        target = by_url.get(canonical.split("#", 1)[0].rstrip("/"))
        if target is not None and target != i:
            named[target] += 1
            points.add(i)
            join(target, i)

    same_text: dict[int, list[int]] = {}
    for i in eligible:
        if lites[i].rep >= 0:
            same_text.setdefault(lites[i].rep, []).append(i)
    # near copies: every page of one text with every page of the other, best pairs first
    pairs = sorted(
        _near_pairs(collected),
        key=lambda p: (-p[0], lites[p[1]].requested_url, lites[p[2]].requested_url),
    )
    for _jaccard, ra, rb in pairs:
        for a in same_text.get(ra, [ra]):
            for b in same_text.get(rb, [rb]):
                lites[a].near.append(lites[b].url)
                lites[b].near.append(lites[a].url)
    for members in same_text.values():
        if len(members) < 2:
            continue
        reps: list[int] = []  # one page per distinct title so far
        for i in sorted(members, key=lambda i: (len(lites[i].url), lites[i].url)):
            if len(reps) >= _MAX_TITLE_GROUPS:  # very many titles: kept apart, not compared
                break
            twin = next((r for r in reps if _same_page(lites[r], lites[i])), None)
            if twin is not None:
                join(twin, i)
            else:
                reps.append(i)
        for i in members:  # same text, different page: noted, both stay searchable
            others = [lites[m].url for m in members if root(m) != root(i)]
            lites[i].near.extend(others[:_MAX_NOTED])
    groups: dict[int, list[int]] = {}
    for i in eligible:
        groups.setdefault(root(i), []).append(i)
    for members in groups.values():
        if len(members) < 2:
            continue
        keep = min(
            members,
            key=lambda i: (
                i in points,
                -named[i],
                len(lites[i].url),
                lites[i].url,
                lites[i].requested_url != lites[i].url,  # the page itself, not a redirect to it
            ),
        )
        for i in members:
            if i != keep:
                lites[i].duplicate_of = lites[keep].url


def _site_name(collected: _Pass1, fallback: str) -> tuple[str, str | None]:
    organization = collected.orgs.most_common(1)[0][0] if collected.orgs else None
    if collected.names:
        return collected.names.most_common(1)[0][0], organization
    if collected.suffixes:
        suffix, count = collected.suffixes.most_common(1)[0]
        if count * 2 >= collected.html_pages:
            return suffix, organization
    return organization or fallback, organization


def _short_title(title: str | None, site_name: str) -> str | None:
    if title and title.endswith(f" | {site_name}"):
        return title[: -len(site_name) - 3].strip() or title
    return title


@dataclass
class StampFiles:
    """Where a run's stamps, chunks and site facts are written."""

    stamps: Path
    chunks: Path
    site: Path

    @classmethod
    def beside(cls, out_dir: Path, run_name: str) -> StampFiles:
        """The three files next to each other, named after the run."""
        return cls(
            stamps=out_dir / f"{run_name}.stamps.jsonl",
            chunks=out_dir / f"{run_name}.chunks.jsonl",
            site=out_dir / f"{run_name}.site.json",
        )


_COVERAGE: dict[str, Callable[[PageStamp], bool]] = {
    "title": lambda s: bool(s.title),
    "meta_description": lambda s: bool(s.meta_description),
    "canonical": lambda s: bool(s.canonical),
    "og": lambda s: bool(s.og),
    "lang": lambda s: bool(s.lang),
    "h1": lambda s: bool(s.h1),
    "json_ld": lambda s: bool(s.schema_org.types),
    "menus": lambda s: bool(s.menus),
    "breadcrumbs": lambda s: bool(s.breadcrumbs),
}


def write_stamped(
    stamped: Iterable[Stamped],
    records_again: Callable[[], Iterable[UrlRecord]],
    files: StampFiles,
    *,
    run_id: str,
    progress: Callable[[str], None] | None = None,
) -> SiteStamp:
    """Collect pass 1, find duplicates, then pass 2: write stamps, chunks and site facts.

    `stamped` is pass 1 in record order; `records_again` reads the same records again, in
    the same order, for pass 2. Temporary files sit next to the outputs and are removed.
    """
    files.stamps.parent.mkdir(parents=True, exist_ok=True)
    workdir = Path(tempfile.mkdtemp(prefix=".stamp-", dir=files.stamps.parent))
    try:
        collected = _Pass1(workdir)
        for item in stamped:
            collected.add(item)
            if progress is not None and len(collected.lites) % PROGRESS_EVERY == 0:
                progress(f"stamped {len(collected.lites)} pages")
        collected.close()
        if not collected.lites:
            msg = "no records to stamp"
            raise ValueError(msg)
        if progress is not None:
            progress(f"stamped {len(collected.lites)} pages; finding duplicates")
        _mark_duplicates(collected)
        fallback = collected.sites.most_common(1)[0][0]
        site_name, organization = _site_name(collected, fallback)
        site_menus = [
            SiteMenu(
                menu_id=menu_id(menu),
                kind=menu.kind,
                label=menu.label,
                items=menu.items,
                item_count=menu.item_count,
                page_count=collected.page_counts[menu_id(menu)],
            )
            for menu in collected.menus.values()
        ]
        pages = knowledge_pages = chunk_total = html_total = 0
        covered: Counter[str] = Counter()
        excluded: Counter[str] = Counter()
        schema_types: Counter[str] = Counter()
        lites = collected.lites
        with (
            collected.stamps_path.open(encoding="utf-8") as first_pass,
            files.stamps.open("w", encoding="utf-8") as stamps_out,
            files.chunks.open("w", encoding="utf-8") as chunks_out,
        ):
            for index, (record, line) in enumerate(zip(records_again(), first_pass, strict=True)):
                stamp = PageStamp.model_validate_json(line)
                lite = lites[index]
                stamp.near_duplicates.extend(lite.near)
                if lite.duplicate_of is not None:
                    stamp.duplicate_of = lite.duplicate_of
                    stamp.knowledge_eligible = False
                    stamp.exclusion_reason = "duplicate"
                if stamp.knowledge_eligible:
                    ctx = PageContext(
                        run_id=run_id,
                        url=_url_of(record),
                        page_key=stamp.page_key,
                        site=site_name,
                        title=_short_title(stamp.title, site_name) or stamp.h1,
                        summary=stamp.page_summary,
                    )
                    page_chunks = chunk_blocks(ctx, record.blocks)
                    stamp.chunk_count = len(page_chunks)
                    chunk_total += len(page_chunks)
                    for chunk in page_chunks:
                        chunks_out.write(chunk.model_dump_json() + "\n")
                    knowledge_pages += 1
                stamps_out.write(stamp.model_dump_json() + "\n")
                pages += 1
                if stamp.exclusion_reason:
                    excluded[stamp.exclusion_reason] += 1
                schema_types.update(stamp.schema_org.types)
                if stamp.metadata_source == "stored_html":
                    html_total += 1
                    covered.update(name for name, test in _COVERAGE.items() if test(stamp))
                if progress is not None and pages % PROGRESS_EVERY == 0:
                    progress(f"wrote {pages} of {len(lites)} pages")
        coverage = (
            {name: round(covered[name] / html_total, 3) for name in _COVERAGE} if html_total else {}
        )
        site = SiteStamp(
            run_id=run_id,
            site=fallback,
            site_name=site_name,
            hosts=sorted(collected.hosts),
            organization=organization,
            menus=sorted(site_menus, key=lambda m: (-m.page_count, m.kind, m.menu_id)),
            pages=pages,
            knowledge_pages=knowledge_pages,
            excluded=dict(excluded),
            chunks=chunk_total,
            schema_types=dict(schema_types),
            metadata_coverage=coverage,
        )
        files.site.write_text(site.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return site
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def stamp_records(
    records: Sequence[UrlRecord], load_payload: PayloadLoader, *, now: datetime | None = None
) -> StampResult:
    """Stamp every record and chunk every page that belongs in the knowledge base.

    In-memory convenience over the streaming passes (for tests and small runs): the
    command line streams the records file instead, see `write_stamped`.
    """
    if not records:
        msg = "no records to stamp"
        raise ValueError(msg)
    when = now or datetime.now(UTC)
    run_id = records[0].run_id
    with tempfile.TemporaryDirectory() as tmp:
        files = StampFiles.beside(Path(tmp), "run")
        site = write_stamped(
            stamp_pages(records, load_payload, run_id=run_id, now=when),
            lambda: records,
            files,
            run_id=run_id,
        )
        with files.stamps.open(encoding="utf-8") as handle:
            stamps = [PageStamp.model_validate_json(line) for line in handle if line.strip()]
        with files.chunks.open(encoding="utf-8") as handle:
            chunks = [Chunk.model_validate_json(line) for line in handle if line.strip()]
    return StampResult(stamps=stamps, chunks=chunks, site=site)
