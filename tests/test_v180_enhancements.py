"""Regression and integration tests for v1.8.0 enhancements."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "academic-writing-skills" / "scripts"
INSTALLER_PATH = ROOT / "scripts" / "install_flat_host_shims.py"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_candidate_text import audit_candidate, compute_prose_diff  # noqa: E402
from audit_companion_limits import (  # noqa: E402
    check_caption_duplicates_and_order,
    extract_caption_occurrences,
    extract_docx_accepted_report,
)
from audit_docx_structure import inspect as inspect_docx  # noqa: E402
from audit_prose_patterns import audit_text as audit_prose_text, split_sentences_unified  # noqa: E402
from audit_revision_triad import audit_revision_triad, normalize_comment_label  # noqa: E402
from build_context_envelope import (  # noqa: E402
    build_scoped_context_envelope,
    load_or_build_spine,
    split_sentences,
)
from verify_delegate_numbers import verify_strict_preservation  # noqa: E402

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W14_NS = "http://schemas.microsoft.com/office/word/2010/wordml"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _make_docx(path: Path, body_xml: str, extra_parts: dict[str, bytes | str] | None = None) -> Path:
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:m="{M_NS}" xmlns:w14="{W14_NS}" xmlns:r="{R_NS}">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    parts: dict[str, bytes] = {
        "[Content_Types].xml": (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            b'<Default Extension="xml" ContentType="application/xml"/>'
            b'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            b'<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            b"</Types>"
        ),
        "word/document.xml": doc_xml.encode("utf-8"),
    }
    if extra_parts:
        for name, content in extra_parts.items():
            parts[name] = content.encode("utf-8") if isinstance(content, str) else content
    with zipfile.ZipFile(path, "w") as zf:
        for name, raw in parts.items():
            zf.writestr(name, raw)
    return path


def test_unified_sentence_splitter_handles_end_abbreviations_consistently():
    cases = [
        ("See Sec. 2. We agree.", ["See Sec. 2.", "We agree."]),
        ("We used the U.S. We agree.", ["We used the U.S.", "We agree."]),
        ("See Fig. 2. Next we test.", ["See Fig. 2.", "Next we test."]),
        ("Compare Group A vs. Group B across trials.", ["Compare Group A vs. Group B across trials."]),
    ]
    for sample, expected in cases:
        assert split_sentences_unified(sample) == expected
        assert split_sentences(sample) == expected


def test_prose019_and_prose020_diagnostics_and_counterexamples():
    # Balanced A B C D cycle over 16 sentences must NOT trigger PROSE019
    cycle = []
    for i in range(4):
        cycle.extend([
            f"Temperature variation shaped regime {i} substantially.",
            f"Policy compliance rose steadily after rollout {i}.",
            f"Enrollment differed markedly across district {i}.",
            f"Secondary indicators tracked baseline demand {i}.",
        ])
    balanced_text = " ".join(cycle)
    balanced_codes = [f["code"] for f in audit_prose_text(balanced_text, "results.md", {})]
    assert "PROSE019" not in balanced_codes

    # Consecutive We openings MUST trigger diagnostic PROSE019
    we_chain = (
        "We evaluated the baseline error across all districts. "
        "We measured subsequent shifts during the recovery window. "
        "We compared variance estimates across paired cohorts. "
        "We verified residual balance in the sensitivity tables. "
        "Summary averages aligned closely."
    )
    we_findings = [f for f in audit_prose_text(we_chain, "results.md", {}) if f["code"] == "PROSE019"]
    assert we_findings and we_findings[0]["severity"] == "diagnostic"
    assert we_findings[0]["metrics"]["max_we_run"] == 4

    # Uppercase acronym after "The" tracked in the_head_counts
    llm_chain = (
        "The LLM achieved lower calibration error than static baselines. "
        "The LLM preserved instruction adherence across held-out splits. "
        "The LLM reduced variance under noisy prompts. "
        "Accuracy metrics stayed stable across trials. "
        "Variance estimates confirmed these comparisons."
    )
    llm_findings = [f for f in audit_prose_text(llm_chain, "results.md", {}) if f["code"] == "PROSE019"]
    assert llm_findings and llm_findings[0]["metrics"]["the_head_counts"].get("the:llm") == 3

    # CJK prose still catches CJK stock phrases without English word-count false triggers
    zh_text = "值得注意的是，研究結果在主要樣本中呈現一致變化。這是第二句。這是第三句。這是第四句。這是第五句。"
    zh_codes = [f["code"] for f in audit_prose_text(zh_text, "results.md", {})]
    assert "PROSE003" in zh_codes
    assert "PROSE019" not in zh_codes
    assert "PROSE020" not in zh_codes

    # Astra [13,13,16,19,19] has sample stdev == 3.0 >= 2.8, must NOT fail PROSE020
    varied_s = [
        " ".join(["alpha"] * 12) + " ends.",
        " ".join(["bravo"] * 12) + " ends.",
        " ".join(["charlie"] * 15) + " ends.",
        " ".join(["delta"] * 18) + " ends.",
        " ".join(["echo"] * 18) + " ends.",
    ]
    assert "PROSE020" not in [f["code"] for f in audit_prose_text(" ".join(varied_s), "results.md", {})]

    # Metronome collapse: 5 equal 18-word sentences trigger PROSE020
    flat_s = [
        "First condition evaluated baseline outcomes across regional cohorts during spring sampling without extra covariates."
        .replace("First", lbl)
        for lbl in ("First", "Second", "Third", "Fourth", "Fifth")
    ]
    # Make exact >=16w uniform sentences
    uniform_para = " ".join(f"{w} factor shaped outcome rates across districts during seasonal surveys under baseline protocols this year today." for w in ("One", "Two", "Three", "Four", "Five"))
    p20 = [f for f in audit_prose_text(uniform_para, "results.md", {}) if f["code"] == "PROSE020"]
    assert p20 and p20[0]["severity"] == "diagnostic"


def test_prose003_obvious_and_standalone_prose_diff_cli(tmp_path: Path):
    before = tmp_path / "before.txt"
    after = tmp_path / "after.txt"
    before.write_text("First model scores fell clearly across tests.", encoding="utf-8")
    after.write_text("Obviously, we tested model accuracy across splits. This shift matters.", encoding="utf-8")

    diff = compute_prose_diff(before.read_text(encoding="utf-8"), after.read_text(encoding="utf-8"), "results.md", {}, block_id="P001")
    intro_codes = [item["code"] for item in diff["introduced"]]
    assert "PROSE003" in intro_codes

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "audit_candidate_text.py"),
            "--no-state",
            "--before",
            str(before),
            str(after),
            "--prose-diff",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    payload = json.loads(proc.stdout)
    assert payload["profile_status"] == "builtin_defaults_only"
    assert any(f["code"] == "PROSE003" for f in payload["findings"])
    assert "prose_diff" in payload


def test_strict_preservation_detects_group_value_swap():
    before = "Group A reached 12.4% while Group B remained at 34.8%."
    swapped = "Group A reached 34.8% while Group B remained at 12.4%."
    report = verify_strict_preservation(before, swapped)
    assert report["status"] == "FAIL"
    assert any(f["code"] == "GROUP_VALUE_SWAP" for f in report["findings"])

    valid_reorder = "Across sites, Group B remained at 34.8%, whereas Group A reached 12.4%."
    ok_report = verify_strict_preservation(before, valid_reorder)
    assert ok_report["status"].startswith("PASS")


def test_multiblock_prepare_verify_end_to_end_via_installed_shim(tmp_path: Path):
    # Install flat shims into isolated temp host skills dir
    shim_dest = tmp_path / "host_skills"
    subprocess.run(
        [sys.executable, str(INSTALLER_PATH), "--dest", str(shim_dest), "--no-delegate-alias"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, str(INSTALLER_PATH), "--dest", str(shim_dest)],
        check=True,
        capture_output=True,
        text=True,
    )
    shim_runner = shim_dest / "manuscript-delegate-pass" / "scripts" / "run_scoped_manuscript_pass.py"
    assert shim_runner.is_file()
    assert (shim_dest / "manuscript-delegate-pass" / "references" / "banned_words.md").is_file()
    assert (shim_dest / "manuscript-delegate-pass" / "assets" / "manuscript_state_template.json").is_file()

    # Build a synthetic DOCX with Heading 1 Results + 3 paragraphs (P002 mutable, P003 frozen, P004 mutable)
    body = (
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>1. Introduction</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>This study tests intervention effects on attendance rates.</w:t></w:r></w:p>'
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>2. Results</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Group A improved by 12.5% compared to baseline (Table 1).</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>FROZEN ANCHOR: Control group stayed at 5.0% overall.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Subgroup B changed by 8.2% under strict quotas (Table 1).</w:t></w:r></w:p>'
        '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Table 1: Outcomes Group A 12.5%, Subgroup B 8.2%.</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
    )
    ms_path = _make_docx(tmp_path / "study.docx", body)

    from build_context_envelope import load_manuscript_blocks  # noqa: E402
    blocks, _ = load_or_build_spine(ms_path)
    para_ids = [b["id"] for b in blocks if not b["is_heading"] and b.get("kind") != "table"]
    mutable1, frozen_mid, mutable2 = para_ids[1], para_ids[2], para_ids[3]

    workdir = tmp_path / "pass1"
    prep = subprocess.run(
        [
            sys.executable,
            str(shim_runner),
            "--manuscript",
            str(ms_path),
            "--target-blocks",
            f"{mutable1},{mutable2}",
            "--frozen-blocks",
            frozen_mid,
            "--backend",
            "envelope-only",
            "--mode",
            "revise",
            "--workdir",
            str(workdir),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert prep.returncode == 0, prep.stderr
    manifest = json.loads((workdir / "pass_manifest.json").read_text(encoding="utf-8"))
    by_id = {b["block_id"]: b for b in manifest["blocks"]}
    assert by_id[frozen_mid]["mode"] == "frozen"
    assert "[FROZEN" in (workdir / "context_envelope.txt").read_text(encoding="utf-8")

    # 1) Failing reply: touches frozen block + drops mutable2 + includes bogus numeric swap -> MUST FAIL and NOT write preview
    bad_reply = tmp_path / "bad_reply.json"
    bad_reply.write_text(
        json.dumps(
            {
                "revised_blocks": [
                    {"block_id": mutable1, "revised_prose": "Group A improved by 99.9% compared to baseline (Table 1)."},
                    {"block_id": frozen_mid, "revised_prose": "Modified frozen paragraph!"},
                ],
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }
        ),
        encoding="utf-8",
    )
    # Plant a stale preview first to verify FAIL deletes it!
    (workdir / "revised_target_preview.md").write_text("STALE PREVIEW", encoding="utf-8")
    ver_fail = subprocess.run(
        [
            sys.executable,
            str(shim_runner),
            "--manuscript",
            str(ms_path),
            "--target-blocks",
            f"{mutable1},{mutable2}",
            "--frozen-blocks",
            frozen_mid,
            "--backend",
            "envelope-only",
            "--mode",
            "revise",
            "--verify-reply",
            str(bad_reply),
            "--workdir",
            str(workdir),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ver_fail.returncode == 1
    assert not (workdir / "revised_target_preview.md").exists()
    assert (workdir / "rejected_candidate_preview.md").is_file()
    vrep = json.loads((workdir / "verification_report.json").read_text(encoding="utf-8"))
    assert mutable2 in vrep["manifest_check"]["missing_ids"]
    assert frozen_mid in vrep["manifest_check"]["frozen_block_touched"]

    # 2) Valid multi-block PASS reply writes revised_target_preview.md cleanly
    good_reply = tmp_path / "good_reply.json"
    good_reply.write_text(
        json.dumps(
            {
                "revised_blocks": [
                    {"block_id": mutable1, "revised_prose": "Across primary runs, Group A improved by 12.5% relative to baseline (Table 1)."},
                    {"block_id": mutable2, "revised_prose": "For Subgroup B, enrollment changed by 8.2% under strict quotas (Table 1)."},
                ],
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }
        ),
        encoding="utf-8",
    )
    ver_ok = subprocess.run(
        [
            sys.executable,
            str(shim_runner),
            "--manuscript",
            str(ms_path),
            "--target-blocks",
            f"{mutable1},{mutable2}",
            "--frozen-blocks",
            frozen_mid,
            "--backend",
            "envelope-only",
            "--mode",
            "revise",
            "--verify-reply",
            str(good_reply),
            "--workdir",
            str(workdir),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ver_ok.returncode == 0, ver_ok.stdout + ver_ok.stderr
    assert (workdir / "revised_target_preview.md").is_file()


def test_ooxml_fail_closed_and_clean_labeled_and_math_para_mark_and_triad(tmp_path: Path):
    # 1) Corrupt XML inside word/document.xml must block
    corrupt_docx = tmp_path / "corrupt.docx"
    with zipfile.ZipFile(corrupt_docx, "w") as zf:
        zf.writestr("word/document.xml", b"<w:document><w:body><broken")
    report = inspect_docx(corrupt_docx)
    assert report["blocked"] is True
    assert report["xml_parse_errors"]

    # 2) Clean-labeled draft vs Track-Changes with oMath q=x vs q=y + deleted para mark
    c_body = (
        '<w:p><w:r><w:t>AB</w:t></w:r>'
        '<w:r><m:oMath><m:r><m:t>q=x</m:t></m:r></m:oMath></w:r>'
        '<w:commentRangeStart w:id="1"/><w:r><w:t>Edited point.</w:t></w:r><w:commentRangeEnd w:id="1"/><w:r><w:commentReference w:id="1"/></w:r>'
        '</w:p>'
        '<w:sectPr><w:lnNumType w:countBy="1"/><w:footerReference w:type="default" r:id="rId1"/></w:sectPr>'
    )
    comments_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:comments xmlns:w="{W_NS}"><w:comment w:id="1" w:author="Author"><w:p><w:r><w:t>[R2-C1] Clarified method.</w:t></w:r></w:p></w:comment></w:comments>'
    )
    rels_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
        f'</Relationships>'
    )
    footer_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:ftr xmlns:w="{W_NS}"><w:p><w:fldSimple w:instr=" PAGE "/></w:p></w:ftr>'
    )
    clean_labeled = _make_docx(
        tmp_path / "clean_labeled.docx",
        c_body,
        {
            "word/comments.xml": comments_xml,
            "word/_rels/document.xml.rels": rels_xml,
            "word/footer1.xml": footer_xml,
        },
    )
    st = inspect_docx(clean_labeled)
    assert st["blocked"] is False
    assert st["line_numbering"]["enabled"] is True
    assert st["line_numbering"]["sections"][0]["restart"] == "newPage"
    assert st["page_numbers"]["enabled"] is True
    cli_labeled = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "audit_docx_structure.py"), "--mode", "clean-labeled", "--json", str(clean_labeled)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert cli_labeled.returncode == 0
    assert json.loads(cli_labeled.stdout)["status"] == "PASS"

    # Track-change version with deleted para mark between A and B, plus footer unverified part notice
    tc_match_body = (
        '<w:p><w:pPr><w:rPr><w:del w:id="10" w:author="ED"/></w:rPr></w:pPr><w:r><w:t>A</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>B</w:t></w:r>'
        '<w:r><m:oMath><m:r><m:t>q=x</m:t></m:r></m:oMath></w:r>'
        '<w:r><w:t>Edited point.</w:t></w:r></w:p>'
    )
    tc_match = _make_docx(tmp_path / "tc_match.docx", tc_match_body)
    acc = extract_docx_accepted_report(clean_labeled)
    assert "word/footer1.xml" in acc["unverified_parts"]

    tc_mismatch_body = (
        '<w:p><w:r><w:t>AB</w:t></w:r>'
        '<w:r><m:oMath><m:r><m:t>q=y</m:t></m:r></m:oMath></w:r>'
        '<w:r><w:t>Edited point.</w:t></w:r></w:p>'
    )
    tc_mismatch = _make_docx(tmp_path / "tc_mismatch.docx", tc_mismatch_body)

    assert normalize_comment_label("Comment 1, Reviewer 2") == "R2-C1"
    triad_ok = audit_revision_triad(clean_revision=clean_labeled, track_change_final=tc_match, stage="final")
    assert triad_ok["accepted_text_parity"]["match"] is True
    assert "word/footer1.xml" in triad_ok["accepted_text_parity"]["unverified_parts"]

    triad_diff = audit_revision_triad(clean_revision=clean_labeled, track_change_final=tc_mismatch, stage="final")
    assert triad_diff["accepted_text_parity"]["match"] is False
    assert any(f["code"] == "TRIAD_ACCEPTED_TEXT_MISMATCH" for f in triad_diff["findings"])

    # Duplicate caption occurrence check
    md_caps = tmp_path / "resp.md"
    md_caps.write_text("Figure R3: First.\n\nFigure R3: Duplicate.\n", encoding="utf-8")
    occ = extract_caption_occurrences(md_caps)
    dup_rep = check_caption_duplicates_and_order(occ)
    assert any(f.get("issue") == "duplicate_caption" and f.get("label") == "Figure R3" for f in dup_rep)


def test_opt_in_writing_ledger_and_layered_cache_invalidation(tmp_path: Path):
    ms_dir = tmp_path / "manuscript_dir"
    ms_dir.mkdir()
    ms = ms_dir / "paper.md"
    ms.write_text(
        "# 1. Introduction\n\nClimate risk requires clear empirical framing.\n\n"
        "# 2. Results\n\nAverage outcomes shifted by 12.5% across trials.\n",
        encoding="utf-8",
    )

    # Single-pass load must NEVER auto-create .writing/
    blocks, spine1 = load_or_build_spine(ms)
    assert not (ms_dir / ".writing").exists()

    # Explicit init_writing_ledger creates ledger + outline in isolated workdir
    ledger_work = tmp_path / "ledger_work"
    res = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "init_writing_ledger.py"),
            str(ms),
            "--init-ledger",
            "--extended-outline",
            "--workdir",
            str(ledger_work),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout)
    ledger_path = Path(info["ledger_path"])
    assert ledger_path.is_file()
    assert Path(info["outline_path"]).is_file()

    blocks2, spine2 = load_or_build_spine(ms, ledger_path=ledger_path)
    ledger_obj1 = json.loads(ledger_path.read_text(encoding="utf-8"))
    _, env1 = build_scoped_context_envelope(blocks2, spine2, target_locator="2. Results", ledger_obj=ledger_obj1)

    # Mutating history only must NOT change spine_inputs_sha256 or envelope_inputs_sha256
    hist_path = Path(info["history_path"])
    hist_path.write_text('{"pass":"p1"}\n', encoding="utf-8")
    _, spine3 = load_or_build_spine(ms, ledger_path=ledger_path)
    assert spine3["spine_inputs_sha256"] == spine2["spine_inputs_sha256"]

    # Recording a new active rule MUST keep spine_inputs_sha256 identical while invalidating envelope_inputs_sha256
    subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "init_writing_ledger.py"),
            str(ms),
            "--record-rule",
            "Vary sentence openings; max 2 consecutive We-openers.",
            "--scope-roles",
            "results",
            "--workdir",
            str(ledger_work),
            "--json",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    blocks4, spine4 = load_or_build_spine(ms, ledger_path=ledger_path)
    assert spine4["spine_inputs_sha256"] == spine2["spine_inputs_sha256"]
    ledger_obj2 = json.loads(ledger_path.read_text(encoding="utf-8"))
    _, env2 = build_scoped_context_envelope(blocks4, spine4, target_locator="2. Results", ledger_obj=ledger_obj2)
    assert env2["envelope_inputs_sha256"] != env1["envelope_inputs_sha256"]


def test_round2_pr58_regressions(tmp_path: Path):
    from audit_revision_triad import parse_response_document
    from init_writing_ledger import build_outline_nodes, sync_ledger_outline

    # 1) Reuse workdir with newly frozen block must FAIL closed
    ms = tmp_path / "ms_scope.md"
    ms.write_text(
        "# 1. Results\n\nGroup A gained 10.0% overall.\n\nGroup B gained 20.0% overall.\n",
        encoding="utf-8",
    )
    blocks_loaded, _sp = load_or_build_spine(ms)
    blocks_s = [b for b in blocks_loaded if not b["is_heading"]]
    b1, b2 = blocks_s[0]["id"], blocks_s[1]["id"]
    wd = tmp_path / "scope_wd"
    subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "run_scoped_manuscript_pass.py"),
            "--manuscript",
            str(ms),
            "--target-blocks",
            f"{b1},{b2}",
            "--backend",
            "envelope-only",
            "--workdir",
            str(wd),
            "--json",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stale_scope_reply = tmp_path / "stale_scope_reply.json"
    stale_scope_reply.write_text(
        json.dumps(
            {
                "revised_blocks": [
                    {"block_id": b1, "revised_prose": "Overall, Group A gained 10.0%."},
                    {"block_id": b2, "revised_prose": "Edits attempted on newly frozen Group B (20.0%)."},
                ],
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }
        ),
        encoding="utf-8",
    )
    recheck = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "run_scoped_manuscript_pass.py"),
            "--manuscript",
            str(ms),
            "--target-blocks",
            f"{b1},{b2}",
            "--frozen-blocks",
            b2,
            "--backend",
            "envelope-only",
            "--verify-reply",
            str(stale_scope_reply),
            "--workdir",
            str(wd),
            "--json",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert recheck.returncode == 1
    assert not (wd / "revised_target_preview.md").exists()
    rep_scope = json.loads((wd / "verification_report.json").read_text(encoding="utf-8"))
    assert "MANIFEST_SCOPE_MISMATCH" in rep_scope["manifest_errors"]
    assert b2 in rep_scope["manifest_check"]["frozen_block_touched"]

    # 2) Ledger outline sync must not steal or duplicate notes when a paragraph is inserted before existing ones
    old_blocks = [
        {"id": "P001", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "First original finding about flow."},
        {"id": "P002", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "Second original finding about storage."},
    ]
    outline_nodes = build_outline_nodes(old_blocks)
    outline_nodes[0]["human_authored"] = {"function": "claim1", "claim": "Orig C1", "evidence_slots": ["Tab1"], "bridge_to": "P002"}
    outline_nodes[1]["human_authored"] = {"function": "claim2", "claim": "Orig C2", "evidence_slots": ["Fig1"], "bridge_to": ""}
    inserted_blocks = [
        {"id": "P001", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "Brand new lead-in paragraph."},
        {"id": "P002", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "First original finding about flow."},
        {"id": "P003", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "Second original finding about storage."},
    ]
    synced = sync_ledger_outline({"outline": outline_nodes}, inserted_blocks)["outline"]
    assert synced[0]["human_authored"]["claim"] == ""
    assert synced[1]["human_authored"]["claim"] == "Orig C1"
    assert synced[2]["human_authored"]["claim"] == "Orig C2"

    # 3) OMML superscript vs subscript parity + 5) w:rPrChange in clean mode
    sup_doc = _make_docx(
        tmp_path / "sup.docx",
        '<w:p><w:r><m:oMath><m:sSup><m:e><m:r><m:t>x</m:t></m:r></m:e><m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup></m:oMath></w:r></w:p>',
    )
    sub_doc = _make_docx(
        tmp_path / "sub.docx",
        '<w:p><w:r><m:oMath><m:sSub><m:e><m:r><m:t>x</m:t></m:r></m:e><m:sub><m:r><m:t>2</m:t></m:r></m:sub></m:sSub></m:oMath></w:r></w:p>',
    )
    assert extract_docx_accepted_report(sup_doc)["paragraphs"] == ["x^{2}"]
    assert extract_docx_accepted_report(sub_doc)["paragraphs"] == ["x_{2}"]
    math_diff = audit_revision_triad(clean_revision=sup_doc, track_change_final=sub_doc, stage="final")
    assert any(f["code"] == "TRIAD_ACCEPTED_TEXT_MISMATCH" for f in math_diff["findings"])

    rpr_clean = _make_docx(
        tmp_path / "rpr_clean.docx",
        '<w:p><w:r><w:rPr><w:rPrChange w:id="1" w:author="Ed" w:date="2026-01-01T00:00:00Z"/></w:rPr><w:t>Hello.</w:t></w:r></w:p>',
    )
    for mode_name in ("clean-labeled", "clean-submission"):
        cli_rpr = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "audit_docx_structure.py"), "--mode", mode_name, "--json", str(rpr_clean)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert cli_rpr.returncode == 2
        assert json.loads(cli_rpr.stdout)["status"] == "BLOCKED"
    triad_rpr = audit_revision_triad(clean_revision=rpr_clean, stage="final")
    assert any(f["code"] == "TRIAD_CLEAN_HAS_TRACKED_CHANGES" for f in triad_rpr["findings"])

    # 4) Respectively ordered trailing value list swap detection
    b_resp = "Group A and Group B reached 12.4% and 34.8%, respectively."
    a_swap = "Group A and Group B reached 34.8% and 12.4%, respectively."
    a_reorder_ok = "Group B and Group A reached 34.8% and 12.4%, respectively."
    assert verify_strict_preservation(b_resp, a_swap)["status"] == "FAIL"
    assert any(f.get("code") == "GROUP_VALUE_SWAP" for f in verify_strict_preservation(b_resp, a_swap)["findings"])
    assert verify_strict_preservation(b_resp, a_reorder_ok)["status"] == "PASS"

    # 6) Reviewer quote only must NOT grant no_manuscript_change; flag unanswered at final stage
    q_only = tmp_path / "quote_only_resp.md"
    q_only.write_text("# R1-C1\n\n> No manuscript change is needed.\n", encoding="utf-8")
    parsed_q = parse_response_document(q_only)
    assert parsed_q["entries"][0]["no_manuscript_change"] is False
    clean_empty_comments = _make_docx(tmp_path / "clean_no_c.docx", "<w:p><w:r><w:t>Body.</w:t></w:r></w:p>")
    triad_q = audit_revision_triad(clean_revision=clean_empty_comments, response_doc=q_only, stage="final")
    q_codes = {f["code"] for f in triad_q["findings"]}
    assert "TRIAD_UNANSWERED_ENTRY" in q_codes
    assert "TRIAD_MISSING_MARGIN_LABEL" in q_codes

    # 7) Corrupt response docx must return BLOCKED cleanly in JSON CLI (exit 2)
    corrupt_resp = tmp_path / "corrupt_resp.docx"
    with zipfile.ZipFile(corrupt_resp, "w") as zf:
        zf.writestr("word/document.xml", b"<w:document><broken")
    cli_corr = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "audit_revision_triad.py"), "--response", str(corrupt_resp), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert cli_corr.returncode == 2
    assert json.loads(cli_corr.stdout)["status"] == "BLOCKED"

    # 8) Option A fixes:
    # 8a) Second sync_ledger_outline retains previously captured unmatched_annotated_nodes
    p1_edited = [
        {"id": "P001", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "Completely rewritten first opening finding."},
        {"id": "P002", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "Second original finding about storage."},
        {"id": "P003", "is_heading": False, "kind": "paragraph", "section_role": "results", "section_heading": "Results", "text": "Extra newly appended paragraph in same section."},
    ]
    sync_once = sync_ledger_outline({"outline": outline_nodes}, p1_edited)
    assert len(sync_once.get("unmatched_annotated_nodes", [])) == 1
    assert sync_once["unmatched_annotated_nodes"][0]["human_authored"]["claim"] == "Orig C1"
    sync_twice = sync_ledger_outline(sync_once, p1_edited)
    assert len(sync_twice.get("unmatched_annotated_nodes", [])) == 1
    assert sync_twice["unmatched_annotated_nodes"][0]["human_authored"]["claim"] == "Orig C1"

    # 8b) Tracked-deleted table rows (w:tr/w:trPr/w:del) excluded from accepted text
    tbl_del_doc = _make_docx(
        tmp_path / "tbl_del.docx",
        "<w:tbl>"
        "<w:tr><w:tc><w:p><w:r><w:t>Kept row</w:t></w:r></w:p></w:tc></w:tr>"
        '<w:tr><w:trPr><w:del w:id="99" w:author="Ed"/></w:trPr><w:tc><w:p><w:r><w:t>Deleted row</w:t></w:r></w:p></w:tc></w:tr>'
        "</w:tbl>",
    )
    tbl_clean_doc = _make_docx(
        tmp_path / "tbl_clean.docx",
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Kept row</w:t></w:r></w:p></w:tc></w:tr></w:tbl>",
    )
    assert extract_docx_accepted_report(tbl_del_doc)["paragraphs"] == ["Kept row"]
    assert audit_revision_triad(clean_revision=tbl_clean_doc, track_change_final=tbl_del_doc, stage="final")["accepted_text_parity"]["match"] is True

    # 8c) Truncated/corrupt pass_manifest.json must fail closed with MANIFEST_INVALID without overwriting manifest
    wd_corrupt = tmp_path / "corrupt_manifest_wd"
    subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "run_scoped_manuscript_pass.py"),
            "--manuscript",
            str(ms),
            "--target-blocks",
            f"{b1},{b2}",
            "--backend",
            "envelope-only",
            "--workdir",
            str(wd_corrupt),
            "--json",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    (wd_corrupt / "pass_manifest.json").write_text("{corrupt", encoding="utf-8")
    ok_payload = tmp_path / "ok_payload.json"
    ok_payload.write_text(
        json.dumps(
            {
                "revised_blocks": [
                    {"block_id": b1, "revised_prose": "Group A gained 10.0% overall."},
                    {"block_id": b2, "revised_prose": "Group B gained 20.0% overall."},
                ],
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }
        ),
        encoding="utf-8",
    )
    corrupt_check = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "run_scoped_manuscript_pass.py"),
            "--manuscript",
            str(ms),
            "--target-blocks",
            f"{b1},{b2}",
            "--backend",
            "envelope-only",
            "--verify-reply",
            str(ok_payload),
            "--workdir",
            str(wd_corrupt),
            "--json",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert corrupt_check.returncode == 1
    assert not (wd_corrupt / "revised_target_preview.md").exists()
    assert (wd_corrupt / "pass_manifest.json").read_text(encoding="utf-8") == "{corrupt"
    assert "MANIFEST_INVALID" in json.loads((wd_corrupt / "verification_report.json").read_text(encoding="utf-8"))["manifest_errors"]
