"""Small git helpers. Every call drops the GIT_* variables a hook passes down."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

__all__ = ["clean_env", "git", "git_ok"]


def clean_env() -> dict[str, str]:
    """The environment without the variables that would point git at another checkout."""
    drop = {"CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"}
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in drop}


def _run(repo: Path, args: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=off", *args],
        cwd=repo,
        env=clean_env(),
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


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
