"""The first admin from environment variables, for a fresh cloud deployment."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.modules.accounts.commands import bootstrap_admin
from src.modules.accounts.store import AccountError, AccountStore
from src.modules.content_processor.cli import main as cli_main

ENV = {
    "CP_BOOTSTRAP_ADMIN_USERNAME": "Owner",
    "CP_BOOTSTRAP_ADMIN_PASSWORD": "a-long-test-pass-123",
    "CP_BOOTSTRAP_ADMIN_NAME": "The Owner",
}


def test_creates_one_admin_who_must_change_the_password(tmp_path: Path) -> None:
    store = AccountStore(tmp_path / "accounts")
    assert "created" in bootstrap_admin(store, ENV)
    [account] = store.all()
    assert (account.username, account.role, account.display_name) == ("owner", "admin", "The Owner")
    assert account.must_change_password is True


def test_does_nothing_once_accounts_exist(tmp_path: Path) -> None:
    store = AccountStore(tmp_path / "accounts")
    bootstrap_admin(store, ENV)
    other = {**ENV, "CP_BOOTSTRAP_ADMIN_USERNAME": "intruder"}
    assert bootstrap_admin(store, other).startswith("skipped")
    assert [a.username for a in store.all()] == ["owner"]


def test_skips_without_both_variables(tmp_path: Path) -> None:
    store = AccountStore(tmp_path / "accounts")
    assert bootstrap_admin(store, {"CP_BOOTSTRAP_ADMIN_USERNAME": "owner"}).startswith("skipped")
    assert not store.active()


def test_refuses_a_weak_password(tmp_path: Path) -> None:
    store = AccountStore(tmp_path / "accounts")
    with pytest.raises(AccountError):
        bootstrap_admin(store, {**ENV, "CP_BOOTSTRAP_ADMIN_PASSWORD": "short"})
    assert not store.active()


def test_the_command_line_action_creates_the_admin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    assert cli_main(["accounts", "bootstrap-admin", "--app-data", str(tmp_path)]) == 0
    [account] = AccountStore(tmp_path / "accounts").all()
    assert (account.username, account.role) == ("owner", "admin")
