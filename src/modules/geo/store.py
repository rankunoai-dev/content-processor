"""The GEO module on disk.

`<app data>/geo/<project>/`: `setup.json` (the saved setup form) and one folder per
tracker import, `imports/<import id>/` with the uploaded file, `import.json` (the rows)
and `geo.xlsx` (the workbook built with the setup of that moment); `latest.txt` names
the newest import.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path

from src.modules.geo.models import GeoSetup, TrackerImport
from src.modules.geo.technical import MediaOutlet

__all__ = ["GeoStore", "read_text_retry", "write_atomic"]

_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
_IMPORT_ID = re.compile(r"^geo-\d{8}-\d{6}-\d{3}$")
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")


class GeoStore:
    """Setups and tracker imports of every project under `<root>`."""

    def __init__(self, root: Path) -> None:
        """Bind to the folder (usually `<app data>/geo`)."""
        self.root = root
        self._lock = threading.Lock()

    def folder(self, project_id: str) -> Path:
        """The project's folder (the id is checked, so it cannot leave the root)."""
        if not _ID.match(project_id):
            raise KeyError(project_id)
        return self.root / project_id

    def setup(self, project_id: str) -> GeoSetup | None:
        """The saved setup, or None."""
        path = self.folder(project_id) / "setup.json"
        if not path.exists():
            return None
        with self._lock:
            return GeoSetup.model_validate_json(path.read_text(encoding="utf-8"))

    def save_setup(self, setup: GeoSetup) -> GeoSetup:
        """Write the setup (atomically)."""
        folder = self.folder(setup.project_id)
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / "setup.json.tmp"
        with self._lock:
            tmp.write_text(setup.model_dump_json(indent=1), encoding="utf-8")
            tmp.replace(folder / "setup.json")
        return setup

    def import_folder(self, project_id: str, import_id: str) -> Path:
        """One import's folder; raises `KeyError` for a malformed id."""
        if not _IMPORT_ID.match(import_id):
            raise KeyError(import_id)
        return self.folder(project_id) / "imports" / import_id

    def save_import(self, imported: TrackerImport, original: bytes) -> Path:
        """Keep the uploaded file and its rows, and make it the latest import."""
        folder = self.import_folder(imported.project_id, imported.import_id)
        folder.mkdir(parents=True, exist_ok=True)
        name = _SAFE_NAME.sub("_", Path(imported.file_name).name)[:120] or "tracker"
        (folder / f"original-{name}").write_bytes(original)
        with self._lock:
            (folder / "import.json").write_text(imported.model_dump_json(), encoding="utf-8")
            latest = self.folder(imported.project_id) / "latest.txt"
            tmp = latest.with_suffix(".tmp")
            tmp.write_text(imported.import_id, encoding="utf-8")
            tmp.replace(latest)
        return folder

    def latest_id(self, project_id: str) -> str | None:
        """The newest import's id, or None."""
        path = self.folder(project_id) / "latest.txt"
        if not path.exists():
            return None
        text = path.read_text(encoding="utf-8").strip()
        return text if _IMPORT_ID.match(text) else None

    def load(self, project_id: str, import_id: str) -> TrackerImport:
        """One import; raises `KeyError` when there is no such import."""
        path = self.import_folder(project_id, import_id) / "import.json"
        if not path.exists():
            raise KeyError(import_id)
        with self._lock:
            return TrackerImport.model_validate_json(path.read_text(encoding="utf-8"))

    def history(self, project_id: str) -> list[str]:
        """Every import id, newest first."""
        folder = self.folder(project_id) / "imports"
        if not folder.exists():
            return []
        return sorted((p.name for p in folder.iterdir() if _IMPORT_ID.match(p.name)), reverse=True)

    def media(self, project_id: str) -> list[MediaOutlet]:
        """The outlets of the uploaded media-mention reports (empty when none)."""
        path = self.folder(project_id) / "media.json"
        if not path.exists():
            return []
        with self._lock:
            data = json.loads(path.read_text(encoding="utf-8"))
        return [MediaOutlet.model_validate(x) for x in data]

    def save_media(self, project_id: str, outlets: list[MediaOutlet]) -> None:
        """Keep the outlets of a media-mention report (replacing the earlier ones)."""
        folder = self.folder(project_id)
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / "media.json.tmp"
        with self._lock:
            tmp.write_text(
                json.dumps([o.model_dump() for o in outlets], ensure_ascii=False), encoding="utf-8"
            )
            tmp.replace(folder / "media.json")

    def workbook(self, project_id: str, import_id: str) -> Path:
        """Where an import's workbook is written."""
        return self.import_folder(project_id, import_id) / "geo.xlsx"


def write_atomic(path: Path, text: str, attempts: int = 20) -> None:
    """Write through a temporary file swapped in.

    Retried while a reader holds the file: Windows refuses to replace an open file.
    """
    import time

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    for attempt in range(attempts):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.05)


def read_text_retry(path: Path, attempts: int = 20) -> str | None:
    """The file's text, retried while it is being swapped; None when it is missing."""
    import time

    for attempt in range(attempts):
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.05)
    return None
