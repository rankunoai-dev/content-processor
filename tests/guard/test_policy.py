"""The rules of the guard, on small real git repositories."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.guard.policy import BLOCK, MAX_BYTES, OWNER, check_changes, check_history

from tests.guard.conftest import Repo


def problems(repo: Repo, level: str) -> list[str]:
    return [
        f"{p.path}: {p.message}"
        for p in check_changes(repo.path, "main", "HEAD")
        if p.level == level
    ]


def test_an_ordinary_change_passes(repo: Repo) -> None:
    repo.commit({"src/new.py": "x = 1\n", "tests/sample.csv": "a,b\n", ".env.example": "KEY=\n"})
    assert check_changes(repo.path, "main", "HEAD") == []
    assert check_history(repo.path, "main", "HEAD") == []


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        ".env.local",
        "deep/.env.production",
        "keys/server.pem",
        "ga4-sa.json",
        "credentials.json",
        "app_data/projects.json",
        "evidence/run/page.html",
        "docs/client.xlsx",
        "report.csv",
        "data.db",
    ],
)
def test_private_and_data_files_are_blocked(repo: Repo, path: str) -> None:
    repo.commit({path: "anything\n"})
    assert len(problems(repo, BLOCK)) == 1


@pytest.mark.parametrize(
    "line",
    [
        "key = 'sk-ant-" + "a1B2c3D4" * 4 + "'",
        "AKIA" + "Q3EGRIYTLK2M9PWZ",
        "-----BEGIN RSA " + "PRIVATE KEY-----",
        "db = 'postgresql://admin:" + "h7Gk2pQz9w@db.company.com/app'",
        'client_secret = "' + 'h7Gk2pQz9wLm4Rt"',
        "ghp_" + "a1B2" * 9,
        'client_secret: str = "' + 'h7Gk2pQz9wLm4Rt"',
        'bright_api_token = "' + 'h7Gk2pQz9wLm4Rt"',
        'latest_api_key = "' + 'h7Gk2pQz9wLm4Rt"',
        'password = "dummy-value-for-this"; secret = "' + 'h7Gk2pQz9wLm4Rt"',
    ],
)
def test_a_real_looking_secret_is_blocked_and_never_printed(repo: Repo, line: str) -> None:
    repo.commit({"src/new.py": f"a = 1\n{line}\n"})
    found = problems(repo, BLOCK)
    assert len(found) == 1
    assert found[0].startswith("src/new.py:2: ")
    assert line not in found[0]
    assert "h7Gk2pQz9w" not in found[0]


@pytest.mark.parametrize(
    "line",
    [
        'password = "dummy-value-for-this"',
        "url = 'postgresql://cp:cp@localhost/app'",
        "api_key = settings.semrush_api_key",
        'token = f"{scheme}://{user}:{password}@{host}"',
        "a" * 40,
    ],
)
def test_made_up_values_are_fine(repo: Repo, line: str) -> None:
    repo.commit({"src/new.py": f"{line}\n"})
    assert problems(repo, BLOCK) == []


@pytest.mark.parametrize(
    ("path", "line", "blocked"),
    [
        (".env.example", "SEMRUSH_API_KEY=" + "h7Gk2pQz9wLm4Rt", True),
        ("docs/setup.md", "BRIGHTDATA_API_TOKEN=" + "h7Gk2pQz9wLm4Rt", True),
        (".env.example", "SEMRUSH_API_KEY=", False),
        (".env.example", "CP_VAULT_KEY=your-own-long-value", False),
        ("deploy/start.sh", "SEMRUSH_API_KEY=$FROM_THE_SERVER", False),
        ("src/new.py", "SORT_KEY = operator.attrgetter", False),
    ],
)
def test_keys_without_quotes_in_settings_files(
    repo: Repo, path: str, line: str, blocked: bool
) -> None:
    repo.commit({path: f"{line}\n"})
    assert bool(problems(repo, BLOCK)) is blocked


def test_a_text_file_nobody_can_read_is_refused(repo: Repo) -> None:
    """PowerShell's `>` writes UTF-16, which git shows as a binary file."""
    (repo.path / "notes.txt").write_text("key", encoding="utf-16")
    (repo.path / "logo.png").write_bytes(b"\x89PNG\0\0")
    repo.commit({})
    assert problems(repo, BLOCK) == ["notes.txt: cannot be read as text; save it as UTF-8"]


def test_made_up_passwords_in_tests_are_fine_but_real_key_shapes_are_not(repo: Repo) -> None:
    repo.commit(
        {"tests/test_a.py": 'password = "correct horse battery"\npassword = "h7Gk2pQz9wLm"\n'}
    )
    assert problems(repo, BLOCK) == []
    repo.commit({"tests/test_a.py": "key = 'sk-ant-" + "a1B2c3D4" * 4 + "'\n"})
    assert len(problems(repo, BLOCK)) == 1


def test_a_secret_removed_by_a_later_commit_is_still_found(repo: Repo) -> None:
    repo.commit({"src/new.py": "key = 'sk-ant-" + "a1B2c3D4" * 4 + "'\n", "client.xlsx": "x"})
    repo.commit({"src/new.py": "key = ''\n", "client.xlsx": None})
    assert check_changes(repo.path, "main", "HEAD") == []
    found = check_history(repo.path, "main", "HEAD")
    assert {p.path for p in found} == {"src/new.py:1", "client.xlsx"}


def test_merging_main_into_a_branch_does_not_blame_the_branch(repo: Repo) -> None:
    repo.commit({"src/mine.py": "x = 1\n"})
    repo.git("switch", "-q", "main")
    repo.commit({"docs/owners_own.xlsx": "x"})
    repo.git("switch", "-q", "work")
    repo.git("merge", "-q", "--no-edit", "main")
    assert check_history(repo.path, "main", "HEAD") == []


def test_a_pull_after_somebody_else_pushed_does_not_blame_the_branch(repo: Repo) -> None:
    repo.git("branch", "colleague")
    repo.git("switch", "-q", "main")
    repo.commit({"docs/owners_own.xlsx": "x"})
    repo.git("switch", "-q", "work")
    repo.git("merge", "-q", "--no-ff", "--no-edit", "main")
    repo.git("switch", "-q", "colleague")
    repo.commit({"src/theirs.py": "x = 1\n"})
    repo.git("switch", "-q", "work")
    repo.git("merge", "-q", "--no-edit", "colleague")  # the last parent is not main
    assert check_history(repo.path, "main", "HEAD") == []


def test_a_key_after_an_old_mac_line_ending(repo: Repo) -> None:
    (repo.path / "src").mkdir()
    (repo.path / "src/new.py").write_bytes(b"a = 1\rkey = 'sk-ant-" + b"a1B2c3D4" * 4 + b"'\n")
    repo.commit({})
    assert len(problems(repo, BLOCK)) == 1


def test_a_merge_conflict_left_in_a_file(repo: Repo) -> None:
    repo.commit({"src/new.py": "<<<<<<< HEAD\na\n=======\nb\n>>>>>>> other\n"})
    assert len(problems(repo, BLOCK)) == 2


def test_a_huge_file(repo: Repo) -> None:
    repo.commit({"docs/big.txt": "x" * (MAX_BYTES + 1)})
    assert "the limit is 5 MB" in problems(repo, BLOCK)[0]


def test_a_lower_coverage_floor(repo: Repo) -> None:
    repo.commit({"pyproject.toml": "[tool.coverage.report]\nfail_under = 10\n"})
    assert problems(repo, BLOCK) == ["pyproject.toml: the test coverage floor was lowered"]


@pytest.mark.parametrize(
    "path", ["scripts/guard/gate.py", ".github/workflows/ci.yml", ".githooks/pre-push", "CLAUDE.md"]
)
def test_the_guard_itself_belongs_to_the_owner(repo: Repo, path: str) -> None:
    repo.commit({path: "changed\n"})
    assert problems(repo, BLOCK) == []
    assert len(problems(repo, OWNER)) == 1


def test_many_deleted_files_and_an_emptied_file_need_the_owner(repo: Repo) -> None:
    repo.git("switch", "-q", "main")
    files = {f"src/f{i}.py": f"x = {i}\n" for i in range(16)}
    repo.commit({**files, "src/long.py": "line\n" * 400})
    repo.git("switch", "-q", "-C", "work")
    repo.commit({**dict.fromkeys(files), "src/long.py": "oops\n"})
    found = " | ".join(problems(repo, OWNER))
    assert "16 files are deleted" in found
    assert "src/long.py: lost" in found


def test_staged_files_are_checked_before_a_commit(repo: Repo) -> None:
    Path(repo.path / ".env").write_text("A=1\n", encoding="utf-8")
    repo.git("add", "-f", ".env")
    assert [p.path for p in check_changes(repo.path, "HEAD", "")] == [".env"]
