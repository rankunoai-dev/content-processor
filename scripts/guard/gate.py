"""The gate every change passes: rules, build pipeline, reviewer agents.

python -m scripts.guard.gate check     everything, on the last commit, without pushing
python -m scripts.guard.gate push      called by .githooks/pre-push
python -m scripts.guard.gate commit    called by .githooks/pre-commit
python -m scripts.guard.gate policy    the rules only (GitHub)
python -m scripts.guard.gate review    the reviewer agents only (GitHub)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from scripts.guard.git import clean_env, git, git_ok
from scripts.guard.policy import BLOCK, OWNER, check_changes, check_history
from scripts.guard.reviewers import Review, ReviewError, review

__all__ = ["main"]

MAIN = "refs/heads/main"
TRUSTED = "origin/main"
_ZERO = "0" * 40
PY = sys.executable
FAST = {
    "Format": [PY, "-m", "ruff", "format", "--check", "."],
    "Lint": [PY, "-m", "ruff", "check", "."],
}
TYPES = [
    *(PY, "-m", "mypy", "--strict", "--explicit-package-bases"),
    *("src", "fixtures", "scripts/guard"),
]
WORKERS = min(8, os.cpu_count() or 4)
"""More are slower: each starts a browser, and good tests run out of time."""
TESTS = [
    *(PY, "-m", "pytest", "-n", str(WORKERS)),
    *("--cov=src", "--cov-report=", "--cov-fail-under=0"),  # COVERAGE judges it afterwards
]
FAILED_TESTS = [PY, "-m", "pytest", "--last-failed", "--last-failed-no-failures=none", "--no-cov"]
COVERAGE = [PY, "-m", "coverage", "report", "--format=total"]
"""Exits with an error under the floor in pyproject.toml."""
WEBUI_FIRST = (
    ["npm", "ci", "--prefer-offline", "--no-audit", "--no-fund"],
    ["npx", "tsc", "-b"],
)
WEBUI_THEN = (["npx", "vitest", "run"], ["npx", "vite", "build"])
"""After the Python tests: together they are so slow that good tests run out of time."""


def say(text: str = "") -> None:
    """Print at once, also when the console cannot show a character."""
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, "replace").decode(encoding), flush=True)


# ---- what already passed


class Passed:
    """Remembers what passed, so pushing the same content again does not repeat the work."""

    def __init__(self, repo: Path) -> None:
        """Open the record kept inside .git."""
        common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
        self.path = Path(common) / "guard" / "passed.json"
        try:
            self.keys: list[str] = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.keys = []

    def add(self, key: str) -> None:
        """Remember one pass."""
        self.keys = [*self.keys[-199:], key]
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self.keys), encoding="utf-8")


def _key(repo: Path, kind: str, *refs: str) -> str:
    """The content of some commits, and of the guard that judged them."""
    trees = [git(repo, "rev-parse", f"{ref}^{{tree}}").strip() for ref in refs]
    guard = [
        git_ok(repo, "rev-parse", f"{ref}:{path}") or ""
        for ref in (TRUSTED, refs[-1])
        for path in ("scripts/guard", ".claude/agents")
    ]
    text = " ".join([kind, PY, *trees, *guard])
    return hashlib.sha256(text.encode()).hexdigest()


# ---- the parts


@contextmanager
def checkout(repo: Path, commit: str) -> Iterator[Path]:
    """A clean copy of exactly what is being pushed, in `repo` under an empty folder.

    Files that were never committed cannot make a broken push look fine, or a good one fail.
    """
    desk = Path(tempfile.mkdtemp(prefix="guard-"))
    tree = desk / "repo"
    try:
        # links become plain text: one could lead a reviewer out of its folder
        options = ("-c", "core.longpaths=true", "-c", "core.symlinks=false")
        git(repo, *options, "worktree", "add", "--detach", str(tree), commit)
        yield desk
    finally:
        # only this one: a general prune also forgets worktrees on a disk that is not connected
        git_ok(repo, "-c", "core.longpaths=true", "worktree", "remove", "--force", str(tree))
        shutil.rmtree(desk, onerror=_writable)


def _writable(func: Callable[..., object], path: str, _exc: object) -> None:
    """Windows will not delete a read-only file."""
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass  # a file still in use: the temporary folder is cleaned by Windows later


def _run(name: str, command: list[str], cwd: Path) -> bool:
    return _exit_code(name, command, cwd) == 0


def _exit_code(name: str, command: list[str], cwd: Path) -> int:
    started = time.monotonic()
    program = shutil.which(command[0]) or command[0]
    done = subprocess.run(
        [program, *command[1:]],
        cwd=cwd,
        env=clean_env() | {"PYTHONUTF8": "1", "CI": "1"},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    passed = done.returncode == 0
    took = f"{time.monotonic() - started:.0f} s"
    tail = "" if passed else "\n" + "\n".join(done.stdout.strip().splitlines()[-40:])
    say(f"  {'PASS' if passed else 'FAIL'}  {name} ({took}){tail}")
    return done.returncode


def rules(repo: Path, base: str, head: str, *, strict: bool = False) -> bool:
    """Check the rules. `strict` (GitHub) also fails on what needs the owner."""
    problems = check_changes(repo, base, head)
    if not any(p.level == BLOCK for p in problems):
        problems += check_history(repo, base, head)
    for level in (BLOCK, OWNER):
        for p in problems:
            if p.level == level:
                say(f"  {'FAIL' if level == BLOCK else 'OWNER'}  {p.path}: {p.message}")
    owner = any(p.level == OWNER for p in problems)
    blocked = any(p.level == BLOCK for p in problems) or (strict and owner)
    if owner:
        say("  OWNER lines can only be let into main by the repository owner.")
    if not blocked:
        say("  PASS  Rules")
    return not blocked


def build(tree: Path, *, webui: bool) -> bool:
    """The same checks as .github/workflows/ci.yml."""
    quick = [_run(name, command, tree) for name, command in FAST.items()]
    if not all(quick):
        return False
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(_run, "Types", TYPES, tree), pool.submit(_tests, tree)]
        if webui:
            jobs.append(pool.submit(_webui, tree, WEBUI_FIRST))
    passed = all(job.result() for job in jobs)
    return passed and (not webui or _webui(tree, WEBUI_THEN))


def _tests(tree: Path) -> bool:
    """All tests; the ones that failed get a second try alone.

    On a busy computer a browser test can run out of time. A broken one fails twice.
    """
    code = _exit_code("Tests", TESTS, tree)
    # 1: all tests ran and some failed. Anything else: the run broke off, so a retry proves nothing
    passed = code == 0 or (code == 1 and _run("Failed tests again, alone", FAILED_TESTS, tree))
    return passed and _run("Test coverage", COVERAGE, tree)


def _webui(tree: Path, commands: tuple[list[str], ...]) -> bool:
    return all(_run(f"Web app: {' '.join(c[:2])}", c, tree / "webui") for c in commands)


def show_review(found: Review) -> bool:
    """Print the findings; True when none stops the push."""
    for f in found.findings:
        where = f"{f.file}:{f.line}"
        if f.dismissed:
            say(f"  note  {where} {f.title} (checked again, not a problem: {f.dismissed})")
            continue
        say(f"  {'FAIL' if f.severity == 'blocker' else 'WARN'}  {where} {f.title}")
        say(f"        {f.why}\n        Fix: {f.fix}   [{f.reviewer}]")
    if not found.blockers:
        say(f"  PASS  Reviewer agents ({len(found.summaries)})")
    return not found.blockers


def _review(repo: Path, base: str, head: str, trusted: str, desk: Path) -> bool:
    try:
        return show_review(review(repo, base, head, trusted, desk))
    except (ReviewError, OSError) as exc:
        say(f"  FAIL  Reviewer agents: {exc}")
        return False


def full(repo: Path, head: str) -> bool:
    """Everything, on one commit, against the main branch on GitHub."""
    head = git(repo, "rev-parse", f"{head}^{{commit}}").strip()
    base = (git_ok(repo, "merge-base", TRUSTED, head) or "").strip()
    if not base:
        say(f"  FAIL  No common history with {TRUSTED}: run `git fetch origin` first.")
        return False
    if base == head:
        say("  Nothing new compared with main.")
        return True
    say("Rules")
    if not rules(repo, base, head):
        return False
    passed = Passed(repo)
    build_key, review_key = _key(repo, "build", head), _key(repo, "review", base, head)
    todo_build, todo_review = build_key not in passed.keys, review_key not in passed.keys
    if not todo_build and not todo_review:
        say("  PASS  Build and reviewers (this exact content already passed)")
        return True
    webui = bool(git(repo, "diff", "--name-only", base, head, "--", "webui").strip())
    say("Build and reviewer agents (5 to 15 minutes)")
    # the reviewers only read; they get their own copy, away from the build's files
    with (
        checkout(repo, head) as desk,
        checkout(repo, head) as reading,
        ThreadPoolExecutor(1) as pool,
    ):
        reviewing = (
            pool.submit(_review, repo, base, head, TRUSTED, reading) if todo_review else None
        )
        built = build(desk / "repo", webui=webui) if todo_build else True
        reviewed = reviewing.result() if reviewing else True
    if todo_build and built:
        passed.add(build_key)
    if todo_review and reviewed:
        passed.add(review_key)
    return built and reviewed


# ---- entry points


def _is_owner(repo: Path) -> bool:
    return (git_ok(repo, "config", "--type=bool", "guard.owner") or "").strip() == "true"


def on_push(repo: Path, lines: list[str]) -> bool:
    """Judge each branch git is about to push."""
    git_ok(repo, "fetch", "--quiet", "origin", "main")  # offline: the last known main is used
    for line in lines:
        local_ref, sha, remote_ref, _remote_sha = line.split()
        if remote_ref == MAIN and (sha == _ZERO or not _is_owner(repo)):
            say("STOPPED: nobody pushes to main. Push your own branch and open a pull request:")
            say("  git switch -c feat/my-change\n  git push -u origin feat/my-change")
            return False
        if sha == _ZERO:
            continue  # deleting a branch or tag sends nothing
        say(f"\nChecking {local_ref} before it is pushed")
        if not full(repo, sha):
            return False
    return True


def on_commit(repo: Path) -> bool:
    """Judge what is staged."""
    branch = (git_ok(repo, "symbolic-ref", "--short", "HEAD") or "").strip()
    if branch == "main" and not _is_owner(repo):
        say("STOPPED: do not commit on main. Start a branch: git switch -c feat/my-change")
        return False
    # finishing a merge: what the other side (main) brings in is not this person's change
    merging = git_ok(repo, "rev-parse", "--verify", "--quiet", "MERGE_HEAD")
    base = merging.strip() if merging else "HEAD"
    blocked = [p for p in check_changes(repo, base, "") if p.level == BLOCK]
    for p in blocked:
        say(f"  FAIL  {p.path}: {p.message}")
    return not blocked


def main(argv: list[str] | None = None) -> int:
    """Run one part of the gate."""
    parser = argparse.ArgumentParser(prog="guard", description=__doc__)
    parser.add_argument("part", choices=["check", "push", "commit", "policy", "review"])
    parser.add_argument("rest", nargs="*", help="what git passes to the hook")
    parser.add_argument("--base", default=TRUSTED)
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args(argv)
    repo = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
    if args.part == "commit":
        good = on_commit(repo)
    elif args.part == "push":
        good = on_push(repo, [line for line in sys.stdin.read().splitlines() if line.strip()])
    elif args.part == "check":
        good = full(repo, args.head)
    else:
        base = git(repo, "merge-base", args.base, args.head).strip()
        if args.part == "policy":
            good = rules(repo, base, args.head, strict=True)
        elif not rules(repo, base, args.head):
            good = False  # a key or client data is not sent to the reviewers
        else:
            with checkout(repo, args.head) as desk:
                good = _review(repo, base, args.head, args.base, desk)
    say("\nGUARD: passed." if good else "\nGUARD: STOPPED. Fix the FAIL lines above, then retry.")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
