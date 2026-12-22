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
- stray internal ids (run-, page-, evidence hashes) are removed, outside web addresses.

The same function serves a card run and a deliverable saved from Claude Desktop (whose
text is already numbered: only the appended sections go).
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
from src.modules.analyst.verify import readable_version

__all__ = ["client_copy", "client_text"]

_ID_CHARS: Final = r"[A-Za-z0-9_.:\-]*[A-Za-z0-9]"
_VERIFICATION = re.compile(r"\n(?:-{3,}[ \t]*\n\s*)?## Verification \(by code\)[ \t]*\n")
_INTERNAL_SOURCES = re.compile(r"\n(?:-{3,}[ \t]*\n\s*)?## Sources[ \t]*\n\s*\| Ref \|")
_TICKED = re.compile(rf"`\[?((?:fact|chunk):{_ID_CHARS})\]?`")
_BARE = re.compile(rf"(?<![\[\w:`])((?:fact|chunk):{_ID_CHARS})(?![\]\w])")
_ADDRESS = re.compile(r"https?://[^\s)\]>|]+|\]\([^)]*\)")
_INTERNAL_ID = re.compile(
    r"`?\b(?:[a-z]+[-_:])+(?=[0-9a-f]*\d)[0-9a-f]{8,}\b`?"
    r"|`?\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{16,}\b`?"
)
_EMPTY_WRAPPERS = re.compile(r"\(\s*[,;]?\s*\)|\[\s*\]|(?<!`)``(?!`)")
_SOURCES_TITLE = re.compile(r"^\*\*Sources\*\*[ \t]*$", re.MULTILINE)
_CELL_SPLIT = re.compile(r"(?<!\\)\|")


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


def _scrub(text: str) -> str:
    """Internal ids out of the text, web addresses untouched, and the gaps they leave tidied."""
    out: list[str] = []
    pos = 0
    for address in _ADDRESS.finditer(text):
        out.append(_scrub_words(text[pos : address.start()]))
        out.append(address.group(0))
        pos = address.end()
    out.append(_scrub_words(text[pos:]))
    return "".join(out)


def _scrub_words(text: str) -> str:
    text = _INTERNAL_ID.sub("", text)
    text = _EMPTY_WRAPPERS.sub("", text)
    text = re.sub(r"(?<=\S)[ \t]{2,}", " ", text)
    text = re.sub(r"\([ \t]+\[", "([", text)
    return re.sub(r"[ \t]+([,.;:)])", r"\1", text)


def client_copy(text: str, ledger: Mapping[str, LedgerEntry] | None = None) -> str:
    """The deliverable as a client reads it (see the module notes)."""
    text = text.replace("\r\n", "\n")
    body, tail = _cut(text)
    known = EvidenceLedger()
    known.entries.update(_table_entries(tail))
    known.entries.update(ledger or {})
    body = _TICKED.sub(r"[\1]", body)
    body = _BARE.sub(lambda m: f"[{m.group(1).rstrip('.:-')}]", body)
    readable = readable_version(body.rstrip(), known)
    readable = _SOURCES_TITLE.sub("## Sources", readable)
    return _scrub(readable).rstrip() + "\n"


def client_text(runs: RunStore, record: RunRecord) -> str | None:
    """A run's result as the client copy (a context pack, which is no deliverable, as is)."""
    text = deliverable_text(runs, record)
    if text is None or not record.files.get("deliverable"):
        return text
    path = runs.folder(record.run_id) / "ledger.json"
    return client_copy(text, load_ledger(path) if path.exists() else None)
