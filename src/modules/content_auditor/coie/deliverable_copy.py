"""F-arch — the Content Recommendations document as a COPY of the client's original Word file.

When the page came in as a .docx, the deliverable is that document with Word comments on the
existing text, never a rebuilt one (§8.3): hyperlinks, images, superscript citation marks,
tables and the author's own wording stay exactly as they were. Nothing existing is edited —
not even "H3 1." to "<H3> 1."; that is a comment. Only three kinds of thing are added:

  comments      every recommendation / finding note, anchored on the runs that carry its text;
                page-level items on the H1 (§2, no scaffold text)
  green text    proposals the template has an empty slot for (Suggested Title / Meta Description
                cells) and judged new sections / FAQs, in Green Accent 6 Lighter 40%, Calibri 11
  tracked edits only for recommendations a reviewer approved (apply_ids), as w:del / w:ins

If the original is not Calibri 11, that is a §7 comment on the H1, not a silent reformat.
"""
from __future__ import annotations

import copy
import re
from collections import Counter
from pathlib import Path
from typing import Optional

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from . import deliverable as dl
from .models import CanonicalPageModel, Finding, JobInput, ModuleResult, Recommendation
from .module0 import REFS_LABEL, _match_label
from .mutate import ApplyLog, plan, tracked_delete_run, tracked_insert_run

SPACES = str.maketrans({"\xa0": " ", " ": " ", " ": " "})


def W(tag: str) -> str:
    return qn(f"w:{tag}")


class ParaMap:
    """A paragraph's text with the run that carries each character. Superscript runs (citation
    marks) are zero-width for matching, as the page model never carries them inside sentences."""

    def __init__(self, paragraph: Paragraph):
        self.p = paragraph
        self.runs: list[tuple] = []                      # (w:r element, start, end)
        parts: list[str] = []
        pos = 0
        for r in paragraph._p.iter(W("r")):
            if r.find(W("commentReference")) is not None:
                continue
            rpr = r.find(W("rPr"))
            sup = rpr is not None and rpr.find(W("vertAlign")) is not None and rpr.find(W("vertAlign")).get(W("val")) == "superscript"
            t = ""
            for child in r:
                if child.tag == W("t"):
                    t += child.text or ""
                elif child.tag == W("br"):
                    t += "\n"
                elif child.tag == W("tab"):
                    t += " "
            if sup:
                t = ""
            self.runs.append((r, pos, pos + len(t)))
            parts.append(t)
            pos += len(t)
        self.text = "".join(parts).translate(SPACES)

    def runs_for(self, s: int, e: int) -> list[Run]:
        out = [Run(r, self.p) for r, a, b in self.runs if b > s and a < e]
        return out or self.all_runs()

    def all_runs(self) -> list[Run]:
        return [Run(r, self.p) for r, a, b in self.runs if b > a] or [Run(r, self.p) for r, _, _ in self.runs]


class Locator:
    def __init__(self, doc: Document):
        self.maps = [ParaMap(p) for p in doc.paragraphs]
        self.table_maps = [ParaMap(p) for t in doc.tables for row in t.rows for c in row.cells for p in c.paragraphs]
        self.unanchored: list[str] = []

    def find(self, anchor: Optional[str], include_tables: bool = False) -> Optional[tuple[ParaMap, int, int]]:
        if not anchor or not anchor.strip():
            return None
        a = " ".join(anchor.translate(SPACES).split())
        maps = self.maps + (self.table_maps if include_tables else [])
        for exact in (True, False):                     # exact case first: the title line often repeats the H1 in another case
            for pm in maps:
                hay = pm.text if exact else pm.text.lower()
                needle = a if exact else a.lower()
                for cand in (needle, needle.rstrip(".!?:;")):
                    if cand:
                        pos = hay.find(cand)
                        if pos >= 0:
                            return pm, pos, pos + len(cand)
        prefix = a[:60]                                  # last resort: the sentence start (a citation mark may sit inside)
        if len(a) > 60:
            for pm in maps:
                pos = pm.text.find(prefix)
                if pos >= 0:
                    return pm, pos, pos + len(prefix)
        return None


def _comment(doc: Document, runs: list[Run], lines: list[str]) -> None:
    dl._add_comment(doc, runs, lines)


def _new_run(paragraph: Paragraph, text: str, cfg: dl.DocConfig, bold: bool = False) -> Run:
    r = paragraph.add_run(text)
    r.bold = bold
    dl._green(r, cfg)
    return r


def _dominant_font(doc: Document) -> tuple[Optional[str], Optional[float]]:
    normal = doc.styles["Normal"]
    c: Counter = Counter()
    for p in doc.paragraphs:
        for r in p.runs:
            if not r.text.strip():
                continue
            name = r.font.name or (p.style.font.name if p.style is not None else None) or normal.font.name
            size = r.font.size or (p.style.font.size if p.style is not None else None) or normal.font.size
            c[(name, size.pt if size else None)] += len(r.text)
    return c.most_common(1)[0][0] if c else (None, None)


def _split_run(run: Run, offset: int) -> Run:
    """Split a run at a text offset; returns the new run holding the tail. Used only when an
    approved change must land on part of a run (text content is unchanged by the split)."""
    r = run._r
    t_el = r.find(W("t"))
    text = t_el.text or ""
    tail = copy.deepcopy(r)
    for el in tail.findall(W("t")):
        tail.remove(el)
    t_el.text = text[:offset]
    t_el.set(qn("xml:space"), "preserve")
    nt = tail.makeelement(W("t"), {qn("xml:space"): "preserve"})
    nt.text = text[offset:]
    tail.append(nt)
    r.addnext(tail)
    return Run(tail, run._parent)


def _isolate(pm: ParaMap, s: int, e: int) -> list[Run]:
    """Runs exactly covering [s, e), splitting the first/last run if needed (approved edits only)."""
    runs: list[Run] = []
    for r_el, a, b in list(pm.runs):
        if b <= s or a >= e or b == a:
            continue
        run = Run(r_el, pm.p)
        if r_el.find(W("br")) is not None or len(r_el.findall(W("t"))) != 1:
            runs.append(run); continue                  # runs with breaks are taken whole
        if a < s:
            run = _split_run(run, s - a); a = s
        if b > e:
            _split_run(run, e - a)
        runs.append(run)
    return runs


def build_on_copy(original: Path, page: CanonicalPageModel, results: dict[str, ModuleResult], job: JobInput, stage: str,
                  out_dir: Path, cfg: dl.DocConfig, recs: list[Recommendation], failed: list[Finding],
                  meta_recs: Optional[list[Recommendation]] = None,
                  apply_ids: Optional[set[str]] = None, author: str = "", apply_log: Optional[ApplyLog] = None) -> Path:
    doc = Document(str(original))
    # Green is a theme reference; the hex fallback is Lighter 40% of THIS document's Accent 6 (F24).
    for rel in doc.part.rels.values():
        if rel.reltype.endswith("/theme"):
            blob = rel.target_part.blob if hasattr(rel.target_part, "blob") else rel.target_part._blob
            m = re.search(rb'<a:accent6>\s*<a:srgbClr val="([0-9A-Fa-f]{6})"', blob)
            if m:
                cfg.accent6_hex = m.group(1).decode().upper()
                cfg.new_hex = dl.lighter(cfg.accent6_hex, 0.4)
    applier = dl.Applier(apply_ids, author, cfg) if apply_ids else None
    loc = Locator(doc)

    # --- the H1 paragraph: home of every page-level comment --------------------------------------
    h1_text = next((h.text for h in page.headers if h.level == 1), None)
    h1_hit = loc.find(h1_text) if h1_text else None
    if h1_hit is None:
        first = next((pm for pm in loc.maps if pm.text.strip()), loc.maps[0] if loc.maps else None)
        h1_hit = (first, 0, len(first.text)) if first else None
    h1_runs = h1_hit[0].runs_for(h1_hit[1], h1_hit[2]) if h1_hit else []

    # --- meta: comments on the template's Existing cells, proposals in the empty Suggested cells -----
    m3_recs = [r for r in recs if r.module == "M3"]
    title_rules = ("META-001", "META-002", "META-003", "META-004", "META-005", "META-010")
    desc_rules = ("META-006", "META-007", "META-008", "META-009", "META-011")
    proposals = meta_recs if meta_recs is not None else m3_recs
    title_rec = next((r for r in proposals if r.proposed_text and "title" in r.change_required.lower()), None)
    desc_rec = next((r for r in proposals if r.proposed_text and "description" in r.change_required.lower()), None)
    cells_found: set[str] = set()
    for table in doc.tables:
        for row in table.rows:
            if len(row.cells) < 2:
                continue
            key = _match_label(row.cells[0].text)
            if key is None:
                continue
            cells_found.add(key)
            cell = row.cells[1]
            cell_runs = [r for p in cell.paragraphs for r in p.runs if r.text.strip()]
            if key in ("meta_title", "meta_description"):
                is_title = key == "meta_title"
                lines = [dl._finding_lines(f, cfg) for f in failed if f.module == "M3" and f.rule_id in (title_rules if is_title else desc_rules)]
                lines += [dl._comment_lines(r, cfg) for r in m3_recs if ("title" if is_title else "description") in r.change_required.lower()]
                for ls in lines:
                    if cell_runs:
                        _comment(doc, cell_runs, ls)
                    elif h1_runs:
                        _comment(doc, h1_runs, ls)
            elif key in ("suggested_title", "suggested_description"):
                rec = title_rec if key == "suggested_title" else desc_rec
                if rec is None:
                    continue
                options = dl._option_lines(rec, cfg)
                if not cell.text.strip():                 # an empty slot in the template: new content, green
                    for i, line in enumerate(options):
                        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
                        _new_run(p, line, cfg)
                else:                                     # the agency already wrote one: never overwrite, comment
                    _comment(doc, cell_runs, ["Change required: Consider these option(s) for this field."] + options)

    # --- body comments on the original runs -------------------------------------------------------
    body_recs = [r for r in recs if r.module != "M3"]
    insert_before: Optional[Paragraph] = next((pm.p for pm in loc.maps if REFS_LABEL.match(pm.text.strip().split("\n")[0] if pm.text.strip() else "")
                                                or any(ln.strip() and REFS_LABEL.match(ln.strip()) for ln in pm.text.split("\n"))), None)
    pending_edits: list[tuple[ParaMap, int, int, Recommendation]] = []
    for r in body_recs:
        if r.context.get("action") == "add" and r.context.get("target") in ("section", "faq") and r.context.get("judged") is not False \
                and r.context.get("gap_type") != "CLIENT_INTERNAL_GAP" and r.proposed_text:
            # judged new content: green paragraphs before the references (or at the end)
            level = 3 if r.context["target"] == "faq" else 2
            head = re.sub(r"^<H\d>\s*\**|\**$", "", r.proposed_text).strip("* ")
            body_lines = r.context.get("outline") or ([r.context["answer_should_cover"]] if r.context.get("answer_should_cover") else [])
            p = insert_before.insert_paragraph_before("") if insert_before is not None else doc.add_paragraph()
            _new_run(p, f"<H{level}> ", cfg); run = _new_run(p, head, cfg, bold=True)
            _comment(doc, [run], dl._comment_lines(r, cfg))
            for line in body_lines:
                p2 = insert_before.insert_paragraph_before("") if insert_before is not None else doc.add_paragraph()
                _new_run(p2, line, cfg)
            if applier and applier.wants(r):
                applier.record(r, plan(r))
            continue
        hit = loc.find(r.anchor)
        if hit is None:                                  # page-level, or text we could not find: the H1 carries it
            if r.anchor:
                loc.unanchored.append(r.anchor)
            if h1_runs:
                _comment(doc, h1_runs, dl._comment_lines(r, cfg))
            if applier and applier.wants(r):
                applier.record(r, plan(r))
            continue
        pm, s, e = hit
        _comment(doc, pm.runs_for(s, e), dl._comment_lines(r, cfg))
        if applier and applier.wants(r):
            pending_edits.append((pm, s, e, r))

    # --- finding notes that have no recommendation: the H1 -------------------------------------------
    for f in failed:
        if f.module == "M3" or f.rule_id in ("HDR-001", "CIT-003", "KW-001"):
            continue
        if h1_runs:
            _comment(doc, h1_runs, dl._finding_lines(f, cfg))

    # --- §7: the original's formatting is reported, not changed ---------------------------------------
    if stage == "seo" and h1_runs:
        name, size = _dominant_font(doc)
        if (name, size) != (cfg.font, float(cfg.size)) and (name or size):
            _comment(doc, h1_runs, [
                f"Change required: Set the document's body text to {cfg.font} {cfg.size}, Black Text 1 (most of it is {name or 'the theme font'} {size or '?'} now). New text added by this review is already {cfg.font} {cfg.size}.",
                "Format: Select all existing text and apply the font and size; keep green only for new content",
                "Rationale: One font and size throughout keeps existing and new content distinguishable only by colour."])

    # --- approved recommendations: tracked changes on the original runs --------------------------------
    if applier:
        for pm, s, e, r in pending_edits:
            op = plan(r)
            if not applier.record(r, op):
                continue
            if op.kind == "replace":
                runs = _isolate(pm, s, e)
                if runs:
                    bold = runs[0].bold
                    for run in runs:
                        tracked_delete_run(run, applier.author)
                    new = tracked_insert_run(pm.p, op.new_text, applier.author, applier.green, after=runs[-1])
                    new.bold = bold
            elif op.kind == "delete":
                for run in _isolate(pm, s, e):
                    tracked_delete_run(run, applier.author)
            elif op.kind == "insert_sentence":
                tracked_insert_run(pm.p, " " + op.new_text, applier.author, applier.green)
        for r in recs:
            if applier.wants(r) and r.id not in applier.seen:
                applier.record(r, plan(r))
        if apply_log is not None:
            apply_log.applied, apply_log.skipped = applier.log.applied, applier.log.skipped

    folder = cfg.folders.get(stage)
    target_dir = out_dir / folder if folder else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out = target_dir / dl.filename(page, job, stage, cfg)
    if applier:
        out = out.with_name(out.stem + "_tracked" + out.suffix)
    doc.save(out)
    return out
