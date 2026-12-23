"""Check a deliverable against the run's evidence ledger, and append its sources.

Three checks, all by code:

1. **References resolve.** Every `[chunk:...]` / `[fact:...]` must be one the run's
   tools handed out. An unknown reference means a made-up citation.
2. **Quotes are verbatim.** Text in double quotes followed by a `[chunk:...]`
   reference must appear word for word (spacing and case aside) in that passage.
3. **Claims are cited.** A line that states numbers, or a long sentence, without
   any reference is listed as uncited (headings, the "Limits" and
   "Recommendations" sections and table headers are not claims).

The run passes when no reference is unknown, no quote fails, and at most a few
lines are uncited. Then code appends a "Sources" table that resolves every cited
reference to its website, page, headings and evidence hashes, so the hashes in
the deliverable always come from the store, never from the model.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Final

from src.modules.analyst.models import Verification
from src.modules.analyst.playground import EvidenceLedger, LedgerEntry
from src.modules.content_processor.knowledge.assist import quote_in

__all__ = [
    "MAX_UNCITED",
    "REF",
    "CODE_PATTERN",
    "FACT_KINDS",
    "FENCE",
    "HEX12",
    "UNRECORDED_SOURCE",
    "normalize_citations",
    "readable_version",
    "sources_section",
    "verify_deliverable",
]

REF = re.compile(r"\[((?:chunk|fact):[A-Za-z0-9_.:\-]+)\]")
MAX_UNCITED = 3

# Citation codes as the analyst tools hand them out, and the shapes they take.
CODE_PATTERN: Final = r"(?:fact|chunk):[A-Za-z0-9_.:\-]+"
FACT_KINDS: Final = (
    "alert|analytics|backlinks|change|competitor|core_web_vitals|demand|gap|geo_brief|issue"
    "|keyword|link_audit|live_page|new-page|offering|page_report|page|pair|project|ranking"
    "|readiness|run|search|serp|theme|topical_map|topic|website"
)
HEX12: Final = r"(?=[0-9a-f]{0,11}\d)(?=[0-9a-f]{0,11}[a-f])[0-9a-f]{12}"
# Atomic, so a code followed by "]" is skipped whole, never cut short at a "-".
_CODE_LIST = re.compile(rf"\[\s*((?>{CODE_PATTERN})(?:\s*[,;]\s*(?>{CODE_PATTERN}))+)\s*\]")
_TICKED = re.compile(rf"`\[?((?>{CODE_PATTERN})(?:\s*[,;]\s*(?>{CODE_PATTERN}))*)\]?`")
_BARE = re.compile(rf"(?<![\[\w:`/])((?>{CODE_PATTERN}))(?![\]\w])")
_BARE_RUN = re.compile(
    rf"(?<![\[\w:`/])((?>{CODE_PATTERN})(?:\s*[,;]\s*(?>{CODE_PATTERN}))+)(?![\]\w])"
)
_MIXED = re.compile(rf"\[([^\[\]\n]*?(?>{CODE_PATTERN})[^\[\]\n]*)\]")
_TICKED_IN_BRACKET = re.compile(rf"\[[^\[\]\n]*`(?>{CODE_PATTERN})`[^\[\]\n]*\]")
_RUN_OF_CODES = re.compile(rf"((?>{CODE_PATTERN})(?:\s*[,;]\s*(?>{CODE_PATTERN}))*)")
_NUMBERS_ONLY = re.compile(r"^\d+(?:\s*,\s*\d+)*$")
_ENGINE_CODE = re.compile(rf"fact:(?:{FACT_KINDS})-{HEX12}|chunk:chk-[0-9a-f]{{20}}")
FENCE = re.compile(r"^[ \t]*(?:```|~~~)[^\n]*\n.*?^[ \t]*(?:```|~~~)[ \t]*$", re.M | re.S)
_QUOTED = re.compile(r"[\"“]([^\"“”]{12,600})[\"”][^\[\n]{0,40}\[(chunk:[A-Za-z0-9_.:\-]+)\]")
_NUMBER = re.compile(r"\d")
_EXEMPT_SECTIONS = re.compile(
    r"^#+\s*(limits|recommend|implementation|action plan|content to create|counter-moves|"
    r"five priorities|quick wins|what makes|internal link|outline|title tag|target length|"
    r"intent|faq|required elements|rewrites)",
    re.IGNORECASE,
)
_TABLE_RULE = re.compile(r"^\|?\s*:?-{3,}")
_MIN_CLAIM_WORDS = 14


def _claims(text: str) -> list[str]:
    """Lines that state something checkable, outside exempt sections and table headers."""
    out: list[str] = []
    exempt = False
    previous_was_header_row = False
    lines = text.splitlines()
    for i, raw in enumerate(lines):
        line = raw.strip()
        if line.startswith("#"):
            exempt = bool(_EXEMPT_SECTIONS.match(line))
            continue
        if not line or exempt or line.startswith(("```", ">")) or _TABLE_RULE.match(line):
            continue
        is_table = line.startswith("|")
        next_is_rule = i + 1 < len(lines) and _TABLE_RULE.match(lines[i + 1].strip())
        if is_table and next_is_rule:
            previous_was_header_row = True
            continue
        previous_was_header_row = previous_was_header_row and is_table
        words = len(line.split())
        if _NUMBER.search(line) or words >= _MIN_CLAIM_WORDS:
            out.append(line)
    return out


def verify_deliverable(text: str, ledger: EvidenceLedger) -> Verification:
    """Resolve references, check quotes and find uncited claims."""
    refs = REF.findall(text)
    unknown = sorted({r for r in refs if r not in ledger.entries})
    failed: list[str] = []
    checked = 0
    for quote, ref in _QUOTED.findall(text):
        entry = ledger.entries.get(ref)
        if entry is None:
            continue
        checked += 1
        if not quote_in(quote, entry.text):
            failed.append(f'"{quote[:120]}" [{ref}]')
    uncited = [line[:200] for line in _claims(text) if not REF.search(line)]
    return Verification(
        references=len(refs),
        resolved=len(refs) - sum(1 for r in refs if r in unknown),
        unknown_refs=unknown,
        quotes_checked=checked,
        quotes_failed=failed,
        uncited_lines=uncited,
        passed=not unknown and not failed and len(uncited) <= MAX_UNCITED,
    )


def _cell(text: str) -> str:
    return " ".join(text.replace("|", "\\|").split())


def sources_section(text: str, ledger: EvidenceLedger, check: Verification) -> str:
    """The "Verification" and "Sources" sections code appends to the deliverable."""
    cited = list(dict.fromkeys(r for r in REF.findall(text) if r in ledger.entries))
    status = "passed" if check.passed else "needs review"
    lines = [
        "",
        "---",
        "",
        "## Verification (by code)",
        "",
        f"- Result: **{status}**. {check.resolved} of {check.references} citations resolve to "
        f"data shown in this run; {check.quotes_checked - len(check.quotes_failed)} of "
        f"{check.quotes_checked} quotes match their passage word for word; "
        f"{len(check.uncited_lines)} line(s) state facts without a citation.",
    ]
    if check.unknown_refs:
        lines.append(f"- Unknown citations (not from this run): {', '.join(check.unknown_refs)}")
    for failure in check.quotes_failed:
        lines.append(f"- Quote not found in its passage: {failure}")
    for line in check.uncited_lines[:10]:
        lines.append(f"- Uncited: {line}")
    lines += [
        "",
        "## Sources",
        "",
        "| Ref | Website | Page | What | Evidence |",
        "|---|---|---|---|---|",
    ]
    for ref in cited:
        entry = ledger.entries[ref]
        evidence = ", ".join(e.removeprefix("evidence:")[:16] for e in entry.evidence_ids) or "-"
        lines.append(
            f"| `{ref}` | {_cell(entry.website)} | {_cell(entry.url or '-')} | "
            f"{_cell(entry.title or entry.kind)[:120]} | {evidence} |"
        )
    if not cited:
        lines.append("| - | - | - | no citations | - |")
    return "\n".join(lines) + "\n"


_REF_RUN = re.compile(r"(?:[ \t]*\[(?:chunk|fact):[A-Za-z0-9_.:\-]+\])+")
_ISSUE_CODE = re.compile(r"^[a-z0-9_ ]{2,48}:\s+")
_FIXED_PREFIX: Final = {
    "change": "changed: ",
    "theme": "theme: ",
    "demand": "demand: ",
    "competitor": "suggested competitor: ",
}
PAGE_KINDS: Final = frozenset({"chunk", "page", "live_page", "new-page"})
"""Entries that stand for a page itself: citations of one address share a number."""
_LEADING_MARKS = re.compile(r"^[\s•·*\-–—>]+")
_SEARCH = re.compile(r'^search\s+"([^"]+)"')


UNRECORDED_SOURCE: Final = "a source this run did not record"


def _source_name(entry: LedgerEntry | None, ref: str) -> str:
    """A source as a reader names it: a page heading, a finding, a search; never a code."""
    if entry is None:
        return UNRECORDED_SOURCE
    if entry.kind == "chunk":
        heading = entry.title.split(" > ")[0] if entry.title else ""
        heading = _LEADING_MARKS.sub("", heading).strip()
        return f"{heading} ({entry.website})" if heading else entry.website
    if entry.kind == "search" and (query := _SEARCH.match(entry.title)):
        title = f'Search results for "{query.group(1)}"'
    elif entry.kind == "pair":
        title = "Pages compared: " + " and ".join(p.strip() for p in entry.title.split(" ~ "))
    elif entry.kind == "issue":
        title = _ISSUE_CODE.sub("", entry.title).strip() or entry.kind
    else:
        title = entry.title.removeprefix(_FIXED_PREFIX.get(entry.kind, "")).strip() or entry.kind
    # a GEO brief records the project's internal id where others record a website
    return f"{title} ({entry.website})" if entry.website and entry.kind != "geo_brief" else title


def readable_version(text: str, ledger: EvidenceLedger, *, first: int = 1) -> str:
    """The deliverable for people: citation codes become numbers, with a Sources list.

    Citations of the same page (passages, page facts) share one number; any other finding
    keeps its own, even when it names a page; neighbouring citations merge into
    one bracket ("[1, 2]"). Numbers follow the order of first citation, from `first`.
    Titles and addresses are escaped, so a "]" in a title or a ")" in an address keeps
    the link whole.
    """
    numbers: dict[str, int] = {}
    sources: list[tuple[int, str, str | None]] = []

    def number(ref: str) -> int:
        entry = ledger.entries.get(ref)
        page = entry is not None and entry.url and entry.kind in PAGE_KINDS
        key = entry.url if page and entry is not None and entry.url else ref
        if key not in numbers:
            numbers[key] = len(numbers) + first
            # A page pair names both addresses, each a link of its own: no outer link.
            url = entry.url if entry is not None and entry.kind != "pair" else None
            sources.append((numbers[key], _source_name(entry, ref), url))
        return numbers[key]

    def replace(match: re.Match[str]) -> str:
        cited = sorted(dict.fromkeys(number(ref) for ref in REF.findall(match.group(0))))
        return " [" + ", ".join(str(n) for n in cited) + "]"

    body = _REF_RUN.sub(replace, text).rstrip()
    if not sources:
        return body + "\n"
    lines = [body, "", "**Sources**", ""]
    for n, name, url in sources:
        if url:
            label = name.replace("[", "\\[").replace("]", "\\]")
            target = url.replace("(", "%28").replace(")", "%29").replace(" ", "%20")
            lines.append(f"{n}. [{label}]({target})")
        else:
            lines.append(f"{n}. {name}")
    return "\n".join(lines) + "\n"


def normalize_citations(text: str, known: Mapping[str, LedgerEntry]) -> str:
    """Every citation code as `[code]`: lists split, backticks and bare codes bracketed.

    Used before a deliverable is checked and saved, and for its client copy, so
    `[fact:a, fact:b]`, `` `fact:a` `` and a bare `fact:a` count as citations everywhere.

    Outside a bracket only a real code counts (one the run recorded, or of the engine's own
    shape), so "fact:72%" stays text. Code blocks are left as written.
    """

    def real(code: str) -> bool:
        return code in known or bool(_ENGINE_CODE.fullmatch(code))

    def ticked(match: re.Match[str]) -> str:
        codes = [c.strip().rstrip(".:-") for c in re.split(r"[,;]", match.group(1))]
        # as inside a bracket: when any code is real, every one is checked
        return "".join(f"[{c}]" for c in codes) if any(map(real, codes)) else match.group(0)

    def unmixed(match: re.Match[str]) -> str:
        """`[see fact:a]` -> `see [fact:a]`; `[A fact:a; B fact:b]` -> `A [fact:a]; B [fact:b]`.

        Each code stays where it was written, next to its own words; `[1, fact:a]` ->
        `[1] [fact:a]`.
        """
        inner = match.group(1)
        codes = [c.rstrip(".:-") for c in re.findall(rf"(?>{CODE_PATTERN})", inner)]
        # Inside a bracket a code is a citation: when any is real, every one is checked, so an
        # invented code beside a real one is reported, never left as text.
        if inner.strip() in codes or not any(map(real, codes)):
            return match.group(0)
        rest = re.sub(rf"(?>{CODE_PATTERN})", "", inner)
        rest = re.sub(r"\s*[,;]\s*(?=[,;]|$)|^\s*[,;]\s*", "", rest).strip(" ,;")
        if _NUMBERS_ONLY.match(rest):
            return f"[{rest}] " + "".join(f"[{c}]" for c in codes)
        return _RUN_OF_CODES.sub(_split_codes, inner).strip()

    def bare(match: re.Match[str]) -> str:
        code = match.group(1)
        core = code.rstrip(".:-")
        return f"[{core}]{code[len(core) :]}" if real(core) else code

    def bare_run(match: re.Match[str]) -> str:
        """`fact:a, fact:b` in running text: when one is real, both are citations."""
        codes = [c.strip().rstrip(".:-") for c in re.split(r"[,;]", match.group(1))]
        return _split_codes(match) if any(map(real, codes)) else match.group(0)

    def convert(part: str) -> str:
        part = _TICKED_IN_BRACKET.sub(_unticked, part)  # `[`fact:a`]` reads as `[fact:a]`
        part = _CODE_LIST.sub(_split_codes, part)
        part = _TICKED.sub(ticked, part)
        part = _MIXED.sub(unmixed, part)  # while the bracket is whole, before bare codes
        part = _BARE_RUN.sub(bare_run, part)
        return _BARE.sub(bare, part)

    out: list[str] = []
    pos = 0
    for fence in FENCE.finditer(text):
        out += [convert(text[pos : fence.start()]), fence.group(0)]
        pos = fence.end()
    out.append(convert(text[pos:]))
    return "".join(out)


def _unticked(match: re.Match[str]) -> str:
    """Backticks around codes inside one bracket dropped: `[`fact:a`, `fact:b`]`."""
    return re.sub(rf"`((?>{CODE_PATTERN}))`", r"\1", match.group(0))


def _split_codes(match: re.Match[str]) -> str:
    """`fact:a, fact:b` -> `[fact:a][fact:b]`; punctuation after a code stays outside it."""
    out = []
    for code in re.split(r"[,;]", match.group(1)):
        code = code.strip()
        core = code.rstrip(".:-")
        out.append(f"[{core}]{code[len(core) :]}")
    return "".join(out)
