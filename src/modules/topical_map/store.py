"""The topical map on disk.

`<app data>/topical_map/<project>/`: `setup.json`, `themes.json`, `urls.txt` (addresses
the team added), `uploads/<id>.json`, `corrections.json` (an analyst's own placing of a
keyword, kept for every later build) and `maps/<id>/` with `map.json`, `keywords.jsonl`
and `topical_map.xlsx`; `latest.txt` names the newest map.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TypeVar

from src.core.schemas import StrictModel
from src.modules.geo.store import read_text_retry, write_atomic
from src.modules.topical_map.importers import KeywordExport
from src.modules.topical_map.models import (
    BuildStatus,
    Keyword,
    SitePage,
    ThemeList,
    TopicalMap,
    TopicalSetup,
)

__all__ = ["TopicalStore"]

_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
_MAP_ID = re.compile(r"^map-\d{8}-\d{6}-\d{3}$")
_UPLOAD_ID = re.compile(r"^up-\d{8}-\d{6}-\d{6}$")
M = TypeVar("M", bound=StrictModel)


class TopicalStore:
    """Every project's topical map under `<root>`."""

    def __init__(self, root: Path) -> None:
        """Bind to the folder (usually `<app data>/topical_map`)."""
        self.root = root

    def folder(self, project_id: str) -> Path:
        """The project's folder (the id is checked, so it cannot leave the root)."""
        if not _ID.match(project_id):
            raise KeyError(project_id)
        return self.root / project_id

    def _read(self, path: Path, model: type[M]) -> M | None:
        text = read_text_retry(path)
        return None if text is None else model.model_validate_json(text)

    # -- setup, themes, addresses, corrections -------------------------------------------

    def setup(self, project_id: str) -> TopicalSetup | None:
        """The saved setup, or None."""
        return self._read(self.folder(project_id) / "setup.json", TopicalSetup)

    def save_setup(self, setup: TopicalSetup) -> None:
        """Keep the setup."""
        path = self.folder(setup.project_id) / "setup.json"
        write_atomic(path, setup.model_dump_json(indent=1))

    def themes(self, project_id: str) -> ThemeList | None:
        """The project's theme list, or None."""
        return self._read(self.folder(project_id) / "themes.json", ThemeList)

    def save_themes(self, project_id: str, themes: ThemeList) -> None:
        """Keep the theme list."""
        write_atomic(self.folder(project_id) / "themes.json", themes.model_dump_json(indent=1))

    def urls(self, project_id: str) -> list[str]:
        """Addresses the team added by hand."""
        text = read_text_retry(self.folder(project_id) / "urls.txt") or ""
        return [u for u in text.splitlines() if u]

    def save_urls(self, project_id: str, urls: Iterable[str]) -> int:
        """Replace the added addresses; returns how many are kept."""
        kept = list(dict.fromkeys(u.strip() for u in urls if u.strip().startswith("http")))
        write_atomic(self.folder(project_id) / "urls.txt", "\n".join(kept))
        return len(kept)

    def corrections(self, project_id: str) -> dict[str, str]:
        """Keyword -> theme id ("" = not relevant), as an analyst set them."""
        text = read_text_retry(self.folder(project_id) / "corrections.json")
        return dict(json.loads(text)) if text else {}

    def correct(self, project_id: str, placed: dict[str, str]) -> dict[str, str]:
        """Add corrections to the kept ones."""
        merged = {**self.corrections(project_id), **placed}
        write_atomic(
            self.folder(project_id) / "corrections.json", json.dumps(merged, ensure_ascii=False)
        )
        return merged

    # -- uploads ------------------------------------------------------------------------

    def add_upload(self, project_id: str, export: KeywordExport) -> KeywordExport:
        """Keep one read export."""
        upload_id = export.uploaded_at.strftime("up-%Y%m%d-%H%M%S-%f")
        saved = export.model_copy(update={"upload_id": upload_id})
        path = self.folder(project_id) / "uploads" / f"{upload_id}.json"
        write_atomic(path, saved.model_dump_json())
        return saved

    def uploads(self, project_id: str) -> list[KeywordExport]:
        """Every kept export, oldest first."""
        folder = self.folder(project_id) / "uploads"
        if not folder.exists():
            return []
        found = (self._read(p, KeywordExport) for p in sorted(folder.glob("up-*.json")))
        return [x for x in found if x is not None]

    def remove_upload(self, project_id: str, upload_id: str) -> None:
        """Forget one export; raises `KeyError` when there is no such upload."""
        if not _UPLOAD_ID.match(upload_id):
            raise KeyError(upload_id)
        path = self.folder(project_id) / "uploads" / f"{upload_id}.json"
        if not path.exists():
            raise KeyError(upload_id)
        path.unlink()

    # -- finished maps --------------------------------------------------------------------

    def map_folder(self, project_id: str, map_id: str) -> Path:
        """One map's folder; raises `KeyError` for a malformed id."""
        if not _MAP_ID.match(map_id):
            raise KeyError(map_id)
        return self.folder(project_id) / "maps" / map_id

    def save_map(self, found: TopicalMap, keywords: Iterable[Keyword]) -> Path:
        """Keep a finished map and its keywords, and make it the latest."""
        folder = self.map_folder(found.project_id, found.map_id)
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "keywords.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
            for k in keywords:
                handle.write(json.dumps(k.to_json(), ensure_ascii=False) + "\n")
        write_atomic(folder / "map.json", found.model_dump_json())
        write_atomic(self.folder(found.project_id) / "latest.txt", found.map_id)
        return folder

    def latest(self, project_id: str) -> TopicalMap | None:
        """The newest finished map, or None."""
        map_id = (read_text_retry(self.folder(project_id) / "latest.txt") or "").strip()
        if not _MAP_ID.match(map_id):
            return None
        return self._read(self.map_folder(project_id, map_id) / "map.json", TopicalMap)

    def keywords(self, project_id: str, map_id: str) -> Iterator[Keyword]:
        """A map's keywords, read one at a time."""
        path = self.map_folder(project_id, map_id) / "keywords.jsonl"
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield Keyword.from_json(json.loads(line))

    def save_site_pages(self, project_id: str, map_id: str, pages: Iterable[SitePage]) -> None:
        """Keep the addresses of a map, with the sub-theme each belongs to."""
        path = self.map_folder(project_id, map_id) / "site_pages.jsonl"
        write_atomic(path, "\n".join(p.model_dump_json() for p in pages))

    def page_labels(self, project_id: str) -> dict[str, dict[str, int]]:
        """Claude's earlier answers about website pages."""
        text = read_text_retry(self.folder(project_id) / "page_labels.json")
        return dict(json.loads(text)) if text else {}

    def save_page_labels(self, project_id: str, labels: dict[str, dict[str, int]]) -> None:
        """Keep them, so that the next build asks only about new pages."""
        write_atomic(self.folder(project_id) / "page_labels.json", json.dumps(labels))

    def workbook(self, project_id: str, map_id: str) -> Path:
        """Where a map's workbook is."""
        return self.map_folder(project_id, map_id) / "topical_map.xlsx"

    # -- the running build ------------------------------------------------------------------

    def status(self, project_id: str) -> BuildStatus:
        """The last build's state."""
        return self._read(self.folder(project_id) / "status.json", BuildStatus) or BuildStatus()

    def save_status(self, project_id: str, status: BuildStatus) -> None:
        """Keep the running build's state."""
        write_atomic(self.folder(project_id) / "status.json", status.model_dump_json())
