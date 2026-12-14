"""Small git helpers. Every call drops the GIT_* variables a hook passes down."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

__all__ = ["clean_env", "git", "git_ok"]


def clean_env() -> dict[str, str]:
    """The environment without what would point git, or a test, at something real.

    GIT_* names another checkout. CP_* and the keys are this app's settings: a live database that
    the database tests would empty, or an account that would be billed. The checks on GitHub run
    without them too.
    """
    return {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "CP_", "BRIGHTDATA_", "ANTHROPIC_"))
        and not k.endswith("_API_KEY")
        and k not in {"CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"}
    }


def _staged_env() -> dict[str, str]:
    """`git commit -a` stages into a file of its own and names it in this variable."""
    index = os.environ.get("GIT_INDEX_FILE")
    return clean_env() | ({"GIT_INDEX_FILE": index} if index else {})


def _run(repo: Path, args: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
    done = subprocess.run(
        ["git", "-c", "core.quotepath=off", *args],
        cwd=repo,
        env=_staged_env() if "--cached" in args else clean_env(),
        capture_output=True,
        check=False,
    )
    # decoded here: text mode also turns a lone carriage return into a new line, which would hide
    # what follows it from the secret check
    out, err = (
        raw.decode("utf-8", "replace").replace("\r\n", "\n") for raw in (done.stdout, done.stderr)
    )
    return subprocess.CompletedProcess(done.args, done.returncode, out, err)


def git(repo: Path, *args: str) -> str:
    """Run git and return its output; a failure raises."""
    done = _run(repo, args)
    if done.returncode != 0:
        msg = f"git {' '.join(args)} failed: {done.stderr.strip()}"
        raise RuntimeError(msg)
    return done.stdout


def git_ok(repo: Path, *args: str) -> str | None:
    """Run git and return its output, or None when it fails."""
    done = _run(repo, args)
    return done.stdout if done.returncode == 0 else None
