#!/usr/bin/env python3
"""Initialize a manuscript state file without overwriting existing work."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _apply_seed_file(state: dict, seed_path: Path) -> None:
    """Seed state fields from an existing ledger or manuscript_state JSON while keeping schema_version 1.1."""
    if not seed_path.is_file():
        raise FileNotFoundError(f"Seed file not found: {seed_path}")
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    if not isinstance(seed, dict):
        raise ValueError(f"Seed file must contain a JSON object: {seed_path}")

    # Case 1: seeding from a .writing/<stem>.ledger.json
    if seed.get("schema") == "writing_ledger.v1" or "learned_anti_regression_rules" in seed or "active_style_caps" in seed:
        if seed.get("title") and not state["project"].get("title"):
            state["project"]["title"] = str(seed["title"])
        caps = seed.get("active_style_caps")
        if isinstance(caps, dict):
            sp = state.setdefault("style_profile", {})
            for k in ("max_inline_interval_brackets", "max_paragraph_decimals", "max_decimals_per_100_words"):
                if caps.get(k) is not None:
                    sp[k] = caps[k]
        rules = seed.get("learned_anti_regression_rules")
        if isinstance(rules, list):
            decisions = state.setdefault("decisions", [])
            for rule in rules:
                if not isinstance(rule, dict):
                    continue
                if not rule.get("active", True) or rule.get("superseded_by"):
                    continue
                decisions.append(
                    {
                        "id": str(rule.get("id") or "RULE"),
                        "decision": str(rule.get("text") or rule.get("rule") or ""),
                        "kind": str(rule.get("kind") or "anti_regression"),
                        "severity": str(rule.get("severity") or "advisory"),
                        "scope_roles": list(rule.get("scope_roles") or []),
                        "source": str(seed_path.name),
                    }
                )
        return

    # Case 2: seeding from an existing manuscript_state-like JSON
    if isinstance(seed.get("project"), dict):
        for k, v in seed["project"].items():
            if v and (k not in state["project"] or not state["project"][k] or state["project"][k] == "replace-with-project-id"):
                state["project"][k] = v
    if isinstance(seed.get("style_profile"), dict):
        state["style_profile"].update({k: v for k, v in seed["style_profile"].items() if v is not None})
    for col in ("semantic_locks", "terminology", "facts", "decisions"):
        if isinstance(seed.get(col), list) and seed[col]:
            state[col] = list(seed[col])
    if isinstance(seed.get("contract"), dict):
        for ck, cv in seed["contract"].items():
            if cv:
                state["contract"][ck] = cv


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="Target manuscript_state.json path")
    parser.add_argument("--project-id", default=None)
    parser.add_argument("--title", default=None)
    parser.add_argument("--seed-from", type=Path, default=None, help="Optional ledger or prior state JSON to seed from")
    args = parser.parse_args()

    target = Path(args.output).expanduser().resolve()
    if target.exists():
        parser.error(f"refusing to overwrite existing file: {target}")

    template = Path(__file__).resolve().parents[1] / "assets" / "manuscript_state_template.json"
    state = json.loads(template.read_text(encoding="utf-8"))
    if args.seed_from is not None:
        _apply_seed_file(state, args.seed_from.expanduser().resolve())
    state["schema_version"] = "1.1"
    if args.project_id:
        state["project"]["id"] = args.project_id
    if args.title:
        state["project"]["title"] = args.title

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
