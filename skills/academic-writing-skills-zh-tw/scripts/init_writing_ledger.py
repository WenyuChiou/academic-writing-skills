#!/usr/bin/env python3
"""Opt-in manuscript writing ledger, stable-anchor outline, and anti-regression rule store.

Creates and maintains `<dir>/.writing/<stem>.ledger.json`, readable `<stem>.outline.md`,
and isolated mutable pass history `<stem>.history.jsonl`. Never invoked automatically
during single-pass execution unless the user or workflow explicitly runs this script.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_context_envelope import (  # noqa: E402
    annotate_manuscript_blocks,
    compute_content_anchor,
    load_manuscript_blocks,
    split_sentences,
    validate_state_object,
)

DEFAULT_STYLE_CAPS: dict[str, Any] = {
    "max_inline_interval_brackets": 2,
    "max_paragraph_decimals": 4,
    "max_decimals_per_100_words": 2.5,
    "max_consecutive_same_opener": 2,
    "max_we_opener_share": 0.25,
    "min_opener_entropy_norm": 0.55,
    "avoid_stock_phrases": True,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text.strip()))


def _opening_sentence(text: str) -> str:
    sents = split_sentences(text)
    if sents:
        return sents[0][:240]
    return re.sub(r"\s+", " ", text).strip()[:240]


def _default_human_authored() -> dict[str, Any]:
    return {
        "function": "",
        "claim": "",
        "evidence_slots": [],
        "bridge_to": "",
    }


def build_outline_nodes(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build hierarchical 1..5 level outline nodes with stable content anchors."""
    counters = [0, 0, 0, 0, 0]
    current_heading_level = 0
    nodes: list[dict[str, Any]] = []

    for idx, block in enumerate(blocks):
        is_heading = bool(block.get("is_heading"))
        if is_heading:
            raw_lvl = block.get("heading_level")
            level = min(max(int(raw_lvl) if raw_lvl is not None else 1, 1), 5)
            current_heading_level = level
        else:
            level = min(max(current_heading_level + 1, 1), 5)

        counters[level - 1] += 1
        for k in range(level, 5):
            counters[k] = 0
        # Ensure ancestor levels are non-zero if a document skips a heading level
        for k in range(level - 1):
            if counters[k] == 0:
                counters[k] = 1

        decimal_path = ".".join(str(counters[k]) for k in range(level))
        text = str(block.get("text") or "")
        nodes.append(
            {
                "node_id": f"N{idx + 1:04d}",
                "block_id": str(block.get("id") or f"P{idx + 1:03d}"),
                "content_anchor": compute_content_anchor(text),
                "level": level,
                "decimal_path": decimal_path,
                "kind": "heading" if is_heading else str(block.get("kind") or "paragraph"),
                "section_role": str(block.get("section_role") or "other"),
                "section_heading": str(block.get("section_heading") or ""),
                "human_authored": _default_human_authored(),
                "auto_snapshot": {
                    "opening_sentence": " ".join(text.split())[:240] if is_heading else _opening_sentence(text),
                    "word_count": 0 if is_heading else _word_count(text),
                },
            }
        )
    return nodes


def sync_ledger_outline(
    ledger: dict[str, Any],
    blocks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Refresh auto_snapshot and outline structure while preserving all human_authored fields."""
    new_nodes = build_outline_nodes(blocks)
    old_nodes_raw = ledger.get("outline") if isinstance(ledger.get("outline"), list) else []
    old_nodes = [n for n in old_nodes_raw if isinstance(n, dict)]

    by_anchor: dict[str, list[int]] = {}
    for idx_o, node in enumerate(old_nodes):
        anc = str(node.get("content_anchor") or "")
        if anc:
            by_anchor.setdefault(anc, []).append(idx_o)

    used_old: set[int] = set()
    matched_idx_by_new: dict[int, int] = {}

    # Pass 1: reserve exact content_anchor matches first so insertions cannot steal/duplicate notes.
    for idx_n, node in enumerate(new_nodes):
        for idx_o in by_anchor.get(node["content_anchor"], []):
            if idx_o not in used_old:
                used_old.add(idx_o)
                matched_idx_by_new[idx_n] = idx_o
                break

    # Pass 2: allow positional fallback only for unambiguous in-place edits within a (section_role, kind) group
    # where unmatched old and new counts are equal (no insertion/deletion shift) and block_id matches.
    unmatched_new_groups: dict[tuple[str, str], list[int]] = {}
    unmatched_old_groups: dict[tuple[str, str], list[int]] = {}
    for idx_n, node in enumerate(new_nodes):
        if idx_n not in matched_idx_by_new:
            key = (str(node.get("section_role") or ""), str(node.get("kind") or ""))
            unmatched_new_groups.setdefault(key, []).append(idx_n)
    for idx_o, old_node in enumerate(old_nodes):
        if idx_o not in used_old:
            key = (str(old_node.get("section_role") or ""), str(old_node.get("kind") or ""))
            unmatched_old_groups.setdefault(key, []).append(idx_o)

    for key, new_idxs in unmatched_new_groups.items():
        old_idxs = unmatched_old_groups.get(key, [])
        if len(new_idxs) != len(old_idxs):
            continue
        by_bid: dict[str, list[int]] = {}
        for idx_o in old_idxs:
            bid = str(old_nodes[idx_o].get("block_id") or "")
            if bid:
                by_bid.setdefault(bid, []).append(idx_o)
        for idx_n in new_idxs:
            bid = str(new_nodes[idx_n].get("block_id") or "")
            cands = by_bid.get(bid, [])
            if len(cands) == 1 and cands[0] not in used_old:
                idx_o = cands[0]
                used_old.add(idx_o)
                matched_idx_by_new[idx_n] = idx_o

    merged: list[dict[str, Any]] = []
    for idx_n, node in enumerate(new_nodes):
        idx_o = matched_idx_by_new.get(idx_n)
        matched = old_nodes[idx_o] if idx_o is not None else None
        if matched is not None and isinstance(matched.get("human_authored"), dict):
            preserved = dict(_default_human_authored())
            preserved.update(matched["human_authored"])
            node["human_authored"] = preserved
        merged.append(node)

    prev_unmatched = [
        item for item in (ledger.get("unmatched_annotated_nodes") or [])
        if isinstance(item, dict)
    ]
    new_unmatched: list[dict[str, Any]] = []
    for idx_o, old_node in enumerate(old_nodes):
        if idx_o in used_old:
            continue
        ha = old_node.get("human_authored")
        if isinstance(ha, dict) and any(bool(v) for v in ha.values()):
            new_unmatched.append({
                "old_block_id": str(old_node.get("block_id") or ""),
                "old_content_anchor": str(old_node.get("content_anchor") or ""),
                "section_role": str(old_node.get("section_role") or ""),
                "human_authored": ha,
            })

    # Carry forward previously preserved unmatched annotations across routine syncs until explicitly resolved.
    combined_unmatched: list[dict[str, Any]] = []
    seen_unmatched: set[tuple[str, str, str]] = set()
    for entry in (*prev_unmatched, *new_unmatched):
        ha_sig = json.dumps(entry.get("human_authored") or {}, sort_keys=True, ensure_ascii=False)
        sig = (
            str(entry.get("old_block_id") or ""),
            str(entry.get("old_content_anchor") or ""),
            ha_sig,
        )
        if sig not in seen_unmatched:
            seen_unmatched.add(sig)
            combined_unmatched.append(entry)

    updated = dict(ledger)
    updated["outline"] = merged
    if combined_unmatched:
        updated["unmatched_annotated_nodes"] = combined_unmatched
    else:
        updated.pop("unmatched_annotated_nodes", None)
    updated["synced_at"] = _now_iso()
    return updated


def render_outline_markdown(ledger: dict[str, Any], extended_outline: bool = False) -> str:
    """Render a human-readable Markdown outline from a writing ledger."""
    title = str(ledger.get("title") or Path(str(ledger.get("manuscript") or "manuscript")).stem)
    lines: list[str] = [
        f"# Writing Outline & Active Principles: {title}",
        "",
        f"- **Manuscript:** `{ledger.get('manuscript', '')}`",
        f"- **History Log (isolated):** `{ledger.get('history_file', '')}`",
        "",
        "## Active Style Caps",
    ]
    caps = ledger.get("active_style_caps") or {}
    if isinstance(caps, dict) and caps:
        for k, v in sorted(caps.items()):
            lines.append(f"- `{k}`: `{v}`")
    else:
        lines.append("- (none)")

    lines.extend(["", "## Learned Anti-Regression Rules"])
    rules = ledger.get("learned_anti_regression_rules") or []
    active_rules = [r for r in rules if isinstance(r, dict) and r.get("active", True) and not r.get("superseded_by")]
    if active_rules:
        for r in active_rules:
            roles = ", ".join(r.get("scope_roles") or []) or "global"
            lines.append(
                f"- **[{r.get('id', 'RULE')}]** ({r.get('kind', 'anti_regression')}, {r.get('severity', 'advisory')}, scope=`{roles}`): {r.get('text', '')}"
            )
    else:
        lines.append("- (none)")

    lines.extend(["", "## Outline" + (" (Extended 5-Level Decimal View)" if extended_outline else "")])
    for node in (ledger.get("outline") or []):
        if not isinstance(node, dict):
            continue
        kind = node.get("kind", "paragraph")
        if not extended_outline and kind != "heading":
            continue
        lvl = min(max(int(node.get("level", 1)), 1), 5)
        indent = "  " * (lvl - 1)
        dec = node.get("decimal_path", str(lvl))
        bid = node.get("block_id", "")
        anc = node.get("content_anchor", "")
        snap = node.get("auto_snapshot") or {}
        human = node.get("human_authored") or {}
        opening = str(snap.get("opening_sentence") or "")
        wc = snap.get("word_count", 0)
        suffix = f" ({wc}w)" if kind != "heading" else (
            f" [{node['section_role']}]" if node.get("section_role", "other") != "other" else "")
        lines.append(f"{indent}- **{dec}** `[{bid} | anchor:{anc}]` {opening}{suffix}")
        for hkey in ("function", "claim", "bridge_to"):
            hval = str(human.get(hkey) or "").strip()
            if hval:
                lines.append(f"{indent}  - *{hkey}*: {hval}")
        slots = human.get("evidence_slots") or []
        if slots:
            lines.append(f"{indent}  - *evidence_slots*: {', '.join(str(s) for s in slots)}")

    return "\n".join(lines).rstrip() + "\n"


def record_anti_regression_rule(
    ledger: dict[str, Any],
    raw_rule: str,
    *,
    rule_id: str | None = None,
    kind: str = "anti_regression",
    severity: str = "advisory",
    scope_roles: list[str] | None = None,
    supersedes: str | None = None,
    active: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Append or update an anti-regression rule in the ledger without touching history."""
    rules: list[dict[str, Any]] = [
        dict(r) for r in (ledger.get("learned_anti_regression_rules") or []) if isinstance(r, dict)
    ]
    parsed: dict[str, Any] = {}
    stripped = raw_rule.strip()
    if stripped.startswith("{"):
        loaded = json.loads(stripped)
        if not isinstance(loaded, dict):
            raise ValueError("--record-rule JSON payload must be an object")
        parsed = loaded

    eff_text = str(parsed.get("text") or parsed.get("rule") or ("" if parsed else stripped)).strip()
    if not eff_text:
        raise ValueError("Recorded rule text must not be empty")

    existing_ids = {str(r.get("id")) for r in rules if r.get("id")}
    eff_id = str(rule_id or parsed.get("id") or "").strip()
    if not eff_id:
        idx = len(rules) + 1
        while f"RULE{idx:03d}" in existing_ids:
            idx += 1
        eff_id = f"RULE{idx:03d}"

    eff_roles = (
        list(parsed.get("scope_roles"))
        if isinstance(parsed.get("scope_roles"), list)
        else (scope_roles or [])
    )
    eff_roles = [str(r).strip() for r in eff_roles if str(r).strip()]
    eff_kind = str(parsed.get("kind") or kind or "anti_regression").strip()
    eff_severity = str(parsed.get("severity") or severity or "advisory").strip()
    eff_active = bool(parsed["active"]) if "active" in parsed else active
    eff_superseded_by = parsed.get("superseded_by", None)

    if supersedes:
        for r in rules:
            if r.get("id") == supersedes:
                r["active"] = False
                r["superseded_by"] = eff_id

    new_rule = {
        "id": eff_id,
        "text": eff_text,
        "active": eff_active,
        "scope_roles": eff_roles,
        "superseded_by": eff_superseded_by,
        "kind": eff_kind,
        "severity": eff_severity,
    }

    replaced = False
    for i, r in enumerate(rules):
        if r.get("id") == eff_id:
            rules[i] = new_rule
            replaced = True
            break
    if not replaced:
        rules.append(new_rule)

    updated = dict(ledger)
    updated["learned_anti_regression_rules"] = rules
    updated["synced_at"] = _now_iso()
    return updated, new_rule


def append_pass_history(history_path: Path, entry: dict[str, Any]) -> None:
    """Append one mutable pass-history event to .writing/<stem>.history.jsonl."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    record = {"timestamp": _now_iso(), **entry}
    with history_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _seed_caps_from_state(state_path: Path | None) -> dict[str, Any]:
    caps = dict(DEFAULT_STYLE_CAPS)
    if state_path is None:
        return caps
    if not state_path.is_file():
        raise FileNotFoundError(f"State file not found: {state_path}")
    state_obj = validate_state_object(json.loads(state_path.read_text(encoding="utf-8")), state_path)
    sp = state_obj.get("style_profile") or {}
    if isinstance(sp, dict):
        for k in ("max_inline_interval_brackets", "max_paragraph_decimals", "max_decimals_per_100_words"):
            if sp.get(k) is not None:
                caps[k] = sp[k]
    return caps


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path, help="Path to .docx, .tex, or .md manuscript")
    parser.add_argument("--init-ledger", action="store_true", help="Initialize .writing/<stem>.ledger.json and outline")
    parser.add_argument("--sync", action="store_true", help="Sync auto_snapshot outline while preserving human_authored fields")
    parser.add_argument("--record-rule", default=None, help="Record an anti-regression rule (plain text or JSON object)")
    parser.add_argument("--rule-id", default=None, help="Optional explicit rule ID")
    parser.add_argument("--rule-kind", default="anti_regression", help="Rule kind (default: anti_regression)")
    parser.add_argument("--rule-severity", default="advisory", help="Rule severity (default: advisory)")
    parser.add_argument("--scope-roles", default=None, help="Comma-separated section roles for --record-rule")
    parser.add_argument("--supersedes", default=None, help="Optional rule ID superseded by --record-rule")
    parser.add_argument("--extended-outline", action="store_true", help="Render 5-level decimal paragraph+heading view in outline.md")
    parser.add_argument("--workdir", type=Path, default=None, help="Base directory for .writing/ (defaults to manuscript parent)")
    parser.add_argument("--state", type=Path, default=None, help="Optional manuscript_state.json to seed style caps")
    parser.add_argument("--force", action="store_true", help="Allow --init-ledger to overwrite existing ledger")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    args = parser.parse_args(argv)

    try:
        ms_path = args.manuscript.expanduser().resolve()
        if not ms_path.is_file():
            raise FileNotFoundError(f"Manuscript file not found: {ms_path}")

        base_dir = args.workdir.expanduser().resolve() if args.workdir is not None else ms_path.parent
        writing_dir = base_dir / ".writing"
        stem = ms_path.stem
        ledger_path = writing_dir / f"{stem}.ledger.json"
        outline_path = writing_dir / f"{stem}.outline.md"
        history_path = writing_dir / f"{stem}.history.jsonl"

        blocks, source_sha, _stats = load_manuscript_blocks(ms_path)
        annotate_manuscript_blocks(blocks)
        title = stem
        for b in blocks[:4]:
            if b.get("kind") != "table":
                title = str(b.get("text") or "").lstrip("# ").strip() or stem
                break

        do_init = args.init_ledger or (not args.sync and args.record_rule is None)
        if args.init_ledger and ledger_path.exists() and not args.sync and not args.force:
            raise FileExistsError(f"Refusing to overwrite existing ledger without --sync or --force: {ledger_path}")

        if ledger_path.exists() and not (args.init_ledger and args.force):
            ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
            if not isinstance(ledger, dict):
                raise ValueError(f"Existing ledger is not a JSON object: {ledger_path}")
        else:
            ledger = {
                "schema": "writing_ledger.v1",
                "manuscript": ms_path.name,
                "source_sha256": source_sha,
                "title": title,
                "created_at": _now_iso(),
                "synced_at": _now_iso(),
                "history_file": history_path.name,
                "active_style_caps": _seed_caps_from_state(args.state),
                "learned_anti_regression_rules": [],
                "outline": build_outline_nodes(blocks),
            }

        if args.sync or (do_init and ledger_path.exists() and args.force):
            ledger["manuscript"] = ms_path.name
            ledger["source_sha256"] = source_sha
            ledger["title"] = title
            ledger = sync_ledger_outline(ledger, blocks)

        recorded_rule: dict[str, Any] | None = None
        if args.record_rule is not None:
            roles_list = [r.strip() for r in args.scope_roles.split(",") if r.strip()] if args.scope_roles else []
            ledger, recorded_rule = record_anti_regression_rule(
                ledger,
                args.record_rule,
                rule_id=args.rule_id,
                kind=args.rule_kind,
                severity=args.rule_severity,
                scope_roles=roles_list,
                supersedes=args.supersedes,
            )

        writing_dir.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        outline_md = render_outline_markdown(ledger, extended_outline=args.extended_outline)
        outline_path.write_text(outline_md, encoding="utf-8")
        if not history_path.exists():
            history_path.write_text("", encoding="utf-8")

        result = {
            "status": "PASS",
            "ledger_path": str(ledger_path),
            "outline_path": str(outline_path),
            "history_path": str(history_path),
            "outline_nodes": len(ledger.get("outline") or []),
            "active_rules": sum(
                1
                for r in (ledger.get("learned_anti_regression_rules") or [])
                if isinstance(r, dict) and r.get("active", True) and not r.get("superseded_by")
            ),
            "extended_outline": bool(args.extended_outline),
            "recorded_rule": recorded_rule,
        }
        if args.as_json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"Ledger: {ledger_path}\nOutline: {outline_path}\nHistory: {history_path}")
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
