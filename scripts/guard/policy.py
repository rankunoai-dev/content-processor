"""The rules a change must keep, checked by plain code (no AI, a second or two).

BLOCK  the change cannot be pushed.
OWNER  it can be pushed to a branch, but the check on GitHub fails, so only the repository
       owner can let it into main.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from scripts.guard.git import git, git_ok

__all__ = ["BLOCK", "OWNER", "Change", "Problem", "check_changes", "check_history", "read_changes"]

BLOCK, OWNER = "BLOCK", "OWNER"
MAX_BYTES = 5 * 1024 * 1024
MAX_DELETED_FILES = 15
"""More deleted files than this in one change needs the owner."""
GUTTED_MIN_LINES, GUTTED_SHARE = 150, 0.7
"""A file this long that loses this share of its lines was probably overwritten by mistake."""

PROTECTED = (
    ".github/",
    ".githooks/",
    ".claude/",
    ".gitattributes",
    ".gitignore",
    "scripts/guard/",
    "scripts/bootstrap.ps1",
    "scripts/verify.ps1",
    "tests/guard/",
    "constraints.txt",
    "pyproject.toml",
    "CLAUDE.md",
    "AGENTS.md",
    "Dockerfile",
    "deploy/",
)
"""The guard itself, the build and the deployment: only the owner changes these."""

_DATA = {
    *(".xlsx", ".xls", ".csv", ".tsv", ".jsonl", ".parquet", ".zip"),
    *(".db", ".sqlite", ".sqlite3", ".dump", ".bak"),
}
_DATA_OK = ("fixtures/", "tests/")
_TEXT = {
    *(".py", ".ts", ".tsx", ".js", ".json", ".md", ".txt", ".yml", ".yaml", ".toml", ".html"),
    *(".css", ".sql", ".sh", ".ps1", ".ini", ".cfg", ".env", ".example", ".csv", ".xml"),
}
_PRIVATE = re.compile(
    r"(^|/)(\.env(\.(?!example$).+)?|id_(rsa|ed25519|ecdsa)|credentials.*\.json|.*-sa\.json|"
    r"service[-_]account.*\.json|.*\.(pem|key|p12|pfx|keystore))$",
    re.I,
)
_RUNTIME = re.compile(
    r"^(app_data|evidence|evidence_store|knowledge_store|url_history|model_cache|exports|"
    r"outputs|logs|spend|scratch|content-auditor)/"
)
_GENERIC = "password or key"
_SECRETS = {
    "private key": re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY"),
    "Anthropic key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    "OpenAI or OpenRouter key": re.compile(r"\bsk-(?:or-|proj-)?[A-Za-z0-9_-]{32,}"),
    "AWS key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "password in an address": re.compile(
        r"\b[a-z][a-z0-9+]*://[^\s:/@'\"{}$<]+:[^\s@'\"{}$<]{6,}@"
    ),
    _GENERIC: re.compile(
        r"(?i)\b\w*(?:password|passwd|secret|api_?key|vault_?key|(?:api|access|auth)_?token)\w*[\"']?"
        r"(?:\s*:\s*[\w.\[\] |]+(?==))?\s*[:=]\s*[\"']([^\"'\s{}$<>]{12,})[\"']"
    ),
}
_UNQUOTED = re.compile(
    r"^\s*(?:export\s+)?\w*(?:KEY|TOKEN|PASSWORD|SECRET)\s*=\s*([^\s\"'#{}$<>]{12,})"
)
"""NAME=value as settings files have it; only looked for where that is not ordinary code."""
_SETTINGS = re.compile(r"(^|/)\.env[^/]*$|\.(md|txt|ya?ml|toml|ini|cfg|sh|ps1)$")
_DUMMY = re.compile(
    r"(?i)example|dummy|placeholder|changeme|your[-_]|xxxx|\*\*\*|test|fake|ci_only|localhost|"
    r"127\.0\.0\.1|cp:cp@"
)
_CONFLICT = re.compile(r"^(<{7} |>{7} |\|{7} )")


@dataclass(frozen=True, slots=True)
class Change:
    """One changed file."""

    status: str
    """A added, M changed, D deleted, T type changed (renames are read as D + A)."""
    path: str
    mode: str
    blob: str
    added: int
    removed: int
    text: bool = True
    """False when git sees a binary file, whose lines nobody can check."""


@dataclass(frozen=True, slots=True)
class Problem:
    """One broken rule."""

    level: str
    path: str
    message: str


def read_changes(repo: Path, base: str, head: str) -> list[Change]:
    """The files that differ between two commits ("" as head: what is staged)."""
    span = [base, head] if head else ["--cached", base]
    counts: dict[str, tuple[int, int]] = {}
    for row in git(repo, "diff", "--numstat", "--no-renames", "-z", *span).split("\0"):
        if row:
            plus, minus, path = row.split("\t", 2)
            counts[path] = (int(plus), int(minus)) if plus != "-" else (-1, 0)
    out: list[Change] = []
    raw = git(repo, "diff", "--raw", "--no-renames", "--no-abbrev", "-z", *span).split("\0")
    for head_row, path in zip(raw[::2], raw[1::2], strict=False):
        _old, mode, _blob_old, blob, status = head_row.lstrip(":").split(" ")
        plus_n, minus_n = counts.get(path, (0, 0))
        out.append(Change(status[0], path, mode, blob, max(plus_n, 0), minus_n, plus_n >= 0))
    return out


def _added_lines(repo: Path, base: str, head: str) -> Iterator[tuple[str, int, str]]:
    """(path, line number, text) of every added line."""
    span = [base, head] if head else ["--cached", base]
    path, number = "", 0
    in_hunk = False
    text = git(repo, "diff", "--unified=0", "--no-renames", "--no-color", "--no-ext-diff", *span)
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
        elif line.startswith("+++ ") and not in_hunk:
            path = line[4:].strip('"').removeprefix("b/").rstrip("\t")
        elif line.startswith("@@"):
            in_hunk = True
            found = re.search(r"\+(\d+)", line)
            number = int(found[1]) if found else 0
        elif in_hunk and line.startswith("+"):
            yield path, number, line[1:]
            number += 1


def _file_problems(repo: Path, base: str, change: Change) -> Iterator[Problem]:
    path = change.path
    if any(path == p or (p.endswith("/") and path.startswith(p)) for p in PROTECTED):
        yield Problem(OWNER, path, "part of the guard, the build or the deployment")
    if change.status == "D":
        return
    if _PRIVATE.search(path):
        yield Problem(BLOCK, path, "looks like a file of passwords or keys; never commit it")
    if _RUNTIME.match(path):
        yield Problem(BLOCK, path, "is scraped or runtime data; it never belongs in git")
    if change.mode == "120000":
        yield Problem(BLOCK, path, "is a symbolic link; commit the real file")
    if change.mode == "160000":
        yield Problem(BLOCK, path, "is another git repository inside this one")
    if (
        change.status == "A"
        and PurePosixPath(path).suffix.lower() in _DATA
        and not path.startswith(_DATA_OK)
    ):
        yield Problem(
            BLOCK, path, "is a data file (client data does not go in git); a made-up test sample "
            "belongs in fixtures/ or tests/",
        )  # fmt: skip
    if not change.text and PurePosixPath(path).suffix.lower() in _TEXT:
        yield Problem(BLOCK, path, "cannot be read as text; save it as UTF-8")
    size = git_ok(repo, "cat-file", "-s", change.blob)
    if size and int(size) > MAX_BYTES:
        yield Problem(BLOCK, path, f"is {int(size) / 1048576:.1f} MB; the limit is 5 MB")
    if change.status == "M" and change.removed >= GUTTED_MIN_LINES:
        before = (git_ok(repo, "show", f"{base}:{path}") or "").count("\n")
        if change.removed - change.added >= before * GUTTED_SHARE:
            yield Problem(
                OWNER, path, f"lost {change.removed - change.added} of its {before} lines: was it "
                "overwritten by mistake?",
            )  # fmt: skip


def _coverage_floor(repo: Path, ref: str) -> int:
    text = git_ok(repo, "show", f"{ref}:pyproject.toml") or ""
    found = re.search(r"^fail_under\s*=\s*(\d+)", text, re.M)
    return int(found[1]) if found else 0


def check_changes(repo: Path, base: str, head: str) -> list[Problem]:
    """Every broken rule of the change from `base` to `head` ("": what is staged)."""
    changes = read_changes(repo, base, head)
    problems = [p for c in changes for p in _file_problems(repo, base, c)]
    gone = [c.path for c in changes if c.status == "D"]
    if len(gone) > MAX_DELETED_FILES:
        shown = ", ".join(gone[:5])
        problems.append(Problem(OWNER, shown, f"{len(gone)} files are deleted in one change"))
    if head and _coverage_floor(repo, head) < _coverage_floor(repo, base):
        problems.append(Problem(BLOCK, "pyproject.toml", "the test coverage floor was lowered"))
    for path, number, line in _added_lines(repo, base, head):
        if _CONFLICT.match(line):
            problems.append(Problem(BLOCK, f"{path}:{number}", "an unresolved merge conflict"))
        problems += _secret(path, number, line)
    return problems


def _secret(path: str, number: int, line: str) -> list[Problem]:
    unquoted = _UNQUOTED.match(line) if _SETTINGS.search(path) else None
    if unquoted and not _DUMMY.search(unquoted[1]):
        return [Problem(BLOCK, f"{path}:{number}", f"looks like a real {_GENERIC}")]
    for name, pattern in _SECRETS.items():
        if name == _GENERIC and path.startswith(_DATA_OK):
            continue  # tests are full of made-up passwords
        for found in pattern.finditer(line):
            # only the value decides, not a name such as latest_api_key; it is never printed
            if not _DUMMY.search(found[1] if name == _GENERIC else found[0]):
                return [Problem(BLOCK, f"{path}:{number}", f"looks like a real {name}")]
    return []


def _sent(repo: Path, before: str, commit: str) -> list[Problem]:
    found = [
        p
        for c in read_changes(repo, before, commit)
        for p in _file_problems(repo, before, c)
        if p.level == BLOCK
    ]
    for path, number, line in _added_lines(repo, before, commit):
        found += _secret(path, number, line)
    return found


def check_history(repo: Path, base: str, head: str) -> list[Problem]:
    """What a single commit added and a later one removed: a push still sends it."""
    problems: list[Problem] = []
    for row in git(repo, "rev-list", "--parents", f"{base}..{head}").splitlines():
        commit, *parents = row.split()
        if not parents:
            problems.append(Problem(BLOCK, commit[:9], "does not start from main"))
            continue
        # a merge brings in what its other sides had; only what none of them had is its own
        each = [_sent(repo, parent, commit) for parent in parents]
        found = [p for p in each[0] if all(p in others for others in each[1:])]
        problems += [
            Problem(BLOCK, p.path, f"{p.message} (in commit {commit[:9]}; take it out of the "
                    "history, deleting it in a later commit is not enough)")
            for p in found
        ]  # fmt: skip
    return problems
