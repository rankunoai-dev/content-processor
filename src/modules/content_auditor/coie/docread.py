"""Read a (possibly redlined) .docx into a structure the QA modules can check.

Two views of every paragraph:
  accepted  insertions kept, deletions dropped — what the page will say
  original  the reverse — what the document said before the tracked edits

Each run carries its resolved font, size and colour, whether it sits inside w:ins / w:del
and under which author, and which comment ranges cover it. Comments carry their author,
text, formatting flags, parent (reply threads from commentsExtended.xml) and the paragraph
indexes their range touches.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from lxml import etree

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "w15": "http://schemas.microsoft.com/office/word/2012/wordml",
}
HEADING = re.compile(r"^<H(\d)>\s*")


def q(tag: str) -> str:
    ns, t = tag.split(":")
    return f"{{{NS[ns]}}}{t}"


@dataclass
class DocRun:
    text: str
    bold: bool = False
    italic: bool = False
    font: Optional[str] = None            # resolved: explicit or document default
    size_pt: Optional[float] = None
    color_val: Optional[str] = None       # hex or "auto"
    color_theme: Optional[str] = None
    color_tint: Optional[str] = None
    inserted: bool = False
    deleted: bool = False
    author: Optional[str] = None
    comment_ids: set[str] = field(default_factory=set)

    @property
    def is_black(self) -> bool:
        return (self.color_theme in (None, "text1") and self.color_val in (None, "auto", "000000")) or self.color_theme == "text1"

    green_hex: Optional[str] = None       # Lighter 40% of this document's own theme Accent 6, set by the reader

    @property
    def is_green(self) -> bool:
        """'Green, Accent 6, Lighter 40%' as Word writes it: the theme reference with a tint of about
        40% lighter, or — for text coloured by value — the shade that tint produces in *this*
        document's theme (F24: the shade differs per theme, so no fixed hex)."""
        if self.color_theme == "accent6":
            try:
                tint = int(self.color_tint or "FF", 16)
            except ValueError:
                tint = 255
            return 0x80 <= tint <= 0xB3                     # ≈ lighter 30–50%
        val = (self.color_val or "").upper()
        if self.green_hex and len(val) == 6:
            try:
                # ±8 per channel: covers Word's rounding of the tint, rejects the shade of a different theme
                return all(abs(int(val[i:i + 2], 16) - int(self.green_hex[i:i + 2], 16)) <= 0x08 for i in (0, 2, 4))
            except ValueError:
                return False
        return False


@dataclass
class DocPara:
    index: int
    runs: list[DocRun]
    in_table: bool = False
    mark_inserted: bool = False           # the paragraph itself is a tracked insertion
    mark_deleted: bool = False

    @property
    def accepted(self) -> str:
        return "".join(r.text for r in self.runs if not r.deleted)

    @property
    def original(self) -> str:
        return "".join(r.text for r in self.runs if not r.inserted)

    @property
    def heading_level(self) -> Optional[int]:
        m = HEADING.match(self.accepted)
        return int(m.group(1)) if m else None

    @property
    def heading_text(self) -> str:
        return HEADING.sub("", self.accepted).strip()

    @property
    def touched(self) -> bool:
        return self.mark_inserted or any(r.inserted or r.deleted for r in self.runs)

    @property
    def is_placeholder(self) -> bool:
        return self.accepted.startswith("[New ") and self.accepted.endswith("]")

    @property
    def is_cta(self) -> bool:
        return self.accepted.startswith(("CTA Button:", "CTA Link:"))


@dataclass
class DocComment:
    id: str
    author: str
    text: str
    parent_id: Optional[str] = None
    uses_bold: bool = False
    uses_color: bool = False
    para_indexes: set[int] = field(default_factory=set)


@dataclass
class DocView:
    path: Path
    paras: list[DocPara]
    comments: list[DocComment]
    default_font: Optional[str]
    default_size_pt: Optional[float]
    theme_accent6: Optional[str] = None

    def body(self) -> list[DocPara]:
        return [p for p in self.paras if not p.in_table]

    def text_accepted(self) -> str:
        return "\n".join(p.accepted for p in self.body())

    @property
    def revision_count(self) -> int:
        return sum(1 for p in self.paras for r in p.runs if r.inserted or r.deleted) + sum(1 for p in self.paras if p.mark_inserted)


# ---------------------------------------------------------------- parsing

def _style_defaults(styles_xml: bytes) -> tuple[Optional[str], Optional[float]]:
    root = etree.fromstring(styles_xml)
    font = size = None
    normal = root.find(f".//w:style[@w:styleId='Normal']", NS)
    for src in (normal, root.find(".//w:docDefaults/w:rPrDefault", NS)):
        if src is None:
            continue
        rpr = src.find(".//w:rPr", NS)
        if rpr is None:
            continue
        rf = rpr.find("w:rFonts", NS)
        if font is None and rf is not None:
            font = rf.get(q("w:ascii")) or rf.get(q("w:hAnsi"))
        sz = rpr.find("w:sz", NS)
        if size is None and sz is not None:
            size = int(sz.get(q("w:val"))) / 2
    return font, size


def _run(r, inserted: bool, deleted: bool, author: Optional[str], comment_ids: set[str],
         default_font: Optional[str], default_size: Optional[float]) -> Optional[DocRun]:
    texts = [t.text or "" for t in r.iter(q("w:t"), q("w:delText"))]
    if r.find("w:commentReference", NS) is not None and not texts:
        return None
    text = "".join(texts)
    rpr = r.find("w:rPr", NS)
    run = DocRun(text=text, inserted=inserted, deleted=deleted, author=author, comment_ids=set(comment_ids),
                 font=default_font, size_pt=default_size)
    if rpr is not None:
        b = rpr.find("w:b", NS)
        run.bold = b is not None and b.get(q("w:val"), "true") not in ("0", "false")
        i = rpr.find("w:i", NS)
        run.italic = i is not None and i.get(q("w:val"), "true") not in ("0", "false")
        rf = rpr.find("w:rFonts", NS)
        if rf is not None and (rf.get(q("w:ascii")) or rf.get(q("w:hAnsi"))):
            run.font = rf.get(q("w:ascii")) or rf.get(q("w:hAnsi"))
        sz = rpr.find("w:sz", NS)
        if sz is not None:
            run.size_pt = int(sz.get(q("w:val"))) / 2
        c = rpr.find("w:color", NS)
        if c is not None:
            run.color_val, run.color_theme, run.color_tint = c.get(q("w:val")), c.get(q("w:themeColor")), c.get(q("w:themeTint"))
    return run


def _para(p, index: int, in_table: bool, default_font, default_size, comment_paras: dict[str, set[int]]) -> DocPara:
    runs: list[DocRun] = []
    open_comments: set[str] = set()
    ppr = p.find("w:pPr", NS)
    mark_ins = ppr is not None and ppr.find("w:rPr/w:ins", NS) is not None
    mark_del = ppr is not None and ppr.find("w:rPr/w:del", NS) is not None

    def walk(node, inserted=False, deleted=False, author=None):
        for child in node:
            tag = etree.QName(child).localname
            if tag == "commentRangeStart":
                open_comments.add(child.get(q("w:id")))
                comment_paras.setdefault(child.get(q("w:id")), set()).add(index)
            elif tag == "commentRangeEnd":
                open_comments.discard(child.get(q("w:id")))
            elif tag == "r":
                run = _run(child, inserted, deleted, author, open_comments, default_font, default_size)
                if run is not None and (run.text or run.deleted):
                    runs.append(run)
            elif tag == "ins":
                walk(child, True, deleted, child.get(q("w:author")))
            elif tag == "del":
                walk(child, inserted, True, child.get(q("w:author")))
            elif tag in ("hyperlink", "smartTag", "sdt", "sdtContent"):
                walk(child, inserted, deleted, author)

    walk(p)
    return DocPara(index=index, runs=runs, in_table=in_table, mark_inserted=mark_ins, mark_deleted=mark_del)


def _comments(z: zipfile.ZipFile) -> list[DocComment]:
    names = z.namelist()
    if "word/comments.xml" not in names:
        return []
    root = etree.fromstring(z.read("word/comments.xml"))
    out: list[DocComment] = []
    para_id_to_cid: dict[str, str] = {}
    for c in root.findall("w:comment", NS):
        cid = c.get(q("w:id"))
        texts, bold, color = [], False, False
        for p in c.findall("w:p", NS):
            pid = p.get(q("w14:paraId"))
            if pid:
                para_id_to_cid.setdefault(pid, cid)
            texts.append("".join(t.text or "" for t in p.iter(q("w:t"))))
            for rpr in p.iter(q("w:rPr")):
                if rpr.find("w:b", NS) is not None:
                    bold = True
                col = rpr.find("w:color", NS)
                if col is not None and col.get(q("w:val")) not in (None, "auto", "000000"):
                    color = True
        out.append(DocComment(id=cid, author=c.get(q("w:author"), ""), text="\n".join(texts).strip(), uses_bold=bold, uses_color=color))
    if "word/commentsExtended.xml" in names:
        ext = etree.fromstring(z.read("word/commentsExtended.xml"))
        for ce in ext.findall("w15:commentEx", NS):
            parent = ce.get(q("w15:paraIdParent"))
            child = ce.get(q("w15:paraId"))
            if parent and child in para_id_to_cid and parent in para_id_to_cid:
                for cm in out:
                    if cm.id == para_id_to_cid[child]:
                        cm.parent_id = para_id_to_cid[parent]
    return out


def _theme_accent6(z: zipfile.ZipFile) -> Optional[str]:
    for name in z.namelist():
        if name.startswith("word/theme/") and name.endswith(".xml"):
            m = re.search(rb'<a:accent6>\s*<a:srgbClr val="([0-9A-Fa-f]{6})"', z.read(name))
            if m:
                return m.group(1).decode().upper()
    return None


def _lighter(hex6: str, amount: float) -> str:
    return "".join(f"{round(int(hex6[i:i + 2], 16) + (255 - int(hex6[i:i + 2], 16)) * amount):02X}" for i in (0, 2, 4))


def read(path: str | Path) -> DocView:
    path = Path(path)
    with zipfile.ZipFile(path) as z:
        doc = etree.fromstring(z.read("word/document.xml"))
        default_font, default_size = _style_defaults(z.read("word/styles.xml")) if "word/styles.xml" in z.namelist() else (None, None)
        comments = _comments(z)
        accent6 = _theme_accent6(z)
        green_hex = _lighter(accent6, 0.4) if accent6 else None
    body = doc.find("w:body", NS)
    paras: list[DocPara] = []
    comment_paras: dict[str, set[int]] = {}
    for el in body:
        tag = etree.QName(el).localname
        if tag == "p":
            paras.append(_para(el, len(paras), False, default_font, default_size, comment_paras))
        elif tag == "tbl":
            for p in el.iter(q("w:p")):
                paras.append(_para(p, len(paras), True, default_font, default_size, comment_paras))
    for cm in comments:
        cm.para_indexes = comment_paras.get(cm.id, set())
    for p in paras:
        for r in p.runs:
            r.green_hex = green_hex
    view = DocView(path=path, paras=paras, comments=comments, default_font=default_font, default_size_pt=default_size)
    view.theme_accent6 = accent6
    return view
