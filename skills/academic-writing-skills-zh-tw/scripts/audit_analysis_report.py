#!/usr/bin/env python3
"""Pure-stdlib consumer gate for research-hub `.research/analysis_audit.json`.

Design invariants:
- Zero third-party dependencies (no PyYAML import, never imports research_hub).
- Never reads or trusts `report["project_root"]` (absolute local path).
- Only auto-discovers `.research/analysis_audit.json` when caller supplied an
  explicit `--project-root` (never falls back to `state.parent`).
- Blocks `SKIP` / empty audits and unaccepted `WARN` findings in submission or
  `--require-analysis-audit` mode.
- Uses chunked 1 MiB SHA-256 streaming with size pre-check for large datasets.
"""

from __future__ import annotations

import hashlib
import json
import re
import stat
from pathlib import Path
from typing import Any

EXPECTED_SCHEMA_VERSION = "analysis_verifier.v1"
REQUIRED_SNAPSHOT_FIELDS = ("inputs_manifest", "inputs_digest", "discovery", "project_scopes")
PLACEHOLDER_PROJECT_IDS = frozenset({"", "replace-with-project-id", "todo", "tbd", "<project-id>"})
WAIVER_RE = re.compile(r"^not[-_\s]?applicable\s*:\s*\S+", re.IGNORECASE)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
RESERVED_NAMES = frozenset(
    {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in range(1, 10)}
)
HASH_CHUNK_BYTES = 1024 * 1024
REPARSE_ATTR = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def _finding(code: str, message: str, artifact: str = ".research/analysis_audit.json") -> dict[str, Any]:
    return {
        "code": code,
        "severity": "error",
        "blocker": True,
        "artifact": artifact,
        "message": message,
    }


def _is_link_or_reparse(path: Path) -> bool:
    try:
        st = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE_ATTR)


def _is_safe_rel(rel: str, *, allow_dot: bool = False) -> bool:
    if not isinstance(rel, str):
        return False
    if allow_dot and rel == ".":
        return True
    if not rel or "\\" in rel or "\x00" in rel or "\n" in rel or "\r" in rel:
        return False
    if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        return False
    for part in rel.split("/"):
        if part in {"", ".", ".."} or part.endswith(".") or ":" in part:
            return False
        if part.split(".", 1)[0].lower() in RESERVED_NAMES:
            return False
    return True


def _resolve_in_root(root_resolved: Path, rel: str, *, allow_dot: bool = False) -> tuple[Path | None, str | None]:
    if not _is_safe_rel(rel, allow_dot=allow_dot):
        return None, f"unsafe relative path {rel!r}"
    if allow_dot and rel == ".":
        if _is_link_or_reparse(root_resolved):
            return None, "project root must not be a symlink or junction"
        return root_resolved, None
    cur = root_resolved
    if _is_link_or_reparse(cur):
        return None, "project root must not be a symlink or junction"
    for part in rel.split("/"):
        cur = cur / part
        if _is_link_or_reparse(cur):
            return None, f"path traverses symlink or junction: {rel!r}"
    try:
        resolved = cur.resolve()
    except OSError as exc:
        return None, f"cannot resolve {rel!r}: {exc}"
    if not resolved.is_relative_to(root_resolved):
        return None, f"path escapes project root: {rel!r}"
    return resolved, None


def _stream_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(HASH_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _clean_project_id(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    val = raw.strip()
    if not val or val.lower() in PLACEHOLDER_PROJECT_IDS:
        return None
    return val


def _has_empirical_indicators(root_resolved: Path) -> bool:
    exp_matrix = root_resolved / ".research" / "experiment_matrix.yml"
    if not _is_link_or_reparse(exp_matrix) and exp_matrix.is_file():
        return True
    root_runs = root_resolved / ".research" / "runs"
    if root_runs.is_dir() and not _is_link_or_reparse(root_runs):
        if any(p.is_file() for p in root_runs.glob("*.json")):
            return True
    projects_dir = root_resolved / ".research" / "projects"
    if projects_dir.is_dir() and not _is_link_or_reparse(projects_dir):
        for pdir in projects_dir.iterdir():
            if pdir.is_dir() and not _is_link_or_reparse(pdir):
                pruns = pdir / "runs"
                if pruns.is_dir() and not _is_link_or_reparse(pruns):
                    if any(p.is_file() for p in pruns.glob("*.json")):
                        return True
    return False


def _parse_accept_warn(raw: list[str] | str | None) -> set[str]:
    if not raw:
        return set()
    items = raw if isinstance(raw, list) else [raw]
    codes: set[str] = set()
    for entry in items:
        for tok in str(entry).split(","):
            val = tok.strip()
            if val:
                codes.add(val)
    return codes


def evaluate_analysis_audit(
    *,
    stage: str,
    explicit_audit_path: Path | None = None,
    explicit_project_root: Path | None = None,
    state_obj: dict[str, Any] | None = None,
    require_analysis_audit: bool = False,
    analysis_waiver: str | None = None,
    accept_warn_codes: list[str] | str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Validate `.research/analysis_audit.json` against snapshot & project invariants.

    Returns `(blocking_findings, metadata_dict)`.
    """
    waiver_text = analysis_waiver.strip() if isinstance(analysis_waiver, str) and analysis_waiver.strip() else None
    accepted_warns = _parse_accept_warn(accept_warn_codes)
    if waiver_text and explicit_audit_path is not None:
        return (
            [_finding("ANALYSIS001", "Cannot combine --analysis-waiver with --analysis-audit")],
            {"status": "blocked", "reason": "waiver_conflicts_with_explicit_audit", "waiver": waiver_text},
        )

    audit_path: Path | None = None
    root_resolved: Path | None = None
    if explicit_project_root is not None:
        root_resolved = explicit_project_root.expanduser().resolve()

    if explicit_audit_path is not None:
        raw_ap = explicit_audit_path.expanduser()
        if _is_link_or_reparse(raw_ap):
            return (
                [_finding("ANALYSIS005", f"analysis_audit file must not be a symlink or junction: {explicit_audit_path}")],
                {"status": "blocked", "reason": "linked_audit_file"},
            )
        audit_path = raw_ap.resolve()
    elif root_resolved is not None:
        research_dir = root_resolved / ".research"
        if _is_link_or_reparse(research_dir):
            return (
                [_finding("ANALYSIS005", "Auto-discovered .research directory must not be a symlink or junction")],
                {"status": "blocked", "reason": "linked_research_dir"},
            )
        candidate = research_dir / "analysis_audit.json"
        if _is_link_or_reparse(candidate):
            return (
                [_finding("ANALYSIS005", "Auto-discovered .research/analysis_audit.json must not be a symlink or junction")],
                {"status": "blocked", "reason": "linked_audit_file"},
            )
        if candidate.is_file():
            audit_path = candidate.resolve()

    if audit_path is None:
        if waiver_text is not None:
            if not WAIVER_RE.match(waiver_text):
                return (
                    [_finding("ANALYSIS001", f"--analysis-waiver must match 'not-applicable: <reason>' (got {waiver_text!r})")],
                    {"status": "blocked", "reason": "invalid_waiver", "waiver": waiver_text},
                )
            return [], {"status": "waived", "reason": "explicit_waiver", "waiver": waiver_text}

        empirical = _has_empirical_indicators(root_resolved) if root_resolved is not None else False
        if require_analysis_audit or (stage == "submission" and empirical):
            reason = (
                "required by --require-analysis-audit"
                if require_analysis_audit
                else "empirical indicators (.research/experiment_matrix.yml or runs/*.json) found at submission stage"
            )
            return (
                [_finding("ANALYSIS001", f"Missing .research/analysis_audit.json ({reason}); run `research-hub context check-analysis --write-report .research/analysis_audit.json` or supply --analysis-waiver \"not-applicable: <reason>\"")],
                {"status": "blocked", "reason": "missing_audit"},
            )
        skip_reason = (
            "no explicit --project-root or --analysis-audit supplied"
            if root_resolved is None
            else "no analysis_audit.json found and no empirical runs/matrix indicators detected"
        )
        return [], {"status": "not_performed", "reason": skip_reason}

    if not audit_path.is_file():
        return (
            [_finding("ANALYSIS001", f"Specified --analysis-audit file not found: {audit_path}", str(audit_path))],
            {"status": "blocked", "reason": "missing_audit_file"},
        )

    try:
        report = json.loads(audit_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return (
            [_finding("ANALYSIS002", f"Invalid analysis_audit JSON: {exc}")],
            {"status": "blocked", "reason": "invalid_json"},
        )

    if not isinstance(report, dict):
        return (
            [_finding("ANALYSIS002", "analysis_audit JSON root must be an object")],
            {"status": "blocked", "reason": "invalid_root"},
        )

    # ANALYSIS007: explicit waiver must not silently override a FAIL analysis_audit.json
    if waiver_text is not None and str(report.get("verdict", "")).upper() == "FAIL":
        return (
            [_finding("ANALYSIS007", f"--analysis-waiver conflicts with auto-discovered failing analysis_audit.json (verdict=FAIL); resolve empirical failure or remove stale report before waiving")],
            {"status": "blocked", "reason": "waiver_conflicts_with_failing_audit", "waiver": waiver_text},
        )

    if report.get("schema_version") != EXPECTED_SCHEMA_VERSION:
        return (
            [_finding("ANALYSIS002", f"Unsupported schema_version {report.get('schema_version')!r}; expected {EXPECTED_SCHEMA_VERSION!r}")],
            {"status": "blocked", "reason": "unsupported_schema"},
        )

    missing_fields = [field for field in REQUIRED_SNAPSHOT_FIELDS if field not in report]
    if missing_fields:
        return (
            [_finding("ANALYSIS002", f"Legacy analysis_audit report missing {', '.join(missing_fields)}; re-run with research-hub >= 1.15.0")],
            {"status": "blocked", "reason": "missing_snapshot_fields"},
        )

    if root_resolved is None:
        return (
            [_finding("ANALYSIS002", "Explicit --project-root is required when validating --analysis-audit (report.project_root is never used)")],
            {"status": "blocked", "reason": "missing_project_root"},
        )

    findings: list[dict[str, Any]] = []
    verdict = report.get("verdict")
    counts = report.get("counts") if isinstance(report.get("counts"), dict) else {}
    ok_flag = report.get("ok")
    fail_n = counts.get("fail") if isinstance(counts.get("fail"), int) and not isinstance(counts.get("fail"), bool) else 0
    pass_n = counts.get("pass") if isinstance(counts.get("pass"), int) and not isinstance(counts.get("pass"), bool) else 0

    # ANALYSIS003: FAIL / unaccepted WARN / SKIP / empty gating
    strict_mode = (stage == "submission") or require_analysis_audit
    if verdict == "FAIL" or ok_flag is False or fail_n > 0:
        findings.append(_finding("ANALYSIS003", f"Analysis audit did not pass (verdict={verdict!r}, ok={ok_flag!r}, fail={fail_n})"))
    elif verdict == "WARN":
        if strict_mode:
            warn_items = [
                f for f in (report.get("findings") if isinstance(report.get("findings"), list) else [])
                if isinstance(f, dict) and f.get("severity") == "WARN"
            ]
            unaccepted = sorted({
                str(f.get("code") or "UNKNOWN_WARN")
                for f in warn_items
                if str(f.get("code") or "") not in accepted_warns
            })
            if unaccepted or not warn_items:
                detail = ", ".join(unaccepted) if unaccepted else "unlabeled WARN verdict"
                findings.append(_finding("ANALYSIS003", f"Unaccepted WARN finding(s) in analysis audit: {detail} (pass --analysis-accept-warn <codes> to accept explicitly)"))
    elif verdict == "SKIP" or pass_n == 0:
        if strict_mode:
            findings.append(_finding("ANALYSIS003", f"Empty or all-SKIP analysis audit cannot pass at {stage} stage (verdict={verdict!r}, pass={pass_n})"))
    elif verdict != "PASS":
        findings.append(_finding("ANALYSIS002", f"Unexpected analysis_audit verdict {verdict!r}"))

    # ANALYSIS004: project scope matching (never trust blank or placeholder IDs)
    scopes_raw = report.get("project_scopes")
    if not isinstance(scopes_raw, list) or not all(isinstance(s, str) for s in scopes_raw):
        findings.append(_finding("ANALYSIS002", "project_scopes must be a list of strings"))
        scopes: set[str] = set()
    else:
        scopes = {s.strip() for s in scopes_raw if _clean_project_id(s)}

    state_pid_raw: Any = None
    if isinstance(state_obj, dict) and isinstance(state_obj.get("project"), dict):
        state_pid_raw = state_obj["project"].get("id")
    state_pid = _clean_project_id(state_pid_raw)

    if strict_mode:
        if not scopes:
            findings.append(_finding("ANALYSIS004", "analysis_audit has empty or placeholder project_scopes; set a real project.id in .research/project_manifest.yml and re-run check-analysis"))
        if isinstance(state_obj, dict) and "project" in state_obj and not state_pid:
            findings.append(_finding("ANALYSIS004", f"Manuscript state project.id is empty or placeholder ({state_pid_raw!r})"))
        elif state_pid and scopes and state_pid not in scopes:
            findings.append(_finding("ANALYSIS004", f"Project ID mismatch: manuscript state has {state_pid!r}, audit covers {sorted(scopes)}"))
    elif state_pid and scopes and state_pid not in scopes:
        findings.append(_finding("ANALYSIS004", f"Project ID mismatch: manuscript state has {state_pid!r}, audit covers {sorted(scopes)}"))

    # ANALYSIS005: digest consistency + path safety + size/streaming SHA-256 verification
    manifest = report.get("inputs_manifest")
    recorded_digest = report.get("inputs_digest")
    recorded_paths: set[str] = set()
    if not isinstance(manifest, list):
        findings.append(_finding("ANALYSIS002", "inputs_manifest must be a list"))
    elif not isinstance(recorded_digest, str) or not SHA256_RE.match(recorded_digest):
        findings.append(_finding("ANALYSIS002", "inputs_digest must be a 64-char lowercase hex SHA-256"))
    else:
        canonical_entries: list[dict[str, Any]] = []
        schema_ok = True
        for item in manifest:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("path"), str)
                or not isinstance(item.get("sha256"), str)
                or not SHA256_RE.match(item["sha256"])
                or not isinstance(item.get("size"), int)
                or isinstance(item.get("size"), bool)
                or item["size"] < 0
            ):
                findings.append(_finding("ANALYSIS002", "Malformed entry in inputs_manifest"))
                schema_ok = False
                break
            canonical_entries.append({"path": item["path"], "sha256": item["sha256"], "size": item["size"]})

        if schema_ok:
            if strict_mode and len(manifest) == 0 and not any(f["code"] == "ANALYSIS003" for f in findings):
                findings.append(_finding("ANALYSIS003", "Analysis audit inputs_manifest is empty (0 verified input files) at strict/submission stage"))
            computed_digest = hashlib.sha256(
                json.dumps(canonical_entries, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
            if computed_digest != recorded_digest:
                findings.append(_finding("ANALYSIS005", f"inputs_digest mismatch: expected {recorded_digest}, recomputed {computed_digest}"))

            for item in manifest:
                rel = item["path"]
                resolved, path_err = _resolve_in_root(root_resolved, rel, allow_dot=False)
                if path_err or resolved is None:
                    findings.append(_finding("ANALYSIS005", f"Unsafe input path in manifest: {path_err}", rel))
                    continue
                recorded_paths.add(rel)
                if not resolved.is_file():
                    findings.append(_finding("ANALYSIS005", f"Audited input missing on disk: {rel}", rel))
                    continue
                try:
                    actual_size = resolved.stat().st_size
                except OSError as exc:
                    findings.append(_finding("ANALYSIS005", f"Cannot stat audited input {rel}: {exc}", rel))
                    continue
                if actual_size != item["size"]:
                    findings.append(_finding("ANALYSIS005", f"Audited input changed size ({rel}: expected {item['size']} B, got {actual_size} B); re-run check-analysis", rel))
                    continue
                try:
                    actual_sha = _stream_sha256(resolved)
                except OSError as exc:
                    findings.append(_finding("ANALYSIS005", f"Cannot hash audited input {rel}: {exc}", rel))
                    continue
                if actual_sha != item["sha256"]:
                    findings.append(_finding("ANALYSIS005", f"Audited input modified since audit ({rel}); re-run check-analysis", rel))

    # ANALYSIS006: replay verifier's declared discovery rules to catch newly added files
    discovery = report.get("discovery")
    if not isinstance(discovery, list):
        findings.append(_finding("ANALYSIS002", "discovery must be a list of {root, pattern} rules"))
    else:
        default_audit_resolved = (root_resolved / ".research" / "analysis_audit.json").resolve()
        for rule in discovery:
            if not isinstance(rule, dict) or not isinstance(rule.get("root"), str) or not isinstance(rule.get("pattern"), str):
                findings.append(_finding("ANALYSIS002", "Malformed rule in discovery"))
                break
            base_rel = rule["root"]
            pat = rule["pattern"]
            if not pat or "\\" in pat or pat.startswith("/") or ".." in pat.split("/"):
                findings.append(_finding("ANALYSIS006", f"Unsafe discovery pattern {pat!r}"))
                continue
            base_dir, base_err = _resolve_in_root(root_resolved, base_rel, allow_dot=True)
            if base_err or base_dir is None:
                findings.append(_finding("ANALYSIS006", f"Unsafe discovery root: {base_err}"))
                continue
            if not base_dir.is_dir():
                continue
            for match in sorted(base_dir.glob(pat)):
                if _is_link_or_reparse(match):
                    rel_link = match.relative_to(root_resolved).as_posix()
                    findings.append(_finding("ANALYSIS006", f"Unverified symlink/junction matched discovery rule: {rel_link}", rel_link))
                    continue
                if not match.is_file():
                    continue
                try:
                    m_res = match.resolve()
                except OSError:
                    continue
                if m_res == audit_path or m_res == default_audit_resolved:
                    continue
                if not m_res.is_relative_to(root_resolved):
                    findings.append(_finding("ANALYSIS006", f"Discovery match escapes project root: {match.name}"))
                    continue
                rel = m_res.relative_to(root_resolved).as_posix()
                if rel not in recorded_paths:
                    findings.append(_finding("ANALYSIS006", f"New unrecorded file added after audit ({rel}); re-run check-analysis", rel))

    meta: dict[str, Any] = {
        "status": "failed" if findings else "passed",
        "verdict": verdict,
        "schema_version": report.get("schema_version"),
        "project_scopes": sorted(scopes),
        "inputs_checked": len(recorded_paths),
        "inputs_digest": recorded_digest if isinstance(recorded_digest, str) else None,
        "accepted_warnings": sorted(accepted_warns),
    }
    return findings, meta
