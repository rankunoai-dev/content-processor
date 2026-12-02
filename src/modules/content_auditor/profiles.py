"""Audit profiles: the rules an audit checks, and turning a brand guide into one.

Every audit runs the default rulebook (COIE's global rules). On top of it:

- a guideline **for all projects** (scope `all`, a client layer): chosen for an audit, and
  one of them may be the **house guideline**, the one every audit starts from;
- a guideline **for one project** (scope `project`, the rulebook's project layer, which wins
  over the others): applied by itself to every page of that project, whatever profile the
  audit uses. A project has at most one; a new one replaces it.

Importing reads the guide (PDF, Word, text or Markdown) into candidate rules without any
model: sentences with must / never / always, each wired to an automatic check when it names
something measurable, else kept for judgement. A person reviews the draft and confirms; the
layer file is written and loaded as an audit would load it. The default rulebook is never
changed, and locked rules stay locked.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal

import yaml

from src.modules.content_auditor.engine import (
    DEFAULT_PROFILE,
    clients_dir,
    data_dir,
    projects_dir,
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
Scope = Literal["all", "project"]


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

    @property
    def _settings(self) -> Path:
        return self.root / "settings.json"

    # -- reading ---------------------------------------------------------------------------

    def _layer_file(self, profile: Profile) -> Path | None:
        setup()
        if profile.scope == "project":
            return projects_dir() / f"{profile.profile_id}.yaml"
        if not profile.client_layer:
            return None
        from src.modules.content_auditor.coie.rules.loader import client_layer_path

        return client_layer_path(profile.client_layer)

    def _layer(self, profile: Profile) -> dict[str, Any]:
        path = self._layer_file(profile)
        if path is None or not path.exists():
            return {}
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    def house_id(self) -> str | None:
        """The guideline every audit starts from (None: the default rulebook)."""
        if not self._settings.exists():
            return None
        value = json.loads(self._settings.read_text(encoding="utf-8")).get("house")
        return str(value) if value else None

    def set_house(self, profile_id: str | None) -> None:
        """Make a guideline for all projects the house guideline (None: the rulebook alone)."""
        if (
            profile_id is not None
            and profile_id != DEFAULT_PROFILE
            and self.get(profile_id).scope != "all"
        ):
            raise ValueError("A project guideline applies to its project only.")
        self.root.mkdir(parents=True, exist_ok=True)
        with self._lock:
            house = None if profile_id == DEFAULT_PROFILE else profile_id
            self._settings.write_text(json.dumps({"house": house}), encoding="utf-8")

    def _counted(self, profile: Profile, house: str | None) -> Profile:
        layer = self._layer(profile)
        project = self._layer_file(profile) if profile.scope == "project" else None
        return profile.model_copy(
            update={
                "rules_added": len(layer.get("rules", []) or []),
                "overrides": len(layer.get("overrides", []) or []),
                "disables": len(layer.get("disables", []) or []),
                "active_rules": rule_count(profile.client_layer, project),
                "house": profile.profile_id == (house or DEFAULT_PROFILE),
            }
        )

    def all(self) -> list[Profile]:
        """The default profile, the bundled ones, then imported ones (newest first)."""
        house = self.house_id()
        out = [
            Profile(
                profile_id=DEFAULT_PROFILE,
                name="Default rulebook",
                kind="default",
                description="The RankUno content rulebook: headings, keywords, meta, FAQs, "
                "gaps, statistics and references.",
            )
        ]
        for pid, (name, description) in _BUNDLED.items():
            out.append(
                Profile(
                    profile_id=pid,
                    name=name,
                    kind="bundled",
                    description=description,
                    client_layer=pid,
                )
            )
        imported = [
            Profile.model_validate_json(path.read_text(encoding="utf-8"))
            for path in (self._profiles.glob("*.json") if self._profiles.exists() else [])
        ]
        imported.sort(key=lambda p: p.created_at or datetime.min.replace(tzinfo=UTC), reverse=True)
        return [self._counted(p, house) for p in [*out, *imported]]

    def get(self, profile_id: str) -> Profile:
        """One profile; raises `KeyError`."""
        for profile in self.all():
            if profile.profile_id == profile_id:
                return profile
        raise KeyError(profile_id)

    def project_guide(self, project_id: str) -> Profile | None:
        """The guideline of one project, if it has one."""
        return next(
            (p for p in self.all() if p.scope == "project" and p.project_id == project_id), None
        )

    def project_layer(self, project_id: str) -> Path | None:
        """The rule layer file of one project's guideline, if it has one."""
        guide = self.project_guide(project_id)
        path = self._layer_file(guide) if guide else None
        return path if path is not None and path.exists() else None

    # -- importing a brand guide -----------------------------------------------------------

    def start_import(
        self,
        guide: Path,
        filename: str,
        profile_name: str,
        *,
        scope: Scope = "all",
        project_id: str | None = None,
    ) -> GuideImport:
        """Read the guide into candidate rules (no model) and keep the draft."""
        if scope == "project" and not project_id:
            raise ValueError("Choose the project this guideline is for.")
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
            import_id=f"imp-{now:%Y%m%d-%H%M%S-%f}-{_slug(profile_name)[:20]}",
            profile_name=profile_name,
            filename=filename,
            created_at=now,
            stats=stats,
            candidates=json.loads(json.dumps(candidates, default=str)),
            placeholders=placeholders,
            scope=scope,
            project_id=project_id if scope == "project" else None,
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
        if not re.match(r"^imp-[A-Za-z0-9-]{1,90}$", import_id):
            raise KeyError(import_id)
        path = self._imports / f"{import_id}.json"
        if not path.exists():
            raise KeyError(import_id)
        return GuideImport.model_validate_json(path.read_text(encoding="utf-8"))

    def _new_id(self, name: str) -> str:
        base = _slug(name)
        profile_id, n = base, 2
        taken = {p.profile_id for p in self.all()}
        while profile_id in taken or not _ID.match(profile_id):
            profile_id, n = f"{base}-{n}", n + 1
        return profile_id

    def confirm(
        self,
        import_id: str,
        *,
        accepted: list[int] | None = None,
        edits: dict[int, dict[str, Any]] | None = None,
        make_house: bool = False,
    ) -> Profile:
        """Write the guideline's layer from the kept candidates and save its profile.

        `accepted`: candidate indexes to keep (None: the draft's own choice). `edits`: per
        index, a new `text`, `severity` or `check`. `make_house`: a guideline for all
        projects becomes the one every audit starts from. A project guideline replaces the
        project's previous one.
        """
        setup()
        from src.modules.content_auditor.coie import rule_import
        from src.modules.content_auditor.coie.rules.loader import build_prompt

        draft = self.get_import(import_id)
        if draft.status == "confirmed":
            raise ValueError("This guide was already turned into a profile.")
        profile_id = self._new_id(draft.profile_name)
        candidates = [dict(c) for c in draft.candidates]
        n = 0
        for c in candidates:
            index = int(c.get("index", -1))
            if accepted is not None:
                c["accepted"] = index in accepted and not c.get("blocked")
            for key, value in (edits or {}).get(index, {}).items():
                if key in ("text", "severity", "check"):
                    c[key] = value
            if c.get("status") == "new":  # ids unique across guidelines (house + project)
                n += 1
                c["id"] = f"CL-{profile_id.upper()}-{n:03d}"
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
        if draft.scope == "project":
            layer["layer"] = "project"
            path = projects_dir() / f"{profile_id}.yaml"
        else:
            path = clients_dir() / f"{profile_id}.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            yaml.safe_dump(layer, sort_keys=False, allow_unicode=True, width=110), encoding="utf-8"
        )
        try:  # load it exactly as an audit would
            if draft.scope == "project":
                build_prompt("M1", None, [], path)
            else:
                build_prompt("M1", profile_id, [], None)
        except Exception as exc:
            path.unlink(missing_ok=True)
            raise ValueError(f"The rules could not be loaded: {exc}") from exc
        previous = self.project_guide(draft.project_id) if draft.project_id else None
        profile = Profile(
            profile_id=profile_id,
            name=draft.profile_name,
            kind="imported",
            description=f"Imported from {draft.filename}"
            + (" for one project" if draft.scope == "project" else " for all projects"),
            client_layer=profile_id if draft.scope == "all" else None,
            source_file=draft.filename,
            created_at=datetime.now(UTC),
            scope=draft.scope,
            project_id=draft.project_id,
        )
        self._profiles.mkdir(parents=True, exist_ok=True)
        with self._lock:
            (self._profiles / f"{profile_id}.json").write_text(
                profile.model_dump_json(), encoding="utf-8"
            )
        if previous is not None:
            self.delete(previous.profile_id)
        self._save_import(
            draft.model_copy(update={"status": "confirmed", "profile_id": profile_id})
        )
        if make_house and draft.scope == "all":
            self.set_house(profile_id)
        return self.get(profile_id)

    def delete(self, profile_id: str) -> None:
        """Remove an imported guideline (the default and bundled ones stay)."""
        profile = self.get(profile_id)
        if profile.kind != "imported":
            raise ValueError("Only imported profiles can be removed.")
        path = self._layer_file(profile)
        (self._profiles / f"{profile_id}.json").unlink(missing_ok=True)
        if path is not None:
            path.unlink(missing_ok=True)
        if self.house_id() == profile_id:
            self.set_house(None)

    def layer_yaml(self, profile_id: str) -> str:
        """The guideline's rule layer as written (empty for the default profile)."""
        profile = self.get(profile_id)
        layer = self._layer(profile)
        if not layer:
            return ""
        return str(yaml.safe_dump(layer, sort_keys=False, allow_unicode=True))


def profile_store() -> ProfileStore:
    """The profile store under the app data folder."""
    return ProfileStore(data_dir())
