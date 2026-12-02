"""Module 0 — Page Intelligence & Baseline Builder.

Turns a URL or a saved HTML file into a CanonicalPageModel. This replaces the manual
"SEO Meta in 1 Click + copy section by section" step (rulebook §8) and the manual word
count (§9 / BASE-003).

Rules enforced here: BASE-001 (section-by-section, keep structure), BASE-002 (CTAs by
label only), BASE-003 (core word count exclusions), FMT-003 (no source styling survives —
we keep plain text only).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup, Tag

from .models import CTA, CanonicalPageModel, Header, Link, Reference, Section, SectionKind

USER_AGENT = "COIE-Module0/0.1 (+content audit; contact: seo team)"

# Elements that never hold page copy.
STRIP_TAGS = ["script", "style", "noscript", "iframe", "svg", "template", "nav", "footer"]

# Class/id fragments that mark a block as non-core (BASE-003 exclusions). Order matters:
# the first match wins.
NON_CORE_PATTERNS: list[tuple[SectionKind, re.Pattern]] = [
    ("consent", re.compile(r"cookie|consent|gdpr|privacy-banner|onetrust", re.I)),
    ("references", re.compile(r"reference|citation|footnote|sources|disclaimer-source", re.I)),
    ("important_info", re.compile(r"important[-_ ]?info|legal|disclaimer|disclosure", re.I)),
    ("related", re.compile(r"related|recommend|you-may-also|more-articles|read-next|carousel", re.I)),
    ("nav", re.compile(r"breadcrumb|share|social|sidebar|menu|skip-link", re.I)),
]

# Heading text that marks the start of a non-core trailing section.
HEADING_KIND_PATTERNS: list[tuple[SectionKind, re.Pattern]] = [
    ("references", re.compile(r"^(references?|sources?|footnotes?|citations?|notes?)\b", re.I)),
    ("related", re.compile(r"^(related|you may also|recommended|more (articles|stories|reading))", re.I)),
    ("important_info", re.compile(r"^(important (information|notes?)|disclaimer|legal)", re.I)),
    ("faq", re.compile(r"^(faqs?|frequently asked)", re.I)),
]

CTA_CLASS = re.compile(r"\b(btn|button|cta)\b", re.I)
WORD = re.compile(r"\b[\w'’-]+\b")
WS = re.compile(r"\s+")


CITE_MARK = re.compile(r"\[(\d+)\]")


def _clean(text: str) -> str:
    text = WS.sub(" ", text).strip()
    text = re.sub(r"\s+(\[\d+\])", r"\1", text)        # "cover [1]" -> "cover[1]"
    return re.sub(r"\s+([.,;:!?])", r"\1", text)


def count_words(text: str) -> int:
    return len(WORD.findall(CITE_MARK.sub("", text)))


def _classify(el: Tag) -> Optional[SectionKind]:
    """Return a non-core kind if any ancestor's class/id/role says so."""
    for node in [el, *el.parents]:
        if not isinstance(node, Tag):
            continue
        ident = " ".join([*node.get("class", []), node.get("id", ""), node.get("role", ""), node.name or ""])
        if node.name in ("aside",):
            return "related"
        for kind, pat in NON_CORE_PATTERNS:
            if pat.search(ident):
                return kind
    return None


def fetch(url: str, render: bool = False, timeout: int = 30) -> str:
    """Return page HTML. render=True uses Playwright for JS-heavy pages (optional)."""
    if render:
        from playwright.sync_api import sync_playwright  # imported lazily: browser may not be installed
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(user_agent=USER_AGENT)
            page.goto(url, wait_until="networkidle", timeout=timeout * 1000)
            html = page.content()
            browser.close()
            return html
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    return resp.text


def build(html: str, url: str, source: str = "live", page_type: str = "other") -> CanonicalPageModel:
    soup = BeautifulSoup(html, "lxml")
    model = CanonicalPageModel(url=url, source=source, page_type=page_type)  # type: ignore[arg-type]

    # --- meta --------------------------------------------------------------------------
    html_tag = soup.find("html")
    model.lang = html_tag.get("lang") if html_tag else None
    if soup.title and soup.title.string:
        model.meta_title = _clean(soup.title.string)
    desc = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if desc and desc.get("content"):
        model.meta_description = _clean(desc["content"])
    canon = soup.find("link", rel=lambda v: v and "canonical" in v)
    if canon and canon.get("href"):
        model.canonical_url = canon["href"]

    # --- references by superscript, before we strip anything -----------------------------
    # Keep in-text citation markers as "[n]" so Module 7 can tie each reference to the
    # sentence it supports.
    sup_refs: dict[int, str] = {}
    for sup in soup.find_all("sup"):
        m = re.search(r"\d+", sup.get_text())
        if m:
            sup_refs.setdefault(int(m.group()), "")
            sup.replace_with(f"[{m.group()}]")

    for tag in soup.find_all(STRIP_TAGS):
        tag.decompose()

    root = soup.find("main") or soup.find("article") or soup.body or soup

    # --- walk in document order, splitting at headings (BASE-001) ------------------------
    current = Section(kind="core")
    sections: list[Section] = [current]
    # A heading's kind (faq, references, ...) is inherited by lower-level headings beneath it
    # until a heading of the same or higher level resets it.
    inherited: Optional[tuple[int, SectionKind]] = None

    for el in root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "a", "button", "td", "th"]):
        if not isinstance(el, Tag):
            continue
        text = _clean(el.get_text(" "))
        if not text:
            continue
        kind = _classify(el)

        if el.name[0] == "h":
            header = Header(level=int(el.name[1]), text=text)
            model.headers.append(header)
            heading_kind = next((k for k, pat in HEADING_KIND_PATTERNS if pat.search(text)), None)
            if inherited and header.level <= inherited[0]:
                inherited = None
            if heading_kind:
                inherited = (header.level, heading_kind)
            elif inherited:
                heading_kind = inherited[1]
            current = Section(heading=header, kind=kind or heading_kind or "core")
            sections.append(current)
            continue

        if el.name in ("a", "button"):
            classes = " ".join(el.get("class", []))
            is_button = el.name == "button" or el.get("role") == "button" or CTA_CLASS.search(classes)
            if is_button and len(text.split()) <= 8:
                cta = CTA(label=text, kind="button" if is_button else "link", href=el.get("href"))
                current.ctas.append(cta)
                model.ctas.append(cta)
            elif el.name == "a" and el.get("href") and not _classify(el):
                model.links.append(Link(text=text, href=el["href"]))
            continue

        # li inside a references section, or any li/p with a leading [n] / n. marker
        if el.name == "li" and (current.kind == "references" or _classify(el) == "references"):
            m = re.match(r"^\[?(\d+)\]?[.)]?\s*(.*)$", text)
            idx = int(m.group(1)) if m else None
            link = el.find("a", href=True)
            model.references.append(Reference(index=idx, text=m.group(2) if m else text, url=link["href"] if link else None))
            continue

        # Skip nested li text that duplicates a paragraph already captured inside it.
        if el.name == "li" and el.find("p"):
            continue
        if el.find_parent("li") and el.name != "li":
            continue

        if kind and current.kind == "core" and not current.heading:
            # loose non-core block outside any heading: keep it, but tagged
            tagged = Section(kind=kind)
            tagged.paragraphs.append(text)
            sections.append(tagged)
            continue
        current.paragraphs.append(text)

    # Superscripts with no reference entry are reported by CIT-005; nothing is invented here.
    model.sections = [s for s in sections if s.heading or s.paragraphs or s.ctas]

    # --- word counts (BASE-003) ------------------------------------------------------------
    counting = page_type != "blog"              # blogs: start at the H1
    by_kind: dict[str, int] = {}
    for s in model.sections:
        s.word_count = count_words(" ".join(([s.heading.text] if s.heading else []) + s.paragraphs))
        by_kind[s.kind] = by_kind.get(s.kind, 0) + s.word_count
        if s.heading and s.heading.level == 1:
            counting = True
        if counting and s.is_core:
            model.word_count_core += s.word_count
    model.word_count_by_kind = by_kind
    return model


# ---------------------------------------------------------------- documents (Word / PDF)
#
# Page copy often arrives as a document before it is on a URL. Both readers produce a flat
# list of blocks, and `_assemble` turns blocks into the same CanonicalPageModel the HTML path
# produces, so every module and the deliverable work unchanged.
#   ("h", level, text)  ("p", text)  ("cta", label, kind)  ("meta_title", text)
#   ("meta_description", text)  ("ref", index, text, url)

CTA_LINE = re.compile(r"^\[?\s*(cta|button|cta button|cta link|link)\s*[:\-–]\s*(.+?)\s*\]?$", re.I)
MARKED_HEADING = re.compile(r"^(<H([1-6])>|H([1-6])(?=[\s:.\-–]))[\s:.\-–]*(.+)$", re.I)   # "<H3> text" or "H3 text" (brackets missing)
REF_ENTRY = re.compile(r"^\[?(\d+)\]?[.)]?\s+(.*)$")
URL_IN = re.compile(r"https?://\S+")

# Labels of the content-recommendation template (table rows, "label: value" lines, or
# "Existing URL- …" paragraphs). Matched on the label text with punctuation stripped.
TEMPLATE_LABELS: list[tuple[str, re.Pattern]] = [
    ("suggested_title", re.compile(r"^(rankuno\s+)?(suggested|new|recommended|proposed)\s+(meta\s*title|title\s*tag|title)$", re.I)),
    ("suggested_description", re.compile(r"^(rankuno\s+)?(suggested|new|recommended|proposed)\s+meta\s*desc(ription)?$", re.I)),
    ("meta_title", re.compile(r"^(existing\s+|current\s+)?(meta\s*title|title\s*tag)$", re.I)),
    ("meta_description", re.compile(r"^(existing\s+|current\s+)?meta\s*desc(ription)?$", re.I)),
    ("suggested_url", re.compile(r"^(suggested|new|recommended|proposed)\s+url$", re.I)),
    ("existing_url", re.compile(r"^(existing\s+|current\s+|page\s+)?url$", re.I)),
    ("keywords", re.compile(r"keyword", re.I)),
    # template furniture that is neither a field nor page content
    ("ignore", re.compile(r"^content structure( (&|and) optimi[sz]ation)? recommendations?$|^page content$|^optimi[sz]ed content$", re.I)),
]
LABEL_VALUE = re.compile(r"^([A-Za-z][A-Za-z /&()]{2,45}?)\s*[:\-–]\s*(.*)$")
# "Citations:" / "References" / "Sources:" as a plain paragraph line (not a heading) still opens the references block
REFS_LABEL = re.compile(r"^(citations?|references?|sources?|footnotes?|endnotes?)\s*:?\s*$", re.I)
DISCLAIMER = re.compile(r"\b(investment advice|does not constitute|for (general )?information(al)? (purposes )?only|disclaimer|all rights reserved|"
                        r"member finra|sipc|licensed (by|under)|not (an|a) offer|terms and conditions apply)\b", re.I)
KW_PRIMARY = re.compile(r"^(primary|main|focus)\s*(kws?|keywords?)\s*[:\-–]?\s*(.*)$", re.I)
KW_SECONDARY = re.compile(r"^(secondary|other|supporting)\s*(kws?|keywords?)\s*[:\-–]?\s*(.*)$", re.I)


def _match_label(label: str) -> Optional[str]:
    lab = re.sub(r"[\s  ]+", " ", label).strip(" :-–  ").lower()
    for key, pat in TEMPLATE_LABELS:
        if pat.search(lab):
            return key
    return None


def _parse_keywords(lines: list[str]) -> tuple[Optional[str], list[str]]:
    """'Primary KW: x' / 'Secondary KWs:' followed by one keyword per line (or commas)."""
    primary: list[str] = []
    secondary: list[str] = []
    mode: Optional[list[str]] = None
    for raw in lines:
        ln = _clean(raw)
        if not ln:
            continue
        m = KW_PRIMARY.match(ln)
        if m:
            mode = primary
            ln = m.group(3)
        else:
            m = KW_SECONDARY.match(ln)
            if m:
                mode = secondary
                ln = m.group(3)
        if not ln or mode is None:
            continue
        mode.extend(k.strip() for k in re.split(r",|;|\n", ln) if k.strip())
    return (primary[0] if primary else None), [k for k in secondary if k.lower() != (primary[0].lower() if primary else "")]


def _template_block(label: str, value_lines: list[str]) -> Optional[tuple]:
    """A block for a recognised template field, or None if the label is not one."""
    key = _match_label(label)
    if key is None:
        return None
    if key == "ignore":
        return ("ignore",)
    if key == "keywords":
        p, s = _parse_keywords(value_lines)
        return ("keywords", p, s)
    value = _clean(" ".join(value_lines))
    return (key, value)


def _block_from_line(text: str) -> Optional[tuple]:
    t = _clean(text)
    if not t:
        return None
    if _match_label(t) == "ignore":
        return ("ignore",)
    if REFS_LABEL.match(t):
        return ("refs_start", t)
    m = LABEL_VALUE.match(t)
    if m and _match_label(m.group(1)):
        blk = _template_block(m.group(1), [m.group(2)])
        if blk:
            return blk
    m = CTA_LINE.match(t)
    if m:
        return ("cta", m.group(2).strip(), "link" if "link" in m.group(1).lower() else "button")
    m = MARKED_HEADING.match(t)
    if m:
        level = int(m.group(2) or m.group(3))
        return ("h", level, m.group(4).strip("* ").strip(), "label", m.group(1).upper())
    return ("p", t)


def _assemble(blocks: list[tuple], url: str, page_type: str) -> CanonicalPageModel:
    model = CanonicalPageModel(url=url, source="file", page_type=page_type)  # type: ignore[arg-type]
    current = Section(kind="core")
    sections: list[Section] = [current]
    inherited: Optional[tuple[int, SectionKind]] = None
    # A style-derived heading (Word "Title"/"Heading 1") that repeats a later labelled heading
    # is the document's own title line, not a page heading: drop it.
    labelled = {_norm_heading(b[2]) for b in blocks if b[0] == "h" and len(b) > 3 and b[3] == "label"}
    if labelled:
        dropped = [b for b in blocks if b[0] == "h" and len(b) > 3 and b[3] == "style" and _norm_heading(b[2]) in labelled]
        if dropped:
            model.document_title = dropped[0][2]
        blocks = [b for b in blocks if b not in dropped]

    for b in blocks:
        kind = b[0]
        if kind == "ignore":
            continue
        if kind in ("meta_title", "meta_description", "suggested_title", "suggested_description", "existing_url", "suggested_url"):
            model.template_fields_found.append(kind)
            if b[1] and not getattr(model, kind):
                setattr(model, kind, b[1])
        elif kind == "keywords":
            model.template_fields_found.append("keywords")
            model.primary_keyword = model.primary_keyword or b[1]
            model.secondary_keywords = model.secondary_keywords or list(b[2])
        elif kind == "h":
            level, text = b[1], b[2]
            header = Header(level=level, text=text, marker=b[4] if len(b) > 4 else None)
            model.headers.append(header)
            heading_kind = next((k for k, pat in HEADING_KIND_PATTERNS if pat.search(text)), None)
            if inherited and level <= inherited[0]:
                inherited = None
            if heading_kind:
                inherited = (level, heading_kind)
            elif inherited:
                heading_kind = inherited[1]
            current = Section(heading=header, kind=heading_kind or "core")
            sections.append(current)
        elif kind == "cta":
            cta = CTA(label=b[1], kind=b[2])
            current.ctas.append(cta); model.ctas.append(cta)
        elif kind == "ref":
            model.references.append(Reference(index=b[1], text=b[2], url=b[3]))
        elif kind == "refs_start":                     # "Citations:" written as a plain line, not a heading
            current = Section(kind="references")
            current.paragraphs.append(b[1])
            sections.append(current)
        elif kind == "p":
            text = b[1]
            if current.kind == "references":
                m = REF_ENTRY.match(text)
                u = URL_IN.search(text)
                if m:
                    model.references.append(Reference(index=int(m.group(1)), text=m.group(2).strip(), url=u.group(0).rstrip(".,)") if u else None))
                elif model.references and not DISCLAIMER.search(text) and len(text.split()) < 40:
                    last = model.references[-1]       # a wrapped continuation of the previous entry
                    last.text = (last.text + " " + text).strip()
                    last.url = last.url or (u.group(0).rstrip(".,)") if u else None)
                else:                                   # boilerplate after the citations: the disclaimer block
                    current = Section(kind="important_info")
                    current.paragraphs.append(text)
                    sections.append(current)
            elif DISCLAIMER.search(text) and current.kind == "core" and len(text.split()) >= 12:
                current = Section(kind="important_info")
                current.paragraphs.append(text)
                sections.append(current)
            else:
                current.paragraphs.append(text)
    # Markers with no entry are a real CIT-005 finding; nothing is invented here.
    model.sections = [s for s in sections if s.heading or s.paragraphs or s.ctas]
    counting = page_type != "blog"
    by_kind: dict[str, int] = {}
    for s in model.sections:
        s.word_count = count_words(" ".join(([s.heading.text] if s.heading else []) + s.paragraphs))
        by_kind[s.kind] = by_kind.get(s.kind, 0) + s.word_count
        if s.heading and s.heading.level == 1:
            counting = True
        if counting and s.is_core:
            model.word_count_core += s.word_count
    model.word_count_by_kind = by_kind
    return model


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _norm_heading(text: str) -> str:
    return re.sub(r"\W+", " ", text).strip().lower()


def _para_lines(p_el) -> list[str]:
    """A paragraph as lines, split on soft line breaks. Walks every run in document order —
    including runs inside hyperlinks, so anchor text is kept (F3) — and turns superscript
    digit runs into [n] citation markers."""
    out: list[str] = []
    buf = ""
    for r in p_el.iter(W_NS + "r"):
        rpr = r.find(W_NS + "rPr")
        va = rpr.find(W_NS + "vertAlign") if rpr is not None else None
        is_sup = va is not None and va.get(W_NS + "val") == "superscript"
        for node in r:
            if node.tag == W_NS + "t":
                t = node.text or ""
                buf += f"[{t.strip()}]" if (is_sup and t.strip().isdigit()) else t
            elif node.tag == W_NS + "br":
                out.append(buf); buf = ""
            elif node.tag == W_NS + "tab":
                buf += " "
    out.append(buf)
    return [_clean(x) for x in out if _clean(x)]


def _cell_lines(cell) -> list[str]:
    """A table cell as lines: one per paragraph, soft line breaks split too."""
    return [ln for p in cell._tc.iter(W_NS + "p") for ln in _para_lines(p)]


def build_from_docx(path: Path, page_type: str = "other") -> CanonicalPageModel:
    from docx import Document
    doc = Document(str(path))
    blocks: list[tuple] = []
    tables_seen = 0
    links: list[Link] = []
    rels = {rid: rel.target_ref for rid, rel in doc.part.rels.items() if rel.reltype.endswith("/hyperlink")}
    R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    for h in doc.element.body.iter(W_NS + "hyperlink"):
        text = _clean("".join(t.text or "" for t in h.iter(W_NS + "t")))
        href = rels.get(h.get(R_ID), "")
        if text and href:
            links.append(Link(text=text, href=href))
    body = doc.element.body
    for el in body:
        tag = el.tag.split("}")[-1]
        if tag == "p":
            from docx.text.paragraph import Paragraph
            p = Paragraph(el, doc)
            style = (p.style.name if p.style is not None else "").lower()
            lines = _para_lines(el)
            if not lines:
                continue
            m = re.match(r"heading (\d)", style)
            if style.startswith("title") or m:
                level = 1 if style.startswith("title") else min(int(m.group(1)), 6)
                blocks.append(("h", level, " ".join(lines), "style")); continue
            for ln in lines:                       # a label like "<H1> …" may follow a soft line break
                blk = _block_from_line(ln)
                if blk:
                    blocks.append(blk)
        elif tag == "tbl":
            from docx.table import Table
            table = Table(el, doc)
            tables_seen += 1
            for row in table.rows:
                cells = [_cell_lines(c) for c in row.cells]
                cells = [c for i, c in enumerate(cells) if i == 0 or c != cells[i - 1]]   # merged cells repeat
                if not cells or not cells[0]:
                    continue
                label = cells[0][0]
                if len(cells) >= 2:                                   # label | value rows
                    blk = _template_block(label, [ln for c in cells[1:] for ln in c])
                    if blk:
                        blocks.append(blk); continue
                else:                                                 # single cell: "label: value" on the first line
                    m = LABEL_VALUE.match(cells[0][0])
                    if m and _match_label(m.group(1)):
                        blk = _template_block(m.group(1), [m.group(2)] + cells[0][1:])
                        if blk:
                            blocks.append(blk); continue
                for c in cells:                                       # not a template row: body text
                    for ln in c:
                        b = _block_from_line(ln)
                        if b:
                            blocks.append(b)
    model = _assemble(blocks, path.resolve().as_uri(), page_type)
    model.tables_seen = tables_seen
    model.links = links
    return model


def _pdf_lines(page) -> list[tuple[float, float, str]]:
    """(font_size, y, text) per visual line, in reading order. Uses pypdf's text visitor,
    which reports the font size and the text matrix for every text run."""
    runs: list[tuple[float, float, str]] = []

    def visit(text, cm, tm, font_dict, font_size):
        if text and text.strip():
            size = float(font_size or 0) * (abs(float(cm[0])) or 1.0)
            runs.append((size, float(tm[5]) + float(cm[5]), text))

    page.extract_text(visitor_text=visit)
    weight: dict[float, int] = {}
    for size, _, text in runs:
        weight[round(size, 1)] = weight.get(round(size, 1), 0) + len(text)
    body = max(weight, key=weight.get) if weight else 0
    lines: list[list] = []
    for size, y, text in runs:
        # a digit-only run set clearly smaller than the body text, next to a line, is a
        # superscript citation (PDF producers raise it with a text rise the visitor cannot see)
        if lines and text.strip().isdigit() and body and size < body * 0.85 and abs(y - lines[-1][1]) < body:
            lines[-1][2] += f"[{text.strip()}]"; continue
        if lines and abs(lines[-1][1] - y) < 2.0:          # same baseline → same line
            lines[-1][0] = max(lines[-1][0], size); lines[-1][2] += text
        else:
            lines.append([size, y, text])
    return [(s, y, _clean(t)) for s, y, t in lines if _clean(t)]


def build_from_pdf(path: Path, page_type: str = "other") -> CanonicalPageModel:
    """Headings are lines set larger than the body text: the largest size is H1, the next
    H2, the next H3. Body lines are joined into paragraphs unless a sentence ended or the
    vertical gap to the next line is clearly a paragraph break."""
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    pages = [_pdf_lines(p) for p in reader.pages]
    all_lines = [ln for pg in pages for ln in pg]
    if not all_lines:
        return _assemble([], path.resolve().as_uri(), page_type)
    # body size = the size carrying the most characters
    weight: dict[float, int] = {}
    for s, _, t in all_lines:
        weight[round(s, 1)] = weight.get(round(s, 1), 0) + len(t)
    body = max(weight, key=weight.get)
    heading_sizes = sorted({round(s, 1) for s, _, _ in all_lines if s >= body * 1.15}, reverse=True)
    level_of = {s: min(i + 1, 6) for i, s in enumerate(heading_sizes)}

    blocks: list[tuple] = []
    for pg in pages:
        gaps = [abs(pg[i][1] - pg[i + 1][1]) for i in range(len(pg) - 1) if round(pg[i][0], 1) == body and round(pg[i + 1][0], 1) == body]
        typical = sorted(gaps)[len(gaps) // 2] if gaps else 0
        buf = ""
        for i, (size, y, text) in enumerate(pg):
            nxt = pg[i + 1] if i + 1 < len(pg) else None
            if round(size, 1) in level_of:
                if buf:
                    blocks.append(_block_from_line(buf) or ("p", buf)); buf = ""
                blocks.append(("h", level_of[round(size, 1)], text)); continue
            blk = _block_from_line(text)
            starts_block = (blk and blk[0] != "p") or bool(re.match(r"^\[?\d{1,3}\]?[.)]\s", text))
            if starts_block and buf:                            # a labelled or numbered line starts a new block …
                blocks.append(_block_from_line(buf) or ("p", buf)); buf = ""
            buf = (buf + " " + text).strip() if buf else text   # … but may still wrap onto the next line
            ends = bool(re.search(r"[.!?:;]$", text))
            big_gap = nxt is not None and typical and abs(y - nxt[1]) > typical * 1.25
            next_is_heading = nxt is not None and round(nxt[0], 1) in level_of
            if ends or big_gap or next_is_heading or nxt is None:
                blocks.append(_block_from_line(buf) or ("p", buf)); buf = ""
        if buf:
            blocks.append(_block_from_line(buf) or ("p", buf))
    return _assemble(blocks, path.resolve().as_uri(), page_type)


def ingest(target: str, render: bool = False, page_type: str = "other") -> CanonicalPageModel:
    """target is a URL, or a path to a saved .html, .docx or .pdf file."""
    path = Path(target)
    if path.exists():
        suffix = path.suffix.lower()
        if suffix == ".docx":
            return build_from_docx(path, page_type)
        if suffix == ".pdf":
            return build_from_pdf(path, page_type)
        return build(path.read_text(encoding="utf-8", errors="replace"), url=path.resolve().as_uri(),
                     source="file", page_type=page_type)
    return build(fetch(target, render=render), url=target, source="live", page_type=page_type)
