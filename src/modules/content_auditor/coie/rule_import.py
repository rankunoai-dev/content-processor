"""Style-guide importer: a client's brand/content guide (PDF, Word, text) → candidate
rules → a draft a person edits → a client layer file under rules/clients/.

The global rulebook (rules/global/rulebook.yaml) is the default for every client and is
never written by this module. An import only produces or extends a *client layer*, which
the loader merges on top of the default (Project > Client > Module upload > Global).

Pipeline
  1. extract_text      PDF (pypdf) / .docx (python-docx) / .txt .md, kept per page or section
  2. candidates        with the AI switch on: the model reads each chunk against the list of
                       existing rules and returns typed candidates (text, modules, enforcement,
                       severity, params, which existing rule it matches and how);
                       with it off: a deterministic pass keeps sentences that read like rules
                       (must / never / always / do not …) and guesses the module from vocabulary
  3. diff              each candidate becomes new | override | disable | duplicate |
                       CONFLICT_LOCKED (would change a locked rule: kept visible, cannot be accepted)
  4. draft             stored in the database; the reviewer accepts/edits/rejects each line
  5. confirm           writes rules/clients/<client>.yaml (new, or merged into an existing layer,
                       previous file backed up), then validates it through the loader
"""
from __future__ import annotations

import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .rules.loader import RULES_DIR, all_rules, build_prompt
from . import db, llm, rule_wiring
from .checkers import catalogue, validate_check
from .models import ModuleResult
from .textutil import rejoin_wrapped_lines

ROOT = Path(__file__).resolve().parents[1]
CLIENTS_DIR = RULES_DIR / "clients"
MODULE_CODES = ["M0", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9", "M10", "MG", "DELIVERABLE", "*"]
PLACEHOLDER_KEYS = ["client_name", "client_team_tag", "brand_suffix", "brand_in_title_limit", "file_naming_pattern"]
RULE_VERB = re.compile(r"\b(must|never|always|do not|don't|should not|shouldn't|should|avoid|prohibited|not allowed|required|only use|use .{1,40} instead|refrain)\b", re.I)
MODULE_HINTS: list[tuple[str, re.Pattern]] = [
    ("M3", re.compile(r"\bmeta (title|description)|title tag|search result", re.I)),
    ("M1", re.compile(r"\bheading|header|h1\b|h2\b|title case|sentence case|capitali[sz]", re.I)),
    ("M2", re.compile(r"\bkeyword", re.I)),
    ("M4", re.compile(r"\bfaq|frequently asked", re.I)),
    ("M6", re.compile(r"\bstatistic|figure|data point|percent|survey", re.I)),
    ("M7", re.compile(r"\bsource|citation|reference|footnote|link", re.I)),
    ("M9", re.compile(r"\bfont|colou?r|track(ed)? change|format|calibri|bold|italic|comment", re.I)),
    ("M8", re.compile(r"\btone|voice|readab|sentence length|reading (grade|level)|jargon|plain english", re.I)),
    ("M5", re.compile(r"\bsection|disclaimer|must include|mandatory (block|paragraph)", re.I)),
]
Relation = Literal["new", "override", "disable", "duplicate"]
Enforcement = Literal["deterministic", "llm_judgment", "human_process"]
Severity = Literal["blocker", "major", "minor", "info"]


# ---------------------------------------------------------------- table

class RuleImport(db.Base):
    __tablename__ = "rule_imports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_id: Mapped[str] = mapped_column(String(60), index=True)
    client_name: Mapped[str] = mapped_column(String(120))
    filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(12), default="draft")      # draft | confirmed
    method: Mapped[str] = mapped_column(String(20), default="heuristic")  # heuristic | model
    candidates: Mapped[list] = mapped_column(JSON, default=list)
    placeholders: Mapped[dict] = mapped_column(JSON, default=dict)
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------- 1. text

def extract_text(path: Path) -> list[dict]:
    """[{'where': 'page 3' | 'section: Headings', 'text': ...}]"""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return [{"where": f"page {i + 1}", "text": (p.extract_text() or "").strip()} for i, p in enumerate(reader.pages) if (p.extract_text() or "").strip()]
    if suffix == ".docx":
        from docx import Document
        doc = Document(str(path))
        out, cur, buf = [], "start", []
        for p in doc.paragraphs:
            if p.style.name.lower().startswith("heading") and p.text.strip():
                if buf:
                    out.append({"where": f"section: {cur}", "text": "\n".join(buf)})
                cur, buf = p.text.strip(), []
            elif p.text.strip():
                buf.append(p.text.strip())
        if buf:
            out.append({"where": f"section: {cur}", "text": "\n".join(buf)})
        return out
    text = path.read_text(encoding="utf-8", errors="replace")
    out, cur, buf = [], "start", []
    for line in text.splitlines():
        if re.match(r"^#{1,6}\s+\S", line):
            if buf:
                out.append({"where": f"section: {cur}", "text": "\n".join(buf)})
            cur, buf = line.lstrip("# ").strip(), []
        elif line.strip():
            buf.append(line.strip())
    if buf:
        out.append({"where": f"section: {cur}", "text": "\n".join(buf)})
    return out


# ---------------------------------------------------------------- 2. candidates

class Candidate(BaseModel):
    text: str = Field(description="The rule as one checkable statement, in the rulebook's voice.")
    modules: list[str] = Field(description='Module codes it applies to, e.g. ["M1"]; ["*"] for brand voice rules that apply everywhere.')
    enforcement: Enforcement = "llm_judgment"
    severity: Severity = "major"
    params: Optional[dict] = Field(default=None, description="Measurable values the rule names (counts, limits, allowed words).")
    proper_nouns: list[str] = Field(default_factory=list, description="Brand names, places, products that keep capitals, if the passage lists any.")
    placeholder_key: Optional[str] = Field(default=None, description=f"If the passage states one of {PLACEHOLDER_KEYS}, which one.")
    placeholder_value: Optional[str] = None
    matches_rule_id: Optional[str] = Field(default=None, description="Existing rule id this restates or changes, if any.")
    relation: Relation = Field(default="new", description="new | override (changes an existing rule's text/params) | disable (forbids what an existing rule asks) | duplicate (same as existing).")
    source_quote: str = Field(description="Verbatim sentence(s) from the guide this came from.")
    where: Optional[str] = None
    check: Optional[dict] = Field(default=None, description="For a MEASURABLE rule: {'type': <checker>, ...its parameters} chosen from the checker catalogue "
                                                            "in the system prompt, with the exact values the guide states. Leave a value null if the guide "
                                                            "does not state it. Omit for rules that need judgement (tone, relevance, quality).")


class Extraction(BaseModel):
    candidates: list[Candidate]


def _guess_modules(sentence: str) -> list[str]:
    hits = [m for m, pat in MODULE_HINTS if pat.search(sentence)]
    return hits[:2] or ["*"]


PREAMBLE = re.compile(r"^(this|the) (guide|document|manual|handbook|section|chapter)\b|^these guidelines\b", re.I)
_rejoin_wrapped_lines = rejoin_wrapped_lines


def attach_check(c: dict) -> dict:
    """Bind a candidate to a generic checker. A valid check proposed by the model is kept; otherwise
    the rule text is wired by coie/rule_wiring.py. Sets check / check_status (wired | needs_values |
    judgement) / check_missing / check_note, and enforcement=deterministic when a check exists."""
    given = c.get("check")
    if isinstance(given, dict) and given.get("type"):
        errors = validate_check(given)
        missing = [e.split("'")[1] for e in errors if e.startswith("missing value")]
        if not [e for e in errors if not e.startswith("missing value")]:
            c.update(check_status="needs_values" if missing else "wired", check_missing=missing, check_source="model",
                     check_note="" if not missing else "the guide states no value for: " + ", ".join(missing), enforcement="deterministic")
            return c
        c["check_note"] = "model proposed an invalid check (" + "; ".join(errors) + "); re-read from the text"
    w = rule_wiring.wire(c["text"])
    c.update(check=w["check"], check_status=w["status"], check_missing=w["missing"], check_source="text" if w["check"] else None,
             check_note=(c.get("check_note") + " — " if c.get("check_note") and w["reason"] else c.get("check_note") or "") + (w["reason"] or ""))
    if w["check"]:
        c["enforcement"] = "deterministic"
        if w["status"] == "needs_values":
            c["check_note"] = (c["check_note"] + "; " if c["check_note"] else "") + "needs a value for: " + ", ".join(w["missing"])
    if w.get("placeholder") and not c.get("placeholder_key"):
        c["placeholder_key"], c["placeholder_value"] = w["placeholder"]
    return c


def heuristic_candidates(chunks: list[dict]) -> list[dict]:
    out, seen = [], set()
    for ch in chunks:
        text = _rejoin_wrapped_lines(ch["text"])
        for sent in re.split(r"(?<=[.!?])\s+|\n+", text):
            for clause in rule_wiring.split_clauses(sent.strip(" •-–—*")):
                s = clause.strip(" •-–—*")
                if not RULE_VERB.search(s) or not (4 <= len(s.split()) <= 60) or PREAMBLE.match(s):
                    continue
                key = s.lower()
                if key in seen:
                    continue
                seen.add(key)
                whole = sent.strip(" •-–—*")
                out.append(attach_check(Candidate(text=s, modules=_guess_modules(s), enforcement="llm_judgment",
                                                  severity="major" if re.search(r"\b(must|never|prohibited|not allowed)\b", s, re.I) else "minor",
                                                  proper_nouns=proper_nouns(whole) if CASING_CUE.search(whole) else [],   # from the whole sentence, not the clause
                                                  source_quote=whole, where=ch["where"]).model_dump()))
    return out


CASING_CUE = re.compile(r"\b(capitals?|capitali[sz]\w*|upper ?case|spell\w*|written as|brand names?|always write)\b", re.I)
NOUN_STOP = {"Never", "Always", "Do", "Use", "The", "Avoid", "Only", "When", "All", "This", "Our", "Write", "Keep", "Every", "Each", "If", "In", "For",
             "And", "Or", "Not", "Headings", "Meta", "Statistics", "Investment", "Title", "Case", "Sentence"}


def proper_nouns(sentence: str) -> list[str]:
    """Capitalised names in a casing rule, multi-word names kept together ("Hong Kong"), sentence
    starters dropped, and the form a rule forbids ("never as MANULIFE") excluded."""
    banned = set(re.findall(r"\bnever\s+(?:as|written as)\s+([A-Z][A-Z0-9&]{2,})", sentence, re.I))
    out: list[str] = []
    for seq in re.findall(r"\b[A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+)*", sentence):
        words = seq.split()
        while words and words[0] in NOUN_STOP:
            words.pop(0)
        words = [w for w in words if w not in banned]
        if words and " ".join(words) not in out:
            out.append(" ".join(words))
    return sorted(out)


def checker_catalogue_text() -> str:
    lines = []
    for c in catalogue():
        ps = ", ".join(f"{k}{'*' if v.get('required') else ''}: {v['type']}" + (f" one of {v['choices']}" if v.get("choices") else "") for k, v in c["params"].items())
        lines.append(f"- {c['type']}: {c['description']} params ({ps})")
    return "\n".join(lines)


def _rule_catalogue(client_id: Optional[str]) -> list[dict]:
    rules = all_rules(client_id if (CLIENTS_DIR / f"{client_id}.yaml").exists() else None, [], None)
    return [{"id": r["id"], "text": r["text"], "modules": r.get("modules", []), "locked": not r.get("overridable", True),
             "params": r.get("params")} for r in rules.values()]


def model_candidates(chunks: list[dict], client_id: str, client_name: str, result: ModuleResult) -> list[dict]:
    cat = _rule_catalogue(client_id)
    cat_text = "\n".join(f"- {r['id']} [{', '.join(r['modules'])}]{' LOCKED' if r['locked'] else ''}: {r['text']}" for r in cat)
    system = ("You turn a client's brand and content style guide into rules for a content-audit system. "
              "Each rule is ONE checkable statement. Map every rule to module codes: M1 headings, M2 keywords, M3 meta title/description, "
              "M4 FAQs, M5 new sections/mandatory blocks, M6 statistics, M7 sources/citations, M8 tone/readability, M9 document formatting, "
              "'*' for brand voice/spelling rules that apply everywhere. If a passage restates or changes an EXISTING rule below, say which "
              "(matches_rule_id) and how (relation). A LOCKED rule cannot be overridden — still report the match so a person sees it.\n\n"
              "For every rule that states something MEASURABLE (a limit, a count, a forbidden or required word or character, a spelling variant, "
              "an age for statistics, a mandatory block, a reading grade, a link policy) fill `check` with one checker from this catalogue and the "
              "values the guide gives (required params are marked *; use null when the guide states no value). Rules that need judgement get no check.\n"
              f"{checker_catalogue_text()}\n\n"
              f"Client: {client_name} (id {client_id}). Placeholder keys the system uses: {PLACEHOLDER_KEYS}.\n\nExisting rules:\n{cat_text}")
    out: list[dict] = []
    buf, size = [], 0
    groups: list[list[dict]] = []
    for ch in chunks:                                   # ~5k words per model call
        buf.append(ch); size += len(ch["text"].split())
        if size >= 5000:
            groups.append(buf); buf, size = [], 0
    if buf:
        groups.append(buf)
    for g in groups:
        user = "Extract every rule from this part of the guide. Quote the source sentence for each. Skip marketing prose that is not a rule.\n\n" + \
               "\n\n".join(f"### {c['where']}\n{c['text']}" for c in g)
        ex = llm.judge(system, user, Extraction, result, module="RULE_IMPORT", max_tokens=16000)
        if ex is None:
            break
        for c in ex.candidates:
            d = c.model_dump()
            if not d.get("where"):
                d["where"] = g[0]["where"] + ("…" if len(g) > 1 else "")
            out.append(attach_check(d))
    return out


# ---------------------------------------------------------------- 3. diff

def diff(candidates: list[dict], client_id: Optional[str]) -> tuple[list[dict], dict]:
    cat = {r["id"]: r for r in _rule_catalogue(client_id)}
    n_new = 0
    for i, c in enumerate(candidates):
        c["index"] = i
        c["modules"] = [m for m in (c.get("modules") or ["*"]) if m in MODULE_CODES] or ["*"]
        c["status"] = c.get("relation", "new")
        c["blocked"] = False
        c["accepted"] = c["status"] in ("new", "override")
        c["note"] = ""
        m = cat.get(c.get("matches_rule_id") or "")
        if c.get("matches_rule_id") and m is None:
            c["matches_rule_id"], c["status"], c["note"] = None, "new", "referenced a rule id that does not exist; treated as new"
        elif m:
            if c["status"] in ("override", "disable") and m["locked"]:
                c["status"], c["blocked"], c["accepted"] = "CONFLICT_LOCKED", True, False
                c["note"] = f"{m['id']} is locked (accuracy/safety); the guide's wording is kept here for the record only"
            elif c["status"] == "duplicate":
                c["accepted"] = False
                c["note"] = f"already covered by {m['id']}"
            elif not set(c["modules"]) & set(m["modules"]) and "*" not in m["modules"]:
                c["note"] = f"{m['id']} belongs to {', '.join(m['modules'])}; check the module"
        if "check_status" not in c:
            attach_check(c)
        if c["status"] == "new":
            n_new += 1
            c["id"] = f"CL-{client_id.upper()}-{n_new:03d}" if client_id else f"CL-{n_new:03d}"
    seen_checks: dict[str, str] = {}                     # two sentences that wire to the identical check → one rule
    for c in candidates:
        if c["status"] == "new" and c.get("check_status") == "wired":
            key = repr(sorted(c["check"].items()))
            if key in seen_checks:
                c["status"], c["accepted"] = "duplicate", False
                c["note"] = f"same automatic check as {seen_checks[key]}"
            else:
                seen_checks[key] = c["id"]
    stats = {k: sum(1 for c in candidates if c["status"] == k) for k in ("new", "override", "disable", "duplicate", "CONFLICT_LOCKED")}
    stats.update({k: sum(1 for c in candidates if c["status"] == "new" and c.get("check_status") == k) for k in ("wired", "needs_values", "judgement")})
    return candidates, stats


# ---------------------------------------------------------------- 4. draft

def build_draft(upload: Path, client_id: str, client_name: str) -> RuleImport:
    db.init_db()
    chunks = extract_text(upload)
    scratch = ModuleResult(module="RULE_IMPORT", page_url=str(upload))
    method = "heuristic"
    cands: list[dict] = []
    if llm.enabled():
        cands = model_candidates(chunks, client_id, client_name, scratch)
        method = "model" if cands else "heuristic"
    if not cands:
        cands = heuristic_candidates(chunks)
    cands, stats = diff(cands, client_id)
    placeholders = {"client_name": client_name}
    for c in cands:
        if c.get("placeholder_key") in PLACEHOLDER_KEYS and c.get("placeholder_value"):
            placeholders[c["placeholder_key"]] = c["placeholder_value"]
    stats.update({"chunks": len(chunks), "words": sum(len(c["text"].split()) for c in chunks),
                  "proper_nouns": sorted({n for c in cands for n in c.get("proper_nouns", [])}),
                  "notes": scratch.skipped})
    imp = RuleImport(client_id=client_id, client_name=client_name, filename=upload.name, method=method,
                     candidates=cands, placeholders=placeholders, stats=stats)
    with db.SessionLocal() as s:
        s.add(imp); s.commit(); s.refresh(imp)
    return imp


def to_yaml(imp: RuleImport | dict) -> str:
    d = imp if isinstance(imp, dict) else {"client_id": imp.client_id, "client_name": imp.client_name, "candidates": imp.candidates,
                                           "placeholders": imp.placeholders, "filename": imp.filename}
    acc = [c for c in d["candidates"] if c.get("accepted") and not c.get("blocked")]
    nouns = sorted({n for c in acc for n in c.get("proper_nouns", [])} | {d["client_name"]})
    overrides = [{"id": "HDR-001", "params": {"proper_nouns": nouns}}] if nouns else []
    for c in acc:
        if c["status"] == "override" and c.get("matches_rule_id"):
            o = {"id": c["matches_rule_id"], "text": c["text"]}
            if c.get("params"):
                o["params"] = c["params"]
            overrides.append(o)
    doc = {
        "version": "1.0.0", "layer": "client", "client_id": d["client_id"],
        "source": f"imported from {d['filename']} on {datetime.now(timezone.utc).date().isoformat()}; the global rulebook stays the default",
        "placeholders": {k: d["placeholders"].get(k) for k in PLACEHOLDER_KEYS},
        "overrides": overrides,
        "disables": [c["matches_rule_id"] for c in acc if c["status"] == "disable" and c.get("matches_rule_id")],
        "rules": [_rule_entry(c, d["filename"]) for c in acc if c["status"] == "new"],
    }
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=110)


def check_state(c: dict) -> tuple[Optional[str], list[str]]:
    """('wired' | 'needs_values' | 'invalid' | None, problems) — re-validated from the candidate as it
    stands now, so values a reviewer typed in count."""
    chk = c.get("check")
    if not isinstance(chk, dict) or not chk.get("type"):
        return None, []
    errors = validate_check(chk)
    if not errors:
        return "wired", []
    if all(e.startswith("missing value") for e in errors):
        return "needs_values", [e.split("'")[1] for e in errors]
    return "invalid", errors


def _rule_entry(c: dict, filename: str) -> dict:
    state, problems = check_state(c)
    entry = {"id": c["id"], "modules": ["MG"] if state == "wired" else c["modules"], "text": c["text"],
             "enforcement": "deterministic" if state == "wired" else ("llm_judgment" if c.get("enforcement") == "deterministic" else c.get("enforcement", "llm_judgment")),
             "severity": c.get("severity", "major"), "overridable": True}
    if c.get("params"):
        entry["params"] = c["params"]
    if state == "wired":
        entry["check"] = c["check"]                       # run by module MG on every audit
    elif state in ("needs_values", "invalid"):
        entry["check_draft"] = c["check"]                 # kept for a person to complete; not run
        entry["check_todo"] = ("needs a value for: " + ", ".join(problems)) if state == "needs_values" else "; ".join(problems)
    entry["note"] = f"from {filename} ({c.get('where', '?')}): “{c.get('source_quote', '')[:160]}”"
    return entry


# ---------------------------------------------------------------- 5. confirm

def confirm(imp: RuleImport, mode: Literal["new", "merge", "replace"]) -> dict:
    target = CLIENTS_DIR / f"{imp.client_id}.yaml"
    new_doc = yaml.safe_load(to_yaml(imp)) or {}
    if target.exists() and mode == "new":
        raise FileExistsError(f"{target.name} already exists — choose merge (add to it) or replace")
    backup = None
    if target.exists():
        backup = target.with_name(f"{target.stem}.bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}.yaml")
        shutil.copy(target, backup)
    if target.exists() and mode == "merge":
        old = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
        ph = {**{k: v for k, v in (old.get("placeholders") or {}).items()}, **{k: v for k, v in new_doc["placeholders"].items() if v is not None}}
        old_ids = {r["id"] for r in old.get("rules", [])}
        old_texts = {r["text"].strip().lower() for r in old.get("rules", [])}
        rules = list(old.get("rules", [])) + [r for r in new_doc["rules"] if r["id"] not in old_ids and r["text"].strip().lower() not in old_texts]
        ov_by_id = {o["id"]: o for o in old.get("overrides", [])}
        for o in new_doc["overrides"]:
            if o["id"] == "HDR-001" and "HDR-001" in ov_by_id:                      # union the proper nouns
                merged = sorted(set(ov_by_id["HDR-001"].get("params", {}).get("proper_nouns", [])) | set(o["params"]["proper_nouns"]))
                ov_by_id["HDR-001"] = {"id": "HDR-001", "params": {**ov_by_id["HDR-001"].get("params", {}), "proper_nouns": merged}}
            else:
                ov_by_id[o["id"]] = o
        doc = {**old, "placeholders": ph, "overrides": list(ov_by_id.values()),
               "disables": sorted(set(old.get("disables", [])) | set(new_doc["disables"])), "rules": rules,
               "source": (old.get("source", "") + "; " if old.get("source") else "") + new_doc["source"]}
    else:
        doc = new_doc
    target.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=110), encoding="utf-8")

    # validate through the loader exactly as a job would load it
    _, active, report = build_prompt("M1", imp.client_id, [], None)
    total = len(all_rules(imp.client_id, [], None))
    layer_rules = doc.get("rules", [])
    result = {"file": str(target.relative_to(ROOT)), "backup": str(backup.relative_to(ROOT)) if backup else None, "mode": mode,
              "rules_in_layer": len(layer_rules), "overrides": len(doc.get("overrides", [])), "disables": len(doc.get("disables", [])),
              "active_rules_total": total, "rejected": report.rejected, "unknown_overrides": report.unknown_overrides,
              "unfilled_placeholders": sorted(report.unresolved_placeholders),
              "generic_checks": sum(1 for r in layer_rules if r.get("check")),
              "checks_needing_values": [{"id": r["id"], "todo": r.get("check_todo")} for r in layer_rules if r.get("check_draft")],
              "judgement_rules": sum(1 for r in layer_rules if not r.get("check") and r.get("enforcement") == "llm_judgment")}
    with db.SessionLocal() as s:
        row = s.get(RuleImport, imp.id)
        row.status, row.confirmed_at, row.result = "confirmed", datetime.now(timezone.utc), result
        s.commit()
    return result


def list_clients() -> dict:
    g = yaml.safe_load((RULES_DIR / "global" / "rulebook.yaml").read_text(encoding="utf-8"))
    out = {"default": {"file": "rules/global/rulebook.yaml", "rules": len(g.get("rules", [])), "version": g.get("version"),
                       "note": "The default rulebook for every client. Imports never change it."}, "clients": []}
    for f in sorted(CLIENTS_DIR.glob("*.yaml")):
        if ".bak-" in f.name:
            continue
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        out["clients"].append({"id": d.get("client_id", f.stem), "file": str(f.relative_to(ROOT)), "rules": len(d.get("rules", [])),
                               "overrides": len(d.get("overrides", [])), "disables": len(d.get("disables", [])),
                               "placeholders": d.get("placeholders", {}), "source": d.get("source")})
    return out
