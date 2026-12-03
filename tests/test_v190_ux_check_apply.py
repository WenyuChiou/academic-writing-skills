"""Regression and integration tests for v1.9.0 UX, manuscript_check, apply_verified_pass, and CJK prose checks."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "academic-writing-skills" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from apply_verified_pass import ApplyPassError, apply_verified_pass  # noqa: E402
from audit_companion_limits import extract_docx_accepted_report  # noqa: E402
from audit_docx_structure import inspect as inspect_docx  # noqa: E402
from audit_prose_patterns import audit_text as audit_prose_text  # noqa: E402
from build_context_envelope import load_or_build_spine  # noqa: E402
from manuscript_check import run_manuscript_check  # noqa: E402

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def _make_docx(path: Path, body_xml: str) -> Path:
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:m="{M_NS}">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        zf.writestr("word/document.xml", doc_xml)
    return path


def _prepare_and_verify_pass(ms_path: Path, target_blocks: str, reply_payload: dict, workdir: Path, *, frozen_blocks: str | None = None, preset: str = "proofread") -> Path:
    cmd = [
        sys.executable,
        str(SCRIPTS_DIR / "run_scoped_manuscript_pass.py"),
        "--manuscript",
        str(ms_path),
        "--target-blocks",
        target_blocks,
        "--preset",
        preset,
        "--backend",
        "envelope-only",
        "--workdir",
        str(workdir),
        "--json",
    ]
    if frozen_blocks:
        cmd.extend(["--frozen-blocks", frozen_blocks])
    prep = subprocess.run(cmd, check=True, capture_output=True, text=True)
    assert json.loads(prep.stdout)["status"] == "ENVELOPE_READY"

    reply_path = workdir / "reply.json"
    reply_path.write_text(json.dumps(reply_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    ver_cmd = list(cmd) + ["--verify-reply", str(reply_path)]
    ver = subprocess.run(ver_cmd, check=True, capture_output=True, text=True)
    assert json.loads(ver.stdout)["status"].startswith("PASS")
    return workdir


def test_cjk_prose021_and_prose022_diagnostics_and_counterexamples():
    bad_punct = "本研究分析了主要樣本,並比較實驗組與對照組差異。結果顯示:模型準確率穩定。"
    bad_codes = [f["code"] for f in audit_prose_text(bad_punct, "zh.md", {})]
    assert "PROSE021" in bad_codes

    clean_cjk = "本研究分析了主要樣本，並利用 (Smith et al., 2020) 與 https://example.com:8080/a 核對數值 1,200、比例 3:2 與 `foo,bar`。"
    clean_codes = [f["code"] for f in audit_prose_text(clean_cjk, "zh.md", {})]
    assert "PROSE021" not in clean_codes
    assert "PROSE022" not in clean_codes

    long_sent = "這是一段持續展開卻從未使用句號切分邏輯步驟的中文結果敘述" + "並且補充更多條件" * 10 + "。"
    assert "PROSE022" in [f["code"] for f in audit_prose_text(long_sent, "zh.md", {})]

    de_stack = "這是一個具有高度的結構的模型的參數的估計方法。"
    assert "PROSE022" in [f["code"] for f in audit_prose_text(de_stack, "zh.md", {})]

    english = "We tested three coastal sensors, calibrated voltage drift, and summarized seasonal error bounds."
    en_codes = [f["code"] for f in audit_prose_text(english, "en.md", {})]
    assert "PROSE021" not in en_codes
    assert "PROSE022" not in en_codes


def test_manuscript_check_across_md_tex_and_docx(tmp_path: Path):
    # Clean Markdown -> PASS
    clean_md = tmp_path / "clean.md"
    clean_md.write_text("# 1. Results\n\nPeak surge dropped by 12% across tested wards.\n", encoding="utf-8")
    r_clean = run_manuscript_check(clean_md, stage="draft")
    assert r_clean["status"] == "PASS"

    # CJK diagnostic -> PASS_WITH_DIAGNOSTICS (exit 0 in CLI)
    diag_md = tmp_path / "diag.md"
    diag_md.write_text("本研究比較了不同方案下的模擬誤差表現,並進一步確認兩組趨勢大致相當。\n", encoding="utf-8")
    proc_diag = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "manuscript_check.py"), str(diag_md), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_diag.returncode == 0
    assert json.loads(proc_diag.stdout)["status"] == "PASS_WITH_DIAGNOSTICS"

    # TeX + BibTeX missing citation -> FINDINGS (exit 1)
    tex = tmp_path / "paper.tex"
    bib = tmp_path / "refs.bib"
    tex.write_text("\\section{Intro}\nSee \\cite{missing_key} for context.\n", encoding="utf-8")
    bib.write_text("@article{other_key,\n  title={Demo}\n}\n", encoding="utf-8")
    proc_tex = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "manuscript_check.py"), str(tex), "--bib", str(bib), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_tex.returncode == 1
    payload_tex = json.loads(proc_tex.stdout)
    assert payload_tex["status"] == "FINDINGS"
    assert any(f["code"] == "COMP008" for f in payload_tex["blocking_findings"])

    # DOCX with tracked change passes draft, fails submission
    docx_p = _make_docx(
        tmp_path / "draft.docx",
        '<w:p><w:ins w:id="1" w:author="Author"><w:r><w:t>Edited line.</w:t></w:r></w:ins></w:p>',
    )
    assert run_manuscript_check(docx_p, stage="draft")["status"] == "PASS"
    sub_report = run_manuscript_check(docx_p, stage="submission")
    assert sub_report["status"] == "FINDINGS"
    assert any(f["code"] == "DOCX001" for f in sub_report["blocking_findings"])


def test_apply_verified_pass_docx_track_changes_clean_and_fail_closed(tmp_path: Path):
    body = (
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>1. Results</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Group A reached 12.5% accuracy in Wave 1.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Control remained at 5.0% accuracy across trials.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Group B reached </w:t></w:r><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></w:p>'
    )
    ms_path = _make_docx(tmp_path / "study.docx", body)
    blocks, _ = load_or_build_spine(ms_path)
    para_ids = [b["id"] for b in blocks if not b["is_heading"]]
    p_mut, p_frozen, p_math = para_ids[0], para_ids[1], para_ids[2]

    wd = _prepare_and_verify_pass(
        ms_path,
        p_mut,
        {
            "revised_blocks": [
                {"block_id": p_mut, "revised_prose": "In Wave 1, Group A reached 12.5% accuracy."}
            ],
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [],
            "unverified_context_locks": [],
        },
        tmp_path / "wd_ok",
        frozen_blocks=p_frozen,
    )

    dry = apply_verified_pass(manuscript=ms_path, workdir=wd, dry_run=True)
    assert dry["status"] == "DRY_RUN"
    assert not (tmp_path / "study.revised.docx").exists()

    applied_tc = apply_verified_pass(manuscript=ms_path, workdir=wd, author="Wenyu Reviewer")
    assert applied_tc["status"] == "APPLIED"
    tc_out = Path(applied_tc["output"])
    assert tc_out.name == "study.revised.docx" and tc_out.is_file()
    insp = inspect_docx(tc_out)
    assert insp["status"] == "PASS" and insp["tracked_changes"] == 2
    assert insp["revision_authors"] == {"Wenyu Reviewer": 2}
    accepted = extract_docx_accepted_report(tc_out)["paragraphs"]
    assert "In Wave 1, Group A reached 12.5% accuracy." in accepted
    assert "Control remained at 5.0% accuracy across trials." in accepted

    clean_out = tmp_path / "study.clean.docx"
    applied_clean = apply_verified_pass(
        manuscript=ms_path,
        workdir=wd,
        output=clean_out,
        docx_mode="clean-replace",
    )
    assert inspect_docx(clean_out)["tracked_changes"] == 0
    assert "In Wave 1, Group A reached 12.5% accuracy." in extract_docx_accepted_report(clean_out)["paragraphs"]

    # Fail-closed: tampered reply JSON after PASS* receipt triggers RECEIPT_HASH_MISMATCH
    tampered_reply = wd / "reply.json"
    tampered_obj = json.loads(tampered_reply.read_text(encoding="utf-8"))
    tampered_obj["revised_blocks"][0]["revised_prose"] = "Tampered unverified claim 99.9%."
    tampered_reply.write_text(json.dumps(tampered_obj), encoding="utf-8")
    with pytest.raises(ApplyPassError) as exc_tamper:
        apply_verified_pass(manuscript=ms_path, workdir=wd, output=tmp_path / "tampered.docx")
    assert exc_tamper.value.code == "RECEIPT_HASH_MISMATCH"

    # Fail-closed: drifted source manuscript rejected
    _make_docx(ms_path, body.replace("12.5%", "12.6%"))
    with pytest.raises(ApplyPassError) as exc_drift:
        apply_verified_pass(manuscript=ms_path, workdir=wd, output=tmp_path / "drifted.docx")
    assert exc_drift.value.code == "SOURCE_SHA_MISMATCH"

    # Restore original and verify unsafe inline <m:oMath> triggers UNSAFE_INLINE_XML unless --allow-flatten
    _make_docx(ms_path, body)
    wd_math = _prepare_and_verify_pass(
        ms_path,
        p_math,
        {
            "revised_blocks": [
                {"block_id": p_math, "revised_prose": "Group B reached x cleanly."}
            ],
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [],
            "unverified_context_locks": [],
        },
        tmp_path / "wd_math",
        preset="revise",
    )
    with pytest.raises(ApplyPassError) as exc_xml:
        apply_verified_pass(manuscript=ms_path, workdir=wd_math, output=tmp_path / "math.docx")
    assert exc_xml.value.code == "UNSAFE_INLINE_XML"


def test_apply_verified_pass_md_and_tex(tmp_path: Path):
    md = tmp_path / "draft.md"
    md.write_text("# 1. Results\n\nGroup A improved by 12.5% over baseline.\n", encoding="utf-8")
    blocks, _ = load_or_build_spine(md)
    pid = [b["id"] for b in blocks if not b["is_heading"]][0]
    wd = _prepare_and_verify_pass(
        md,
        pid,
        {
            "revised_blocks": [{"block_id": pid, "revised_prose": "Across trials, Group A improved by 12.5% over baseline."}],
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [],
            "unverified_context_locks": [],
        },
        tmp_path / "wd_md",
    )
    res_md = apply_verified_pass(manuscript=md, workdir=wd)
    assert Path(res_md["output"]).read_text(encoding="utf-8") == "# 1. Results\n\nAcross trials, Group A improved by 12.5% over baseline.\n"

    tex = tmp_path / "paper.tex"
    tex.write_text("\\section{Results}\nGroup A improved by 12.5 percentage points over baseline.\n", encoding="utf-8")
    tblocks, _ = load_or_build_spine(tex)
    tpid = [b["id"] for b in tblocks if not b["is_heading"]][0]
    wd_tex = _prepare_and_verify_pass(
        tex,
        tpid,
        {
            "revised_blocks": [{"block_id": tpid, "revised_prose": "Over baseline, Group A improved by 12.5 percentage points."}],
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [],
            "unverified_context_locks": [],
        },
        tmp_path / "wd_tex",
    )
    res_tex = apply_verified_pass(manuscript=tex, workdir=wd_tex)
    assert Path(res_tex["output"]).read_text(encoding="utf-8") == "\\section{Results}\nOver baseline, Group A improved by 12.5 percentage points.\n"

    # Unescaped/macro TeX text alters verbatim span -> fail-closed SOURCE_SPAN_NOT_FOUND
    tex_esc = tmp_path / "paper_esc.tex"
    tex_esc.write_text("\\section{Results}\nGroup A improved by 12.5\\% over baseline.\n", encoding="utf-8")
    eblocks, _ = load_or_build_spine(tex_esc)
    epid = [b["id"] for b in eblocks if not b["is_heading"]][0]
    wd_esc = _prepare_and_verify_pass(
        tex_esc,
        epid,
        {
            "revised_blocks": [{"block_id": epid, "revised_prose": "Across trials, Group A improved by 12.5% over baseline."}],
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [],
            "unverified_context_locks": [],
        },
        tmp_path / "wd_esc",
    )
    with pytest.raises(ApplyPassError) as exc_tex:
        apply_verified_pass(manuscript=tex_esc, workdir=wd_esc)
    assert exc_tex.value.code == "SOURCE_SPAN_NOT_FOUND"


def test_public_neutrality_quickstart_and_readme_faq():
    for rel in (
        "skills/academic-writing-skills/SKILL.md",
        "skills/academic-writing-skills-zh-tw/SKILL.md",
        "skills/academic-writing-skills-zh-cn/SKILL.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for leaked in ("PiDS", "WC_vX", "survey-paper-wcvx"):
            assert leaked not in text, (rel, leaked)

    qs_dir = ROOT / "examples" / "quickstart"
    for fname in ("README.md", "sample_draft.md", "sample_reviewer_comment.md"):
        assert (qs_dir / fname).is_file(), fname
    assert (ROOT / "examples" / "lab-overlay-template.md").is_file()

    qs_report = run_manuscript_check(qs_dir / "sample_draft.md", stage="draft")
    assert qs_report["status"] == "FINDINGS"
    assert any(f["code"] == "PROSE003" for f in qs_report["blocking_findings"])
    assert any(f["code"] == "PROSE018" for f in qs_report["blocking_findings"])
    assert any(f["code"] == "PROSE012" for f in qs_report["diagnostic_findings"])

    plugin_ver = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    for readme_name in ("README.md", "README.zh-TW.md", "README.zh-CN.md"):
        content = (ROOT / readme_name).read_text(encoding="utf-8")
        assert "Turnitin" in content, readme_name
        assert "manuscript_check.py" in content, readme_name
        assert f"v{plugin_ver}" in content, readme_name


def test_v200_slim_skill_severity_calibration_and_neutral_overlay(tmp_path: Path):
    # 1. Core SKILL.md slimmed across EN / zh-TW / zh-CN (<= 205 lines)
    for rel in (
        "skills/academic-writing-skills/SKILL.md",
        "skills/academic-writing-skills-zh-tw/SKILL.md",
        "skills/academic-writing-skills-zh-cn/SKILL.md",
    ):
        lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
        assert len(lines) <= 205, (rel, len(lines))

    # 2. Functional em-dash (PROSE007) and connective (PROSE012) are non-blocking diagnostics (exit 0)
    stylistic_md = tmp_path / "stylistic.md"
    stylistic_md.write_text(
        "# 1. Methods\n\nWe evaluated the basin gauge\u2014which remained calibrated after storm peak\u2014across three events.\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "manuscript_check.py"), str(stylistic_md), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(proc.stdout)
    assert report["status"] == "PASS_WITH_DIAGNOSTICS"
    assert report["blocking_count"] == 0
    assert any(f["code"] == "PROSE007" for f in report["diagnostic_findings"])

    # 3. De-personalized overlay across skills, docs, evals, and READMEs
    for area in ("skills", "docs", "evals"):
        for path in (ROOT / area).rglob("*"):
            if path.is_file() and path.suffix in {".md", ".py", ".json", ".yaml", ".yml"}:
                assert "ethan" not in path.read_text(encoding="utf-8").lower(), path
    for readme_name in ("README.md", "README.zh-TW.md", "README.zh-CN.md"):
        assert "ethan" not in (ROOT / readme_name).read_text(encoding="utf-8").lower(), readme_name


def test_manuscript_check_project_root_resolves_nested_state_artifacts(tmp_path: Path):
    ms_path = _make_docx(
        tmp_path / "study.docx",
        "<w:p><w:r><w:t>Peak surge dropped by 12.5% across 12 gauges.</w:t></w:r></w:p>",
    )
    state_dir = tmp_path / ".research" / "projects" / "p1"
    state_dir.mkdir(parents=True)
    state_path = state_dir / "manuscript_state.json"
    state_obj = {
        "schema_version": "1.1",
        "project": {"id": "p1", "title": "Nested State Demo", "archetype": "empirical"},
        "artifacts": [
            {"id": "art-ms", "path": "study.docx", "role": "main_manuscript", "status": "ACTIVE", "required_for_release": True}
        ],
        "authority_sources": [],
        "contract": {"gap": "Gap", "task": "Task", "outcomes": ["Peak surge"], "questions": [{"id": "q1", "text": "Q1", "lock": "SEMANTIC"}], "contribution": "Contrib", "nonclaims": []},
        "alignment": [{"question_id": "q1", "method": "hydro", "evidence": "study.docx", "result": "12.5%", "interpretation": "drop", "limitation": "sample", "contribution": "c1", "status": "DRAFT"}],
        "sections": [],
        "issues": [],
        "review_rounds": [],
        "release": {"status": "WORKING", "candidate_artifact_ids": ["art-ms"]},
    }
    state_path.write_text(json.dumps(state_obj, indent=2), encoding="utf-8")

    # Without --project-root, state directory lookup fails on nested study.docx
    nested_default = run_manuscript_check(ms_path, stage="draft", state_path=state_path)
    assert nested_default["status"] == "FINDINGS"
    assert any(f["code"] in {"FILE002", "TEXT000"} for f in nested_default["blocking_findings"])

    # With --project-root, relative artifact resolves against tmp_path cleanly
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "manuscript_check.py"),
            str(ms_path),
            "--stage",
            "draft",
            "--state",
            str(state_path),
            "--project-root",
            str(tmp_path),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(proc.stdout)
    assert report["status"] in {"PASS", "PASS_WITH_DIAGNOSTICS"}
    assert not any(f["code"] in {"FILE002", "TEXT000"} for f in report["blocking_findings"])

    # Nonexistent --project-root returns structured ERROR
    err_report = run_manuscript_check(ms_path, state_path=state_path, project_root=tmp_path / "missing-dir")
    assert err_report["status"] == "ERROR"
