"""Track Changes & Text Mutation Engine.

Turns an *approved* recommendation into a tracked change in the Word document:

  w:ins   new text / new paragraphs (kept green: FMT-002 and FMT-005 both apply)
  w:del   removed text, with w:delText inside, so Word shows strike-through

`plan()` decides what a recommendation does to the text, or why it cannot be applied yet.
Nothing is ever invented: a stale statistic with no replacement figure, a dead reference
with no new URL, a client gap, an unresolved conflict and a meta tag (which lives in the
table) are all reported as not applicable with the reason.

The primitives below build OOXML directly because python-docx has no tracked-change API.
Element order inside w:rPr matters to the schema: a deleted paragraph mark's w:del must be
the first child of that rPr, and w:ins on a paragraph mark likewise; both are built that way.
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Literal, Optional

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from .models import Recommendation

DEFAULT_AUTHOR = "COIE (Content team)"
_ids = itertools.count(1000)          # tracked-change ids; separate space from comment ids
_HDR = re.compile(r"^<H\d>\s*\**|\**$")


def _stamp(el, author: str) -> None:
    el.set(qn("w:id"), str(next(_ids)))
    el.set(qn("w:author"), author)
    el.set(qn("w:date"), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))


# ---------------------------------------------------------------- primitives

def tracked_delete_run(run: Run, author: str) -> None:
    """Wrap an existing run in w:del and turn its w:t into w:delText."""
    r = run._r
    parent = r.getparent()
    d = OxmlElement("w:del")
    _stamp(d, author)
    parent.replace(r, d)
    d.append(r)
    for t in r.findall(qn("w:t")):
        t.tag = qn("w:delText")


def tracked_insert_run(paragraph: Paragraph, text: str, author: str, style: Callable[[Run], None],
                       after: Optional[Run] = None) -> Run:
    """Insert `text` as a tracked run, after `after` (or at the paragraph end)."""
    ins = OxmlElement("w:ins")
    _stamp(ins, author)
    if after is not None:
        anchor = after._r
        if anchor.getparent().tag == qn("w:del"):          # we just deleted it: go after the w:del
            anchor = anchor.getparent()
        anchor.addnext(ins)
    else:
        paragraph._p.append(ins)
    r = OxmlElement("w:r")
    ins.append(r)
    run = Run(r, paragraph)
    run.text = text
    style(run)
    return run


def tracked_replace_run(run: Run, new_text: str, author: str, style: Callable[[Run], None]) -> Run:
    paragraph = run._parent
    tracked_delete_run(run, author)
    return tracked_insert_run(paragraph, new_text, author, style, after=run)


def mark_paragraph_inserted(paragraph: Paragraph, author: str) -> None:
    """Flag the paragraph mark itself as inserted so accepting/rejecting removes the whole
    paragraph, not just its runs."""
    pPr = paragraph._p.get_or_add_pPr()
    rPr = pPr.find(qn("w:rPr"))
    if rPr is None:
        rPr = OxmlElement("w:rPr")
        pPr.append(rPr)
    ins = OxmlElement("w:ins")
    _stamp(ins, author)
    rPr.insert(0, ins)


# ---------------------------------------------------------------- planning

OpKind = Literal["replace", "insert_paragraphs", "insert_sentence", "delete", "none"]


@dataclass
class Operation:
    kind: OpKind
    reason: str = ""                        # why "none", or a short description otherwise
    new_text: Optional[str] = None          # replace / insert_sentence
    lines: list[str] = field(default_factory=list)   # insert_paragraphs: ("<H2>", text) handled by caller


def plan(rec: Recommendation) -> Operation:
    ctx = rec.context
    if rec.status == "needs_decision":
        return Operation("none", "unresolved conflict — decide first")
    if rec.needs_client_input or ctx.get("gap_type") == "CLIENT_INTERNAL_GAP":
        return Operation("none", "awaiting client input")
    if rec.module == "M3":
        return Operation("none", "meta tags are set in the meta table / CMS, not the body text")
    action, target = ctx.get("action"), ctx.get("target")

    if action == "remove" and rec.anchor:
        return Operation("delete", f"delete “{rec.anchor[:50]}…”")
    if target == "header" and rec.proposed_text:
        return Operation("replace", "replace header text", new_text=_HDR.sub("", rec.proposed_text).strip("* "))
    if action == "add" and target in ("section", "faq"):
        if not rec.proposed_text:
            return Operation("none", "no header text to insert")
        head = _HDR.sub("", rec.proposed_text).strip("* ")
        body = list(ctx.get("outline") or ([ctx["answer_should_cover"]] if ctx.get("answer_should_cover") else []))
        if not ctx.get("judged", True) and target == "section":
            return Operation("none", "candidate only — needs SEO review before it is drafted")
        return Operation("insert_paragraphs", f"insert {'FAQ' if target == 'faq' else 'section'} “{head}”", new_text=head, lines=body)
    if target == "keyword":
        if rec.proposed_text:
            return Operation("insert_sentence", "insert drafted sentence", new_text=rec.proposed_text)
        return Operation("none", "no drafted sentence (model pass did not run)")
    if target == "statistic":
        return Operation("none", "needs a replacement figure and source from the content team")
    if target == "reference":
        return Operation("none", "needs a replacement source URL from the content team")
    if rec.proposed_text and rec.anchor and action in ("modify", "replace", "update"):
        return Operation("replace", "replace anchored text", new_text=rec.proposed_text)
    return Operation("none", "no automatic text operation for this recommendation")


@dataclass
class ApplyLog:
    applied: list[tuple[str, str]] = field(default_factory=list)   # (rec id, description)
    skipped: list[tuple[str, str]] = field(default_factory=list)   # (rec id, reason)
