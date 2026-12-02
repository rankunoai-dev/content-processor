"""Wire a rule written in plain English to a generic checker (coie/checkers.py).

    wire("Never use exclamation marks in body copy.")
    → {"status": "wired", "check": {"type": "pattern_absent", "pattern": "!", "scope": "body", "label": "exclamation marks"}}

    wire("Do not mention competitors by name.")
    → {"status": "needs_values", "check": {"type": "forbidden_terms", "terms": None, ...}, "missing": ["terms"], ...}

    wire("Keep the tone warm and confident.")
    → {"status": "judgement", "check": None, "reason": "no measurable condition found"}

Three outcomes, never a guess: `wired` (complete, validated), `needs_values` (the right checker
but the guide did not state a value — a person fills it in before confirming) and `judgement`
(nothing measurable; the rule goes to the model with the AI switch on). Used by the importer on
both paths: the model proposes a check and this module validates it, or, with the AI switch off,
this module proposes it. Conditions a plain check cannot evaluate ("unless…", "without
explaining it", "where appropriate") send the rule to judgement on purpose.
"""
from __future__ import annotations

import re
from typing import Optional

from . import checkers

NUM_WORDS = {"one": 1, "a": 1, "an": 1, "single": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty-five": 25, "thirty": 30, "forty": 40, "fifty": 50,
             "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "one hundred": 100, "two hundred": 200}
NUM = r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty(?:-five)?|thirty|forty|fifty|sixty|seventy|eighty|ninety|(?:one |two )?hundred)"
UNIT = r"(characters?|chars?|words?|sentences?|lines?)"

CONDITIONAL = re.compile(r"\b(unless|except|without (first )?(explaining|defining|checking|approval)|only (if|when|where)|where (appropriate|relevant|possible)|if (needed|necessary|possible|appropriate)|as (appropriate|needed)|in most cases|generally|wherever possible)\b", re.I)
NEGATION = re.compile(r"\b(never|do not|don't|must not|mustn't|should not|shouldn't|may not|cannot|can't|avoid|refrain from|not allowed|prohibited|banned|forbidden|no(?! (more|longer|fewer|less|greater|shorter)))\b", re.I)
QUOTED = re.compile(r"[\"“”„']([^\"“”„']{1,60})[\"“”„']")
CAP_STOP = {"Never", "Always", "Do", "Use", "The", "Avoid", "Only", "When", "All", "This", "Our", "Write", "Keep", "Every", "Each", "If", "In",
            "For", "And", "Or", "Not", "Headings", "Meta", "Statistics", "Investment", "Hong", "Kong"}

LENGTH_TARGETS = [("meta_title", re.compile(r"\b(meta ?titles?|title tags?|page titles?|seo titles?|browser titles?)\b", re.I)),
                  ("meta_description", re.compile(r"\bmeta ?descriptions?\b", re.I)),
                  ("faq_answer", re.compile(r"\bfaq answers?\b|\banswers? to (each |every |an? )?(faq|question)", re.I)),
                  ("h1", re.compile(r"\bh1s?\b(?! (or|and|,) h[2-6])", re.I)),
                  ("headers", re.compile(r"\b(headings?|headers?|sub-?headings?|h[2-6]s?)\b", re.I)),
                  ("sentence", re.compile(r"\bsentences?\b", re.I)),
                  ("paragraph", re.compile(r"\bparagraphs?\b", re.I)),
                  ("page_words", re.compile(r"\b(word count|articles?|blog posts?|pages?|pieces?|copy)\b", re.I))]
COUNT_TARGETS = [("faqs", re.compile(r"\bfaqs?\b|frequently asked questions?", re.I)),
                 ("h1", re.compile(r"\bh1s?\b", re.I)), ("h2", re.compile(r"\bh2s?\b", re.I)), ("h3", re.compile(r"\bh3s?\b", re.I)),
                 ("headings", re.compile(r"\b(headings?|headers?|sub-?headings?)\b", re.I)),
                 ("ctas", re.compile(r"\bctas?\b|calls? to action", re.I)),
                 ("external_links", re.compile(r"\b(external|outbound|third[- ]party) (links?|sources?)\b", re.I)),
                 ("links", re.compile(r"\b(hyper)?links?\b", re.I)),
                 ("images", re.compile(r"\b(images?|pictures?|photos?|graphics?)\b", re.I)),
                 ("statistics", re.compile(r"\b(statistics?|stats?|data points?)\b", re.I)),
                 ("citations", re.compile(r"\b(citations?|references?|sources?|footnotes?)\b", re.I)),
                 ("paragraphs", re.compile(r"\bparagraphs?\b", re.I))]
PUNCTUATION = {  # name in the guide → (regex, case-sensitive, label)
    "exclamation": (r"!", False, "exclamation marks"), "ampersand": (r"&", False, "ampersands"), "semicolon": (r";", False, "semicolons"),
    "em dash": (r"—", False, "em dashes"), "em-dash": (r"—", False, "em dashes"), "ellips": (r"(\.\.\.|…)", False, "ellipses"),
    "all caps": (r"\b[A-Z]{4,}\b", True, "words in all capitals"), "all capitals": (r"\b[A-Z]{4,}\b", True, "words in all capitals"),
    "block capitals": (r"\b[A-Z]{4,}\b", True, "words in all capitals"), "upper case": (r"\b[A-Z]{4,}\b", True, "words in all capitals"),
    "contraction": (r"\b\w+n't\b|\b(we|you|they|it|I|that|there|who|what)['’](re|ve|ll|d|m)\b", False, "contractions"),
    "emoji": (r"[\U0001F300-\U0001FAFF☀-➿]", False, "emoji"), "question mark": (r"\?", False, "question marks"),
    "percent sign": (r"%", False, "percent signs"), "percentage sign": (r"%", False, "percent signs"), "hashtag": (r"#\w+", False, "hashtags"),
    "bullet": (r"^[•\-–*]\s", False, "bullet characters"), "slash": (r"\w/\w", False, "slashes between words"),
}
SCOPE_HINTS = [("meta_title", re.compile(r"\b(meta ?titles?|title tags?)\b", re.I)), ("meta_description", re.compile(r"\bmeta ?descriptions?\b", re.I)),
               ("meta", re.compile(r"\bmeta (tags?|data)\b|search (listings?|results?|snippets?)", re.I)),
               ("headers", re.compile(r"\b(in|for|within) (the )?(headings?|headers?|titles?|h[1-6])\b", re.I)),
               ("h1", re.compile(r"\bin the h1\b", re.I)), ("faq", re.compile(r"\bfaqs?\b", re.I)),
               ("body", re.compile(r"\b(body (copy|text)|running text|main (copy|text)|paragraph text|prose)\b", re.I))]


def _num(tok: str) -> Optional[int]:
    tok = tok.strip().lower()
    return int(tok) if tok.isdigit() else NUM_WORDS.get(tok)


def _scope(s: str, default: str) -> str:
    for name, rx in SCOPE_HINTS:
        if rx.search(s):
            return name
    return default


def _limits(s: str) -> tuple[Optional[int], Optional[int], Optional[str]]:
    """(min, max, unit) from phrasing like 'must not exceed 60 characters', 'between 4 and 5', '160–165 characters'."""
    lo = hi = None
    unit = None
    m = re.search(r"\bbetween\s+" + NUM + r"\s+and\s+" + NUM + r"(?:\s+" + UNIT + ")?", s, re.I) or \
        re.search(r"\b" + NUM + r"\s*(?:-|–|—|to)\s*" + NUM + r"\s*" + UNIT, s, re.I) or \
        re.search(r"\b" + NUM + r"\s*(?:-|–|—|to)\s*" + NUM + r"\b(?!\s*(?:%|percent|years?))", s, re.I)
    if m:
        lo, hi = _num(m.group(1)), _num(m.group(2))
        unit = (m.group(3) if m.lastindex and m.lastindex >= 3 else None)
    if hi is None:
        m = re.search(r"\b(?:must|should|may|can|shall|will)?\s*(?:not|never|n't)?\s*(?:exceed|be (?:longer|more|greater|higher|bigger) than|go (?:over|beyond|past)|run (?:over|past|beyond)|be over)\s+" + NUM + r"(?:\s+" + UNIT + ")?", s, re.I) or \
            re.search(r"\b(?:no|not) (?:more|longer|greater) than\s+" + NUM + r"(?:\s+" + UNIT + ")?", s, re.I) or \
            re.search(r"\b(?:at most|a maximum of|maximum(?: of)?|max\.?(?: of)?|up to|under|below|within|capped at|limited to|keep(?:ing)? .{0,30} (?:to|under|below|within))\s+" + NUM + r"(?:\s+" + UNIT + ")?", s, re.I) or \
            re.search(r"\b" + NUM + r"\s+" + UNIT + r"\s+(?:or (?:fewer|less|shorter)|maximum|max\.?|at most|tops)\b", s, re.I)
        if m:
            hi = _num(m.group(1)); unit = unit or (m.group(2) if m.lastindex and m.lastindex >= 2 else None)
    if lo is None:
        m = re.search(r"\b(?:at least|a minimum of|minimum(?: of)?|min\.?(?: of)?|no (?:fewer|less|shorter) than|not (?:fewer|less) than)\s+" + NUM + r"(?:\s+" + UNIT + ")?", s, re.I) or \
            re.search(r"\b" + NUM + r"\s+" + UNIT + r"\s+(?:or (?:more|longer)|minimum|min\.?|at least)\b", s, re.I)
        if m:
            lo = _num(m.group(1)); unit = unit or (m.group(2) if m.lastindex and m.lastindex >= 2 else None)
    if lo is None and hi is None:
        m = re.search(r"\b(?:exactly|only|just)\s+" + NUM + r"\b|\b(?:a single|one)\s+(?:h1|cta|call to action|primary keyword)\b|\b" + NUM + r"\s+(?:h1|cta)s?\s+per page\b", s, re.I)
        if m:
            n = _num(m.group(1) or m.group(2) or "one") if m.lastindex else 1
            lo = hi = n if n is not None else 1
    if unit is None:
        um = re.search(r"\b" + UNIT + r"\b", s, re.I)
        unit = um.group(1) if um else None
    if unit:
        unit = {"c": "chars", "w": "words", "s": "sentences", "l": "sentences"}[unit[0].lower()]
    return lo, hi, unit


def _result(check: Optional[dict], reason: str = "", placeholder: Optional[tuple[str, str]] = None) -> dict:
    if check is None:
        return {"status": "judgement", "check": None, "missing": [], "reason": reason or "no measurable condition found", "placeholder": None}
    errors = checkers.validate_check(check)
    missing = [e.split("'")[1] for e in errors if e.startswith("missing value")]
    other = [e for e in errors if not e.startswith("missing value")]
    if other:
        return {"status": "judgement", "check": None, "missing": [], "reason": "automatic check rejected: " + "; ".join(other), "placeholder": None}
    return {"status": "needs_values" if missing else "wired", "check": check, "missing": missing, "reason": reason, "placeholder": placeholder}


def _terms_from(s: str) -> list[str]:
    terms = [t.strip() for t in QUOTED.findall(s) if t.strip()]
    if terms:
        return terms
    m = re.search(r"\b(?:such as|like|e\.g\.|for example|including)\s+(.+?)(?:[.;:]|$| without| unless| in )", s, re.I)
    if m:
        return [t.strip(" .") for t in re.split(r",\s*|\s+(?:and|or)\s+", m.group(1)) if t.strip(" .")]
    m = re.search(r"\b(?:described|referred to|labelled|labeled|called|presented|marketed)\s+as\s+(?:an? |the )?([a-z][a-z\- ]{2,30}?)(?:[.,;]|$| in | on | when )", s, re.I)
    if m:
        return [m.group(1).strip()]
    m = re.search(r"\bthe (?:word|term|phrase)s?\s+(.+?)(?:[.;]|$)", s, re.I)
    if m:
        return [t.strip(" .") for t in re.split(r",\s*|\s+(?:and|or)\s+", m.group(1)) if t.strip(" .")]
    return []


def wire(text: str) -> dict:
    s = " ".join(text.split())
    low = s.lower()
    if CONDITIONAL.search(s):
        return _result(None, "has a condition a plain check cannot evaluate (" + CONDITIONAL.search(s).group(0) + ")")
    neg = bool(NEGATION.search(s))

    # brand / acronym casing: "never as MANULIFE", "always write Manulife with a capital M", "MPF and VHIS are always upper case"
    m = re.search(r"\b(?i:never\s+(?:as|written as|spelt|spelled|in the form))\s+([A-Z][A-Z0-9&]{2,})\b", s)
    if m:
        return _result({"type": "pattern_absent", "pattern": r"\b" + re.escape(m.group(1)) + r"\b", "scope": _scope(s, "all"), "case_sensitive": True,
                        "label": f"“{m.group(1)}” in capitals"})
    if re.search(r"\bwith a capital [A-Z]\b|\b(?:always|must) (?:be )?(?:written|write|spelt|spelled|appear)s?\b.{0,30}\bcapital", s, re.I):
        nouns = [w for w in re.findall(r"\b[A-Z][a-z]{2,}\b", s) if w not in CAP_STOP]
        if nouns:
            return _result({"type": "pattern_absent", "pattern": r"(?<![A-Za-z])(?:" + "|".join(re.escape(n.lower()) for n in nouns) + r")(?![A-Za-z])",
                            "scope": _scope(s, "all"), "case_sensitive": True, "label": ", ".join(f"“{n}”" for n in nouns) + " without the capital"})
    if re.search(r"\b(?:always|must be|are|is)\s+(?:in |written in )?(?:upper ?case|all caps|capitals|block capitals)\b", low):
        acr = [w for w in re.findall(r"\b[A-Z][A-Z0-9]{1,}\b", s) if w not in CAP_STOP]
        if acr:
            forms = [f for a in acr for f in (a.lower(), a.capitalize())]
            return _result({"type": "pattern_absent", "pattern": r"\b(?:" + "|".join(re.escape(f) for f in forms) + r")\b", "scope": _scope(s, "all"),
                            "case_sensitive": True, "label": ", ".join(acr) + " not in capitals"})
    if re.search(r"\bkeep their capitals|\bproper nouns?\b|\bbrand names?\b.{0,40}\bcapital", low):
        return _result(None, "proper-noun casing: covered by the heading-case proper-noun list (HDR-001 override), no separate check needed")

    # "use X instead of Y"
    m = re.search(r"\b(?:use|write|say|prefer)\s+[\"“']([^\"”']{1,40})[\"”']\s+(?:instead of|rather than|not)\s+[\"“']([^\"”']{1,40})[\"”']", s, re.I)
    if m:
        return _result({"type": "forbidden_terms", "terms": [m.group(2)], "scope": _scope(s, "all"), "replacement_hint": m.group(1)})

    # spelling variant
    m = re.search(r"\b(british|uk|canadian|american|us|australian)\b[^.]{0,25}\bspelling", low) or re.search(r"\bspell(?:ing)?\b[^.]{0,30}\b(british|uk|canadian|american|us|australian)\b", low)
    if m:
        v = {"uk": "british", "us": "american", "australian": "british"}.get(m.group(1), m.group(1))
        return _result({"type": "spelling_variant", "variant": v, "scope": _scope(s, "all")})

    # statistics age
    if re.search(r"\b(statistic|stat|figure|data|number|research|survey|stud(y|ies))s?\b", low) and re.search(r"\byears?\b", low):
        m = re.search(r"\b(?:older than|more than|over|beyond|exceeding)\s+" + NUM + r"\s+years?", low) or re.search(r"\b(?:within|from|in|of) (?:the )?(?:last|past|previous|most recent)\s+" + NUM + r"\s+years?", low) or \
            re.search(r"\b" + NUM + r"[- ]years?[- ]old\b", low) or re.search(r"\b(?:no|not) (?:more|older) than\s+" + NUM + r"\s+years?", low)
        return _result({"type": "statistic_age", "max_years": _num(m.group(1)) if m else None})

    # reading level (body copy, not meta tags)
    if re.search(r"\breading (level|grade|age|ease)|grade[- ]level|flesch|plain (english|language)\b", low) and not re.search(r"\bmeta\b", low):
        m = re.search(r"\bgrade\s+(\d{1,2})\b|\b(\d{1,2})(?:th|st|nd|rd)[- ]grade\b|\byear\s+(\d{1,2})\b", low)
        grade = next((int(g) for g in (m.groups() if m else ()) if g), None)
        if grade is None:
            grade = 9 if re.search(r"secondary[- ]school|high[- ]school|teenager|1[3-6][- ]year[- ]old", low) else 6 if re.search(r"primary[- ]school|elementary|1[0-2][- ]year[- ]old", low) else \
                    8 if re.search(r"general public|lay (reader|audience)|non-?specialist|everyone", low) else None
        return _result({"type": "reading_level", "max_grade": grade}, "grade inferred from the audience named" if grade and not m else "")

    # heading case
    if re.search(r"\b(headings?|headers?|titles?|h[1-6])\b", low) and re.search(r"\b(sentence|title) case\b|\bcapitali[sz]e (every|each|all) word", low):
        title_case_wanted = re.search(r"\btitle case\b|capitali[sz]e (every|each|all) word", low) and not neg
        return _result({"type": "heading_case", "case": "title" if title_case_wanted else "sentence"})

    # keyword placement
    if re.search(r"\bkeywords?\b", low) and re.search(r"\b(appear|include|use|place|feature|mention|contain|sit|go)\w*\b", low):
        where = "h1" if re.search(r"\bh1\b", low) else "meta_title" if re.search(r"\b(meta ?title|title tag)\b", low) else "meta_description" if "meta description" in low else \
                "first_words" if re.search(r"\b(first|opening|introduct)", low) else None
        if where:
            chk = {"type": "keyword_position", "where": where}
            m = re.search(r"\bfirst\s+" + NUM + r"\s+words", low)
            if m and where == "first_words":
                chk["first_n_words"] = _num(m.group(1))
            return _result(chk)

    # required block / disclaimer
    m = re.search(r"\b(?:must|should|needs? to|has to|have to|always)\s+(?:include|contain|carry|have|end with|feature|show|display)\s+(?:the |a |an |our )?(?:standard |mandatory |legal |regulatory |approved |full |usual |required )*(.+?)\s*(disclaimer|block|section|notice|statement|footer|boilerplate|paragraph)\b", s, re.I)
    if m:
        name = re.sub(r"^(?:the |a |an |our )", "", m.group(1).strip(" \"“”'")).strip()
        generic = name.lower() in ("", "a", "an", "the", "standard", "legal", "mandatory", "product", "risk") or len(name) < 3
        chk = {"type": "required_block", "heading": None if generic else name}
        if re.search(r"\b(at|to) the (end|bottom|foot)\b|\bend with\b", low):
            chk["position"] = "end"
        return _result(chk)

    # link policy
    if re.search(r"\b(hyper)?links?\b|\burls?\b", low):
        if "https" in low:
            return _result({"type": "link_policy", "https_only": True})
        if neg and re.search(r"\blink(s|ing)? to\b", low):
            terms = _terms_from(s)
            return _result({"type": "link_policy", "blocked_domains": terms or None})
        lo, hi, _ = _limits(s)
        if lo is not None and re.search(r"\b(external|outbound|third[- ]party)\b", low):
            return _result({"type": "link_policy", "min_external": lo})

    # ends/starts with a given text (brand suffix on the title etc.)
    m = re.search(r"\b(must|should|always|needs? to)\s+(end|finish|close|start|begin|open)\s+with\b", s, re.I)
    if m and QUOTED.search(s):
        literal = QUOTED.search(s).group(1).strip()
        start = m.group(2).lower() in ("start", "begin", "open")
        pat = (r"^\s*" + re.escape(literal)) if start else (re.escape(literal) + r"\s*$")
        on_title = bool(re.search(r"\b(meta ?titles?|title tags?)\b", low))
        return _result({"type": "pattern_present", "pattern": pat, "scope": _scope(s, "meta_title" if on_title else "all"),
                        "label": f"“{literal}” at the {'start' if start else 'end'}"},
                       placeholder=("brand_suffix", literal) if on_title and not start else None)

    # forbidden punctuation / character classes
    for key, (pat, cs, label) in PUNCTUATION.items():
        if key in low and neg:
            chk = {"type": "pattern_absent", "pattern": pat, "scope": _scope(s, "body"), "label": label}
            if cs:
                chk["case_sensitive"] = True
            return _result(chk)

    # forbidden words / phrases
    if neg and re.search(r"\b(us(e|ing)|say(ing)?|writ(e|ing|ten)|mention\w*|describ\w*|call\w*|referr?\w*|promis\w*|claim\w*|the (words?|terms?|phrases?)|language|jargon|slang|named?)\b", low):
        terms = _terms_from(s)
        chk = {"type": "forbidden_terms", "terms": terms or None, "scope": _scope(s, "all")}
        m = re.search(r"\b(?:use|write|say|prefer)\s+[\"“']([^\"”']{1,40})[\"”']\s+instead", s, re.I)
        if m:
            chk["replacement_hint"] = m.group(1)
            chk["terms"] = [t for t in terms if t != m.group(1)] or None
        return _result(chk, "" if terms else "the guide names no specific words")

    # required words
    if not neg and re.search(r"\b(must|should|always)\s+(include|contain|use|mention|feature)\b", low) and QUOTED.search(s):
        return _result({"type": "required_terms", "terms": [t.strip() for t in QUOTED.findall(s)], "scope": _scope(s, "all")})

    # lengths and counts (needs a number)
    lo, hi, unit = _limits(s)
    if lo is not None or hi is not None:
        found = sorted(((rx.search(s).start(), name) for name, rx in LENGTH_TARGETS if rx.search(s)), key=lambda t: t[0])
        for _, name in found:                                     # the subject is the earliest mention, not the unit word
            if unit or name in ("meta_title", "meta_description"):
                chk = {"type": "length_range", "target": name, "unit": unit or "chars"}
                if lo is not None:
                    chk["min"] = lo
                if hi is not None:
                    chk["max"] = hi
                return _result(chk)
        for name, rx in COUNT_TARGETS:
            if rx.search(s) and not unit:
                chk = {"type": "count_range", "what": name}
                if lo is not None:
                    chk["min"] = lo
                if hi is not None:
                    chk["max"] = hi
                return _result(chk)
        if unit == "words" and re.search(r"\b(long|length|minimum|at least|word count)\b", low):
            chk = {"type": "length_range", "target": "page_words", "unit": "words"}
            if lo is not None:
                chk["min"] = lo
            if hi is not None:
                chk["max"] = hi
            return _result(chk)

    return _result(None)


SPLIT = re.compile(r";\s+|,?\s+and\s+(?=(?:it |they |which |this )?(?:must|should|never|do not|don't|may not|cannot|is|are)\b)", re.I)
VERB_START = re.compile(r"^(must|should|never|do not|don't|may not|cannot|is|are|always|avoid)\b", re.I)
PRONOUN = re.compile(r"^(it|they|which|this)\s+(?=(?:must|should|never|do not|don't|may not|cannot|is|are)\b)", re.I)


def split_clauses(sentence: str) -> list[str]:
    """'Meta titles must end with X and must not exceed 60 characters.' → two sentences, the
    subject carried into the second. One clause per rule keeps one check per rule."""
    parts = [p.strip() for p in SPLIT.split(sentence) if p and p.strip()]
    if len(parts) < 2:
        return [sentence]
    first = parts[0]
    m = re.search(r"\b(must|should|never|do not|don't|may not|cannot|always|avoid|is|are)\b", first, re.I)
    subject = first[: m.start()].strip() if m and 0 < m.start() < 60 else ""
    out = [first.rstrip(".") + "."]
    for p in parts[1:]:
        p = PRONOUN.sub("", p)
        if VERB_START.match(p) and subject:
            p = f"{subject} {p}"
        out.append(p[0].upper() + p[1:].rstrip(".") + ".")
    return out
