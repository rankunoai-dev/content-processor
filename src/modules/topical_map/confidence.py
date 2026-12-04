"""How sure the theme list is: the same question asked again from other data.

Two fresh theme lists are made, each from a different half of the searches and without
seeing the first list. A sample of searches is sorted into all of them. A theme that comes
back (its searches stay together, apart from the others) is certain; one that is split or
merged each time is a matter of choice. A keyword list that the team had grouped itself is a
third, human, opinion.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Final

from src.modules.topical_map.claude import ClaudeError, JsonClaude
from src.modules.topical_map.models import Confidence, ThemeList
from src.modules.topical_map.organise import NOT_RELEVANT, Group, label_batch, suggest_themes

__all__ = ["matched", "theme_confidence"]

RUNS: Final = 2
SAMPLE: Final = 450
BATCH: Final = 150


def matched(
    ours: Sequence[str], theirs: Sequence[str]
) -> tuple[float, dict[str, float], dict[str, str]]:
    """(share sorted alike, the share per theme, the other group most of it went to).

    Each of our themes is paired with one of theirs, the biggest overlap first, so a list
    with everything in one group cannot score well.
    """
    pairs = Counter(zip(ours, theirs, strict=True))
    partner: dict[str, str] = {}
    taken: set[str] = set()
    sizes = Counter(theirs)
    size = Counter(ours)
    # the closest pairs first: shared searches against all searches of both
    closest = sorted(pairs, key=lambda p: -pairs[p] / (size[p[0]] + sizes[p[1]] - pairs[p]))
    for a, b in closest:
        if a not in partner and b not in taken:
            partner[a] = b
            taken.add(b)
    share = {a: pairs[a, partner[a]] / n if a in partner else 0.0 for a, n in size.items()}
    total = sum(pairs[a, b] for a, b in partner.items())
    most: dict[str, str] = {}
    for (a, b), _n in pairs.most_common():
        most.setdefault(a, b)
    return (total / len(ours) if ours else 0.0), share, most


def theme_confidence(
    groups: Sequence[Group],
    themes: ThemeList,
    business: str,
    offerings: Sequence[str],
    suites: Sequence[str],
    claude: JsonClaude | None,
    theme_model: str,
    label_model: str,
    earlier: Confidence | None,
    notes: list[str],
) -> Confidence:
    """Every check that the project's data allows."""
    out = Confidence()
    placed = [g for g in groups if g.theme_id and g.theme_id != NOT_RELEVANT]
    judged = [g.agreed for g in placed if g.agreed is not None]
    if judged:
        out.local_agreement = round(sum(judged) / len(judged), 3)
    team = [(g, k.team_group) for g in placed for k in g.members[:1] if k.team_group]
    if len(team) >= 50:
        # the team's groups are finer: each is asked whether our themes keep it together
        by_group: dict[str, Counter[str]] = defaultdict(Counter)
        for g, name in team:
            by_group[name][g.theme_id] += 1
        together = sum(c.most_common(1)[0][1] for c in by_group.values())
        out.team_agreement = round(together / len(team), 3)
        out.team_keywords, out.team_groups = len(team), len(by_group)
    if earlier is not None and earlier.reruns:  # same themes as last time: same answer
        out.reruns = earlier.reruns
        out.rerun_agreement = earlier.rerun_agreement
        out.themes, out.moved = earlier.themes, earlier.moved
        return out
    if claude is None or len(placed) < 60:
        return out
    each = SAMPLE // max(1, len(themes.themes))  # the same number from every theme
    taken: Counter[str] = Counter()
    sample: list[Group] = []
    for g in placed:
        if not g.head.brand and taken[g.theme_id] < each:
            taken[g.theme_id] += 1
            sample.append(g)
    names = {t.theme_id: t.name for t in themes.themes}
    shares: dict[str, list[float]] = defaultdict(list)
    moved: dict[str, list[str]] = defaultdict(list)
    for run in range(RUNS):
        try:
            other = suggest_themes(
                groups[run::RUNS], business, offerings, claude, theme_model, None, suites
            )
            batches = [list(enumerate(sample))[i : i + BATCH] for i in range(0, len(sample), BATCH)]
            found: dict[int, tuple[str, str]] = {}
            with ThreadPoolExecutor(max_workers=3) as pool:
                for part in pool.map(
                    lambda b: label_batch(b, other, business, claude, label_model),  # noqa: B023
                    batches,
                ):
                    found.update(part)
        except ClaudeError as exc:
            notes.append(f"A check of the number of themes was not run: {exc}")
            break
        rows = [(sample[i].theme_id, t) for i, (t, _why) in found.items()]
        alike, share, most = matched([a for a, _ in rows], [b for _, b in rows])
        out.reruns.append(len(other.themes))
        out.rerun_agreement.append(round(alike, 3))
        theirs = {t.theme_id: t.name for t in other.themes}
        for a, value in share.items():
            shares[a].append(value)
            if value < 0.5 and most.get(a) in theirs:
                moved[a].append(theirs[most[a]])
    out.themes = {a: round(sum(v) / len(v), 2) for a, v in shares.items() if a in names}
    out.moved = {a: ", ".join(dict.fromkeys(v)) for a, v in moved.items() if a in names}
    return out
