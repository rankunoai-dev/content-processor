"""The local side of grouping ($0): variants, text vectors, and learning from labels.

Tested on two hand-made keyword maps (RFC 0010, section 5): learning from 10% labelled
keywords gave the analysts' top-level group 91% of the time on one and 79% on the other;
matching by meaning to theme names alone gave 35-68%.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any, Final

from src.modules.content_processor.knowledge.numeric import np

__all__ = ["Learner", "group_key", "stems", "text_vectors"]

Embed = Callable[[list[str]], Sequence[Sequence[float]] | None]
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_SMALL: Final = frozenset(
    ("a", "an", "the", "of", "for", "to", "in", "on", "at", "by")
    + ("and", "or", "is", "are", "do", "does", "with", "from", "your", "my")
)
_VOCABULARY: Final = 2000
_RIDGE: Final = 0.3


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def stems(text: str) -> list[str]:
    """The words that carry meaning, singular."""
    return [w for w in map(_stem, _WORD.findall(text.casefold())) if w not in _SMALL]


def group_key(keyword: str) -> str:
    """The same for plurals, word order and small words ("rfps software" = "software for rfp")."""
    words = [_stem(w) for w in _WORD.findall(keyword.casefold())]
    kept = [w for w in words if w not in _SMALL] or words
    return " ".join(sorted(kept))


def text_vectors(texts: Sequence[str], embed: Embed | None) -> Any:
    """Unit rows: words and word pairs, plus meaning when a model is available."""
    tokens: list[list[str]] = []
    for text in texts:
        words = [_stem(w) for w in _WORD.findall(text.casefold())]
        tokens.append([*words, *(f"{a} {b}" for a, b in zip(words, words[1:], strict=False))])
    counts = Counter(t for row in tokens for t in set(row))
    kept = sorted(t for t, c in counts.most_common(_VOCABULARY) if c >= 2)
    index = {t: i for i, t in enumerate(kept)}
    matrix = np.zeros((len(texts), max(1, len(kept))), dtype=np.float32)
    for i, row in enumerate(tokens):
        for t in row:
            j = index.get(t)
            if j is not None:
                matrix[i, j] = math.log(1 + len(texts) / counts[t])
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    matrix /= np.where(norms == 0, 1, norms)
    found = embed(list(texts)) if embed is not None and texts else None
    if found is None:
        return matrix
    meaning = np.asarray(found, dtype=np.float32)
    meaning = meaning[:, np.any(meaning != 0, axis=0)]  # stored vectors are padded with zeros
    return np.hstack([matrix, meaning * 0.8])


class Learner:
    """Learns groups from labelled rows (ridge regression); deterministic."""

    def __init__(self, vectors: Any, labels: Sequence[str | None]) -> None:
        """`labels`: the group of each row, None where it is not known."""
        self.vectors = vectors
        known = [i for i, x in enumerate(labels) if x is not None]
        self.groups = sorted({str(labels[i]) for i in known})
        column = {g: j for j, g in enumerate(self.groups)}
        rows = vectors[known]
        wanted = np.zeros((len(known), len(self.groups)), dtype=np.float32)
        for k, i in enumerate(known):
            wanted[k, column[str(labels[i])]] = 1.0
        size = rows.shape[1]
        gram = rows.T @ rows + _RIDGE * np.eye(size, dtype=np.float32)
        self._known = known
        self._inverse_rows = np.linalg.solve(gram, rows.T)  # kept to leave each row out
        self.weights = self._inverse_rows @ wanted
        self._wanted = wanted

    def scores(self) -> Any:
        """Every row's score per group; a labelled row is scored as if it was never seen."""
        out = self.vectors @ self.weights
        rows = self.vectors[self._known]
        own = np.einsum("ij,ji->i", rows, self._inverse_rows)
        left_out = np.clip(1.0 - own, 1e-3, None)[:, None]
        out[self._known] = (out[self._known] - own[:, None] * self._wanted) / left_out
        return out

    def guesses(self) -> list[tuple[str, float]]:
        """(group, margin over the next one) for every row."""
        scores = self.scores()
        best = scores.argmax(axis=1)
        if scores.shape[1] == 1:
            return [(self.groups[0], 1.0)] * len(scores)
        top = np.sort(scores, axis=1)
        return [(self.groups[int(b)], float(t[-1] - t[-2])) for b, t in zip(best, top, strict=True)]
