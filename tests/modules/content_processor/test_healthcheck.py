"""The platform health check: `/` answers 200, and on Railway its Host is allowed."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.modules.content_processor.webapi.app import create_app

REPO = Path(__file__).resolve().parents[3]
START = REPO / "deploy" / "start.sh"
HEALTH = "http://healthcheck.railway.app"


def _dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>app</title>", encoding="utf-8")
    return dist


def test_root_answers_the_health_check_when_its_host_is_allowed(tmp_path: Path) -> None:
    app = create_app(
        tmp_path / "exports",
        static_dir=_dist(tmp_path),
        allowed_hosts=["myapp.up.railway.app", "healthcheck.railway.app"],
    )
    response = TestClient(app, base_url=HEALTH).get("/")
    assert response.status_code == 200
    assert "<title>app</title>" in response.text


def test_health_check_host_is_refused_when_not_listed(tmp_path: Path) -> None:
    app = create_app(
        tmp_path / "exports", static_dir=_dist(tmp_path), allowed_hosts=["myapp.up.railway.app"]
    )
    assert TestClient(app, base_url=HEALTH).get("/").status_code == 400


def _start_calls(tmp_path: Path, env: dict[str, str]) -> list[list[str]]:
    """Run start.sh with a stand-in `python`; one [module, hosts, base URL] per call."""
    sh = shutil.which("sh")
    if sh is None:
        pytest.skip("no POSIX shell on this machine")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    fake = bin_dir / "python"
    fake.write_text(
        '#!/bin/sh\nprintf "%s|%s|%s\\n" "$2 $3 $4" '
        '"${CP_ALLOWED_HOSTS:-}" "${CP_APP_BASE_URL:-}"\n',
        encoding="utf-8",
    )
    fake.chmod(0o755)
    base = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("RAILWAY_", "CP_")) and k != "AUDIT_LOG_PATH"
    }
    run_env = {
        **base,
        "PATH": f"{bin_dir.as_posix()}{os.pathsep}{base.get('PATH', '')}",
        "CP_DATA_ROOT": (tmp_path / "data").as_posix(),
        **env,
    }
    done = subprocess.run(  # noqa: S603 - fixed script, test-controlled environment
        [sh, START.as_posix()], env=run_env, capture_output=True, text=True, check=True
    )
    return [line.split("|") for line in done.stdout.splitlines() if line]


def _allowed_hosts_after_start(tmp_path: Path, env: dict[str, str]) -> str:
    return _start_calls(tmp_path, env)[-1][1]


def test_start_script_adds_railway_hosts(tmp_path: Path) -> None:
    hosts = _allowed_hosts_after_start(
        tmp_path,
        {
            "RAILWAY_ENVIRONMENT_NAME": "production",
            "RAILWAY_PUBLIC_DOMAIN": "myapp.up.railway.app",
            "CP_ALLOWED_HOSTS": "myapp.up.railway.app",
        },
    )
    assert hosts.split(",") == ["myapp.up.railway.app", "healthcheck.railway.app"]


def test_start_script_leaves_hosts_alone_off_railway(tmp_path: Path) -> None:
    hosts = _allowed_hosts_after_start(tmp_path, {"CP_ALLOWED_HOSTS": "example.com"})
    assert hosts == "example.com"


def test_start_script_sets_the_base_url_on_railway(tmp_path: Path) -> None:
    calls = _start_calls(
        tmp_path,
        {"RAILWAY_SERVICE_ID": "svc", "RAILWAY_PUBLIC_DOMAIN": "myapp.up.railway.app"},
    )
    assert calls[-1][2] == "https://myapp.up.railway.app"
    kept = _start_calls(
        tmp_path / "again",
        {
            "RAILWAY_SERVICE_ID": "svc",
            "RAILWAY_PUBLIC_DOMAIN": "myapp.up.railway.app",
            "CP_APP_BASE_URL": "https://app.example.com",
        },
    )
    assert kept[-1][2] == "https://app.example.com"


def _railway_volume(tmp_path: Path) -> dict[str, str]:
    return {
        "RAILWAY_SERVICE_ID": "svc",
        "RAILWAY_VOLUME_MOUNT_PATH": (tmp_path / "data").as_posix(),
        "CP_BOOTSTRAP_ADMIN_USERNAME": "owner",
        "CP_BOOTSTRAP_ADMIN_PASSWORD": "a-long-test-pass-123",
    }


def test_start_script_bootstraps_the_admin_only_when_asked(tmp_path: Path) -> None:
    plain = _start_calls(tmp_path, {})
    assert [c[0].split()[0] for c in plain] == ["src.modules.content_processor.webapi"]
    asked = _start_calls(tmp_path / "again", _railway_volume(tmp_path / "again"))
    assert [c[0] for c in asked][0] == "src.modules.content_processor.cli accounts bootstrap-admin"
    assert asked[-1][0].split()[0] == "src.modules.content_processor.webapi"


def test_start_script_skips_the_bootstrap_once_accounts_exist(tmp_path: Path) -> None:
    accounts = tmp_path / "data" / "app_data" / "accounts" / "accounts.json"
    accounts.parent.mkdir(parents=True)
    accounts.write_text('{"owner": {}}', encoding="utf-8")
    calls = _start_calls(tmp_path, _railway_volume(tmp_path))
    assert [c[0].split()[0] for c in calls] == ["src.modules.content_processor.webapi"]


def test_start_script_refuses_the_bootstrap_without_a_volume(tmp_path: Path) -> None:
    env = {**_railway_volume(tmp_path), "RAILWAY_VOLUME_MOUNT_PATH": ""}
    with pytest.raises(subprocess.CalledProcessError) as stopped:
        _start_calls(tmp_path, env)
    assert "no volume is mounted" in stopped.value.stderr
    assert stopped.value.stdout == ""  # neither the bootstrap nor the server ran


def test_start_script_never_passes_the_bootstrap_password_on(tmp_path: Path) -> None:
    sh = shutil.which("sh")
    if sh is None:
        pytest.skip("no POSIX shell on this machine")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "python"
    fake.write_text('#!/bin/sh\nprintf "%s|%s\\n" "$2" "${CP_BOOTSTRAP_ADMIN_PASSWORD:-}"\n')
    fake.chmod(0o755)
    base = {k: v for k, v in os.environ.items() if not k.startswith(("RAILWAY_", "CP_"))}
    env = {
        **base,
        "PATH": f"{bin_dir.as_posix()}{os.pathsep}{base.get('PATH', '')}",
        "CP_DATA_ROOT": (tmp_path / "data").as_posix(),
        **_railway_volume(tmp_path),
    }
    done = subprocess.run(  # noqa: S603 - fixed script, test-controlled environment
        [sh, START.as_posix()], env=env, capture_output=True, text=True, check=True
    )
    bootstrap, server = done.stdout.splitlines()
    assert bootstrap.endswith("|a-long-test-pass-123")  # the bootstrap itself needs it
    assert server == "src.modules.content_processor.webapi|"


def test_start_script_adds_the_public_domain_when_hosts_are_unset(tmp_path: Path) -> None:
    hosts = _allowed_hosts_after_start(
        tmp_path,
        {"RAILWAY_ENVIRONMENT_NAME": "production", "RAILWAY_PUBLIC_DOMAIN": "myapp.up.railway.app"},
    )
    assert hosts.split(",") == [
        "127.0.0.1",
        "localhost",
        "healthcheck.railway.app",
        "myapp.up.railway.app",
    ]


def test_start_script_refuses_the_bootstrap_on_an_unmounted_folder_off_railway(
    tmp_path: Path,
) -> None:
    env = {
        "CP_BOOTSTRAP_ADMIN_USERNAME": "owner",
        "CP_BOOTSTRAP_ADMIN_PASSWORD": "a-long-test-pass-123",
    }
    with pytest.raises(subprocess.CalledProcessError) as stopped:
        _start_calls(tmp_path, env)  # CP_DATA_ROOT is a plain temporary folder
    assert "no volume is mounted" in stopped.value.stderr
    assert stopped.value.stdout == ""


def test_start_script_accepts_a_mount_path_with_a_trailing_slash(tmp_path: Path) -> None:
    env = {
        **_railway_volume(tmp_path),
        "RAILWAY_VOLUME_MOUNT_PATH": f"{(tmp_path / 'data').as_posix()}/",
    }
    calls = _start_calls(tmp_path, env)
    assert calls[0][0] == "src.modules.content_processor.cli accounts bootstrap-admin"


def test_start_script_refuses_when_the_app_data_is_off_the_volume(tmp_path: Path) -> None:
    env = {**_railway_volume(tmp_path), "CP_APP_DATA_ROOT": (tmp_path / "elsewhere").as_posix()}
    with pytest.raises(subprocess.CalledProcessError) as stopped:
        _start_calls(tmp_path, env)
    assert "no volume is mounted" in stopped.value.stderr


def test_start_script_bootstraps_on_a_mounted_folder_off_railway(tmp_path: Path) -> None:
    if not Path("/proc/mounts").exists():
        pytest.skip("no /proc/mounts on this machine")
    roots = {
        name: (tmp_path / name.lower()).as_posix()
        for name in (
            "CP_APP_DATA_ROOT",
            "CP_EVIDENCE_ROOT",
            "CP_URL_HISTORY_ROOT",
            "CP_KNOWLEDGE_ROOT",
            "CP_MODEL_CACHE_DIR",
            "CP_SPEND_DIR",
            "CP_EXPORTS_DIR",
        )
    }
    env = {
        **roots,
        "CP_DATA_ROOT": "/proc",  # always a mount point; nothing is written there
        "AUDIT_LOG_PATH": (tmp_path / "logs" / "audit.jsonl").as_posix(),
        "CP_BOOTSTRAP_ADMIN_USERNAME": "owner",
        "CP_BOOTSTRAP_ADMIN_PASSWORD": "a-long-test-pass-123",
    }
    calls = _start_calls(tmp_path, env)
    assert calls[0][0] == "src.modules.content_processor.cli accounts bootstrap-admin"


def test_start_script_refuses_cleanly_when_railway_has_no_volume_at_all(tmp_path: Path) -> None:
    env = {k: v for k, v in _railway_volume(tmp_path).items() if k != "RAILWAY_VOLUME_MOUNT_PATH"}
    with pytest.raises(subprocess.CalledProcessError) as stopped:
        _start_calls(tmp_path, env)
    assert "no volume is mounted" in stopped.value.stderr


def test_start_script_refuses_a_volume_holding_only_the_app_data(tmp_path: Path) -> None:
    env = {
        **_railway_volume(tmp_path),
        "RAILWAY_VOLUME_MOUNT_PATH": (tmp_path / "data" / "app_data").as_posix(),
    }
    with pytest.raises(subprocess.CalledProcessError) as stopped:
        _start_calls(tmp_path, env)
    assert "no volume is mounted" in stopped.value.stderr
