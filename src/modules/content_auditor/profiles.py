"""Audit profiles: the rules an audit checks, and turning a brand guide into one.

Every audit runs the default rulebook (COIE's global rules). A profile may add a client
layer on top: a bundled one (Manulife) or one imported from a brand guide. Importing reads
the guide (PDF, Word, text or Markdown) into candidate rules without any model: sentences
with must / never / always, each wired to an automatic check when it names something
measurable, else kept for judgement. A person reviews the draft (keep, drop, fill values)
and confirms; the profile's layer file is written, and checked by loading it as an audit
would. The default rulebook is never changed.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import yaml

from src.modules.content_auditor.engine import (
    DEFAULT_PROFILE,
    clients_dir,
    data_dir,
    rule_count,
    setup,
)
from src.modules.content_auditor.models import GuideImport, Profile

__all__ = [
    "ALLOWED_GUIDES",
    "MAX_GUIDE_BYTES",
    "ProfileStore",
    "profile_store",
]

ALLOWED_GUIDES: Final = (".pdf", ".docx", ".txt", ".md")
MAX_GUIDE_BYTES: Final = 15 * 1024 * 1024
_ID: Final = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")
_BUNDLED: Final = {"manulife": ("Manulife", "Manulife's client layer from the COIE project")}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")[:50] or "profile"


class ProfileStore:
    """Profiles and guide imports under `<app data>/content_auditor`."""

    def __init__(self, root: Path) -> None:
        """Bind to the folder."""
        self.root = root
        self._lock = threading.Lock()

    @property
    def _profiles(self) -> Path:
        return self.root / "profiles"

    @property
    def _imports(self) -> Path:
        return self.root / "imports"

    def _layer(self, layer: str) -> dict[str, Any]:
        setup()
        from src.modules.content_auditor.coie.rules.loader import client_layer_path

        path = client_layer_path(layer)
        if not path.exists():
            return {}
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    def _counted(self, profile: Profile) -> Profile:
        layer = self._layer(profile.client_layer) if profile.client_layer else {}
        return profile.model_copy(
            update={
                "rules_added": len(layer.get("rules", []) or []),
                "overrides": len(layer.get("overrides", []) or []),
                "disables": len(layer.get("disables", []) or []),
                "active_rules": rule_count(profile.client_layer),
            }
        )

    def all(self) -> list[Profile]:
        """The default profile, the bundled ones, then imported ones (newest first)."""
        out = [
            self._counted(
                Profile(
                    profile_id=DEFAULT_PROFILE,
                    name="Default rulebook",
                    kind="default",
                    description="The RankUno content rulebook: headings, keywords, meta, FAQs, "
                    "gaps, statistics and references.",
                )
            )
        ]
        for pid, (name, description) in _BUNDLED.items():
            out.append(
                self._counted(
                    Profile(
                        profile_id=pid,
                        name=name,
                        kind="bundled",
                        description=description,
                        client_layer=pid,
                    )
                )
            )
        imported = []
        for path in self._profiles.glob("*.json") if self._profiles.exists() else []:
            imported.append(Profile.model_validate_json(path.read_text(encoding="utf-8")))
        imported.sort(key=lambda p: p.created_at or datetime.min.replace(tzinfo=UTC), reverse=True)
        return out + [self._counted(p) for p in imported]

    def get(self, profile_id: str) -> Profile:
        """One profile; raises `KeyError`."""
        for profile in self.all():
            if profile.profile_id == profile_id:
                return profile
        raise KeyError(profile_id)

    # -- importing a brand guide -----------------------------------------------------------

    def start_import(self, guide: Path, filename: str, profile_name: str) -> GuideImport:
        """Read the guide into candidate rules (no model) and keep the draft."""
        setup()
        from src.modules.content_auditor.coie import rule_import

        chunks = rule_import.extract_text(guide)
        if not chunks:
            raise ValueError(f"No text could be read from {filename}.")
        candidates, stats = rule_import.diff(rule_import.heuristic_candidates(chunks), None)
        placeholders: dict[str, Any] = {"client_name": profile_name}
        for c in candidates:
            key = c.get("placeholder_key")
            if key in rule_import.PLACEHOLDER_KEYS and c.get("placeholder_value"):
                placeholders[key] = c["placeholder_value"]
        stats.update(
            {
                "sections": len(chunks),
                "words": sum(len(c["text"].split()) for c in chunks),
                "proper_nouns": sorted({n for c in candidates for n in c.get("proper_nouns", [])}),
            }
        )
        now = datetime.now(UTC)
        draft = GuideImport(
            import_id=f"imp-{now:%Y%m%d-%H%M%S}-{_slug(profile_name)[:20]}",
            profile_name=profile_name,
            filename=filename,
            created_at=now,
            stats=stats,
            candidates=json.loads(json.dumps(candidates, default=str)),
            placeholders=placeholders,
        )
        self._save_import(draft)
        return draft

    def _save_import(self, draft: GuideImport) -> None:
        self._imports.mkdir(parents=True, exist_ok=True)
        with self._lock:
            (self._imports / f"{draft.import_id}.json").write_text(
                draft.model_dump_json(), encoding="utf-8"
            )

    def get_import(self, import_id: str) -> GuideImport:
        """One draft; raises `KeyError`."""
        if not re.match(r"^imp-[A-Za-z0-9-]{1,80}$", import_id):
            raise KeyError(import_id)
        path = self._imports / f"{import_id}.json"
        if not path.exists():
            raise KeyError(import_id)
        return GuideImport.model_validate_json(path.read_text(encoding="utf-8"))

    def confirm(
        self,
        import_id: str,
        *,
        accepted: list[int] | None = None,
        edits: dict[int, dict[str, Any]] | None = None,
    ) -> Profile:
        """Write the profile's layer from the kept candidates and save the profile.

        `accepted`: candidate indexes to keep (None: the draft's own choice). `edits`: per
        index, a new `text`, `severity` or `check` (for example a value the guide left out).
        """
        setup()
        from src.modules.content_auditor.coie import rule_import
        from src.modules.content_auditor.coie.rules.loader import build_prompt

        draft = self.get_import(import_id)
        if draft.status == "confirmed":
            raise ValueError("This guide was already turned into a profile.")
        candidates = [dict(c) for c in draft.candidates]
        for c in candidates:
            index = int(c.get("index", -1))
            if accepted is not None:
                c["accepted"] = index in accepted and not c.get("blocked")
            for key, value in (edits or {}).get(index, {}).items():
                if key in ("text", "severity", "check"):
                    c[key] = value
        base = _slug(draft.profile_name)
        profile_id, n = base, 2
        taken = {p.profile_id for p in self.all()}
        while profile_id in taken or not _ID.match(profile_id):
            profile_id, n = f"{base}-{n}", n + 1
        layer = yaml.safe_load(
            rule_import.to_yaml(
                {
                    "client_id": profile_id,
                    "client_name": draft.profile_name,
                    "candidates": candidates,
                    "placeholders": draft.placeholders,
                    "filename": draft.filename,
                }
            )
        )
        path = clients_dir() / f"{profile_id}.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            yaml.safe_dump(layer, sort_keys=False, allow_unicode=True, width=110), encoding="utf-8"
        )
        try:
            build_prompt("M1", profile_id, [], None)  # load it exactly as an audit would
        except Exception as exc:
            path.unlink(missing_ok=True)
            raise ValueError(f"The rules could not be loaded: {exc}") from exc
        profile = Profile(
            profile_id=profile_id,
            name=draft.profile_name,
            kind="imported",
            description=f"Imported from {draft.filename}",
            client_layer=profile_id,
            source_file=draft.filename,
            created_at=datetime.now(UTC),
        )
        self._profiles.mkdir(parents=True, exist_ok=True)
        with self._lock:
            (self._profiles / f"{profile_id}.json").write_text(
                profile.model_dump_json(), encoding="utf-8"
            )
        self._save_import(
            draft.model_copy(update={"status": "confirmed", "profile_id": profile_id})
        )
        return self._counted(profile)

    def delete(self, profile_id: str) -> None:
        """Remove an imported profile (the default and bundled ones stay)."""
        profile = self.get(profile_id)
        if profile.kind != "imported":
            raise ValueError("Only imported profiles can be removed.")
        (self._profiles / f"{profile_id}.json").unlink(missing_ok=True)
        (clients_dir() / f"{profile_id}.yaml").unlink(missing_ok=True)

    def layer_yaml(self, profile_id: str) -> str:
        """The profile's rule layer as written (empty for the default profile)."""
        profile = self.get(profile_id)
        if not profile.client_layer:
            return ""
        return str(
            yaml.safe_dump(self._layer(profile.client_layer), sort_keys=False, allow_unicode=True)
        )


def profile_store() -> ProfileStore:
    """The profile store under the app data folder."""
    return ProfileStore(data_dir())
