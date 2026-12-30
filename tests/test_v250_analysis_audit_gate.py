"""Tests for AWS v2.5.0 pure-stdlib Stage 4 -> Stage 7 analysis_audit.json gate."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EN_SCRIPTS = ROOT / "skills" / "academic-writing-skills" / "scripts"
TW_SCRIPTS = ROOT / "skills" / "academic-writing-skills-zh-tw" / "scripts"
CN_SCRIPTS = ROOT / "skills" / "academic-writing-skills-zh-cn" / "scripts"

if str(EN_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EN_SCRIPTS))

from audit_analysis_report import _is_safe_rel, evaluate_analysis_audit  # noqa: E402
from manuscript_check import run_manuscript_check  # noqa: E402

UNSAFE_VECTORS = [
    "../outside.csv",
    "data/../../outside.csv",
    "/etc/passwd",
    "C:/Windows/win.ini",
    "C:\\Windows\\win.ini",
    "data\\train.csv",
    "data//train.csv",
    "data/./train.csv",
    "data/CON.csv",
    "data/nul.json",
    "data/file.csv.",
    "data/file.csv:stream",
    "data/file\n.csv",
    "",
]


def _sha_size(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def _digest(manifest: list[dict]) -> str:
    canon = [{"path": x["path"], "sha256": x["sha256"], "size": x["size"]} for x in manifest]
    return hashlib.sha256(json.dumps(canon, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _build_empirical_project(root: Path, project_id: str = "hydro-abm") -> tuple[Path, dict]:
    (root / ".research" / "runs").mkdir(parents=True, exist_ok=True)
    (root / "data").mkdir(exist_ok=True)
    (root / "results").mkdir(exist_ok=True)
    (root / "data" / "train.csv").write_text("id,split,val\n1,train,0.5\n", encoding="utf-8")
    (root / "results" / "main.json").write_text('{"auc": 0.9}', encoding="utf-8")
    (root / ".research" / "runs" / "run_01.json").write_text('{"run_id": "run_01"}', encoding="utf-8")
    (root / ".research" / "experiment_matrix.yml").write_text("experiments: []\n", encoding="utf-8")
    ms = root / "manuscript.md"
    ms.write_text("# Draft\n\nResults show steady gains.\n", encoding="utf-8")
    manifest = []
    for rel, role in (
        (".research/experiment_matrix.yml", "metadata"),
        (".research/runs/run_01.json", "run"),
        ("data/train.csv", "data"),
        ("results/main.json", "result"),
    ):
        sha, size = _sha_size(root / rel)
        manifest.append({"path": rel, "sha256": sha, "size": size, "role": role})
    manifest.sort(key=lambda x: x["path"])
    audit = {
        "schema_version": "analysis_verifier.v1",
        "ok": True,
        "verdict": "PASS",
        "project_root": "C:/DO_NOT_READ_THIS_PATH/fake_user",
        "project_id": project_id,
        "project_scopes": [project_id],
        "checked_at": "2026-12-20T00:00:00+00:00",
        "inputs_manifest": manifest,
        "inputs_digest": _digest(manifest),
        "discovery": [
            {"root": ".research/runs", "pattern": "*.json"},
            {"root": "data", "pattern": "*.csv"},
            {"root": "results", "pattern": "*.json"},
        ],
        "counts": {"fail": 0, "warn": 0, "pass": 4, "skip": 0},
        "gates": {},
        "findings": [],
    }
    audit_path = root / ".research" / "analysis_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return audit_path, audit


def test_trilingual_scripts_are_byte_identical() -> None:
    for name in ("audit_analysis_report.py", "manuscript_check.py"):
        en_bytes = (EN_SCRIPTS / name).read_bytes()
        assert (TW_SCRIPTS / name).read_bytes() == en_bytes, f"zh-tw drift: {name}"
        assert (CN_SCRIPTS / name).read_bytes() == en_bytes, f"zh-cn drift: {name}"


def test_pass_stale_extra_and_legacy_audit(tmp_path: Path) -> None:
    audit_path, audit = _build_empirical_project(tmp_path)
    state = {"project": {"id": "hydro-abm"}}
    findings, meta = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj=state,
    )
    assert findings == [] and meta["status"] == "passed"

    # Legacy report without inputs_manifest -> ANALYSIS002 mentioning research-hub >= 1.15.0
    legacy = {k: v for k, v in audit.items() if k not in ("inputs_manifest", "inputs_digest", "discovery", "project_scopes")}
    audit_path.write_text(json.dumps(legacy), encoding="utf-8")
    findings, _ = evaluate_analysis_audit(stage="submission", explicit_project_root=tmp_path, state_obj=state)
    assert any(f["code"] == "ANALYSIS002" and "1.15.0" in f["message"] for f in findings)

    # Restore valid report, then mutate data/train.csv -> ANALYSIS005
    audit_path.write_text(json.dumps(audit), encoding="utf-8")
    (tmp_path / "data" / "train.csv").write_text("id,split,val\n1,train,0.99\n", encoding="utf-8")
    findings, _ = evaluate_analysis_audit(stage="submission", explicit_project_root=tmp_path, state_obj=state)
    assert any(f["code"] == "ANALYSIS005" and "data/train.csv" in f["message"] for f in findings)

    # Restore CSV, then add runs/run_02.json -> ANALYSIS006
    (tmp_path / "data" / "train.csv").write_text("id,split,val\n1,train,0.5\n", encoding="utf-8")
    (tmp_path / ".research" / "runs" / "run_02.json").write_text("{}", encoding="utf-8")
    findings, _ = evaluate_analysis_audit(stage="submission", explicit_project_root=tmp_path, state_obj=state)
    assert any(f["code"] == "ANALYSIS006" and "run_02.json" in f["message"] for f in findings)


def test_skip_and_warn_blocking_and_accept_warn(tmp_path: Path) -> None:
    audit_path, audit = _build_empirical_project(tmp_path)
    state = {"project": {"id": "hydro-abm"}}

    skip_rep = dict(audit, verdict="SKIP", ok=True, counts={"fail": 0, "warn": 0, "pass": 0, "skip": 4})
    audit_path.write_text(json.dumps(skip_rep), encoding="utf-8")
    findings, _ = evaluate_analysis_audit(stage="submission", explicit_project_root=tmp_path, state_obj=state)
    assert any(f["code"] == "ANALYSIS003" for f in findings)

    warn_rep = dict(
        audit,
        verdict="WARN",
        ok=True,
        counts={"fail": 0, "warn": 1, "pass": 3, "skip": 0},
        findings=[{"gate": "RUNS", "severity": "WARN", "code": "RUNS.STALE_OUTPUT", "target": "r", "message": "stale"}],
    )
    audit_path.write_text(json.dumps(warn_rep), encoding="utf-8")
    findings_blocked, _ = evaluate_analysis_audit(stage="submission", explicit_project_root=tmp_path, state_obj=state)
    assert any(f["code"] == "ANALYSIS003" and "RUNS.STALE_OUTPUT" in f["message"] for f in findings_blocked)

    findings_ok, meta_ok = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj=state,
        accept_warn_codes="RUNS.STALE_OUTPUT",
    )
    assert findings_ok == [] and meta_ok["status"] == "passed"


def test_project_scope_placeholder_waiver_and_explicit_root_guard(tmp_path: Path) -> None:
    audit_path, audit = _build_empirical_project(tmp_path, project_id="proj-alpha")

    # Wrong project id -> ANALYSIS004
    findings, _ = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj={"project": {"id": "proj-beta"}},
    )
    assert any(f["code"] == "ANALYSIS004" for f in findings)

    # Placeholder project id -> ANALYSIS004
    findings, _ = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj={"project": {"id": "replace-with-project-id"}},
    )
    assert any(f["code"] == "ANALYSIS004" for f in findings)

    # Missing audit on empirical project at submission -> ANALYSIS001; waiver echoes
    audit_path.unlink()
    findings, _ = evaluate_analysis_audit(stage="submission", explicit_project_root=tmp_path, state_obj={"project": {"id": "proj-alpha"}})
    assert any(f["code"] == "ANALYSIS001" for f in findings)

    findings_w, meta_w = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj={"project": {"id": "proj-alpha"}},
        analysis_waiver="not-applicable: synthetic pilot",
    )
    assert findings_w == [] and meta_w["status"] == "waived" and meta_w["waiver"] == "not-applicable: synthetic pilot"

    # Without explicit --project-root, state.parent is NOT auto-discovered
    ms = tmp_path / "manuscript.md"
    state_file = tmp_path / "state.json"
    state_file.write_text(
        json.dumps({"project": {"id": "proj-alpha"}, "artifacts": [], "authority_sources": [], "contract": {"questions": []}, "alignment": [], "issues": [], "release": {"status": "WORKING"}}),
        encoding="utf-8",
    )
    rep = run_manuscript_check(ms, stage="submission", state_path=state_file, project_root=None)
    assert rep["metadata"]["analysis_audit"]["status"] == "not_performed"


def test_unsafe_paths_and_windows_junction(tmp_path: Path, request) -> None:
    for bad in UNSAFE_VECTORS:
        assert not _is_safe_rel(bad), f"expected unsafe: {bad!r}"

    if os.name == "nt":
        audit_path, audit = _build_empirical_project(tmp_path / "proj")
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "secret.csv").write_text("x\n1\n", encoding="utf-8")
        junc = tmp_path / "proj" / "linked_data"
        proc = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc), str(outside)], capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        # Remove only the test junction, never its target, even on assertion failure.
        request.addfinalizer(junc.rmdir)
        sha, size = _sha_size(outside / "secret.csv")
        audit["inputs_manifest"].append({"path": "linked_data/secret.csv", "sha256": sha, "size": size, "role": "data"})
        audit["inputs_digest"] = _digest(audit["inputs_manifest"])
        audit_path.write_text(json.dumps(audit), encoding="utf-8")
        findings, _ = evaluate_analysis_audit(
            stage="submission",
            explicit_project_root=tmp_path / "proj",
            state_obj={"project": {"id": "hydro-abm"}},
        )
        assert any(f["code"] == "ANALYSIS005" and "symlink or junction" in f["message"] for f in findings)


def test_flat_delegate_shim_bundles_audit_analysis_report_and_runs_help(tmp_path: Path) -> None:
    import sys
    repo_root = Path(__file__).resolve().parents[1]
    scripts_dir = str(repo_root / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from install_flat_host_shims import install_shims

    dest = tmp_path / "flat_skills"
    install_shims(repo_root, dest, include_locales=False, include_delegate_alias=True, force=True)
    shim_scripts = dest / "manuscript-delegate-pass" / "scripts"
    assert (shim_scripts / "audit_analysis_report.py").is_file()
    proc = subprocess.run(
        [sys.executable, str(shim_scripts / "manuscript_check.py"), "--help"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout


def test_warn_only_zero_pass_can_be_explicitly_accepted(tmp_path: Path) -> None:
    audit_path, audit = _build_empirical_project(tmp_path)
    warn_only = dict(
        audit,
        verdict="WARN",
        ok=True,
        counts={"fail": 0, "warn": 1, "pass": 0, "skip": 3},
        findings=[{"gate": "RUNS", "severity": "WARN", "code": "RUNS.MISSING_SEED", "target": "exp1", "message": "no seed"}],
    )
    audit_path.write_text(json.dumps(warn_only), encoding="utf-8")
    blocked, _ = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj={"project": {"id": "hydro-abm"}},
    )
    assert any(f["code"] == "ANALYSIS003" and "RUNS.MISSING_SEED" in f["message"] for f in blocked)

    accepted, meta = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj={"project": {"id": "hydro-abm"}},
        accept_warn_codes="RUNS.MISSING_SEED",
    )
    assert accepted == [] and meta["status"] == "passed"


def test_stateless_strict_rejects_empty_or_placeholder_scopes_and_empty_manifest(tmp_path: Path) -> None:
    audit_path, audit = _build_empirical_project(tmp_path)

    for bad_scopes in ([], ["replace-with-project-id"]):
        bad_rep = dict(audit, project_scopes=bad_scopes)
        audit_path.write_text(json.dumps(bad_rep), encoding="utf-8")
        findings, _ = evaluate_analysis_audit(
            stage="submission",
            explicit_project_root=tmp_path,
            state_obj=None,
        )
        assert any(f["code"] == "ANALYSIS004" for f in findings), f"expected ANALYSIS004 for {bad_scopes}"

    empty_rep = dict(audit, inputs_manifest=[], inputs_digest=_digest([]))
    audit_path.write_text(json.dumps(empty_rep), encoding="utf-8")
    findings, _ = evaluate_analysis_audit(
        stage="submission",
        explicit_project_root=tmp_path,
        state_obj=None,
    )
    assert any(f["code"] == "ANALYSIS003" and "inputs_manifest is empty" in f["message"] for f in findings)
