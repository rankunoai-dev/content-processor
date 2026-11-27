"""The key vault: a pasted key is encrypted with CP_VAULT_KEY and never returned."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.modules.connections.api import register_connection_routes
from src.modules.connections.store import ConnectionStore, SavedConnectionError
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectStore

SECRET = "sk-live-7f3a9c2e-do-not-leak"


def _key() -> str:
    return Fernet.generate_key().decode("ascii")


def _store(tmp_path: Path, vault: str | None) -> ConnectionStore:
    return ConnectionStore(
        tmp_path,
        secret_lookup=lambda name: None,
        vault_lookup=lambda: vault,
    )


def test_a_pasted_key_is_encrypted_on_disk_and_opens_with_the_vault_key(tmp_path: Path) -> None:
    key = _key()
    store = _store(tmp_path, key)
    item = store.add(platform="semrush", label="Vault", created_by="ana", secret=SECRET)
    raw = (tmp_path / "connections.json").read_text(encoding="utf-8")
    assert SECRET not in raw  # the key is never in clear in the app's data
    assert item.secret_cipher and item.secret_env == ""
    assert store.storage(item) == "vault"
    assert store.key_set(item) is True
    assert store.secret(item) == SECRET


def test_saving_a_pasted_key_without_the_vault_key_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SavedConnectionError, match="CP_VAULT_KEY"):
        _store(tmp_path, None).add(
            platform="semrush", label="Vault", created_by="ana", secret=SECRET
        )
    assert not (tmp_path / "connections.json").exists()


def test_an_invalid_vault_key_counts_as_not_set(tmp_path: Path) -> None:
    with pytest.raises(SavedConnectionError, match="CP_VAULT_KEY"):
        _store(tmp_path, "not-a-fernet-key").add(
            platform="semrush", label="Vault", created_by="ana", secret=SECRET
        )


def test_a_wrong_vault_key_cannot_open_the_key_and_does_not_leak_it(tmp_path: Path) -> None:
    store = _store(tmp_path, _key())
    item = store.add(platform="ahrefs", label="Vault", created_by="ana", secret=SECRET)
    other = _store(tmp_path, _key())
    with pytest.raises(SavedConnectionError, match="could not be opened") as caught:
        other.secret(item)
    assert SECRET not in str(caught.value)


def test_a_vaulted_key_needs_the_vault_key_to_be_read(tmp_path: Path) -> None:
    store = _store(tmp_path, _key())
    item = store.add(platform="semrush", label="Vault", created_by="ana", secret=SECRET)
    locked = _store(tmp_path, None)
    assert locked.key_set(item) is False
    with pytest.raises(SavedConnectionError, match="CP_VAULT_KEY is not set"):
        locked.secret(item)


def test_an_environment_connection_still_works_without_a_vault(tmp_path: Path) -> None:
    store = ConnectionStore(
        tmp_path,
        secret_lookup=lambda name: "env-value" if name == "SEMRUSH_AGENCY" else None,
        vault_lookup=lambda: None,
    )
    item = store.add(platform="semrush", label="Env", secret_env="SEMRUSH_AGENCY", created_by="x")
    assert store.storage(item) == "environment"
    assert store.secret(item) == "env-value"


def test_a_connection_needs_either_a_variable_name_or_a_pasted_key(tmp_path: Path) -> None:
    with pytest.raises(SavedConnectionError, match="variable name"):
        _store(tmp_path, _key()).add(platform="semrush", label="None", created_by="x")


def test_the_api_stores_a_pasted_key_and_never_returns_it(tmp_path: Path) -> None:
    projects = ProjectStore(tmp_path / "app_data")
    connections = ConnectionStore(
        tmp_path / "app_data" / "connections",
        secret_lookup=lambda name: None,
        vault_lookup=_key_holder(),
    )
    app = FastAPI()
    register_connection_routes(
        app,
        projects=projects,
        connections=connections,
        signer=TokenSigner(b"k" * 32),
    )
    client = TestClient(app)
    created = client.post(
        "/api/connections",
        json={"platform": "semrush", "label": "Agency", "secret": SECRET},
    )
    assert created.status_code == 201, created.text
    body = created.text
    assert SECRET not in body
    assert created.json()["storage"] == "vault" and created.json()["key_set"] is True
    listed = client.get("/api/connections").text
    assert SECRET not in listed


def _key_holder():  # type: ignore[no-untyped-def]
    key = _key()
    return lambda: key
