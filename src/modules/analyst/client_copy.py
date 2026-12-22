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

import re
from collections.abc import Mapping
from typing import Final

from src.modules.analyst.affected import load_ledger
from src.modules.analyst.desktop import deliverable_text
from src.modules.analyst.models import RunRecord
from src.modules.analyst.playground import EvidenceLedger, LedgerEntry
from src.modules.analyst.runs import RunStore
from src.modules.analyst.verify import UNRECORDED_SOURCE, readable_version

__all__ = ["client_copy", "client_text"]

_CODE: Final = r"(?:fact|chunk):[A-Za-z0-9_.:\-]+"
_VERIFICATION = re.compile(r"\n(?:-{3,}[ \t]*\n\s*)?## Verification \(by code\)[ \t]*\n")
_INTERNAL_SOURCES = re.compile(r"\n(?:-{3,}[ \t]*\n\s*)?## Sources[ \t]*\n\s*\| Ref \|")
_CODE_LIST = re.compile(rf"\[\s*((?>{_CODE})(?:\s*[,;]\s*(?>{_CODE}))+)\s*\]")
_TICKED = re.compile(rf"`\[?((?>{_CODE})(?:\s*[,;]\s*(?>{_CODE}))*)\]?`")
# Atomic, so a code followed by "]" is skipped whole, never cut short at a "-" inside it.
_BARE = re.compile(rf"(?<![\[\w:`/])((?>{_CODE}))(?![\]\w])")
_MIXED = re.compile(rf"\[([^\[\]\n]*?(?>{_CODE})[^\[\]\n]*)\]")
_NUMBERS_ONLY = re.compile(r"^\d+(?:\s*,\s*\d+)*$")
_OLD_UNKNOWN = re.compile(rf"unknown source \({_CODE}\)")
_SOURCES_LIST = re.compile(
    r"\n\*\*Sources\*\*[ \t]*\n(?:[ \t]*\n)*(?P<items>(?:\d+\.[^\n]*(?:\n|$))+)\s*$"
)
_ITEM_NUMBER = re.compile(r"^(\d+)\.", re.MULTILINE)
_SOURCES_TITLE = re.compile(r"^\*\*Sources\*\*[ \t]*$", re.MULTILINE)
_CELL_SPLIT = re.compile(r"(?<!\\)\|")
_GAP_BEFORE_REF = re.compile(r"\([ \t]+(?=\[\d)")

# Ids the engine itself makes, by their exact shape: run-<12 hex> and a fact's
# <kind>-<12 hex>, chk-<20 hex>, evidence:<hash>, and a bare hash of 16+ hex characters.
# Each hash holds a letter and a digit. Never inside a path or a word, so
# "/news/launch-20250101", "sku-12345678" and "report-20240115" stay.
_HEX12: Final = r"(?=[0-9a-f]{0,11}\d)(?=[0-9a-f]{0,11}[a-f])[0-9a-f]{12}"
_ID: Final = (
    rf"(?:[a-z][a-z_]{{1,23}}-{_HEX12}"
    r"|chk-[0-9a-f]{20}"
    r"|evidence:[0-9a-f]{12,64}"
    r"|(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{16,})"
)
_IDS: Final = rf"{_ID}(?:\s*[,;]\s*{_ID})*"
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
        found[ref] = LedgerEntry(ref=ref, kind=kind, website=cells[1], url=url, title=cells[3])
    return found


def _bracketed(match: re.Match[str]) -> str:
    """A bare code in brackets; a full stop or colon that ends a sentence stays outside."""
    code = match.group(1)
    core = code.rstrip(".:-")
    return f"[{core}]{code[len(core) :]}"


def _codes_as_refs(text: str) -> str:
    """Every citation code as `[code]`: lists split, backticks and bare codes bracketed."""
    text = _CODE_LIST.sub(_split_codes, text)
    text = _TICKED.sub(_split_codes, text)
    text = _MIXED.sub(_unmixed, text)  # while the bracket is whole, before bare codes
    return _BARE.sub(_bracketed, text)


def _split_codes(match: re.Match[str]) -> str:
    """`fact:a, fact:b` -> `[fact:a][fact:b]`."""
    return "".join(f"[{c.strip()}]" for c in re.split(r"[,;]", match.group(1)))


def _unmixed(match: re.Match[str]) -> str:
    """`[see fact:a]` -> `see [fact:a]`; `[1, fact:a]` -> `[1] [fact:a]`. Bare `[code]` stays."""
    inner = match.group(1)
    codes = re.findall(rf"(?>{_CODE})", inner)
    if inner.strip() in codes:
        return match.group(0)
    rest = re.sub(rf"(?>{_CODE})", "", inner)
    rest = re.sub(r"\s*[,;]\s*(?=[,;]|$)|^\s*[,;]\s*", "", rest).strip(" ,;")
    words = f"[{rest}]" if _NUMBERS_ONLY.match(rest) else rest
    refs = "".join(f"[{c.rstrip('.:-')}]" for c in codes)
    return f"{words} {refs}" if words else refs


def _scrub(text: str) -> str:
    """Internal ids out of the text; code blocks, addresses and other code untouched."""

    def piece(m: re.Match[str]) -> str:
        return "" if m.group("wrapped") is not None else m.group(0)

    return _PIECES.sub(piece, text)


def client_copy(text: str, ledger: Mapping[str, LedgerEntry] | None = None) -> str:
    """The deliverable as a client reads it (see the module notes)."""
    text = text.replace("\r\n", "\n")
    body, tail = _cut(text)
    known = EvidenceLedger()
    known.entries.update(_table_entries(tail))
    known.entries.update(ledger or {})
    body = _OLD_UNKNOWN.sub(UNRECORDED_SOURCE, body).rstrip() + "\n"
    listed = _SOURCES_LIST.search(body)
    main = body[: listed.start()] if listed else body
    items = listed.group("items").rstrip() if listed else ""
    if re.search(_CODE, items):
        items = ""  # a list the model wrote with codes: the numbered list below replaces it
    numbers = [int(n) for n in _ITEM_NUMBER.findall(items)]
    readable = readable_version(
        _codes_as_refs(main).rstrip(), known, first=max(numbers, default=0) + 1
    )
    if items:
        # Already numbered (a Claude Desktop answer): new sources continue its list.
        head, found, added = readable.rpartition("\n**Sources**\n")
        main_text, more = (head, added.strip()) if found else (readable, "")
        readable = main_text.rstrip() + "\n\n## Sources\n\n" + items
        readable += ("\n" + more if more else "") + "\n"
    readable = _SOURCES_TITLE.sub("## Sources", readable)
    readable = _GAP_BEFORE_REF.sub("(", readable)
    return _scrub(readable).rstrip() + "\n"


def client_text(runs: RunStore, record: RunRecord) -> str | None:
    """A run's result as the client copy (a context pack, which is no deliverable, as is)."""
    text = deliverable_text(runs, record)
    if text is None or not record.files.get("deliverable"):
        return text
    path = runs.folder(record.run_id) / "ledger.json"
    return client_copy(text, load_ledger(path) if path.exists() else None)
