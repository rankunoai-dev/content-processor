"""Build the instruction block a COIE module runs with.

Layers, lowest to highest priority:
    global default  -> rules/global/rulebook.yaml
    module upload   -> a user-uploaded rule set scoped to one module
    client          -> rules/clients/<client>.yaml
    project         -> a project-level rule file (same schema as a client file)

Each higher layer may add rules, override fields of existing ones, or disable them.
Rules with overridable: false ignore every layer above global; attempts are reported.

Usage:
    python rules/loader.py M3 --client manulife
    python rules/loader.py M3 --client manulife --upload path/to/upload.yaml --json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

RULES_DIR = Path(__file__).parent
LAYER_ORDER = ["global", "module_upload", "client", "project"]
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@dataclass
class LayerFile:
    layer: str
    source: str
    rules: list[dict] = field(default_factory=list)
    overrides: list[dict] = field(default_factory=list)
    disables: list[str] = field(default_factory=list)
    placeholders: dict = field(default_factory=dict)
    settings: dict = field(default_factory=dict)         # e.g. strict_rulebook_only: false
    enables: list[str] = field(default_factory=list)     # extension rules this layer switches on in strict mode


@dataclass
class MergeReport:
    rejected: list[dict] = field(default_factory=list)   # attempts to change locked rules
    unresolved_placeholders: set[str] = field(default_factory=set)
    unknown_overrides: list[dict] = field(default_factory=list)
    suppressed: list[str] = field(default_factory=list)  # extension rules left out by strict rulebook-only mode
    strict: bool = True


def clients_dirs() -> list[Path]:
    """Where client layers are looked up: the platform's profiles folder, then this package."""
    found = [Path(p) for p in os.environ.get("COIE_CLIENTS_DIR", "").split(os.pathsep) if p]
    return [*found, RULES_DIR / "clients"]


def client_layer_path(client: str) -> Path:
    """The client's layer file (the first folder that has it; else the bundled path)."""
    for folder in clients_dirs():
        path = folder / f"{client}.yaml"
        if path.exists():
            return path
    return RULES_DIR / "clients" / f"{client}.yaml"


def load_layer(path: Path, layer: str) -> LayerFile:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return LayerFile(
        layer=layer,
        source=str(path),
        rules=data.get("rules") or [],
        overrides=data.get("overrides") or [],
        disables=data.get("disables") or [],
        placeholders=data.get("placeholders") or {},
        settings=data.get("settings") or {},
        enables=data.get("enables") or [],
    )


def strict_mode(layers: list[LayerFile]) -> bool:
    """Strict rulebook-only mode: ON unless the environment (COIE_STRICT_RULEBOOK=0) or the highest
    layer that states `settings.strict_rulebook_only` turns it off."""
    env = os.getenv("COIE_STRICT_RULEBOOK", "").strip().lower()
    if env in ("0", "false", "no", "off"):
        return False
    if env in ("1", "true", "yes", "on"):
        return True
    strict = True
    for lf in sorted(layers, key=lambda l: LAYER_ORDER.index(l.layer)):
        if "strict_rulebook_only" in lf.settings:
            strict = bool(lf.settings["strict_rulebook_only"])
    return strict


def merge(layers: list[LayerFile]) -> tuple[dict[str, dict], dict, MergeReport]:
    """Merge layers in LAYER_ORDER. Returns (rules by id, placeholders, report)."""
    layers = sorted(layers, key=lambda l: LAYER_ORDER.index(l.layer))
    rules: dict[str, dict] = {}
    placeholders: dict = {}
    report = MergeReport()

    for lf in layers:
        placeholders.update({k: v for k, v in lf.placeholders.items() if v is not None})

        for rule in lf.rules:
            rule = copy.deepcopy(rule)
            rule.setdefault("overridable", True)
            rule["source_layer"] = lf.layer
            existing = rules.get(rule["id"])
            if existing and not existing["overridable"]:
                report.rejected.append({"id": rule["id"], "layer": lf.layer, "attempt": "replace"})
                continue
            rules[rule["id"]] = rule

        for ov in lf.overrides:
            target = rules.get(ov["id"])
            if target is None:
                report.unknown_overrides.append({"id": ov["id"], "layer": lf.layer})
                continue
            if not target["overridable"]:
                report.rejected.append({"id": ov["id"], "layer": lf.layer, "attempt": "override"})
                continue
            for key, value in ov.items():
                if key == "id":
                    continue
                if key == "params" and isinstance(target.get("params"), dict):
                    target["params"].update(value)        # partial param override
                else:
                    target[key] = value
            target["source_layer"] = lf.layer

        for rid in lf.disables:
            target = rules.get(rid)
            if target is None:
                report.unknown_overrides.append({"id": rid, "layer": lf.layer})
            elif not target["overridable"]:
                report.rejected.append({"id": rid, "layer": lf.layer, "attempt": "disable"})
            else:
                target["disabled"] = True
                target["source_layer"] = lf.layer

    # Strict rulebook-only mode (F11): extension rules — checks COIE added beyond the source
    # rulebook — stay out unless a layer enables them. Safety/process extensions are exempt.
    report.strict = strict_mode(layers)
    if report.strict:
        enabled = {rid for lf in layers for rid in lf.enables}
        for rid, r in rules.items():
            if r.get("origin") == "extension" and not r.get("strict_exempt") and rid not in enabled and not r.get("disabled"):
                r["disabled"] = True
                r["disabled_reason"] = "strict rulebook-only mode"
                report.suppressed.append(rid)

    return rules, placeholders, report


def fill(text: str, placeholders: dict, report: MergeReport) -> str:
    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key in placeholders:
            return str(placeholders[key])
        report.unresolved_placeholders.add(key)
        return m.group(0)
    return PLACEHOLDER.sub(sub, text)


def fill_value(value, placeholders: dict, report: MergeReport):
    """Fill placeholders in nested params. A value that is exactly one placeholder keeps
    the placeholder's type (bool, int, ...) instead of becoming a string."""
    if isinstance(value, dict):
        return {k: fill_value(v, placeholders, report) for k, v in value.items()}
    if isinstance(value, list):
        return [fill_value(v, placeholders, report) for v in value]
    if isinstance(value, str):
        whole = PLACEHOLDER.fullmatch(value)
        if whole and whole.group(1) in placeholders:
            return placeholders[whole.group(1)]
        return fill(value, placeholders, report)
    return value


def rules_for_module(rules: dict[str, dict], module: str) -> list[dict]:
    out = []
    for r in rules.values():
        if r.get("disabled"):
            continue
        mods = r.get("modules", [])
        if "*" in mods or module in mods:
            out.append(r)
    return sorted(out, key=lambda r: (r["severity"] != "blocker", r["id"]))


def render_rule(r: dict, placeholders: dict, report: MergeReport) -> str:
    line = f"- [{r['id']}] ({r['severity']}{', locked' if not r['overridable'] else ''}) {r['text']}"
    params = r.get("params")
    if params:
        line += "\n    params: " + json.dumps(params, ensure_ascii=False)
    return fill(line, placeholders, report)


def all_rules(client: str | None, uploads: list[Path], project: Path | None) -> dict[str, dict]:
    """The merged rule set across every module (used by the Conflict Engine for precedence)."""
    layers = [load_layer(RULES_DIR / "global" / "rulebook.yaml", "global")]
    if client:
        layers.append(load_layer(client_layer_path(client), "client"))
    for up in uploads:
        layers.append(load_layer(up, "module_upload"))
    if project:
        layers.append(load_layer(project, "project"))
    rules, _, _ = merge(layers)
    return {rid: r for rid, r in rules.items() if not r.get("disabled")}


def build_prompt(module: str, client: str | None, uploads: list[Path], project: Path | None):
    layers = [load_layer(RULES_DIR / "global" / "rulebook.yaml", "global")]
    if client:
        layers.append(load_layer(client_layer_path(client), "client"))
    for up in uploads:
        layers.append(load_layer(up, "module_upload"))
    if project:
        layers.append(load_layer(project, "project"))

    rules, placeholders, report = merge(layers)
    active = rules_for_module(rules, module)
    for r in active:                                   # fill placeholders inside params too
        if isinstance(r.get("params"), dict):
            r["params"] = fill_value(r["params"], placeholders, report)

    preamble = (RULES_DIR / "global" / "preamble.md").read_text(encoding="utf-8")
    preamble = re.sub(r"<!--.*?-->\s*", "", preamble, flags=re.S)
    preamble = fill(preamble, placeholders, report)

    rule_block = "\n".join(render_rule(r, placeholders, report) for r in active)
    prompt = (
        f"{preamble.rstrip()}\n\n"
        f"# Active rules for module {module}\n\n"
        f"Rules marked `locked` cannot be overridden. Cite rule IDs in every finding.\n\n"
        f"{rule_block}\n"
    )
    return prompt, active, report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module", help="Module code, e.g. M3 or DELIVERABLE")
    ap.add_argument("--client")
    ap.add_argument("--upload", action="append", default=[], type=Path, help="module-scoped rule upload (repeatable)")
    ap.add_argument("--project", type=Path)
    ap.add_argument("--json", action="store_true", help="print the merged rule objects instead of the prompt")
    args = ap.parse_args()

    prompt, active, report = build_prompt(args.module, args.client, args.upload, args.project)

    if args.json:
        print(json.dumps({"module": args.module, "rules": active, "report": {
            "rejected": report.rejected,
            "unknown_overrides": report.unknown_overrides,
            "unresolved_placeholders": sorted(report.unresolved_placeholders),
        }}, indent=2, ensure_ascii=False))
    else:
        print(prompt)

    if report.rejected or report.unknown_overrides or report.unresolved_placeholders:
        print("\n# --- loader report ---", file=sys.stderr)
        for r in report.rejected:
            print(f"REJECTED  {r['layer']} tried to {r['attempt']} locked rule {r['id']}", file=sys.stderr)
        for r in report.unknown_overrides:
            print(f"UNKNOWN   {r['layer']} references rule {r['id']} which does not exist", file=sys.stderr)
        for p in sorted(report.unresolved_placeholders):
            print(f"UNFILLED  {{{{{p}}}}} has no value in any layer", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
