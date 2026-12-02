"""Small text helpers shared by the document readers and the style-guide importer."""
from __future__ import annotations

import re

FUNCTION_WORD_END = re.compile(r"\b(and|or|of|the|a|an|to|in|with|for|by|as|at|on|from|that|which)$", re.I)


def looks_like_heading(line: str, nxt: str = "", max_words: int = 10) -> bool:
    """Short, starts with a capital, no sentence punctuation at the end, does not end in a
    function word, and the next line (if any) starts a new sentence."""
    ln = line.strip()
    if not ln or len(ln.split()) > max_words or ln[:1].islower() or ln[:1].isdigit() and "." not in ln[:3]:
        return False
    if re.search(r"[.!?:;,]$", ln) and not ln.endswith("?"):
        return False
    if FUNCTION_WORD_END.search(ln):
        return False
    return not nxt or nxt.strip()[:1].isupper() or nxt.strip()[:1] in "[\"'“"


def rejoin_wrapped_lines(text: str) -> str:
    """PDF text wraps mid-sentence. Join a line to the next unless it ends a sentence, is
    blank, or looks like a heading."""
    lines = text.split("\n")
    out: list[str] = []
    for i, raw in enumerate(lines):
        ln = raw.strip()
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if not ln:
            out.append("\n"); continue
        ends_sentence = bool(re.search(r"[.!?:;]$", ln))
        out.append(ln + ("\n" if ends_sentence or looks_like_heading(ln, nxt, 7) or not nxt else " "))
    return "".join(out)
