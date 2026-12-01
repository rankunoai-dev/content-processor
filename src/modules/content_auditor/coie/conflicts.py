"""Conflict Engine — reconcile recommendations across modules before anyone sees them.

Every recommendation becomes a node. Pairs are related in one of four ways:

  duplicate      same module, same ask, same passage            → keep one (auto)
  merge          same passage, compatible asks                   → one combined comment (auto)
  dependency     a statistic and the reference it cites          → one combined change (auto)
  contradiction  different replacement text for the same passage,
                 or remove-vs-modify, or the same topic proposed
                 twice (FAQ vs new section)                      → never auto; HITL queue with
                                                                    the policy's suggested winner

Precedence, used to pick a merge's lead and a contradiction's suggested winner:
  1. a recommendation driven by a locked rule beats one driven only by overridable rules
  2. then the higher rule severity
  3. then module order (M3, M1, M2, M5, M4, M6, M7, M8)
A removal is never auto-applied over a modification: that pair is always a contradiction.

Output is a `ConflictReport` whose `resolved` list is what the deliverable renders and what
the HITL dashboard queues: merged items carry `related` ids and a `merged_from` context so
the audit trail survives; contradictions carry `status = needs_decision`.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .rules.loader import all_rules
from .models import CanonicalPageModel, JobInput, ModuleResult, Recommendation
from .module2 import tokens

Kind = Literal["duplicate", "merge", "dependency", "contradiction"]
SEV = {"blocker": 3, "major": 2, "minor": 1, "info": 0}
MODULE_ORDER = ["M3", "M1", "M2", "M5", "M4", "M6", "M7", "M8"]
REMOVAL = re.compile(r"^\s*(remove|delete|drop)\b", re.I)


class Conflict(BaseModel):
    kind: Kind
    rec_ids: list[str]
    explanation: str
    resolution: str
    auto_resolved: bool
    winner: Optional[str] = None


class ConflictReport(BaseModel):
    conflicts: list[Conflict] = Field(default_factory=list)
    resolved: list[Recommendation] = Field(default_factory=list)   # what goes forward, ordered
    needs_decision: list[str] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)


# ---------------------------------------------------------------- helpers

def _norm(s: Optional[str]) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def _overlap(a: Optional[str], b: Optional[str]) -> bool:
    a, b = _norm(a), _norm(b)
    return bool(a and b) and (a == b or a in b or b in a)


_PAGE_TOPIC: set[str] = set()      # H1 + primary keyword tokens; set per resolve() call


def _topic_overlap(a: str, b: str) -> bool:
    """Topics collide when most *distinctive* content words of the shorter one appear in the
    other. The page's own topic words ("term", "insurance") are present in nearly every
    proposal and must not count; with nothing distinctive left, require an exact match."""
    ta, tb = set(tokens(a)) - _PAGE_TOPIC, set(tokens(b)) - _PAGE_TOPIC
    if not ta or not tb:
        return bool(tokens(a)) and set(tokens(a)) == set(tokens(b))
    return len(ta & tb) / min(len(ta), len(tb)) >= 0.6


def _is_removal(rec: Recommendation) -> bool:
    return rec.context.get("action") == "remove" or bool(REMOVAL.match(rec.change_required))


def precedence(rec: Recommendation, rules: dict[str, dict]) -> tuple[int, int, int]:
    locked = any(not rules.get(r, {}).get("overridable", True) for r in rec.rule_ids)
    sev = max((SEV.get(rules.get(r, {}).get("severity", "minor"), 1) for r in rec.rule_ids), default=1)
    order = len(MODULE_ORDER) - (MODULE_ORDER.index(rec.module) if rec.module in MODULE_ORDER else len(MODULE_ORDER))
    return (1 if locked else 0, sev, order)


def relate(a: Recommendation, b: Recommendation) -> Optional[tuple[Kind, str]]:
    """How two recommendations relate, or None if they are independent."""
    ca, cb = a.context, b.context

    # statistic <-> the reference it cites (M6 <-> M7)
    if ca.get("target") == "statistic" and cb.get("target") == "reference" and cb.get("reference_index") in (ca.get("citations") or []):
        return "dependency", f"statistic {a.id} cites reference [{cb['reference_index']}] that {b.id} wants replaced; this is one change"
    if cb.get("target") == "statistic" and ca.get("target") == "reference" and ca.get("reference_index") in (cb.get("citations") or []):
        return "dependency", f"statistic {b.id} cites reference [{ca['reference_index']}] that {a.id} wants replaced; this is one change"

    # same topic proposed twice (e.g. M4 FAQ vs M5 new section) — anchors differ, topics collide
    if ca.get("topic") and cb.get("topic") and a.module != b.module and _topic_overlap(ca["topic"], cb["topic"]):
        return "contradiction", f"{a.id} and {b.id} both propose new content on “{ca['topic']}”; keep one or they will duplicate each other (SEC-002, FAQ-002)"

    # New sections / FAQs that follow the same heading are siblings, not rivals. Their only
    # possible conflict is the topic collision handled above.
    if (ca.get("action") == "add" and ca.get("target") in ("section", "faq")) or \
            (cb.get("action") == "add" and cb.get("target") in ("section", "faq")):
        return None

    # A question for the client is never folded into an internal change: different readers.
    if a.needs_client_input != b.needs_client_input:
        return None
    # Meta tags live in the table, headings in the body: coincident text is not the same passage.
    meta = {"meta_title", "meta_description"}
    if (ca.get("target") in meta) != (cb.get("target") in meta):
        return None

    if not _overlap(a.anchor, b.anchor):
        return None

    # same passage from here on
    if a.module == b.module and _norm(a.change_required) == _norm(b.change_required) \
            and _norm(a.proposed_text) == _norm(b.proposed_text):
        return "duplicate", f"{a.id} and {b.id} are the same ask on the same passage"
    if _is_removal(a) != _is_removal(b):
        remover = a.id if _is_removal(a) else b.id
        return "contradiction", f"{remover} removes the passage that the other recommendation modifies"
    if a.proposed_text and b.proposed_text and _norm(a.proposed_text) != _norm(b.proposed_text) \
            and ca.get("target", "x") == cb.get("target", "y"):
        return "contradiction", f"{a.id} and {b.id} propose different replacement text for the same passage"
    # One change per comment (§2): two asks merge only when they are the same kind of change to the
    # same passage (e.g. two edits of one header). Different kinds of change on one passage stay as
    # separate comments on the same anchor.
    if ca.get("target", "x") != cb.get("target", "y"):
        return None
    return "merge", f"{a.id} and {b.id} are the same kind of change to the same passage and can be one comment"


def _parts(rec: Recommendation, field: str) -> list[str]:
    """The flat list behind a (possibly already merged) field, so re-merging never nests."""
    stored = rec.context.get(f"_{field}")
    return list(stored) if stored else [getattr(rec, field)]


def _dedupe(items: list[str]) -> list[str]:
    """Drop exact repeats and near-repeats (one item's words almost all inside another's), so a
    merged Format never reads "Updated reference entry; Updated reference entry at the bottom…"."""
    out: list[str] = []
    for x in items:
        tx = set(tokens(x))
        dup = False
        for i, y in enumerate(out):
            ty = set(tokens(y))
            if _norm(x) == _norm(y) or (tx and ty and len(tx & ty) / min(len(tx), len(ty)) >= 0.8):
                if len(x) > len(y):                   # keep the fuller wording
                    out[i] = x
                dup = True
                break
        if not dup:
            out.append(x)
    return out


def _numbered(items: list[str]) -> str:
    """One sentence per item, numbered when there is more than one, each starting with a capital."""
    items = [x[0].upper() + x[1:] if x else x for x in items]
    if len(items) == 1:
        return items[0]
    return " ".join(f"{i}) {x.rstrip('.;')}." for i, x in enumerate(items, 1))


def _merge(a: Recommendation, b: Recommendation, rules: dict[str, dict], kind: Kind) -> Recommendation:
    lead, other = (a, b) if precedence(a, rules) >= precedence(b, rules) else (b, a)
    if kind == "dependency":                       # statistic first, its source second: that is the order of work
        stat = a if a.context.get("target") == "statistic" else b
        ref = b if stat is a else a
        lead, other = stat, ref
    asks = _dedupe(_parts(lead, "change_required") + _parts(other, "change_required"))
    fmts = _dedupe(_parts(lead, "format") + _parts(other, "format"))
    whys = _dedupe(_parts(lead, "rationale") + _parts(other, "rationale"))
    return Recommendation(
        module=lead.module,
        change_required=_numbered(asks),
        format=_numbered(fmts),
        rationale=" Also: ".join(whys),
        inspiration=lead.inspiration or other.inspiration,
        anchor=lead.anchor, audience=lead.audience if lead.audience == other.audience else "content",
        rule_ids=sorted(set(lead.rule_ids) | set(other.rule_ids)),
        proposed_text=lead.proposed_text or other.proposed_text,
        needs_client_input=lead.needs_client_input or other.needs_client_input,
        id=lead.id, status="open", related=sorted({*lead.related, *other.related, a.id, b.id} - {lead.id}),
        context={**other.context, **lead.context, "merged_from": sorted({*lead.context.get("merged_from", [lead.id]),
                                                                       *other.context.get("merged_from", [other.id])}),
                 "_change_required": asks, "_format": fmts, "_rationale": whys})


# ---------------------------------------------------------------- entry point

def resolve(results: dict[str, ModuleResult], job: JobInput, page: Optional[CanonicalPageModel] = None) -> ConflictReport:
    global _PAGE_TOPIC
    h1 = next((h.text for h in page.headers if h.level == 1), "") if page else ""
    _PAGE_TOPIC = set(tokens(h1 + " " + (job.primary_keyword or "")))
    rules = all_rules(job.client, job.uploads, job.project)
    report = ConflictReport()

    originals: dict[str, Recommendation] = {}
    for mod, res in results.items():
        for i, rec in enumerate(res.recommendations, 1):
            rec.id = rec.id or f"{mod}-{i}"
            originals[rec.id] = rec
    alive: dict[str, Recommendation] = {rid: r.model_copy(deep=True) for rid, r in originals.items()}
    PRIORITY = {"duplicate": 0, "dependency": 1, "merge": 2}

    def relations(kinds: set[str]) -> list[tuple[int, str, str, Kind, str]]:
        ids = list(alive)
        out = []
        for i, ia in enumerate(ids):
            for ib in ids[i + 1:]:
                rel = relate(alive[ia], alive[ib])
                if rel and rel[0] in kinds:
                    out.append((PRIORITY.get(rel[0], 9), ia, ib, rel[0], rel[1]))
        return sorted(out)

    # Automatic resolution, one pair at a time, highest-priority kind first: duplicates go
    # before dependencies so a duplicate is not absorbed twice; merges last.
    while True:
        auto = relations({"duplicate", "dependency", "merge"})
        if not auto:
            break
        _, ia, ib, kind, why = auto[0]
        a, b = alive[ia], alive[ib]
        if kind == "duplicate":
            winner, loser = (a, b) if precedence(a, rules) >= precedence(b, rules) else (b, a)
            originals[loser.id].status = "superseded"; originals[loser.id].related.append(winner.id)
            del alive[loser.id]
            report.conflicts.append(Conflict(kind=kind, rec_ids=[a.id, b.id], explanation=why,
                                             resolution=f"kept {winner.id}", auto_resolved=True, winner=winner.id))
        else:
            merged = _merge(a, b, rules, kind)
            for src in (a, b):
                if src.id != merged.id:
                    del alive[src.id]
                originals[src.id].status = "merged"
                if merged.id not in originals[src.id].related:
                    originals[src.id].related.append(merged.id)
            alive[merged.id] = merged
            report.conflicts.append(Conflict(kind=kind, rec_ids=[a.id, b.id], explanation=why,
                                             resolution=f"merged into {merged.id}", auto_resolved=True, winner=merged.id))

    # Contradictions among what remains: both stay, a person decides.
    for _, ia, ib, kind, why in relations({"contradiction"}):
        a, b = alive[ia], alive[ib]
        suggested = a if precedence(a, rules) >= precedence(b, rules) else b
        for rec, other in ((a, b), (b, a)):
            rec.status = "needs_decision"
            if other.id not in rec.related:
                rec.related.append(other.id)
            originals[rec.id].status = "needs_decision"
        report.conflicts.append(Conflict(kind=kind, rec_ids=[a.id, b.id], explanation=why,
                                         resolution=f"decision needed; policy suggests {suggested.id}",
                                         auto_resolved=False, winner=suggested.id))

    resolved = list(alive.values())
    resolved.sort(key=lambda r: (r.status != "needs_decision", tuple(-x for x in precedence(r, rules)), r.id or ""))
    report.resolved = resolved
    report.needs_decision = [r.id for r in resolved if r.status == "needs_decision"]
    kinds = {k: sum(1 for c in report.conflicts if c.kind == k) for k in ("duplicate", "merge", "dependency", "contradiction")}
    report.summary = {"recommendations_in": len(originals), "recommendations_out": len(resolved), **kinds,
                      "needs_decision": len(report.needs_decision)}
    return report
