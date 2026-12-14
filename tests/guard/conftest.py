"""A small git repository with a main branch, its copy on a "server", and a work branch."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from scripts.guard.git import clean_env


class Repo:
    """A repository a test can commit to."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def git(self, *args: str) -> str:
        done = subprocess.run(  # noqa: S603 - only git, on a temporary folder
            ["git", *args],  # noqa: S607
            cwd=self.path,
            env=clean_env(),
            capture_output=True,
            text=True,
            check=True,
        )
        return done.stdout.strip()

    def commit(self, files: dict[str, str | None]) -> str:
        """Write (or delete: None) some files, commit them and return the commit id."""
        for name, text in files.items():
            path = self.path / name
            if text is None:
                path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        self.git("add", "-A", "-f")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    path = tmp_path / "work"
    path.mkdir()
    made = Repo(path)
    made.git("init", "-q", "-b", "main")
    for key, value in {
        "user.name": "Test",
        "user.email": "test@example.com",
        "core.autocrlf": "false",
        "core.hooksPath": ".no-hooks",
        "commit.gpgsign": "false",
    }.items():
        made.git("config", key, value)
    made.commit({"README.md": "hello\n", "pyproject.toml": "fail_under = 85\n"})
    made.git("clone", "-q", "--bare", str(path), str(tmp_path / "server.git"))
    made.git("remote", "add", "origin", str(tmp_path / "server.git"))
    made.git("fetch", "-q", "origin")
    made.git("switch", "-q", "-c", "work")
    return made
