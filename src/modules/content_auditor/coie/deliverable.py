"""Deliverable Generator — the Content Recommendations Word document.

Turns a page model plus module results into the .docx the rulebook describes:

  §7  Calibri 11; existing content Black/Text 1; new content Green/Accent 6 Lighter 40%
  §8  existing page content copied section by section, headers marked <Hn>, CTAs as
      "CTA Button: Label"
  §2  every recommendation is a Word comment anchored to the exact text it concerns,
      structured Change required / Format / Rationale / Inspiration, and prefixed with
      the client tag when the client has to act
  §10 three stages of the same document:
        seo        everything (the SEO team's working copy)
        lc         only client-actionable and source/reference comments; meta table
                   reduced to URL + new meta (DLV-002, DLV-003)
        authoring  only comments for the authoring team (DLV-004)

Formatting values and stage rules are read from the rulebook (module "DELIVERABLE"), so a
client layer that changes the colour, the kept columns or the folder names takes effect
here without code changes.

    python -m coie.deliverable results.json --client manulife --stage seo --out-dir out/
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
from typing import Optional
from urllib.parse import unquote, urlparse

from docx import Document
from docx.enum.dml import MSO_THEME_COLOR
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from .rules.loader import build_prompt
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation
from .mutate import (DEFAULT_AUTHOR, ApplyLog, mark_paragraph_inserted, plan, tracked_delete_run,
                     tracked_insert_run, tracked_replace_run)

Anchor = tuple[str, list[str], Optional[Recommendation]]     # (anchor text, comment lines, rec or None for a finding note)

AUTHOR = "COIE (SEO team)"
INITIALS = "SEO"
STAGES = ("seo", "lc", "authoring")
UNFILLED = re.compile(r"\{\{\w+\}\}")

META_ROWS = [  # (key, label)
    ("keywords", "Keywords"),
    ("existing_url", "Existing URL"),
    ("suggested_url", "Suggested URL"),
    ("existing_meta_title", "Existing Meta Title"),
    ("existing_meta_description", "Existing Meta Description"),
    ("new_meta_title", "New Meta Title"),
    ("new_meta_description", "New Meta Description"),
]


# ---------------------------------------------------------------- config from the rulebook

class DocConfig:
    def __init__(self, job: JobInput):
        _, active, _ = build_prompt("DELIVERABLE", job.client, job.uploads, job.project)
        _, cmt_active, _ = build_prompt("M9", job.client, job.uploads, job.project)
        rules = {r["id"]: r for r in active + cmt_active}
        p = lambda rid, key, default: rules.get(rid, {}).get("params", {}).get(key, default)
        self.font: str = p("FMT-001", "font", "Calibri")
        self.size: int = int(p("FMT-001", "size_pt", 11))
        new = p("FMT-002", "new_color", {})
        self.new_theme_tint: str = str(new.get("theme_tint", "99"))
        # The client's theme Accent 6 (placeholder accent6_hex, e.g. 4EA72E) decides both the
        # document theme we write and the hex fallback: "Lighter 40%" of it.
        accent = str(new.get("accent6_hex", "")).lstrip("#")
        self.accent6_hex: str = accent if re.fullmatch(r"[0-9A-Fa-f]{6}", accent) else "70AD47"
        self.new_hex: str = lighter(self.accent6_hex, 0.4)
        self.show_rule_refs: bool = os.getenv("COIE_COMMENT_RULE_REFS", "").lower() in ("1", "true", "yes")
        self.rules = rules
        self.keep_columns: list[str] = p("DLV-003", "keep_columns", ["existing_url", "suggested_url", "new_meta_title", "new_meta_description"])
        self.folders: dict = p("DLV-006", "folders", {})
        tag = p("CMT-005", "client_team_tag", "")
        self.client_tag: Optional[str] = None if (not tag or UNFILLED.search(str(tag))) else str(tag)
        pattern = p("FMT-006", "pattern", None)
        self.file_pattern: Optional[str] = None if (not pattern or UNFILLED.search(str(pattern))) else str(pattern)
        self.stage: str = "seo"


def lighter(hex6: str, amount: float) -> str:
    """Word's "Lighter N%" of a theme colour: each channel moves N% of the way to white."""
    r, g, b = (int(hex6[i:i + 2], 16) for i in (0, 2, 4))
    return "".join(f"{round(c + (255 - c) * amount):02X}" for c in (r, g, b))


# ---------------------------------------------------------------- run formatting

_CFG: Optional["DocConfig"] = None            # the configuration of the document being built (fonts for every run we write)


def _font(run: Run, cfg: Optional["DocConfig"] = None) -> None:
    """§7 explicitly on the run: Calibri 11 (or the client's values) for every script slot, so no
    theme font (Cambria/Aptos) can take over whatever the template's defaults say."""
    cfg = cfg or _CFG
    if cfg is None:
        return
    run.font.name = cfg.font
    run.font.size = Pt(cfg.size)
    rfonts = run._r.get_or_add_rPr().get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), cfg.font)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]


def _black(run: Run) -> None:
    run.font.color.theme_color = MSO_THEME_COLOR.TEXT_1
    _font(run)


def _green(run: Run, cfg: DocConfig) -> None:
    color = run._r.get_or_add_rPr().get_or_add_color()
    color.set(qn("w:val"), cfg.new_hex)
    color.set(qn("w:themeColor"), "accent6")
    color.set(qn("w:themeTint"), cfg.new_theme_tint)
    _font(run, cfg)


def _base_styles(doc: Document, cfg: DocConfig) -> None:
    for name in ("Normal", "Table Grid"):
        try:
            st = doc.styles[name]
        except KeyError:
            continue
        st.font.name = cfg.font
        st.font.size = Pt(cfg.size)
        rpr = st.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = rpr._add_rFonts()
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rfonts.set(qn(attr), cfg.font)
    doc.styles["Normal"].paragraph_format.space_after = Pt(6)
    # Document defaults point at theme fonts (minorHAnsi → Cambria/Aptos in some themes); §7 wants
    # one explicit font, so the defaults and the theme's own font slots both say Calibri.
    defaults = doc.styles.element.find(qn("w:docDefaults"))
    rpr_default = defaults.find(qn("w:rPrDefault") + "/" + qn("w:rPr")) if defaults is not None else None
    if rpr_default is not None:
        rf = rpr_default.find(qn("w:rFonts"))
        if rf is None:
            rf = rpr_default.makeelement(qn("w:rFonts"), {}); rpr_default.insert(0, rf)
        for attr in list(rf.attrib):
            del rf.attrib[attr]
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rf.set(qn(attr), cfg.font)
        sz = rpr_default.find(qn("w:sz"))
        if sz is None:
            sz = rpr_default.makeelement(qn("w:sz"), {}); rpr_default.append(sz)
        sz.set(qn("w:val"), str(cfg.size * 2))
    # python-docx's default template carries an old Office theme whose Accent 6 is ORANGE
    # (F79646). "Green, Accent 6, Lighter 40%" is a theme reference, so the document's theme
    # must define Accent 6 as the client's green or Word renders the new text orange (F29).
    for rel in doc.part.rels.values():
        if rel.reltype.endswith("/theme"):
            part = rel.target_part
            blob = part.blob if hasattr(part, "blob") else part._blob
            patched = re.sub(rb'(<a:accent6>\s*<a:srgbClr val=")[0-9A-Fa-f]{6}', lambda m: m.group(1) + cfg.accent6_hex.encode(), blob, count=1)
            patched = re.sub(rb'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*', lambda m: m.group(1) + cfg.font.encode(), patched)
            part._blob = patched
    # python-docx's default template ships <w:zoom> without the schema-required w:percent;
    # Word tolerates it, strict validators do not.
    zoom = doc.settings.element.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None:
        zoom.set(qn("w:percent"), "100")


# ---------------------------------------------------------------- comments

INTERNAL_NOTE = re.compile(r"[^.;!?]*\b(for SEO review|SEO team|SEO decision|needs SEO review|candidate only|not yet a section to write|"
                           r"model pass did not run|has not been judged|unjudged|Module \d+ topic candidate)\b[^.;!?]*[.;!?]?\s*", re.I)


def _for_readers(text: str, cfg: DocConfig) -> str:
    """Content-team and client copies (lc / authoring) carry no SEO-internal working notes."""
    if cfg.stage == "seo":
        return text
    cleaned = INTERNAL_NOTE.sub("", text).strip()
    return cleaned or text


def meta_options(rec: Recommendation) -> list[str]:
    """The proposal(s) of a Module 3 recommendation: up to two options (F17), the first being the
    one carried into the L&C copy unless the reviewer chose the other."""
    opts = [o for o in (rec.context.get("options") or []) if o] or ([rec.proposed_text] if rec.proposed_text else [])
    chosen = rec.context.get("chosen_option")
    if chosen in (1, 2) and len(opts) >= chosen:
        opts = [opts[chosen - 1]] + [o for i, o in enumerate(opts, 1) if i != chosen]
    return opts


def _option_lines(rec: Recommendation, cfg: DocConfig) -> list[str]:
    opts = meta_options(rec)
    if cfg.stage != "seo":
        opts = opts[:1]                                   # L&C / authoring see the single approved option
    if len(opts) == 1:
        return [f"Proposed ({len(opts[0])} characters): {opts[0]}"]
    return [f"Option {i} ({len(o)} characters): {o}" for i, o in enumerate(opts, 1)]


def _comment_lines(rec: Recommendation, cfg: DocConfig) -> list[str]:
    lines = []
    head = "Change required: " + rec.change_required
    if rec.status == "needs_decision":
        head = f"DECISION NEEDED (conflicts with {', '.join(rec.related)}): {head}"
    if rec.needs_client_input and cfg.client_tag:          # tag goes first, always (CMT-005)
        head = f"{cfg.client_tag} {head}"
    lines.append(head)
    if rec.module == "M3":
        lines += _option_lines(rec, cfg)                  # the comment carries the proposal, the table repeats it
    elif rec.proposed_text:
        lines.append("Proposed: " + rec.proposed_text)
    lines.append("Format: " + rec.format)
    lines.append("Rationale: " + rec.rationale)
    if rec.inspiration:
        lines.append("Inspiration: " + rec.inspiration)
    if cfg.show_rule_refs:                               # off by default: rule IDs live in the data, not in what writers read (F14)
        lines.append("Ref: " + ", ".join(rec.rule_ids))
    return [_for_readers(_plain(l), cfg) for l in lines]


RULE_REF = re.compile(r"\s*\((?:[A-Z]{2,5}-\d{3}(?:\.\.\d{3})?(?:[,/ ]+)?)+\)")   # "(STAT-001)", "(KW-001, KW-002)", "(SEC-001..005)"


def _plain(text: str) -> str:
    """Comment text is plain: no markdown bold/italics markers (F12) and no internal rule
    IDs in parentheses (F14) — those live in the data, not in what writers read."""
    text = re.sub(r"\*{1,2}([^*]+)\*{1,2}", r"\1", text)
    return RULE_REF.sub("", text)


def _finding_lines(f: Finding, cfg: DocConfig) -> list[str]:
    """Actionable wording for a failed check that has no recommendation of its own (F13).
    Each template says what to change, how, and why; numbers come from the finding."""
    m = f.measured or {}
    rule_text = cfg.rules.get(f.rule_id, {}).get("text", "")
    t: dict[str, tuple[str, str, str]] = {   # rule → (change required, format, rationale)
        "META-001": (f"Bring the meta title within {m.get('min', 60)}–{m.get('max', 65)} characters including spaces (it is {m.get('chars', '?')}). Keep the primary keyword near the start.",
                     "One line, primary keyword first, brand suffix as agreed with the client", "Titles outside the range are cut off or look thin in search results."),
        "META-006": (f"Bring the meta description within {m.get('min', 160)}–{m.get('max', 165)} characters including spaces (it is {m.get('chars', '?')}).",
                     "One or two sentences saying what the page offers, with a secondary keyword where it reads naturally and one clear call to action",
                     "Descriptions in this range show in full in search results; shorter ones waste the space, longer ones are cut off."),
        "META-004": (f"Remove the repeated words from the meta title ({', '.join(m.get('repeated', [])) or 'see title'}).", "One line", "Repetition wastes characters and reads as keyword stuffing."),
        "META-009": (f"Keep one call to action in the meta description (it has {len(m.get('ctas', []))}).", "One CTA at the end", "One clear next step performs better than several."),
        "META-010": (("Fill in the Suggested meta title field; it is empty." if m.get("present") else "Add a Suggested meta title field to the document; it is missing."),
                     "The new meta title in the template's Suggested Title field, 60–65 characters including spaces", "The rulebook asks for the suggested meta title to be provided in the document."),
        "META-011": (("Fill in the Suggested meta description field; it is empty." if m.get("present") else "Add a Suggested meta description field to the document; it is missing."),
                     "The new meta description in the template's Suggested Meta Description field, 160–165 characters including spaces", "The rulebook asks for the suggested meta description to be provided in the document."),
        "FAQ-001": (f"Add {max(m.get('min', 4) - m.get('existing', 0), 0)} FAQs so the page carries {m.get('min', 4)}–{m.get('max', 5)}. Each must answer a question readers actually ask, add information the page does not already give, and say what the answer covers — never add a question only to place a keyword.",
                    "<H3> question in sentence case, bold; a direct, concise answer under each; placed in an FAQ section", "FAQs that add genuine value help readers and give the page extra answers to rank for."),
        "HDR-005": (("Add one H1 that states the page topic." if m.get("h1_count", 1) == 0 else "Keep a single H1; demote the others to H2."), "<H1> in sentence case, bold", "A page has one main heading so readers and search engines know its subject."),
        "HDR-006": ("Add the missing heading level so the structure steps down one level at a time (e.g. an <H2> between the H1 and the H3s).", "<H2> in sentence case, bold, introducing the group of H3s", "Readers and search engines follow the heading hierarchy; a jump from H1 to H3 breaks it."),
        "HDR-007": (f"Reword the duplicated heading(s) so each is distinct ({'; '.join(m.get('duplicates', [])) or 'see headings'}).", "Sentence case, bold", "Two identical headings make the structure ambiguous."),
        "KW-005": ("Work the primary keyword, or a close variant, into the H1 and the opening paragraph where it reads naturally.", "Edit the existing H1 / first paragraph", "The main keyword belongs where readers and search engines look first."),
        "KW-004": ("Reduce how often the keyword appears; keep it only where it reads naturally.", "Rewrite the sentences that repeat it", "Over-use reads as stuffing and hurts readability."),
        "SEC-006": (f"Consider sections for: {', '.join(m.get('missing', [])) or 'see list'} — each only if it adds information readers of this page need.", "<H2> per section, sentence case, bold", "These are sections readers expect on this kind of page; add only those that add genuine value."),
        "STAT-002": ("Update the statistic with a figure from the last two years, with its source; keep the old figure only as dated context.", "Revised sentence with the year and a citation", "Research statistics older than two years need a current source."),
        "STAT-006": ("Add a source and date for the figure, or remove it.", "Citation marker in the sentence plus a reference entry", "An unsourced statistic cannot be checked."),
        "CIT-005": (f"Match citations to references: markers without an entry {m.get('orphans', [])}, entries never cited {m.get('uncited', [])}.", "Numbered reference list matching the markers in the text", "Every claim marker must lead to a reference and every reference must be used."),
        "FLOW-002": ("Review the passage for repetition, missing context or an abrupt transition and reword it.", "Edit in place", "The page should read as one piece after the changes."),
        "FLOW-004": ("Split the over-long sentence(s) into two or three.", "Edit in place; keep all facts and citation markers", "Long sentences are hard to follow."),
    }
    if f.rule_id in t:
        change, fmt, why = t[f.rule_id]
    else:
        change, fmt, why = (f"Fix: {f.message}", "Edit in place", rule_text or f.message)
    lines = [f"Change required: {change}"]
    if f.rule_id in ("META-001", "META-006"):           # the drafted options come from the model pass; say so rather than ask someone to write it
        lines.append("Proposed: no drafted option yet — the AI pass that writes two options with character counts has not run on this page.")
    lines += [f"Format: {fmt}", f"Rationale: {why}"]
    return [_for_readers(_plain(l), cfg) for l in lines] + ([f"Ref: {f.rule_id}"] if cfg.show_rule_refs else [])


def _add_comment(doc: Document, runs: list[Run], lines: list[str], author: str = AUTHOR, initials: str = INITIALS) -> None:
    comment = doc.add_comment(runs=runs, text=lines[0], author=author, initials=initials)
    for line in lines[1:]:
        if hasattr(comment, "add_paragraph"):
            comment.add_paragraph(line)
        else:                                            # older python-docx: single paragraph
            comment.paragraphs[0].add_run("\n" + line)


# ---------------------------------------------------------------- anchored text

def _find_anchor(anchor: str, text: str) -> tuple[int, int]:
    """(start, end) of `anchor` in `text`, or (-1, -1). Module anchors are cleaned sentences
    ("…life cover.") while the document keeps citation markers ("…life cover[1]."), so the
    trailing punctuation is allowed to differ."""
    a = anchor.strip()
    for cand in (a, a.rstrip(".!?:;")):
        if not cand:
            continue
        for hay, needle in ((text, cand), (text.lower(), cand.lower())):
            pos = hay.find(needle)
            if pos >= 0:
                return pos, pos + len(needle)
    return -1, -1


def _anchor_in(anchor: Optional[str], text: str) -> bool:
    return bool(anchor and anchor.strip()) and _find_anchor(anchor, text)[0] >= 0


class Applier:
    """Which approved recommendations to apply as tracked changes, and the log of what happened."""
    def __init__(self, apply_ids: Optional[set[str]], author: str, cfg: DocConfig):
        self.ids = apply_ids or set()
        self.all = apply_ids is not None and "all" in apply_ids
        self.author = author
        self.cfg = cfg
        self.log = ApplyLog()
        self.seen: set[str] = set()

    def wants(self, rec: Optional[Recommendation]) -> bool:
        return bool(rec and rec.id and (self.all or rec.id in self.ids))

    def green(self, run: Run) -> None:
        _green(run, self.cfg)

    def record(self, rec: Recommendation, op) -> bool:
        """Log the planned operation once per rec; True if it is to be applied."""
        if rec.id in self.seen:
            return False
        self.seen.add(rec.id)
        if op.kind == "none":
            self.log.skipped.append((rec.id, op.reason))
            return False
        self.log.applied.append((rec.id, op.reason))
        return True


def _write_anchored(doc: Document, para: Paragraph, text: str, anchors: list[Anchor],
                    bold: bool = False, prefix: str = "", applier: Optional["Applier"] = None) -> None:
    """Write `text` into `para` in black, splitting runs so each anchor substring is its own
    run, then attach one comment per anchor. Anchors that are not found get attached to the
    whole paragraph so nothing is silently dropped (CMT-003 prefers exact, tolerates whole).
    Approved recommendations on an anchor are applied as tracked changes to that run."""
    spans: list[tuple[int, int, list[str], Optional[Recommendation]]] = []
    found_anchors: set[str] = set()
    for anchor, lines, rec in anchors:
        s, e = _find_anchor(anchor, text) if anchor else (-1, -1)
        if s >= 0:
            spans.append((s, e, lines, rec))
            found_anchors.add(anchor)
    spans.sort(key=lambda t: (t[0], t[1]))
    merged: list[tuple[int, int, list[tuple[list[str], Optional[Recommendation]]]]] = []
    for s, e, lines, rec in spans:
        if merged and s < merged[-1][1]:                 # overlapping anchors share one run
            ps, pe, pl = merged[-1]
            merged[-1] = (ps, max(pe, e), pl + [(lines, rec)])
        else:
            merged.append((s, e, [(lines, rec)]))

    if prefix:
        r = para.add_run(prefix)
        r.bold = bold
        _black(r)
    cursor = 0
    pending: list[tuple[Run, list[str], Optional[Recommendation]]] = []
    all_runs: list[Run] = []
    for s, e, items in merged:
        if s > cursor:
            r = para.add_run(text[cursor:s]); r.bold = bold; _black(r); all_runs.append(r)
        r = para.add_run(text[s:e]); r.bold = bold; _black(r); all_runs.append(r)
        for lines, rec in items:
            pending.append((r, lines, rec))
        cursor = e
    if cursor < len(text):
        r = para.add_run(text[cursor:]); r.bold = bold; _black(r); all_runs.append(r)
    if not all_runs:                                    # empty text
        r = para.add_run(text); r.bold = bold; _black(r); all_runs.append(r)

    for run, lines, rec in pending:
        _add_comment(doc, [run], lines)
    for anchor, lines, rec in anchors:
        if anchor not in found_anchors:
            _add_comment(doc, all_runs, lines)

    # tracked changes, after comments are anchored so the comment range survives the edit
    if applier:
        for run, _, rec in pending:
            if not applier.wants(rec):
                continue
            op = plan(rec)
            if not applier.record(rec, op):
                continue
            if op.kind == "replace":
                new = tracked_replace_run(run, op.new_text, applier.author, applier.green)
                new.bold = bold
            elif op.kind == "delete":
                tracked_delete_run(run, applier.author)
            elif op.kind == "insert_sentence":
                tracked_insert_run(para, " " + op.new_text, applier.author, applier.green)


# ---------------------------------------------------------------- new content (green)

def _write_new_content(doc: Document, cfg: DocConfig, after_heading: str, body_recs: list[Recommendation], used: set[int],
                       applier: Optional["Applier"] = None) -> None:
    """Proposed sections / FAQs whose context.position_after is `after_heading`. Proposals are
    green; an approved proposal is additionally written as a tracked insertion."""
    for i, r in enumerate(body_recs):
        if i in used or r.context.get("target") not in ("section", "faq") or r.context.get("action") != "add":
            continue
        if (r.context.get("position_after") or r.anchor or "").strip().lower() != after_heading.strip().lower():
            continue
        if r.context.get("judged") is False:          # an unjudged candidate is a comment, never an insert (§5)
            continue
        used.add(i)
        if r.context.get("gap_type") == "CLIENT_INTERNAL_GAP":
            # nothing is drafted for the client's gap: a green placeholder line carries the comment
            p = doc.add_paragraph()
            run = p.add_run(f"[New {'FAQ' if r.context['target'] == 'faq' else 'section'} pending client input: {r.context.get('topic')}]")
            run.italic = True; _green(run, cfg)
            _add_comment(doc, [run], _comment_lines(r, cfg))
            if applier and applier.wants(r):
                applier.record(r, plan(r))
            continue
        tracked = bool(applier and applier.wants(r) and applier.record(r, plan(r)))
        level = 3 if r.context["target"] == "faq" else 2
        text = re.sub(r"^<H\d>\s*\**|\**$", "", r.proposed_text or r.context.get("topic", "")).strip("* ")
        body_lines = r.context.get("outline") or ([r.context["answer_should_cover"]] if r.context.get("answer_should_cover") else [])
        p = doc.add_paragraph()
        if tracked:
            mark_paragraph_inserted(p, applier.author)
            pre = tracked_insert_run(p, f"<H{level}> ", applier.author, applier.green)
            run = tracked_insert_run(p, text, applier.author, applier.green); run.bold = True
        else:
            pre = p.add_run(f"<H{level}> "); _green(pre, cfg)
            run = p.add_run(text); run.bold = True; _green(run, cfg)
        _add_comment(doc, [run], _comment_lines(r, cfg))
        for line in body_lines:
            p = doc.add_paragraph()
            line_text = ("• " if r.context["target"] == "section" and len(body_lines) > 1 else "") + line
            if tracked:
                mark_paragraph_inserted(p, applier.author)
                tracked_insert_run(p, line_text, applier.author, applier.green)
            else:
                run = p.add_run(line_text); _green(run, cfg)


# ---------------------------------------------------------------- stage filters

def _keep_rec(rec: Recommendation, stage: str) -> bool:
    if stage == "seo":
        return True
    if rec.status == "needs_decision":                   # unresolved items never leave the SEO team
        return False
    if stage == "lc":                                    # DLV-002
        return rec.needs_client_input or rec.module == "M7" or bool(rec.inspiration and "http" in rec.inspiration)
    if stage == "authoring":                             # DLV-004
        return rec.audience == "authoring"
    return True


def _keep_finding_comments(stage: str) -> bool:
    return stage == "seo"                                # finding-only notes are SEO-internal


# ---------------------------------------------------------------- the document

def _slug(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme == "file":                          # local file: just the file name, URL-decoded (F7)
        path = Path(unquote(parsed.path)).stem
    else:
        path = unquote(parsed.path).strip("/").replace("/", "-") or "page"
    return re.sub(r"[^A-Za-z0-9-]+", "-", path).strip("-")[:60] or "page"


def source_docx(page: CanonicalPageModel) -> Optional[Path]:
    """The original Word file behind a page model, when the input was a .docx that still exists."""
    if page.source != "file" or not page.url.lower().endswith(".docx"):
        return None
    parsed = urlparse(page.url)
    path = Path(unquote(parsed.path.lstrip("/"))) if parsed.scheme == "file" else Path(page.url)
    if not path.exists():                                  # Windows: file:///C:/x → /C:/x
        alt = Path(unquote(parsed.path))
        path = alt if alt.exists() else path
    return path if path.exists() else None


def filename(page: CanonicalPageModel, job: JobInput, stage: str, cfg: DocConfig) -> str:
    today = date.today().strftime("%Y%m%d")
    if cfg.file_pattern:
        return cfg.file_pattern.format(client=job.client or "coie", slug=_slug(page.url), stage=stage, date=today)
    return f"{job.client or 'coie'}_{_slug(page.url)}_content-recos_{stage}_{today}.docx"


def build(page: CanonicalPageModel, results: dict[str, ModuleResult], job: JobInput, stage: str, out_dir: Path,
          resolved: Optional[list[Recommendation]] = None, apply_ids: Optional[set[str]] = None,
          author: str = DEFAULT_AUTHOR, apply_log: Optional[ApplyLog] = None) -> Path:
    """`resolved` is the Conflict Engine's output; without it the raw per-module lists are used.
    `apply_ids` ({"all"} or recommendation ids) applies those approved recommendations as
    tracked changes; what was applied or skipped is written into `apply_log`."""
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {STAGES}")
    global _CFG
    cfg = DocConfig(job)
    cfg.stage = stage
    _CFG = cfg
    source = resolved if resolved is not None else [r for res in results.values() for r in res.recommendations]
    recs = [r for r in source if _keep_rec(r, stage)]
    # Finding-only notes are for checks that produced no recommendation; a rule that already
    # drives an anchored recommendation — or that a recommendation resolves — would just repeat itself.
    covered_rules = {rid for r in recs for rid in r.rule_ids} | {rid for r in recs for rid in (r.context.get("resolves") or [])}
    failed = ([f for res in results.values() for f in res.failed() if f.rule_id not in covered_rules]
              if _keep_finding_comments(stage) else [])

    # F-arch: a Word document as input is annotated on a COPY of itself — comments on the original
    # text, nothing rewritten, links / images / superscripts untouched (§8.3).
    original = source_docx(page)
    if original is not None:
        from .deliverable_copy import build_on_copy
        meta_recs = [r for r in source if r.module == "M3" and r.proposed_text]      # proposals reach every stage's Suggested cells
        return build_on_copy(original, page, results, job, stage, out_dir, cfg, recs, failed, meta_recs,
                             apply_ids=apply_ids, author=author, apply_log=apply_log)

    doc = Document()
    _base_styles(doc, cfg)
    applier = Applier(apply_ids, author, cfg) if apply_ids else None
    m3 = results.get("M3")

    # --- title block --------------------------------------------------------------------------
    p = doc.add_paragraph()
    r = p.add_run(f"Content recommendations — {page.meta_title or page.url}"); r.bold = True; _black(r)   # FMT-001: one size throughout
    p = doc.add_paragraph()
    stage_label = {"seo": "SEO working copy", "lc": "For L&C review", "authoring": "For Authoring team"}[stage]
    r = p.add_run(f"{stage_label} · {date.today().isoformat()} · {job.client or ''}".rstrip(" ·")); _black(r)

    # --- meta table -----------------------------------------------------------------------------
    m3_recs = {r.change_required: r for r in (m3.recommendations if m3 else [])}
    title_rec = next((r for r in m3_recs.values() if r.proposed_text and "title" in r.change_required.lower()), None)
    desc_rec = next((r for r in m3_recs.values() if r.proposed_text and "description" in r.change_required.lower()), None)
    new_title = "\n".join(_option_lines(title_rec, cfg)) if title_rec else None
    new_desc = "\n".join(_option_lines(desc_rec, cfg)) if desc_rec else None
    values = {
        "keywords": ", ".join(([job.primary_keyword] if job.primary_keyword else []) + list(job.secondary_keywords)) or "—",
        "existing_url": page.existing_url or (page.url if not page.url.startswith("file:") else "(not stated in the document)"),
        "suggested_url": page.suggested_url or "No change",
        "existing_meta_title": page.meta_title or "(none)",
        "existing_meta_description": page.meta_description or "(none)",
        "new_meta_title": new_title or "Pending — no proposal generated",
        "new_meta_description": new_desc or "Pending — no proposal generated",
    }
    rows = META_ROWS if stage == "seo" else [(k, l) for k, l in META_ROWS if k in cfg.keep_columns]
    row_keys = {k for k, _ in rows}
    # M3 comments anchor to the Existing Meta cells (CMT-003). When a stage drops those rows
    # (DLV-003 for L&C), they anchor to the New Meta cells instead so nothing is lost.
    title_anchor = "existing_meta_title" if "existing_meta_title" in row_keys else "new_meta_title"
    desc_anchor = "existing_meta_description" if "existing_meta_description" in row_keys else "new_meta_description"
    title_rules = ("META-001", "META-002", "META-003", "META-004", "META-005", "META-010")
    desc_rules = ("META-006", "META-007", "META-008", "META-009", "META-011")
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for key, label in rows:
        cells = table.add_row().cells
        lr = cells[0].paragraphs[0].add_run(label); lr.bold = True; _black(lr)
        vr = cells[1].paragraphs[0].add_run(values[key])
        if key.startswith("new_") and values[key] and not values[key].startswith("Pending"):
            _green(vr, cfg)
        else:
            _black(vr)
        if key == title_anchor:
            lines = [_finding_lines(f, cfg) for f in failed if f.module == "M3" and f.rule_id in title_rules]
            lines += [_comment_lines(r, cfg) for r in recs if r.module == "M3" and "title" in r.change_required.lower()]
            for ls in lines:
                _add_comment(doc, [vr], ls)
        if key == desc_anchor:
            lines = [_finding_lines(f, cfg) for f in failed if f.module == "M3" and f.rule_id in desc_rules]
            lines += [_comment_lines(r, cfg) for r in recs if r.module == "M3" and "description" in r.change_required.lower()]
            for ls in lines:
                _add_comment(doc, [vr], ls)
    for row in table.rows:
        row.cells[0].width = Pt(130)
        row.cells[1].width = Pt(380)

    doc.add_paragraph()

    # --- body: existing content, section by section (BASE-001) ---------------------------------------
    body_recs = [r for r in recs if r.module != "M3"]
    used: set[int] = set()
    h1_runs: list[Run] = []                           # page-level comments are anchored to the H1 (never to scaffold text)
    page_level_failed = [f for f in failed if f.module not in ("M3",) and f.rule_id not in ("HDR-001", "CIT-003", "KW-001")]

    for sec in page.sections:
        if sec.kind in ("nav", "consent"):
            continue
        if sec.heading:
            anchors: list[Anchor] = []
            for i, r in enumerate(body_recs):
                if r.context.get("action") == "add" and r.context.get("target") in ("section", "faq"):
                    continue                                  # new content is rendered inline, not as an anchor
                if i not in used and r.anchor and r.anchor.strip().lower() == sec.heading.text.strip().lower():
                    anchors.append((sec.heading.text, _comment_lines(r, cfg), r)); used.add(i)
            if sec.kind == "references":
                for f in failed:
                    if f.rule_id == "CIT-005":
                        anchors.append((sec.heading.text, _finding_lines(f, cfg), None))
            p = doc.add_paragraph()
            _write_anchored(doc, p, sec.heading.text, anchors, bold=True, prefix=f"<H{sec.heading.level}> ", applier=applier)
            if not h1_runs and (sec.heading.level == 1 or not any(h.level == 1 for h in page.headers)):
                h1_runs = [r for r in p.runs if r.text.strip()][1:] or list(p.runs)   # the header text, not the <H1> marker

        for para_text in sec.paragraphs:
            anchors = []
            for i, r in enumerate(body_recs):
                if r.context.get("action") == "add" and r.context.get("target") in ("section", "faq"):
                    continue                                  # new content is rendered inline, not as an anchor
                if i not in used and _anchor_in(r.anchor, para_text):
                    anchors.append((r.anchor.strip(), _comment_lines(r, cfg), r)); used.add(i)
            p = doc.add_paragraph()
            _write_anchored(doc, p, para_text, anchors, applier=applier)

        for cta in sec.ctas:
            p = doc.add_paragraph()
            r = p.add_run(f"CTA {'Button' if cta.kind == 'button' else 'Link'}: {cta.label}"); _black(r)

        if sec.kind == "references":
            for ref in page.references:
                line = f"[{ref.index}] {ref.text}" + (f" — {ref.url}" if ref.url else "")
                anchors = []
                for i, r in enumerate(body_recs):
                    if i not in used and r.anchor and r.anchor.strip() == ref.text.strip():
                        anchors.append((ref.text.strip(), _comment_lines(r, cfg), r)); used.add(i)
                p = doc.add_paragraph()
                _write_anchored(doc, p, line, anchors, applier=applier)

        # New content proposed to follow this section: rendered inline in green (rulebook §1, §7).
        # FAQ proposals follow the FAQ heading's section; new sections follow context.position_after.
        if sec.heading:
            _write_new_content(doc, cfg, sec.heading.text, body_recs, used, applier=applier)

    # references captured by Module 0 with no references block on the page at all
    if page.references and not any(s.kind == "references" for s in page.sections):
        p = doc.add_paragraph(); r = p.add_run("<H2> "); _black(r); r = p.add_run("References"); r.bold = True; _black(r)
        for ref in page.references:
            line = f"[{ref.index}] {ref.text}" + (f" — {ref.url}" if ref.url else "")
            anchors = [(ref.text.strip(), _comment_lines(r_, cfg), r_) for i, r_ in enumerate(body_recs)
                       if i not in used and r_.anchor and r_.anchor.strip() == ref.text.strip()]
            used.update(i for i, r_ in enumerate(body_recs) if r_.anchor and r_.anchor.strip() == ref.text.strip())
            p = doc.add_paragraph(); _write_anchored(doc, p, line, anchors, applier=applier)

    # new content with no matching heading on the page (e.g. FAQs for a page with no FAQ section)
    stray_new = [i for i, r in enumerate(body_recs) if i not in used and r.context.get("target") in ("section", "faq") and r.context.get("action") == "add"]
    if stray_new:
        doc.add_paragraph()
        p = doc.add_paragraph(); run = p.add_run("<H2> "); _green(run, cfg); run = p.add_run("Proposed new content"); run.bold = True; _green(run, cfg)
        for i in stray_new:
            body_recs[i].context["position_after"] = "Proposed new content"
        _write_new_content(doc, cfg, "Proposed new content", body_recs, used, applier=applier)

    # --- anything that applies to the page as a whole rides on the H1 (no scaffold text) ---------
    leftovers = [r for i, r in enumerate(body_recs) if i not in used]
    if applier:                                           # approved but nothing to anchor to → log why
        for r in leftovers:
            if applier.wants(r):
                applier.record(r, plan(r))
    other_failed = [f for f in page_level_failed if f.rule_id != "CIT-005"]
    if leftovers or other_failed:
        if not h1_runs:                                    # a page without any heading: the first paragraph stands in
            first = next((p for p in doc.paragraphs if p.runs and p.text.strip()), None)
            h1_runs = list(first.runs) if first else [doc.add_paragraph().add_run(page.meta_title or page.url)]
        for rec in leftovers:
            _add_comment(doc, h1_runs, _comment_lines(rec, cfg))
        for f in other_failed:
            _add_comment(doc, h1_runs, _finding_lines(f, cfg))

    # --- save ---------------------------------------------------------------------------------
    folder = cfg.folders.get(stage)
    target_dir = out_dir / folder if folder else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out = target_dir / filename(page, job, stage, cfg)
    if applier:
        for r in recs:                                    # approved M3 etc. that never reach the body loop
            if applier.wants(r) and r.id not in applier.seen:
                applier.record(r, plan(r))
        if apply_log is not None:
            apply_log.applied, apply_log.skipped = applier.log.applied, applier.log.skipped
        out = out.with_name(out.stem + "_tracked" + out.suffix)   # never overwrite the un-applied document
    doc.save(out)
    return out


# ---------------------------------------------------------------- CLI

def load_results(path: Path) -> tuple[CanonicalPageModel, dict[str, ModuleResult], Optional[list[Recommendation]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    page = CanonicalPageModel.model_validate(data["page"])
    results = {k: ModuleResult.model_validate(v) for k, v in data["modules"].items()}
    resolved = None
    if data.get("conflicts"):
        resolved = [Recommendation.model_validate(r) for r in data["conflicts"].get("resolved", [])]
    return page, results, resolved


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results_json", type=Path, help="JSON written by `python -m coie.run ... --out`")
    ap.add_argument("--client")
    ap.add_argument("--stage", choices=STAGES, default="seo")
    ap.add_argument("--out-dir", type=Path, default=Path("out"))
    ap.add_argument("-k", "--primary-keyword")
    ap.add_argument("-s", "--secondary-keyword", action="append", default=[])
    ap.add_argument("--upload", action="append", default=[], type=Path)
    ap.add_argument("--project", type=Path)
    ap.add_argument("--apply", help="approved recommendation ids to apply as tracked changes, comma-separated, or 'all'")
    ap.add_argument("--author", default=DEFAULT_AUTHOR, help="author name on the tracked changes")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    page, results, resolved = load_results(args.results_json)
    job = JobInput(primary_keyword=args.primary_keyword, secondary_keywords=args.secondary_keyword,
                   client=args.client, uploads=args.upload, project=args.project)
    apply_ids = {s.strip() for s in args.apply.split(",") if s.strip()} if args.apply else None
    log = ApplyLog()
    out = build(page, results, job, args.stage, args.out_dir, resolved=resolved, apply_ids=apply_ids,
                author=args.author, apply_log=log)
    print(f"wrote {out}")
    if apply_ids:
        print(f"\n== Tracked changes by {args.author}: {len(log.applied)} applied, {len(log.skipped)} skipped")
        for rid, what in log.applied:
            print(f"  applied {rid:7} {what}")
        for rid, why in log.skipped:
            print(f"  skipped {rid:7} {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
