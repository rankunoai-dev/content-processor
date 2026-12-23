"""The client copy of a card's result: plain numbered sources, no codes, no internal checks.

A stored deliverable keeps what an analyst needs: `[fact:...]` / `[chunk:...]` citation
codes, the "Verification (by code)" section and the internal Sources table with evidence
ids. The client copy is what the Markdown, Word and PDF downloads and the project reports
show:

- the sections code appends (Verification, the internal Sources table) and the rule above
  them are cut;
- citation codes, bracketed, in backticks or bare, become numbers, one per page, with a
  "Sources" list of linked page titles. Titles come from the run's ledger; without one,
  from the internal Sources table; a code found in neither shows as "a source this run
  did not record", never as the code;
- stray ids the engine makes (run-, chk-, evidence: hashes) are removed with the brackets
  or space only they needed; code blocks, addresses and other text are left as written.

The same function serves a card run and a deliverable saved from Claude Desktop, whose
text is already numbered: the appended sections go, and any code left in it continues
that numbering instead of starting again at 1.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping
from typing import Final

from src.modules.analyst.affected import load_ledger
from src.modules.analyst.desktop import deliverable_text
from src.modules.analyst.models import RunRecord
from src.modules.analyst.playground import EvidenceLedger, LedgerEntry
from src.modules.analyst.runs import RunStore
from src.modules.analyst.verify import (
    CODE_PATTERN,
    FACT_KINDS,
    FENCE,
    HEX12,
    REF,
    UNRECORDED_SOURCE,
    normalize_citations,
    readable_version,
)

__all__ = ["client_copy", "client_text"]

_log = logging.getLogger(__name__)

_VERIFICATION = re.compile(r"\n(?:-{3,}[ \t]*\n\s*)?## Verification \(by code\)[ \t]*\n")
_INTERNAL_SOURCES = re.compile(r"\n(?:-{3,}[ \t]*\n\s*)?## Sources[ \t]*\n\s*\| Ref \|")
_PLAIN_NUMBERS = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_OLD_UNKNOWN = re.compile(rf"unknown source \({CODE_PATTERN}\)")
_SOURCES_LIST = re.compile(
    r"\n(?:\*\*Sources\*\*|#{1,4} Sources)[ \t]*\n(?:[ \t]*\n)*"
    r"(?P<items>(?:(?:\d+\.|[-*])[ \t][^\n]*(?:\n|$))+)\s*$"
)
_ITEM_NUMBER = re.compile(r"^(\d+)\.", re.MULTILINE)
_ITEM_MARK = re.compile(r"^(?:\d+\.|[-*])[ \t]+", re.MULTILINE)
_SOURCES_TITLE = re.compile(r"^\*\*Sources\*\*[ \t]*$", re.MULTILINE)
_CELL_SPLIT = re.compile(r"(?<!\\)\|")
_GAP_BEFORE_REF = re.compile(r"\([ \t]+(?=\[\d)")

# Ids the engine itself makes, by their exact shape: run-<12 hex> and a fact's
# <kind>-<12 hex> (the kinds the analyst tools record), chk-<20 hex>, evidence:<hash>, and
# a bare hash of 16+ hex characters, removed only when it is a recorded evidence hash. Each
# hash holds a letter and a digit. Never inside a path or a word, so "/news/launch-20250101",
# "sku-1a2b3c4d5e6f" and "report-20240115" stay.
_BARE_HASH = re.compile(r"[0-9a-f]{16,}")
_ID: Final = (
    rf"(?:(?:{FACT_KINDS})-{HEX12}"
    r"|chk-[0-9a-f]{20}"
    r"|evidence:[0-9a-f]{12,64}"
    r"|(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{16,})"
)
_IDS: Final = rf"{_ID}(?:\s*[,;]\s*{_ID})*"
_ONE_ID = re.compile(_ID)
_EDGE: Final = r"(?<![\w/.\-:#])"
_END: Final = r"(?![\w/\-])"
_LABEL: Final = r"(?:(?i:evidence|run|ref|id)s?\s*:?\s*)?"
# One pass over the text: protected pieces (code blocks, addresses, link targets, code spans
# that are more than an id) come back unchanged; an id goes together with the wrapper or the
# space that only it needed, so nothing around it is tidied.
_PIECES = re.compile(
    rf"""
    (?P<fence>^[ \t]*(?:```|~~~)[^\n]*\n.*?^[ \t]*(?:```|~~~)[ \t]*$)
  | (?P<address>https?://[^\s)\]>|]+|\]\([^)\n]*\))
  | (?P<wrapped>[ \t]*\([ \t]*{_LABEL}`?{_EDGE}{_IDS}{_END}`?[ \t]*\)
               |[ \t]*\[[ \t]*`?{_EDGE}{_IDS}{_END}`?[ \t]*\](?!\()
               |[ \t]*`{_IDS}`
               |[ \t]+{_EDGE}{_IDS}{_END}
               |{_EDGE}{_IDS}{_END}[ \t]*)
  | (?P<code>(?<!`)`[^`\n]+`(?!`))
    """,
    re.VERBOSE | re.MULTILINE | re.DOTALL,
)


def _cut(text: str) -> tuple[str, str]:
    """(body, tail): the tail is everything code appended for analysts."""
    cuts = [m.start() for m in (_VERIFICATION.search(text), _INTERNAL_SOURCES.search(text)) if m]
    if not cuts:
        return text, ""
    return text[: min(cuts)], text[min(cuts) :]


def _table_entries(tail: str) -> dict[str, LedgerEntry]:
    """Sources from the internal table (`| Ref | Website | Page | What | Evidence |`)."""
    found: dict[str, LedgerEntry] = {}
    for line in tail.splitlines():
        if not line.lstrip().startswith("| `"):
            continue
        body = line.strip().removeprefix("|").removesuffix("|")
        cells = [c.strip().replace("\\|", "|") for c in _CELL_SPLIT.split(body)]
        if len(cells) < 4:
            continue
        ref = cells[0].strip("`").strip()
        if not ref.startswith(("fact:", "chunk:")):
            continue
        url = cells[2] if cells[2].startswith(("http://", "https://")) else None
        kind = "chunk" if ref.startswith("chunk:") else "fact"
        evidence = [f"evidence:{e.strip()}" for e in cells[4].split(",")] if len(cells) > 4 else []
        found[ref] = LedgerEntry(
            ref=ref,
            kind=kind,
            website=cells[1],
            url=url,
            title=cells[3],
            evidence_ids=[e for e in evidence if _BARE_HASH.fullmatch(e.removeprefix("evidence:"))],
        )
    return found


def _scrub(text: str, hashes: frozenset[str]) -> str:
    """Internal ids out of the text; code blocks, addresses and other code untouched.

    A bare hash goes only when it is (the start of) an evidence hash the run recorded.
    """

    def engine_made(found: str) -> bool:
        if not _BARE_HASH.fullmatch(found):
            return True
        return any(h.startswith(found) for h in hashes)

    def piece(m: re.Match[str]) -> str:
        if m.group("wrapped") is None:
            return m.group(0)
        ids = [i.group(0) for i in _ONE_ID.finditer(m.group("wrapped"))]
        return "" if all(map(engine_made, ids)) else m.group(0)

    return _PIECES.sub(piece, text)


def client_copy(text: str, ledger: Mapping[str, LedgerEntry] | None = None) -> str:
    """The deliverable as a client reads it (see the module notes)."""
    text = text.replace("\r\n", "\n")
    body, tail = _cut(text)
    known = EvidenceLedger()
    known.entries.update(_table_entries(tail))
    known.entries.update(ledger or {})
    hashes = frozenset(
        e.removeprefix("evidence:") for entry in known.entries.values() for e in entry.evidence_ids
    )
    body = _OLD_UNKNOWN.sub(UNRECORDED_SOURCE, body).rstrip() + "\n"
    listed = _SOURCES_LIST.search(body)
    main = body[: listed.start()] if listed else body
    items = listed.group("items").rstrip() if listed else ""
    main = normalize_citations(main, known.entries)
    extra: list[str] = []

    def in_words(line: str) -> str:
        return re.sub(
            rf"\s*`?\[?(?>{CODE_PATTERN})\]?`?", lambda m: _name_of(m.group(0), known), line
        )

    if re.search(CODE_PATTERN, items):
        if REF.search(main) and not _PLAIN_NUMBERS.search(main):
            # A list the model wrote with codes: the generated list replaces it. Its sources
            # the text never cites (a report, a study, a page named only here) are kept
            # after the generated ones, their codes named in words.
            cited = set(REF.findall(main))
            extra = [
                in_words(_ITEM_MARK.sub("", line)).strip()
                for line in items.splitlines()
                if line.strip()
                and not any(
                    c.rstrip(".:-") in cited for c in re.findall(rf"(?>{CODE_PATTERN})", line)
                )
            ]
            items = ""
        else:
            # The text cites by its own numbers: keep its list, codes named in words.
            items = in_words(items)
    numbers = [int(n) for n in _ITEM_NUMBER.findall(items)]
    readable = readable_version(main.rstrip(), known, first=max(numbers, default=0) + 1)
    if items:
        # Already numbered (a Claude Desktop answer): new sources continue its list.
        # Split off a generated list only when one was added (the text cited codes).
        head, found, added = readable.rpartition("\n**Sources**\n")
        if not REF.search(main):
            found = ""
        main_text, more = (head, added.strip()) if found else (readable, "")
        readable = main_text.rstrip() + "\n\n**Sources**\n\n" + items
        readable += ("\n" + more if more else "") + "\n"
    if extra:
        readable = _with_more_sources(readable, extra)
    readable = _sources_heading(readable)
    readable = _outside_code(readable, lambda part: _GAP_BEFORE_REF.sub("(", part))
    return _scrub(readable, hashes).rstrip() + "\n"


def _sources_heading(text: str) -> str:
    """The last "**Sources**" outside code (the list that ends the copy) as a heading.

    A "**Sources**" the model wrote earlier in its text stays as written.
    """
    fences = [(f.start(), f.end()) for f in FENCE.finditer(text)]
    found = [
        m
        for m in _SOURCES_TITLE.finditer(text)
        if not any(start <= m.start() < end for start, end in fences)
    ]
    if not found:
        return text
    last = found[-1]
    return text[: last.start()] + "## Sources" + text[last.end() :]


def _outside_code(text: str, change: Callable[[str], str]) -> str:
    """`change` applied to the text between fenced code blocks only."""
    out: list[str] = []
    pos = 0
    for fence in FENCE.finditer(text):
        out += [change(text[pos : fence.start()]), fence.group(0)]
        pos = fence.end()
    out.append(change(text[pos:]))
    return "".join(out)


def _with_more_sources(readable: str, extra: list[str]) -> str:
    """Sources the model listed without a code, numbered after the generated ones."""
    head, found, listed = readable.rpartition("\n**Sources**\n")
    numbers = [int(n) for n in _ITEM_NUMBER.findall(listed)] if found else []
    start = max(numbers, default=0) + 1
    lines = [f"{start + i}. {item}" for i, item in enumerate(extra)]
    if found:
        return readable.rstrip() + "\n" + "\n".join(lines) + "\n"
    return readable.rstrip() + "\n\n**Sources**\n\n" + "\n".join(lines) + "\n"


def _name_of(found: str, known: EvidenceLedger) -> str:
    """A code inside a model-written source line: its source in words, or nothing."""
    code = found.strip().strip("`[]").rstrip(".:-")
    entry = known.entries.get(code)
    if entry is None:
        return ""
    one = EvidenceLedger()
    one.entries[code] = entry
    single = readable_version(f"x [{code}]", one)
    line = single.rsplit("\n1. ", 1)[-1].strip()
    return f" ({line})" if line else ""


def client_text(runs: RunStore, record: RunRecord) -> str | None:
    """A run's result as the client copy (a context pack, which is no deliverable, as is)."""
    text = deliverable_text(runs, record)
    if text is None or not record.files.get("deliverable"):
        return text
    path = runs.folder(record.run_id) / "ledger.json"
    ledger = None
    if path.exists():
        try:
            ledger = load_ledger(path)
        except (ValueError, TypeError):
            # A damaged ledger must not stop the report: the text names its own sources.
            _log.warning("Run %s: ledger.json could not be read", record.run_id)
    return client_copy(text, ledger)
