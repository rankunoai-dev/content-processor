"""Where the vendored COIE engine writes (platform: `<app data>/content_auditor`).

`COIE_APP_DIR` (set by `src.modules.content_auditor.engine`) wins; else the platform's app
data folder. The rulebook itself (`rules/`) is read from this package.
"""
from __future__ import annotations

import os
from pathlib import Path

FROZEN = False


def _app_dir() -> Path:
    if os.environ.get("COIE_APP_DIR"):
        return Path(os.environ["COIE_APP_DIR"])
    from src.core.config import get_settings

    return Path(get_settings().cp_app_data_root) / "content_auditor"


APP_DIR = _app_dir()
BUNDLE_DIR = Path(__file__).resolve().parent
