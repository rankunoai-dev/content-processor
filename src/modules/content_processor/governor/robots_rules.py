"""robots.txt read the way Google reads it (RFC 9309 and Google's documentation).

Python's `urllib.robotparser` applies the first rule that matches and does not know the
`*` and `$` wildcards, so a page Google may crawl could be reported blocked, and the
reverse. Here, as Google does:

- **Groups.** A crawler follows the one group whose user-agent is the most specific match
  for its name (case does not matter; `googlebot` also covers `Googlebot-Image` unless that
  has its own group). Groups naming the same crawler are combined. Without a match it
  follows `*`; without `*`, everything is allowed.
- **Rules.** `allow` and `disallow` paths match the start of the path and query; `*` is
  any run of characters and `$` the end of the address. The longest matching path wins;
  on a tie, `allow` wins. An empty path matches nothing.
- **Limits.** Only the first 500 KiB are read. Lines other than user-agent, allow,
  disallow, sitemap and crawl-delay are ignored (and listed). `/robots.txt` itself is
  always allowed.
- **Status of the robots.txt request** (`availability`): a 4xx other than 429 means no
  rules (crawl everything); a 5xx, a 429 or no answer means Google crawls nothing for now.

Google ignores `crawl-delay`; it is kept here because our own crawler is polite with it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Final, Literal
from urllib.parse import quote, unquote, urlsplit

__all__ = [
    "MAX_ROBOTS_BYTES",
    "RobotsMatch",
    "RobotsTxt",
    "availability",
]

MAX_ROBOTS_BYTES: Final = 500 * 1024
"""Google reads at most 500 KiB of a robots.txt file."""
_FIELDS: Final = frozenset({"user-agent", "allow", "disallow", "sitemap", "crawl-delay"})
_SAFE: Final = "/?=&;:@!$'()*+,~%-._"


_FALLBACK: Final[dict[str, str]] = {
    "googlebot-image": "googlebot",
    "googlebot-video": "googlebot",
    "googlebot-news": "googlebot",
}
"""Google's crawlers that follow Googlebot's group when they have none of their own."""


def availability(status: int | None) -> Literal["rules", "allow_all", "disallow_all"]:
    """What the answer to the robots.txt request means before any rule is read."""
    if status is None or status == 429 or status >= 500:
        return "disallow_all"
    if status >= 400:
        return "allow_all"
    return "rules"


def _normalise(text: str) -> str:
    """One spelling for paths: characters percent-encoded once, escapes in capitals."""
    return quote(unquote(text), safe=_SAFE)


def _matches(rule: str, target: str) -> bool:
    """Whether a rule path (with `*` and a closing `$`) matches the start of `target`.

    The pieces between wildcards are found in order with `str.find`, the leftmost each
    time, which is exact for `*` and takes linear time whatever the file holds (a regular
    expression with many `*` can backtrack for ever on a long address).
    """
    exact = rule.endswith("$")
    body = rule[:-1] if exact else rule
    parts = body.split("*")
    if not target.startswith(parts[0]):
        return False
    if len(parts) == 1:
        return not exact or len(target) == len(parts[0])
    pos = len(parts[0])
    for part in parts[1:-1]:
        if not part:
            continue
        found = target.find(part, pos)
        if found < 0:
            return False
        pos = found + len(part)
    last = parts[-1]
    if exact:
        return target.endswith(last) and len(target) - len(last) >= pos
    return not last or target.find(last, pos) >= 0


@dataclass(frozen=True)
class RobotsMatch:
    """The rule that decided, for one crawler and one address."""

    allowed: bool
    group: str
    """The user-agent the crawler followed ('*', a name, or '' when no group applied)."""
    rule: str
    """The deciding line, e.g. 'disallow: /private/' ('' when no rule matched)."""


@dataclass
class _Group:
    agents: list[str] = field(default_factory=list)
    rules: list[tuple[bool, str]] = field(default_factory=list)
    """(allow, path), in file order."""
    delay: float | None = None


class RobotsTxt:
    """A parsed robots.txt."""

    def __init__(self, body: str) -> None:
        """Parse the file (only its first 500 KiB, as Google does)."""
        data = body.encode("utf-8", "replace")[:MAX_ROBOTS_BYTES].decode("utf-8", "ignore")
        self.sitemaps: list[str] = []
        self.ignored: list[str] = []
        """Lines Google does not use (unknown fields, rules before any user-agent)."""
        self._groups: list[_Group] = []
        group: _Group | None = None
        last_was_agent = False
        for raw in data.lstrip("\ufeff").splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            name, sep, value = line.partition(":")
            name, value = name.strip().lower(), value.strip()
            if not sep or name not in _FIELDS:
                self.ignored.append(raw.strip())
                continue
            if name == "sitemap":
                self.sitemaps.append(value)
                continue
            if name == "user-agent":
                if group is None or not last_was_agent:
                    group = _Group()
                    self._groups.append(group)
                group.agents.append(value.split("/")[0].strip().lower())
                last_was_agent = True
                continue
            last_was_agent = False
            if group is None:
                self.ignored.append(raw.strip())
                continue
            if name == "crawl-delay":
                try:
                    delay = float(value)
                except ValueError:
                    self.ignored.append(raw.strip())
                else:
                    if math.isfinite(delay) and delay >= 0:
                        group.delay = delay
                    else:
                        self.ignored.append(raw.strip())
            else:
                group.rules.append((name == "allow", value))

    def _followed(self, agent: str, *, lenient: bool = False) -> tuple[str, list[_Group]]:
        """The groups a crawler follows: its own name, a documented fallback, else `*`.

        Names match whole (RFC 9309): `Applebot` does not govern `Applebot-Extended`.
        `lenient` (our own crawler) also obeys a group named by a part of the name
        (`Rankuno` governs `RankunoContentBot`), the longest such name first: when in doubt
        about a site owner's wishes, the crawler stays away.
        """
        token = agent.split("/")[0].strip().lower()
        names = {n for g in self._groups for n in g.agents}
        tried = [token, _FALLBACK.get(token, "")]
        if lenient:
            tried += sorted((n for n in names if n != "*" and n in token), key=len, reverse=True)
        key = next((n for n in tried if n and n in names), "*")
        groups = [g for g in self._groups if key in g.agents]
        return (key if groups else ""), groups

    def match(self, agent: str, url: str, *, lenient: bool = False) -> RobotsMatch:
        """Whether `agent` may crawl `url`, and the rule that decided (`lenient`: see _followed)."""
        parts = urlsplit(url)
        target = _normalise((parts.path or "/") + (f"?{parts.query}" if parts.query else ""))
        if target == "/robots.txt":
            return RobotsMatch(True, "", "")
        key, groups = self._followed(agent, lenient=lenient)
        best: tuple[int, bool, str] | None = None  # (length, allow, line)
        for group in groups:
            for allow, path in group.rules:
                if not path:
                    continue
                rule = _normalise(path)
                if not _matches(rule, target):
                    continue
                length = len(rule)
                if (
                    best is None
                    or length > best[0]
                    or (length == best[0] and allow and not best[1])
                ):
                    best = (length, allow, f"{'Allow' if allow else 'Disallow'}: {path}")
        if best is None:
            return RobotsMatch(True, key, "")
        return RobotsMatch(best[1], key, best[2])

    def allowed(self, agent: str, url: str, *, lenient: bool = False) -> bool:
        """Whether `agent` may crawl `url` (`lenient`: see _followed)."""
        return self.match(agent, url, lenient=lenient).allowed

    def crawl_delay(self, agent: str, *, lenient: bool = False) -> float | None:
        """The crawl-delay of the group the agent follows (Google itself ignores it)."""
        groups = self._followed(agent, lenient=lenient)[1]
        delays = [g.delay for g in groups if g.delay is not None]
        return delays[0] if delays else None
