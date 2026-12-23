#!/usr/bin/env python3
"""Audit the exact candidate passage against project terminology and prose rules."""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from audit_prose_patterns import audit_text as audit_prose_text, compute_prose_metrics
from audit_reader_flow import reader_lines, reader_review
from audit_text_consistency import applies_to_role, artifact_role, audit_fragment, docx_text


MANUAL_CHECKS = [
    "paragraph contract and adjacent-paragraph flow",
    "claim scope and preservation of locked meaning",
    "functional transitions and cumulative information flow",
    "literature-example ordering from broad context to the closest precedent and gap, or another explicit evidentiary logic",
    "function-preserving concision and sentence rhythm",
    "sentence-opening families and repeated clause shapes, including We first/We then/We next; preserve necessary procedural order without cosmetic synonym or voice rotation",
    "natural scholarly subjects, syntax, and disciplinary accessibility",
    "reader accessibility, including nonessential field shorthand, transition templates, and indirect verbs",
    "claim-to-citation support and reference-list changes",
    "observable stock or AI-like prose features without authorship inference",
    "dash and hyphen style, including grammatical role, established open compounds, density, and suspended compounds",
    "necessary technical repetition versus avoidable restatement",
    "host-journal register and plain-language functional explanation at first use of guest-domain or statistical terms",
    "cross-surface propagation of bundled condition caveats, denominators, and legacy-versus-primary construct scope",
    "guided 5-step Results arc for non-specialists (purpose -> display orientation -> selective high-value metrics -> immediate so what -> macro-to-micro and shallow-to-deep link to hypotheses/SQ/overarching goal)",
    "cross-disciplinary disambiguation of everyday polysemous modifiers (local, conditioning, calibration, agent) and While-clause anti-echo compression",
    "two-stage pre-writing evidence-value triage and selective numeric reporting (report exact numbers only when calibrating gap magnitude, shifting interval verdicts, or anchoring substantive item-group/subgroup exceptions; reconcile Mode R omissions against downstream sections)",
]


def audit_profile(state: dict) -> list[dict]:
    findings: list[dict] = []
    if not (state.get("style_profile") or state.get("terminology") or state.get("semantic_locks")):
        findings.append({"code": "CAND001", "message": "no project terminology or style profile was loaded"})
    for index, lock in enumerate(state.get("semantic_locks", []), start=1):
        missing = [key for key in ("id", "kind", "canonical") if not str(lock.get(key, "")).strip()]
        if missing:
            findings.append({
                "code": "CAND002",
                "message": f"semantic_locks[{index}] is not auditable; missing {', '.join(missing)}",
            })
    for index, term in enumerate(state.get("terminology", []), start=1):
        if not str(term.get("id", term.get("concept", ""))).strip() or not str(term.get("preferred", "")).strip():
            findings.append({
                "code": "CAND003",
                "message": f"terminology[{index}] requires an id or concept and a preferred term",
            })
        if term.get("status") == "PROPOSED":
            findings.append({
                "code": "CAND004",
                "message": f"terminology[{index}] is proposed, not confirmed; keep it in terminology_proposals",
            })
    return findings


_COUNT_AGGREGATED_PROSE_CODES = {
    "PROSE001", "PROSE002", "PROSE003", "PROSE004",
    "PROSE005", "PROSE007", "PROSE011",
}


def _classify_profile_status(state: dict, findings: list[dict], *, no_state: bool = False) -> str:
    if no_state:
        return "builtin_defaults_only"
    if any(str(item.get("code", "")).startswith("CAND00") for item in findings):
        return "unconfigured"
    profile = state.get("style_profile") or {}
    has_confirmed = bool(
        state.get("terminology")
        or state.get("semantic_locks")
        or any(
            profile.get(key)
            for key in (
                "protected_terms",
                "allowed_repetitions",
                "discouraged_phrases",
                "preferred_open_compounds",
                "allow_parallel_openers",
            )
        )
    )
    return "project_confirmed" if has_confirmed else "builtin_defaults_only"


def _expand_prose_occurrences(
    text: str,
    scope_key: str,
    state: dict,
    block_id: str | None = None,
) -> dict[tuple[str, str, str, int], dict[str, Any]]:
    raw_findings = audit_prose_text(text, scope_key, state)
    occ_counts: dict[tuple[str, str, str], int] = defaultdict(int)
    occurrences: dict[tuple[str, str, str, int], dict[str, Any]] = {}
    for finding in raw_findings:
        code = str(finding.get("code", ""))
        raw_match = str(finding.get("match", finding.get("message", "")))
        match_norm = re.sub(r"\s+", " ", raw_match.strip().casefold())
        repeat = max(1, int(finding.get("count", 1))) if code in _COUNT_AGGREGATED_PROSE_CODES else 1
        for _ in range(repeat):
            occ_idx = occ_counts[(scope_key, code, match_norm)]
            occ_counts[(scope_key, code, match_norm)] += 1
            key = (scope_key, code, match_norm, occ_idx)
            entry: dict[str, Any] = {
                "key": [scope_key, code, match_norm, occ_idx],
                "block_id": block_id,
                "label": scope_key,
                "code": code,
                "match": raw_match,
                "match_norm": match_norm,
                "occ_idx": occ_idx,
                "severity": finding.get("severity", "standard"),
                "message": finding.get("message", ""),
            }
            if "paragraph" in finding:
                entry["paragraph"] = finding["paragraph"]
            if "metrics" in finding:
                entry["metrics"] = finding["metrics"]
            occurrences[key] = entry
    return occurrences


def compute_prose_diff(
    before_text: str | None,
    after_text: str,
    label: str,
    state: dict,
    block_id: str | None = None,
) -> dict[str, Any]:
    """Compute occurrence-level before-vs-after prose findings and cadence/opener metrics."""
    scope_key = block_id or label
    after_entries = _expand_prose_occurrences(after_text, scope_key, state, block_id=block_id)
    after_metrics = compute_prose_metrics(after_text, state)

    if before_text is None:
        no_baseline = list(after_entries.values())
        return {
            "label": label,
            "block_id": block_id,
            "has_baseline": False,
            "introduced": [],
            "resolved": [],
            "persisting": [],
            "no_baseline": no_baseline,
            "before_metrics": None,
            "after_metrics": after_metrics,
            "summary": {
                "introduced_count": 0,
                "resolved_count": 0,
                "persisting_count": 0,
                "no_baseline_count": len(no_baseline),
            },
        }

    before_entries = _expand_prose_occurrences(before_text, scope_key, state, block_id=block_id)
    before_metrics = compute_prose_metrics(before_text, state)
    introduced = [entry for key, entry in after_entries.items() if key not in before_entries]
    resolved = [entry for key, entry in before_entries.items() if key not in after_entries]
    persisting = [entry for key, entry in after_entries.items() if key in before_entries]
    return {
        "label": label,
        "block_id": block_id,
        "has_baseline": True,
        "introduced": introduced,
        "resolved": resolved,
        "persisting": persisting,
        "no_baseline": [],
        "before_metrics": before_metrics,
        "after_metrics": after_metrics,
        "summary": {
            "introduced_count": len(introduced),
            "resolved_count": len(resolved),
            "persisting_count": len(persisting),
            "no_baseline_count": 0,
        },
    }


def check_context(state: dict, label: str, state_bytes: bytes | None = None) -> dict:
    """Bind scan evidence to its inputs without certifying semantic coverage."""
    role = artifact_role(state, label) if state_bytes is not None else None
    terms = state.get("terminology", []) if state_bytes is not None else []
    scoped = [term for term in terms if term.get("scope_roles")]
    scoped_rules = bool(scoped) or any(
        entry.get(key) for collection, key in (("semantic_locks", "required_roles"), ("facts", "scope_roles"))
        for entry in state.get(collection, [])
    )
    rule_paths = [
        "SKILL.md", "references/state-and-authority.md",
        "references/universal-integrity.md", "references/prose-and-citation-editing.md",
        "scripts/audit_candidate_text.py", "scripts/audit_text_consistency.py",
        "scripts/audit_prose_patterns.py",
    ]
    root = Path(__file__).resolve().parents[1]
    fingerprints = {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in rule_paths
    }
    project = state.get("project", {}) if state_bytes is not None else {}
    return {
        "state_sha256": hashlib.sha256(state_bytes).hexdigest() if state_bytes is not None else None,
        "project_id": project.get("id") if isinstance(project, dict) else None,
        "artifact_role": role,
        "scope_unresolved": role is None and scoped_rules,
        "rule_sha256": fingerprints,
        "terminology_coverage": {
            "registered_entries": len(terms),
            "applicable_entries": sum(applies_to_role(term, role, "scope_roles") for term in terms)
            if role is not None else sum(not term.get("scope_roles") for term in terms),
            "scope_unresolved": bool(role is None and scoped),
            "inventory_completeness_certified": False,
            "scan_basis": (
                "builtin_prose_defaults_only; no project state loaded"
                if state_bytes is None
                else "registered_patterns_only; contextual review remains required"
            ),
        },
    }


def audit_candidate(text: str, artifact: str, state: dict) -> list[dict]:
    findings = audit_profile(state)
    findings.extend(audit_fragment(text, artifact, state))
    findings.extend(audit_prose_text(text, artifact, state))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", help="manuscript_state.json (or candidate path when --no-state is set)")
    parser.add_argument("candidate", nargs="?", default=None, help="UTF-8 text file containing the exact candidate passage")
    parser.add_argument("--no-state", action="store_true", help="audit using built-in prose defaults without a state JSON file")
    parser.add_argument("--before", default=None, metavar="PATH", help="optional UTF-8 baseline passage for before-vs-after prose diff")
    parser.add_argument("--prose-diff", action="store_true", help="include occurrence-level prose diff and cadence/opener metrics")
    parser.add_argument("--label", default="candidate")
    parser.add_argument("--review-record", type=Path, help="optional JSON array of declared reviews for named units")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    try:
        if args.no_state:
            if args.candidate is not None:
                raise ValueError("unexpected extra positional argument when --no-state is set")
            state_bytes: bytes | None = None
            state: dict[str, Any] = {}
            candidate_path = Path(args.state).expanduser()
        else:
            if args.candidate is None:
                raise ValueError("candidate path is required unless --no-state is set")
            state_bytes = Path(args.state).expanduser().read_bytes()
            state = json.loads(state_bytes.decode("utf-8"))
            candidate_path = Path(args.candidate).expanduser()

        raw = candidate_path.read_bytes()
        text = docx_text(candidate_path) if candidate_path.suffix.lower() == ".docx" else raw.decode("utf-8-sig")
        findings = audit_prose_text(text, args.label, state) if args.no_state else audit_candidate(text, args.label, state)
        profile_loaded = (not args.no_state) and not any(item["code"].startswith("CAND00") for item in findings)
        profile_status = _classify_profile_status(state, findings, no_state=args.no_state)
        result: dict[str, Any] = {
            "status": "FINDINGS" if findings else "PASS",
            "candidate_sha256": hashlib.sha256(raw).hexdigest(),
            "profile_loaded": profile_loaded,
            "profile_status": profile_status,
            "findings": findings,
            "manual_checks_required": MANUAL_CHECKS,
            **check_context(state, args.label, state_bytes),
        }
        records = json.loads(args.review_record.read_text(encoding="utf-8-sig")) if args.review_record else []
        result["reader_review"] = reader_review(
            text, unit=args.label, digest=result["candidate_sha256"], records=records,
        )
        before_text: str | None = None
        if args.before is not None:
            before_raw = Path(args.before).expanduser().read_bytes()
            before_text = docx_text(Path(args.before).expanduser()) if args.before.lower().endswith(".docx") else before_raw.decode("utf-8-sig")
            result["before_sha256"] = hashlib.sha256(before_raw).hexdigest()
        if args.prose_diff or args.before is not None:
            result["prose_diff"] = compute_prose_diff(before_text, text, args.label, state)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        result = {
            "status": "ERROR", "candidate_sha256": None, "profile_loaded": False,
            "profile_status": "unconfigured",
            "findings": [{"code": "CAND000", "message": str(exc)}],
            "manual_checks_required": MANUAL_CHECKS,
        }

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['status']}: {len(result['findings'])} finding(s) (configured scan only)")
        print(f"{len(MANUAL_CHECKS)} manual checks remain; review syntax and sentence-to-sentence flow separately.")
        print(f"candidate_sha256: {result['candidate_sha256']}")
        if "reader_review" in result:
            print("\n".join(reader_lines(result["reader_review"])))
        if "terminology_coverage" in result:
            coverage = result["terminology_coverage"]
            print(f"terminology: {coverage['registered_entries']} registered entries; inventory completeness not certified")
            if result["scope_unresolved"]:
                print("artifact role unresolved: scoped matches are conservative diagnostics")
        if "prose_diff" in result:
            summary = result["prose_diff"]["summary"]
            print(
                "prose_diff: "
                f"+{summary['introduced_count']} introduced, "
                f"-{summary['resolved_count']} resolved, "
                f"={summary['persisting_count']} persisting, "
                f"{summary['no_baseline_count']} no_baseline"
            )
        for item in result["findings"]:
            print(f"{item['code']}: {item['message']} ({item.get('match', args.label)})")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
