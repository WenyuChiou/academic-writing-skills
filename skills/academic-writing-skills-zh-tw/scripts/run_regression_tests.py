#!/usr/bin/env python3
"""Run deterministic regression tests for manuscript audit scripts."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import tempfile
import time
import zipfile
from pathlib import Path

from audit_docx_structure import inspect
from audit_manuscript_state import audit
from audit_candidate_text import MANUAL_CHECKS, audit_candidate
from audit_prose_patterns import audit as audit_prose, audit_text as audit_prose_text, sentences
from audit_text_consistency import audit as audit_text
from build_context_envelope import (
    INFORMATIVE_NUMBER_RE,
    M_NS,
    build_scoped_context_envelope,
    classify_section_role,
    extract_from_markdown,
    load_or_build_spine,
    locate_target_blocks,
    main as build_env_main,
)
from run_scoped_manuscript_pass import (
    BackendExecutionError,
    _extract_json_object,
    _prepare_windows_safe_exec_cmd,
    assemble_backend_command,
    evaluate_delegate_reply,
    main as run_scoped_pass_main,
    parse_backend_output,
    validate_delegate_reply_schema,
)
from verify_delegate_numbers import (
    extract_authoritative_spine_texts,
    extract_numeric_tokens,
    main as verify_numbers_main,
    read_source_file_text,
    verify_curated_salience,
    verify_strict_preservation,
)


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
W15 = "http://schemas.microsoft.com/office/word/2012/wordml"


def make_docx(path: Path, inner_xml: str) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body>{inner_xml}</w:body></w:document>')


def make_comment_docx(path: Path, parent_id: str = "A0000001") -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{W}"><w:body><w:p><w:ins w:author="Wenyu Chiou"><w:r><w:t>new</w:t></w:r></w:ins></w:p></w:body></w:document>',
        )
        archive.writestr(
            "word/comments.xml",
            f'<w:comments xmlns:w="{W}" xmlns:w14="{W14}">'
            '<w:comment w:id="0" w:author="Advisor Reviewer"><w:p w14:paraId="A0000001"><w:r><w:t>Revise.</w:t></w:r></w:p></w:comment>'
            '<w:comment w:id="1" w:author="Wenyu Chiou"><w:p w14:paraId="B0000001"><w:r><w:t>Revised.</w:t></w:r></w:p></w:comment>'
            '</w:comments>',
        )
        archive.writestr(
            "word/commentsExtended.xml",
            f'<w15:commentsEx xmlns:w15="{W15}">'
            '<w15:commentEx w15:paraId="A0000001" w15:done="0"/>'
            f'<w15:commentEx w15:paraId="B0000001" w15:paraIdParent="{parent_id}" w15:done="0"/>'
            '</w15:commentsEx>',
        )


def make_review_docx(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{W}"><w:body><w:p>'
            '<w:r><w:t>Accepted wording.</w:t></w:r>'
            '<w:del><w:r><w:delText>LLM households and nominal significance.</w:delText></w:r></w:del>'
            '</w:p></w:body></w:document>',
        )
        archive.writestr(
            "word/comments.xml",
            f'<w:comments xmlns:w="{W}"><w:comment w:id="0" w:author="Reviewer">'
            '<w:p><w:r><w:t>LLM households and nominal significance.</w:t></w:r></w:p>'
            '</w:comment></w:comments>',
        )


def base_state(root: Path) -> dict:
    artifact = root / "manuscript.md"
    artifact.write_text("Locked SQ text. Funding TEST-GRANT-ALPHA. LLM-generated respondents.\n", encoding="utf-8")
    return {
        "project": {"id": "fixture"},
        "artifacts": [{"id": "main", "path": artifact.name, "role": "main_manuscript", "status": "ACTIVE", "required_for_release": True}],
        "authority_sources": [{"id": "src", "status": "VERIFIED"}],
        "contract": {"questions": [{"id": "Q1"}]},
        "semantic_locks": [{"id": "sq", "kind": "EXACT", "canonical": "Locked SQ text.", "required_roles": ["main_manuscript"], "forbidden_variants": ["What similarities and differences"]}],
        "terminology": [{"id": "llm-artifact", "preferred": "LLM-generated respondents", "prohibited": ["LLM households"], "scope_roles": ["main_manuscript"]}],
        "facts": [{"id": "funding", "value": "TEST-GRANT-ALPHA", "source_id": "src", "scope_roles": ["main_manuscript"], "expected_strings": ["TEST-GRANT-ALPHA"], "forbidden_strings": ["TEST-GRANT-BETA"]}],
        "alignment": [{"question_id": "Q1", "method": "m", "evidence": "e", "result": "r", "interpretation": "i", "limitation": "l", "contribution": "c", "status": "COMPLETE"}],
        "dimensions": [{"id": "model-reporting", "values": ["Gemma", "Sonnet"], "required_fields": ["workload"], "coverage": [{"value": "Gemma", "field": "workload", "status": "COMPLETE", "evidence": "SM"}, {"value": "Sonnet", "field": "workload", "status": "COMPLETE", "evidence": "SM"}]}],
        "issues": [],
        "release": {"status": "WORKING", "candidate_artifact_ids": ["main"], "required_checks": [], "completed_checks": [], "checked_hashes": {}, "visual_check": "NOT_RUN"},
    }


def require(condition: bool, label: str) -> None:
    if not condition:
        raise AssertionError(label)


def main() -> int:
    tests: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state = base_state(root)
        require(not any(item["blocker"] for item in audit(state, root)), "clean state unexpectedly blocked")
        tests.append("clean state")

        missing = copy.deepcopy(state)
        missing["dimensions"][0]["coverage"].pop()
        require(any(item["code"] == "DIM001" for item in audit(missing, root)), "missing model field not detected")
        tests.append("dimension omission")

        blocked = copy.deepcopy(state)
        blocked["issues"] = [{"id": "X", "severity": "S4", "evidence_status": "CONFIRMED", "status": "OPEN", "description": "semantic drift"}]
        require(any(item["code"] == "ISSUE002" for item in audit(blocked, root)), "open S4 blocker not detected")
        tests.append("release blocker")

        working = copy.deepcopy(state)
        working["release"]["required_checks"] = ["argument_structure"]
        release_findings = audit(working, root)
        require(any(item["code"] == "RELEASE002" and not item["blocker"] for item in release_findings), "working-stage release reminder became blocker")
        tests.append("working-stage release reminder")

        ready = copy.deepcopy(state)
        ready["release"]["status"] = "SUBMISSION_READY"
        ready["release"]["visual_check"] = "PASSED"
        ready["release"]["checked_hashes"] = {"main": hashlib.sha256((root / "manuscript.md").read_bytes()).hexdigest()}
        require(not any(item["blocker"] for item in audit(ready, root)), "complete ready release unexpectedly blocked")
        tests.append("submission-ready release")

        require(not audit_text(state, root), "clean text unexpectedly flagged")
        require(not audit_prose(state, root), "clean prose unexpectedly flagged")
        (root / "manuscript.md").write_text("What similarities and differences. Funding TEST-GRANT-BETA. LLM households.\n", encoding="utf-8")
        codes = {item["code"] for item in audit_text(state, root)}
        require({"LOCK001", "LOCK002", "TERM001", "FACT101", "FACT102"}.issubset(codes), "semantic/fact drift set incomplete")
        tests.append("semantic and fact drift")

        alias_state = copy.deepcopy(state)
        alias_state["terminology"] = [{
            "concept": "flood experience", "preferred": "flood experience", "avoid": ["FE"],
            "scope_roles": ["main_manuscript"],
        }]
        (root / "manuscript.md").write_text("FE was used as a shorthand.\n", encoding="utf-8")
        require(any(item["code"] == "TERM001" for item in audit_text(alias_state, root)), "legacy avoid alias was ignored")
        tests.append("terminology avoid alias")

        candidate_state = copy.deepcopy(alias_state)
        candidate_state["style_profile"] = {"discouraged_phrases": ["together"]}
        candidate_findings = audit_candidate("Together, FE summarizes the result.", "candidate", candidate_state)
        require({"PROSE003", "TERM001"}.issubset({item["code"] for item in candidate_findings}), "candidate gate missed introduced prose or terminology")
        require(not audit_candidate("Flood experience summarizes the result.", "candidate", candidate_state), "clean candidate unexpectedly flagged")
        require(not audit_candidate("Sufficient evidence summarizes the result.", "candidate", candidate_state), "short prohibited term matched inside a longer word")
        tests.append("exact candidate prose and terminology gate")

        malformed = copy.deepcopy(state)
        malformed["semantic_locks"] = [{"term": "decision variables", "rule": "Use consistently."}]
        require(any(item["code"] == "STATE101" and item["blocker"] for item in audit(malformed, root)), "nonauditable semantic lock silently passed")
        require(any(item["code"] == "CAND002" for item in audit_candidate("Decision variables were compared.", "candidate", malformed)), "candidate gate accepted a malformed project profile")
        tests.append("state schema rejects nonauditable locks")

        prose = copy.deepcopy(state)
        (root / "manuscript.md").write_text(
            "It is important to note that the model reports one result. "
            "This analysis shows that repeated framing can obscure evidence. "
            "This analysis shows that repeated framing can obscure interpretation. "
            "This analysis shows that repeated framing can obscure the contribution. "
            "The same complete sentence appears here for deterministic testing. "
            "The same complete sentence appears here for deterministic testing.\n",
            encoding="utf-8",
        )
        prose_codes = {item["code"] for item in audit_prose(prose, root)}
        require({"PROSE001", "PROSE002", "PROSE003", "PROSE004"}.issubset(prose_codes), "prose-pattern audit incomplete")
        tests.append("observable prose patterns")

        functional = copy.deepcopy(state)
        functional["style_profile"] = {
            "preferred_open_compounds": ["disaster management"],
        }
        (root / "manuscript.md").write_text(
            "This result identifies one limitation. These findings require another check. "
            "Overall, results are mixed. The subgroup- and topic-specific pattern is unclear. "
            "Evidence—rather than fluency—sets the boundary. "
            "A profile-conditioned, model-specific, group-sensitive, response-level comparison follows. "
            "The review covers disaster-management phases.\n",
            encoding="utf-8",
        )
        functional_codes = {item["code"] for item in audit_prose(functional, root)}
        require(
            {"PROSE006", "PROSE007", "PROSE008", "PROSE009", "PROSE010", "PROSE011"}.issubset(functional_codes),
            "functional prose and dash diagnostics incomplete",
        )
        tests.append("functional prose and dash diagnostics")

        require(
            len(sentences("Hullman et al. (2026) provide one boundary. Another sentence follows.")) == 2,
            "sentence splitter treated et al. as a sentence boundary",
        )
        tests.append("scholarly abbreviation sentence splitting")

        open_compound = copy.deepcopy(state)
        open_compound["style_profile"] = {"preferred_open_compounds": ["disaster management"]}
        require(
            any(
                item["code"] == "PROSE011"
                for item in audit_candidate(
                    "The review covers disaster-management phases.",
                    "candidate",
                    open_compound,
                )
            ),
            "registered open compound was not detected in the exact candidate",
        )
        require(
            not audit_candidate(
                "The review covers phases of disaster management and disaster-related tasks.",
                "candidate",
                open_compound,
            ),
            "preferred open compound or valid related compound was incorrectly flagged",
        )
        tests.append("registered open-compound hyphenation")

        require(
            any(
                "literature-example ordering" in check
                and "closest precedent" in check
                for check in MANUAL_CHECKS
            ),
            "exact-candidate gate omitted cumulative literature-example ordering",
        )
        tests.append("cumulative literature-example ordering gate")

        accessibility = copy.deepcopy(state)
        flagged_accessibility = audit_candidate(
            "Beyond simulation, survey studies draw on post-event data.",
            "candidate",
            accessibility,
        )
        require(
            any(item["code"] == "PROSE012" for item in flagged_accessibility),
            "context-sensitive connective and indirect verb were not reported",
        )
        require(
            not audit_candidate(
                "Survey studies use post-event data to predict evacuation decisions.",
                "candidate",
                accessibility,
            ),
            "direct reader-accessible wording was incorrectly flagged",
        )
        tests.append("context-sensitive connective and indirect-verb review")

        sequence = (
            "We first fit the income distributions. "
            "We then sample incomes from these distributions. "
            "We next calculate losses relative to income."
        )
        frames = [item for item in audit_prose_text(sequence, "candidate", {}) if item["code"] == "PROSE013"]
        require(len(frames) == 1 and frames[0]["count"] == 3, "varying procedural sentence frames were missed")
        require(frames[0]["paragraph"] == 1 and frames[0]["sentence_start"] == 1, "frame finding lacks a local anchor")
        require(frames[0]["sentence_end"] == 3, "frame finding has an incorrect end anchor")
        anchored = [item for item in audit_prose_text("The inputs are fixed. " + sequence, "anchored", {}) if item["code"] == "PROSE013"]
        require(len(anchored) == 1 and anchored[0]["sentence_start"] == 2 and anchored[0]["sentence_end"] == 4, "noninitial frame anchors are incorrect")
        separated = [item for item in audit_prose_text(sequence + " The inputs are fixed. " + sequence, "separated", {}) if item["code"] == "PROSE013"]
        require([(item["sentence_start"], item["sentence_end"]) for item in separated] == [(1, 3), (5, 7)], "multiple disjoint frame runs were merged or misanchored")
        require("preserve" in frames[0]["message"], "procedural ordering was treated as an automatic error")
        require(
            any(item["code"] == "PROSE013" for item in audit_candidate(sequence, "candidate", state)),
            "exact-candidate gate missed procedural frame repetition",
        )
        tests.append("varying sentence-frame family and exact-candidate coverage")

        for label, passage in {
            "two necessary steps": "We first fit the distributions. We then sample incomes.",
            "separate paragraphs": "We first fit distributions.\n\nWe then sample incomes.\n\nWe next calculate losses.",
            "wrapped paragraph": "We first fit\nthe distributions. We then sample\nincomes. We next calculate losses.",
            "intervening finding": "We first fit distributions. The fit meets the stated criterion. We then sample incomes. We next calculate losses.",
            "content-led repair": "We fit the income distributions and sample incomes from them. The sampled incomes are then used to calculate losses relative to income.",
        }.items():
            expected = label == "wrapped paragraph"
            actual = any(item["code"] == "PROSE013" for item in audit_prose_text(passage, label, {}))
            require(actual == expected, f"sentence-frame boundary failed: {label}")
        tests.append("procedural-frame scope and necessary-order boundaries")

        frames_docx = root / "frames.docx"
        make_docx(frames_docx, "".join(
            f"<w:p><w:r><w:t>{sentence}</w:t></w:r></w:p>"
            for sentence in (
                "We first fit distributions.", "We then sample incomes.", "We next calculate losses.",
            )
        ))
        frames_state = copy.deepcopy(state)
        frames_state["artifacts"][0]["path"] = frames_docx.name
        require(
            not any(item["code"] == "PROSE013" for item in audit_prose(frames_state, root)),
            "DOCX paragraph boundaries were flattened into one procedural run",
        )
        tests.append("DOCX procedural-frame paragraph boundaries")

        for passage in (
            "Taken together, the findings distinguish losses before and after payouts.",
            "Taken together the findings distinguish the two loss measures.",
            "Beyond insurance, relocation changes exposure.",
            "These findings suggest that exposure shapes adoption.",
            "These findings show higher retention under stable rules.",
            "These studies suggest a narrower role for subsidies.",
            "These studies show diverging effects across basins.",
            "These studies show up to a 20% reduction in losses.",
            "Discussion\n\nThese findings suggest that exposure shapes adoption.",
        ):
            prose012_hits = [item for item in audit_prose_text(passage, "connective", {}) if item["code"] == "PROSE012"]
            require(
                prose012_hits and all(item.get("severity") == "diagnostic" for item in prose012_hits),
                f"contextual transition was missed or lacked diagnostic severity: {passage}",
            )
        require(
            not any(item["code"] == "PROSE012" for item in audit_prose_text(
                "Floodwater extended beyond the study boundary. Samples were taken together for analysis. Our calibrated findings suggest higher uptake. These studies show up in the appendix.",
                "literal uses", {},
            )),
            "literal beyond, nonconnective taken together, qualified subject, or 'show up' was treated as a stock opening",
        )
        tests.append("Taken together review and literal beyond boundary")

        require(
            any("sentence-opening families" in check and "necessary procedural order" in check for check in MANUAL_CHECKS),
            "manual candidate gate omitted structural variety and procedural-order preservation",
        )
        tests.append("sentence-family manual acceptance gate")

        require(
            any(
                "reader accessibility" in check
                and "field shorthand" in check
                for check in MANUAL_CHECKS
            ),
            "exact-candidate gate omitted reader-accessibility review",
        )
        tests.append("reader-accessibility exact-candidate gate")

        review_docx = root / "review.docx"
        make_review_docx(review_docx)
        review_state = copy.deepcopy(state)
        review_state["artifacts"][0]["path"] = review_docx.name
        review_state["semantic_locks"] = []
        review_state["facts"] = []
        review_state["terminology"] = [{
            "id": "llm-artifact", "preferred": "LLM-generated respondents",
            "prohibited": ["LLM households"], "scope_roles": ["main_manuscript"],
        }]
        review_state["style_profile"] = {"discouraged_phrases": ["nominal significance"]}
        require(not audit_text(review_state, root), "deleted text or comments polluted terminology audit")
        require(not audit_prose(review_state, root), "deleted text or comments polluted prose audit")
        tests.append("accepted-view DOCX extraction")

        field_docx = root / "field.docx"
        make_docx(field_docx, '<w:p><w:r><w:instrText>REF _Ref1</w:instrText></w:r><w:r><w:t>Text</w:t></w:r></w:p>')
        report = inspect(field_docx)
        require(report["tracked_changes"] == 0 and report["counts"]["field_instructions"] == 1, "field instruction misclassified as tracked change")
        tests.append("OOXML field false positive")

        edit_docx = root / "edit.docx"
        make_docx(edit_docx, '<w:p><w:ins><w:r><w:t>new</w:t></w:r></w:ins></w:p>')
        require(inspect(edit_docx)["tracked_changes"] == 1, "exact insertion tag not detected")
        tests.append("OOXML insertion")

        comment_docx = root / "comments.docx"
        make_comment_docx(comment_docx)
        comment_report = inspect(comment_docx)
        require(comment_report["revision_authors"] == {"Wenyu Chiou": 1}, "revision author not detected")
        require(comment_report["comment_authors"] == {"Advisor Reviewer": 1, "Wenyu Chiou": 1}, "comment authors not detected")
        require(comment_report["reply_authors"] == {"Wenyu Chiou": 1}, "reply author not detected")
        require(not comment_report["orphan_parent_para_ids"], "valid parent link marked orphan")
        tests.append("OOXML author and reply linkage")

        orphan_docx = root / "orphan-comment.docx"
        make_comment_docx(orphan_docx, parent_id="DEADBEEF")
        require(inspect(orphan_docx)["orphan_parent_para_ids"] == ["DEADBEEF"], "orphan reply parent not detected")
        tests.append("OOXML orphan reply parent")

        split_docx = root / "split.docx"
        make_docx(split_docx, '<w:p><w:r><w:t>Locked SQ</w:t></w:r><w:r><w:t> text.</w:t></w:r></w:p>')
        split_state = copy.deepcopy(state)
        split_state["artifacts"][0]["path"] = split_docx.name
        split_state["facts"] = []
        split_state["terminology"] = []
        require(
            not audit_text(split_state, root),
            "exact lock split across Word runs was missed",
        )
        tests.append("DOCX split-run text reconstruction")

        require(
            any("host-journal register" in check for check in MANUAL_CHECKS)
            and any("bundled condition caveats" in check for check in MANUAL_CHECKS)
            and any("guided 5-step Results arc" in check for check in MANUAL_CHECKS)
            and any("polysemous modifiers" in check for check in MANUAL_CHECKS),
            "manual candidate gate omitted host-register, bundled-condition, guided-results, or polysemous checks",
        )
        tests.append("host-register onboarding, guided results, and bundled-condition manual checks")

        second_wave = (
            "It is not merely a prompt trick; it is a watershed shift. "
            "Model A achieved 0.04 on Figure 2, thereby highlighting the urgent need for management. "
            "Two models reached 0.04 on the Wave 2 metric (p < 0.01)."
        )
        second_codes = {item["code"] for item in audit_prose_text(second_wave, "second-wave", {})}
        require(
            {"PROSE014", "PROSE015", "PROSE016", "PROSE017"}.issubset(second_codes),
            f"second-wave / guided-results codes incomplete: {sorted(second_codes)}",
        )
        require(
            any(item["code"] == "PROSE003" for item in audit_prose_text("綜上所述，本研究賦能防洪調適。", "cjk-stock", {})),
            "CJK stock phrase audit missed boilerplate",
        )
        require(
            not any(
                item["code"] in {"PROSE014", "PROSE015", "PROSE016", "PROSE017"}
                for item in audit_prose_text(
                    "To evaluate household transitions, Figure 2 compares errors. "
                    "Both models reached 0.04 each at Wave 2, limiting inference to exploratory trends.",
                    "guided-clean", {},
                )
            ),
            "clean guided Results passage triggered false-positive PROSE014-017",
        )
        tests.append("second-wave AI tells, CJK stock phrases, and guided Results cues")

        from audit_companion_limits import (
            _extract_captions, check_abstract, check_caption_sync, check_csv_table, check_discrete_band,
            check_docx_tables, check_highlights, check_latex_citations, check_latex_tables,
            check_text_formatting,
        )
        from audit_figure_style import lint_png_file, lint_python_script
        import struct

        hl = root / "highlights.txt"
        hl.write_text("Highlights\n- " + ("x" * 90) + "\n- Concise highlight line.\n", encoding="utf-8")
        require(any(item["code"] == "COMP001" for item in check_highlights(hl)), "long highlight missed")
        abs_file = root / "abstract.txt"
        abs_file.write_text(("word " * 260).strip(), encoding="utf-8")
        require(any(item["code"] == "COMP002" for item in check_abstract(abs_file)), "long abstract missed")
        cap_file = root / "captions.txt"
        cap_file.write_text("Figure 1. Accuracy by group.\nShaded bands show 95% CIs.\n", encoding="utf-8")
        ms_cap = root / "ms_cap.txt"
        ms_cap.write_text("Figure 1. Accuracy by group.\nShaded bands show standard deviations.\n$-40K and 0.208[0.189, 0.229].\n", encoding="utf-8")
        require(any(item["code"] == "COMP003" for item in check_caption_sync(ms_cap, cap_file)), "multiline caption continuation mismatch missed")
        require(len(check_text_formatting(ms_cap)) == 2, "numeric currency/CI spacing check missed")
        md_cap_a = root / "md_cap_a.md"
        md_cap_b = root / "md_cap_b.md"
        md_cap_a.write_text("> **Figure 1.** Accuracy across basins.\n", encoding="utf-8")
        md_cap_b.write_text("**Figure 1.** Accuracy across states.\n", encoding="utf-8")
        require(any(item["code"] == "COMP003" for item in check_caption_sync(md_cap_a, md_cap_b)), "Markdown bold/blockquote caption mismatch missed")
        esc_md = root / "escaped_currency.md"
        esc_md.write_text(r"Estimated bias was \$-40K in Markdown.", encoding="utf-8")
        require(any(item["code"] == "COMP004" for item in check_text_formatting(esc_md)), "escaped \\$-40K in Markdown missed")

        word_cap_docx = root / "word_caps.docx"
        make_docx(
            word_cap_docx,
            '<w:p><w:r><w:t>first</w:t><w:br/><w:t>second</w:t></w:r>'
            '<w:moveFrom w:author="A"><w:r><w:t> oldmoved</w:t></w:r></w:moveFrom></w:p>'
            '<w:moveFrom w:author="A"><w:p><w:r><w:t>three hidden words</w:t></w:r></w:p></w:moveFrom>',
        )
        require(check_abstract(word_cap_docx, max_words=2) == [], "w:moveFrom paragraph or run was counted or w:br merged words")
        two_words = root / "word_breaks.docx"
        make_docx(two_words, '<w:p><w:r><w:t>alpha</w:t><w:br/><w:t>beta</w:t></w:r></w:p>')
        require(any(item["code"] == "COMP002" for item in check_abstract(two_words, max_words=1)), "w:br word split not counted cleanly")
        csv_file = root / "table.csv"
        csv_file.write_text("model,status,val\nA,available,NA\n", encoding="utf-8")
        require(any(item["code"] == "COMP005" for item in check_csv_table(csv_file)), "CSV available/NA missed")
        require(any(item["code"] == "COMP006" for item in check_discrete_band(3, 0.114)), "discrete step band missed")
        tests.append("companion limits, caption sync, currency/CI formatting, and discrete-band checks")

        bad_plot = root / "bad_plot.py"
        bad_plot.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei']\n"
            "f, (ax1, ax2) = plt.subplots(1, 2)\n"
            "f.suptitle('Baked')\n"
            "ax1.legend()\n"
            "ax1.set_ylabel('RMSEA ≤ 0.08')\n"
            "ax1.set_yticks([0.00, 0.04, 0.08, 0.10, 0.12])\n"
            "ax1.set_ylim(0, 38)\n"
            "ax2.set_ylim(0, 45)\n"
            "f.savefig('x.png')\n",
            encoding="utf-8",
        )
        fig_codes = {item["code"] for item in lint_python_script(bad_plot)}
        require({"FIG001", "FIG002", "FIG003", "FIG004", "FIG005"}.issubset(fig_codes), f"figure linter missed codes: {sorted(fig_codes)}")
        plt_title_script = root / "plt_title_only.py"
        plt_title_script.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams.update({'axes.unicode_minus': False})\n"
            "fig, ax = plt.subplots()\n"
            "plt.title('Accuracy by condition')\n"
            "def draw():\n    title('Deferred title')\n"
            "from matplotlib.pyplot import title\n"
            "draw()\n"
            "fig.savefig('t.png')\n",
            encoding="utf-8",
        )
        plt_title_findings = lint_python_script(plt_title_script)
        require(
            [item["line"] for item in plt_title_findings if item["code"] == "FIG001"] == [4, 6],
            f"plt.title / deferred import FIG001 mismatch: {plt_title_findings}",
        )
        rebound_leg = root / "rebound_legend.py"
        rebound_leg.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams.update({'axes.unicode_minus': False})\n"
            "plot = plt.figure()\n"
            "plot = plot.add_subplot(111)\n"
            "plot.legend()\n"
            "fig_mc, ax_mc = plt.subplots()\n"
            "match 1:\n"
            "    case 1:\n"
            "        ax_mc.legend()\n",
            encoding="utf-8",
        )
        require(
            sum(1 for item in lint_python_script(rebound_leg) if item["code"] == "FIG002") == 2,
            "reassigned or match-case axis legend missed FIG002",
        )
        add_sub_plot = root / "add_sub.py"
        add_sub_plot.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams.update({'axes.unicode_minus': False})\n"
            "canvas = plt.figure()\n"
            "p1 = canvas.add_subplot(1, 2, 1)\n"
            "p2 = canvas.add_subplot(1, 2, 2)\n"
            "p1.set_ylim(0, 10)\n"
            "match 1:\n"
            "    case 1:\n"
            "        p2.set_ylim(0, 20)\n",
            encoding="utf-8",
        )
        require(any(item["code"] == "FIG005" for item in lint_python_script(add_sub_plot)), "add_subplot Fig005 missed")
        scale_isolation = root / "scale_isolation.py"
        scale_isolation.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams.update({'axes.unicode_minus': False})\n"
            "fig1, ax = plt.subplots()\n"
            "ax.set_yscale('log')\n"
            "plt.yscale('log')\n"
            "fig2, ax = plt.subplots()\n"
            "ax.set_yticks([1, 2, 3, 4])\n"
            "fig3, ax_bad = plt.subplots()\n"
            "ax_bad.set_yscale('log')\n"
            "ax_bad.set_yticks([1, 10, 12, 100])\n"
            "fig_mp, (ax_mp1, ax_mp2) = plt.subplots(1, 2)\n"
            "plt.yscale('log')\n"
            "ax_mp1.set_yticks([0.00, 0.04, 0.08, 0.10, 0.12])\n"
            "ax_mp2.set_yticks([1, 10, 100, 1000])\n"
            "plt.yscale('log')\n"
            "plt.figure()\n"
            "ax_g = plt.gca()\n"
            "ax_g.set_yticks([1, 2, 3, 4])\n"
            "ax_sub = plt.subplot(111)\n"
            "ax_sub.set_yscale('log')\n"
            "ax_sub = plt.subplot(1, 1, 1)\n"
            "ax_sub.set_yticks([1, 10, 100, 1000])\n"
            "plt.figure()\n"
            "ax_sub_new = plt.subplot(111)\n"
            "ax_sub_new.set_yticks([1, 2, 3, 4])\n"
            "fig_clf = plt.figure()\n"
            "ax_clf = fig_clf.add_subplot(111)\n"
            "ax_clf.set_yscale('log')\n"
            "ax_clf_sub = plt.subplot(111)\n"
            "ax_clf_sub.set_yticks([1, 10, 100, 1000])\n"
            "fig_clf.clf()\n"
            "ax_clf = fig_clf.add_subplot(111)\n"
            "ax_clf.set_yticks([1, 2, 3, 4])\n"
            "fig_sup = plt.figure()\n"
            "ax_sup = fig_sup.add_subplot(111)\n"
            "ax_sup.set_xticks([0.00, 0.04, 0.08, 0.10, 0.12])\n"
            "ax_sup.set_xticks([0.00, 0.04, 0.08, 0.12])\n"
            "fig_exp = plt.figure()\n"
            "ax_exp = fig_exp.add_subplot(111)\n"
            "ax_exp.set_xticks([0.00, 0.04, 0.08, 0.10, 0.12])\n"
            "fig_exp.savefig('before.png')\n"
            "ax_exp.set_xticks([0.00, 0.04, 0.08, 0.12])\n"
            "fig_exp.savefig('after.png')\n"
            "class PlotBox:\n"
            "    fig_cls, ax_cls = plt.subplots()\n"
            "    ax_cls.set_yticks([0.00, 0.04, 0.08, 0.10, 0.12])\n",
            encoding="utf-8",
        )
        require(
            [item["line"] for item in lint_python_script(scale_isolation) if item["code"] == "FIG004"] == [10, 13, 40, 46],
            f"scale isolation / log / ClassDef FIG004 mismatch: {lint_python_script(scale_isolation)}",
        )
        clean_separate_figs = root / "separate_figs.py"
        clean_separate_figs.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams.update({'axes.unicode_minus': False})\n"
            "if True:\n"
            "    fig, (ax1, ax2) = plt.subplots(1, 2)\n"
            "    ax1.set_xlabel(r'$-0.25$')\n"
            "    ax1.set_ylim(0, 10)\n"
            "    ax2.set_ylim(0, 10)\n"
            "    def unused_helper():\n"
            "        ax2.set_ylim(0, 99)\n"
            "def f1():\n    f, ax = plt.subplots()\n    ax.set_ylim(0, 10)\n    ax.set_ylim(0, 12)\n"
            "figure_custom, ax_c = plt.subplots()\n"
            "figure_custom.legend(loc='upper center')\n"
            "if __name__ == '__main__':\n"
            "    canvas, ax_m = plt.subplots()\n"
            "    canvas.legend(loc='upper center')\n"
            "def f2():\n    f, ax2 = plt.subplots()\n    ax2.set_ylim(0, 99)\n"
            "fig_a, (ax1, ax2) = plt.subplots(1, 2)\n"
            "ax1.set_ylim(0, 10)\n"
            "ax2.set_ylim(0, 10)\n"
            "fig_b, ax1 = plt.subplots()\n"
            "ax1.set_ylim(0, 100)\n"
            "fig_log, ax_log = plt.subplots()\n"
            "ax_log.set_xscale('log')\n"
            "ax_log.set_xticks([1, 10, 100, 1000])\n"
            "ax_log.set_yscale('symlog')\n"
            "ax_log.set_yticks([0, 1, 10, 100])\n"
            "def title(s):\n    return s\n"
            "def local_import_scope():\n    from matplotlib.pyplot import title\n    _ = title\n"
            "_ = title('not a plot title')\n",
            encoding="utf-8",
        )
        require(lint_python_script(clean_separate_figs) == [], f"false positive on mathtext / nested def / separate figs: {lint_python_script(clean_separate_figs)}")
        small_png = root / "small.png"
        ihdr_data = struct.pack(">IIBBBBB", 640, 400, 8, 2, 0, 0, 0)
        small_png.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00")
        require(any(item["code"] == "FIG006" for item in lint_png_file(small_png)), "narrow PNG width missed")
        tests.append("static figure style AST and PNG width linter")

        tex_doc = root / "manuscript.tex"
        tex_doc.write_text(
            "\\documentclass{article}\n"
            "% \\cite{ghost_comment_key}\n"
            "\\begin{document}\n"
            "\\begin{abstract}Short abstract.\\end{abstract}\n"
            "\\citestyle{authoryear}\n"
            "\\newcites{supp}{Supplementary references}\n"
            "\\section{Results}\n"
            "It is not merely an LLM; it is a watershed shift \\parencite{smith2024,missing2025}.\n"
            "See \\citeurl{url2024}, \\citeyearpar{yr2024}, \\footfullcite{ff2024}, \\citetext{see also \\citealp{paren2024}}, "
            "\\volcite{2}[14]{smith2024}, and \\parencites[see][]{multiA}[cf.]{multiB}.\n"
            "The change was $-0.25$ units overall.\n"
            "\\begin{figure}\\caption{Accuracy by group. Shaded bands show standard deviations.}\\end{figure}\n"
            "\\begin{table}\\begin{tabular}[t]{p{3cm}|c}\\hline\\hline A & \\$-40K \\\\\\hline\\end{tabular}\\end{table}\n"
            "\\begin{longtable}{lc}\\caption{Long table summary.}\\label{tab:lt}\\\\ \\endfirsthead "
            "\\caption[]{Long table summary (continued).}\\\\ \\endhead A & B \\\\ \\end{longtable}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        bib_doc = root / "refs.bib"
        bib_doc.write_text(
            "@article{\n  smith2024,\n  title={Flood}\n}\n"
            "@misc{url2024,\n  title={URL}\n}\n"
            "@article{yr2024,\n  title={YearPar}\n}\n"
            "@article{ff2024,\n  title={FootFull}\n}\n"
            "@article{multiA,\n  title={A}\n}\n"
            "@article{multiB,\n  title={B}\n}\n"
            "@comment{ @article{disabled2021, title={Disabled}} }\n"
            "@comment{Reviewer called this \"unfinished.}\n"
            "@article(paren2024,\n  title={Effect of treatment (pilot study},\n  note=\"Quoted ) paren\",\n  year={2024}\n)\n"
            "@article{uncited2023,\n  title={Extra}\n}\n",
            encoding="utf-8",
        )
        cited_disabled_tex = root / "disabled_cite.tex"
        cited_disabled_tex.write_text("\\cite{disabled2021}\n", encoding="utf-8")
        require(
            any(item["code"] == "COMP008" and item["key"] == "disabled2021" for item in check_latex_citations([cited_disabled_tex], [bib_doc])),
            "disabled key inside @comment{...} block satisfied missing-entry check",
        )
        clean_math_tex = root / "clean_math.tex"
        clean_math_tex.write_text("The change was $-0.25$ units and the bias was -$40\\text{K}.\n", encoding="utf-8")
        require(check_text_formatting(clean_math_tex) == [], f"false positive COMP004 on inline math: {check_text_formatting(clean_math_tex)}")
        tex_state = {"artifacts": [{"id": "tex", "path": "manuscript.tex", "role": "manuscript", "status": "ACTIVE"}]}
        tex_prose_codes = {item["code"] for item in audit_prose(tex_state, root)}
        require("PROSE014" in tex_prose_codes, f"LaTeX prose unwrap missed PROSE014: {sorted(tex_prose_codes)}")
        require(check_abstract(tex_doc, max_words=5) == [], "LaTeX abstract environment word count included body")
        tex_caps = _extract_captions(tex_doc)
        require(tex_caps.get("Table 1") == "Long table summary.", f"longtable caption unexpected: {tex_caps}")
        require(any(item["code"] == "COMP003" for item in check_caption_sync(tex_doc, cap_file)), "LaTeX caption sync mismatch missed")
        require(len(check_text_formatting(tex_doc)) == 1, f"expected only escaped \\$-40K COMP004: {check_text_formatting(tex_doc)}")
        require(len(check_latex_tables(tex_doc)) >= 2, "LaTeX COMP007 vertical-rule/double-hline check missed")
        clean_currency_cap_tex = root / "currency_cap.tex"
        clean_currency_cap_tex.write_text(
            "\\begin{figure}\\caption{Costs were \\$40 and \\$50.}\\end{figure}\n",
            encoding="utf-8",
        )
        clean_currency_cap_md = root / "currency_cap.md"
        clean_currency_cap_md.write_text(
            "**Figure 1.** Costs were $40 and $50.\n",
            encoding="utf-8",
        )
        require(
            check_caption_sync(clean_currency_cap_tex, clean_currency_cap_md) == [],
            f"false positive COMP003 on two escaped currency tokens: {check_caption_sync(clean_currency_cap_tex, clean_currency_cap_md)}",
        )
        cite_keys = {item["key"] for item in check_latex_citations([tex_doc], [bib_doc])}
        require(cite_keys == {"missing2025", "uncited2023"}, f"BibTeX reconciliation unexpected keys: {cite_keys}")
        tests.append("LaTeX prose unwrapping, abstract/caption sync, booktabs COMP007, and BibTeX COMP008")

        bad_tbl_docx = root / "bad_table.docx"
        make_docx(
            bad_tbl_docx,
            '<w:tbl><w:tblPr><w:tblBorders><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>'
            '<w:tr><w:tc><w:p><w:r><w:t>H1</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:t>V1</w:t></w:r></w:p></w:tc></w:tr></w:tbl>',
        )
        docx_tbl_msgs = [item["message"] for item in check_docx_tables(bad_tbl_docx)]
        require(
            any("vertical borders" in msg for msg in docx_tbl_msgs) and any("w:tblHeader" in msg for msg in docx_tbl_msgs),
            f"Word table COMP009 missed border/header findings: {docx_tbl_msgs}",
        )
        styled_grid_docx = root / "styled_grid.docx"
        with zipfile.ZipFile(styled_grid_docx, "w") as archive:
            archive.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/></w:tblPr>'
                '<w:tr><w:trPr><w:tblHeader/></w:trPr><w:tc><w:p><w:r><w:t>H1</w:t></w:r></w:p></w:tc></w:tr>'
                '<w:tr><w:tc><w:p><w:r><w:t>V1</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
                '</w:body></w:document>',
            )
            archive.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}"><w:style w:type="table" w:styleId="TableGrid">'
                '<w:tblPr><w:tblBorders><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>'
                '</w:style></w:styles>',
            )
        require(
            any("vertical borders" in item["message"] for item in check_docx_tables(styled_grid_docx)),
            "Word TableGrid inherited vertical border missed",
        )
        clean_tbl_docx = root / "clean_table.docx"
        with zipfile.ZipFile(clean_tbl_docx, "w") as archive:
            archive.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/>'
                '<w:tblBorders><w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/></w:tblBorders></w:tblPr>'
                '<w:tr><w:trPr><w:tblHeader/></w:trPr><w:tc><w:p><w:r><w:t>H1</w:t></w:r></w:p></w:tc></w:tr>'
                '<w:tr><w:tc><w:p><w:r><w:t>V1</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
                '</w:body></w:document>',
            )
            archive.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}"><w:style w:type="table" w:styleId="TableGrid">'
                '<w:tblPr><w:tblBorders><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>'
                '</w:style></w:styles>',
            )
        require(check_docx_tables(clean_tbl_docx) == [], f"false positive on overridden Word three-line table: {check_docx_tables(clean_tbl_docx)}")
        tests.append("Word .docx three-line table borders and w:tblHeader COMP009 check")

        # 34. PROSE018 inline-numeric-overload-candidate boundary and citation non-false-positive checks
        cite_heavy_para = (
            "Figure 2 compares adaptation pathways across prior studies [1, 2], regional flood benchmarks [3, 4], "
            "household surveys [5–8], longitudinal panels [9, 12], and policy syntheses [14, 15]. "
            "Mean adoption rose from 0.24 to 0.38 across the two basins, indicating bounded uptake."
        )
        require(
            not any(f["code"] == "PROSE018" for f in audit_prose_text(cite_heavy_para, "cite_ok", {})),
            "PROSE018 falsely triggered on integer literature citations [1, 2]",
        )
        overloaded_ci_para = (
            "Table 2 reports change MAE differences of +0.015 ([+0.006, +0.024]) and +0.019 ([+0.009, +0.029]) "
            "on the index, +0.014 ([+0.005, +0.023]) on Tension, +0.016 ([+0.007, +0.025]) on Fatigue, "
            "and +0.013 ([+0.004, +0.022]) on Irritability, answering RQ1."
        )
        require(
            any(f["code"] == "PROSE018" for f in audit_prose_text(overloaded_ci_para, "ci_wall", {})),
            "PROSE018 missed 5-bracket decimal CI wall in display-linked paragraph",
        )
        apa_currency_ci_para = (
            "Figure 3a plots damage relief of +$9.42M ([+$6.85M, +$11.98M]), -$0.18M ([-$0.61M, +$0.24M]), "
            "and APA standardized shifts of .14 ([.10, .18]) and -.09 ([-.15, -.03]), bounding adaptation."
        )
        require(
            any(f["code"] == "PROSE018" for f in audit_prose_text(apa_currency_ci_para, "apa_curr_ci", {})),
            "PROSE018 missed currency/APA leading-dot 4-bracket CI wall",
        )
        overloaded_dec_para = (
            "Figure 4 shows cell values of 0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18, 0.19, 0.21, "
            "0.22, 0.23, 0.24, 0.25, 0.26, 0.27, 0.28, 0.29, 0.31, and 0.32 across routine cells, "
            "confirming uniform behavior."
        )
        require(
            any(f["code"] == "PROSE018" for f in audit_prose_text(overloaded_dec_para, "dec_dump", {})),
            "PROSE018 missed >=18 high-density decimal dump",
        )
        require(any("selective numeric reporting" in item for item in MANUAL_CHECKS), "MANUAL_CHECKS missing selective numeric reporting check")
        tests.append("PROSE018 inline-numeric-overload-candidate and citation-bracket immunity")

        # 35. OOXML custom heading styles, <m:oMath>, <w:tbl>, w:del exclusion, and References truncation
        spine_docx = root / "custom_spine.docx"
        with zipfile.ZipFile(spine_docx, "w") as archive:
            archive.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="paragraph" w:styleId="1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="21"><w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="a4"><w:name w:val="List Paragraph"/></w:style>'
                '<w:style w:type="paragraph" w:styleId="ad"><w:name w:val="Bibliography"/></w:style>'
                '</w:styles>',
            )
            archive.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}" xmlns:m="{M_NS}"><w:body>'
                '<w:p><w:r><w:t>Synthetic Coupled Survey and Flood Model Manuscript</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="1"/></w:pPr><w:r><w:t>Key Points:</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
                '<w:r><w:t>Bundled Memory lowers error on Rumination by 0.052 but drops direction accuracy by 3.8%.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:r><w:t>Abstract</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>We evaluate 1,400 respondents across three waves. On Rumination, direction accuracy fell by 3.8%.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="a4"/><w:outlineLvl w:val="0"/><w:numPr><w:numId w:val="2"/></w:numPr></w:pPr><w:r><w:t>Introduction</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>However, prior studies leave untested whether bundled histories improve individual updating. RQ1: Does the bundled Memory condition improve change accuracy on self-reported distress scores?</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="1"/></w:pPr><w:r><w:t>3. Methodology</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Confidence intervals use 2,000 respondent-level paired bootstrap resamples conditional on 3 fixed saved repetitions. </w:t></w:r>'
                '<m:oMath><m:r><m:t>Delta_MAE = MAE_Base - MAE_Memory</m:t></m:r></m:oMath>'
                '<w:del><w:r><w:delText> deleted 9999 old text</w:delText></w:r></w:del></w:p>'
                '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Outcome</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Delta_Dir</w:t></w:r></w:p></w:tc></w:tr>'
                '<w:tr><w:tc><w:p><w:r><w:t>Tension</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>-1.9%</w:t></w:r></w:p></w:tc></w:tr>'
                '<w:tr><w:tc><w:p><w:r><w:t>Rumination</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>-3.8%</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
                '<w:p><w:pPr><w:pStyle w:val="1"/></w:pPr><w:r><w:t>4. Results</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="21"/></w:pPr><w:r><w:t>4.2 Within-Respondent Contrasts</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Table 1 shows Tension shifted by -1.9% and Rumination shifted by -3.8% (0.052 MAE gain).</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="1"/></w:pPr><w:r><w:t>5. Discussion</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>The -3.8% Rumination reversal in Section 4.2 bounds longitudinal deployment.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="1"/></w:pPr><w:r><w:t>References</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="ad"/></w:pPr><w:r><w:t>Smith (2024). Journal of Testing, 12, 100-120.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:r><w:t>Figures</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Figure 1. Paired change differences across subscales.</w:t></w:r></w:p>'
                '</w:body></w:document>',
            )
        paper_mem = root / ".paper"
        paper_mem.mkdir(exist_ok=True)
        (paper_mem / "claims.yml").write_text("- id: C1\n  statement: Bundled Memory diverges across Rumination\n  status: supported\n", encoding="utf-8")
        s_blocks, spine_obj = load_or_build_spine(spine_docx, paper_dir=paper_mem)
        require(spine_obj["extraction_stats"]["omath_count"] == 1, f"expected 1 oMath, got {spine_obj['extraction_stats']}")
        require(spine_obj["extraction_stats"]["table_count"] == 1, f"expected 1 table, got {spine_obj['extraction_stats']}")
        require(spine_obj["extraction_stats"]["skipped_reference_blocks"] >= 2, "References truncation did not skip bibliography")
        require(not any("9999" in b["text"] or "Smith (2024)" in b["text"] for b in s_blocks), "w:del or References leaked into spine blocks")
        require("Figure 1" in spine_obj["display_inventory"], "post-References Figures section was lost")
        require(bool(spine_obj["external_memory"]["paper_claims"]), ".paper/claims.yml not fused into spine")
        env_txt, env_meta = build_scoped_context_envelope(s_blocks, spine_obj, target_locator="4.2")
        require(env_meta["within_budget"] and env_meta["est_tokens"] <= 4500, f"envelope exceeded budget: {env_meta}")
        require("Delta_MAE = MAE_Base - MAE_Memory" in env_txt, "oMath formula missing from context envelope")
        # Verify range locator retains embedded Txx table blocks, CommonMark single-newline headings/tables parse cleanly, and cache invalidates on .paper edits
        md_with_tbl, _ = extract_from_markdown("# 1. Intro\n\nLead.\n\n# 2. Results\n\nBefore.\n\n| A | B |\n|---|---|\n| X | 0.5 |\n\nAfter.\n")
        rng_ids = [md_with_tbl[idx]["id"] for idx in locate_target_blocks(md_with_tbl, "P002..P005")]
        require("T01" in rng_ids, f"block range locator dropped embedded table T01: {rng_ids}")
        md_compact, _ = extract_from_markdown(
            "# Compact Title\n## Abstract\nRumination dropped by 3.8% (p = 1.2e-4).\n"
            "## 4. Results\n### 4.2 Subscales\nRumination shifted by −3.8% (p = 1.2E-04).\n"
            "| Subscale | Delta |\n|---|---|\n| Rumination | -3.8% |\n"
            "## 5. Discussion\nDirection accuracy fell by 3.8% (p = 1.2e-4).\n"
        )
        sp_compact = load_or_build_spine.__globals__["build_architecture_spine"](md_compact, "sha")
        deps_compact = load_or_build_spine.__globals__["compute_downstream_dependencies"](
            md_compact, locate_target_blocks(md_compact, "4.2")
        )
        dep_items = {d["item"] for d in deps_compact}
        require(
            ("-3.8%" in dep_items or "3.8%" in dep_items)
            and bool(dep_items & {"1.2e-4", "1.2E-04"})
            and "-4" not in dep_items,
            f"downstream dependencies failed on single-newline Markdown / unsigned-vs-signed % / sci notation: {deps_compact}",
        )
        env_compact, meta_compact = build_scoped_context_envelope(md_compact, sp_compact, target_locator="4.2")
        require(
            env_compact.count("Rumination | -3.8%") == 1 and meta_compact["within_budget"],
            "embedded table in target subsection was duplicated across Section 5 and Section 9",
        )
        cache_p = root / "spine_cache_test.json"
        _, cached_s1 = load_or_build_spine(spine_docx, paper_dir=paper_mem, cache_file=cache_p)
        (paper_mem / "claims.yml").write_text("- id: C2\n  statement: Updated claim text\n  status: supported\n", encoding="utf-8")
        _, cached_s2 = load_or_build_spine(spine_docx, paper_dir=paper_mem, cache_file=cache_p)
        require(any("C2" in c for c in cached_s2["external_memory"]["paper_claims"]), "spine cache did not invalidate on .paper/claims.yml update")
        tests.append("build_context_envelope OOXML custom headings, oMath, w:tbl, References cut, and .paper fusion")

        # 36. LaTeX \input{} recursive root-relative expansion and bibliography truncation
        tex_subdir = root / "tex_sections"
        tex_subdir.mkdir(exist_ok=True)
        (tex_subdir / "nested_sub.tex").write_text("Equation (1) holds $N = 500$ fixed.\n", encoding="utf-8")
        sub_tex = tex_subdir / "methods_sub.tex"
        sub_tex.write_text("Bootstrap uses 2,000 resamples across $N = 500$ households.\n\\input{tex_sections/nested_sub}\n", encoding="utf-8")
        main_tex_env = root / "env_main.tex"
        main_tex_env.write_text(
            "\\documentclass{article}\\begin{document}\n"
            "\\title{LaTeX Spine Test}\n"
            "\\section{Introduction}\nRQ1: How do policies shift losses?\n"
            "\\section{Methods}\n\\input{tex_sections/methods_sub}\n"
            "\\section{Results}\nLosses dropped by 12.4\\%.\n"
            "\\begin{thebibliography}{9}\n\\bibitem{k} Ignored reference 88.8\\%.\n\\end{thebibliography}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        t_blocks, t_spine = load_or_build_spine(main_tex_env)
        require(any("2,000 resamples" in m for m in t_spine["methods_and_identification_locks"]), "LaTeX \\input expansion missed methods lock")
        require(any("Equation (1)" in m for m in t_spine["methods_and_identification_locks"]), "LaTeX root-relative nested \\input missed")
        require(not any("88.8" in b["text"] for b in t_blocks), "LaTeX thebibliography leaked into blocks")
        tests.append("build_context_envelope LaTeX \\input expansion and bibliography truncation")

        # 37. verify_delegate_numbers strict_preservation and curated_salience (provenance, sign, Mode R partition, downstream orphan)
        strict_ok = verify_strict_preservation(
            "Direction accuracy changed by -2.4% across N = 1,400 respondents (r = 0.42, p = 1.2e-4).",
            "Across N = 1,400 respondents (r = .42, p = 1.2E-04), direction accuracy showed a 2.4% decrease.",
        )
        require(strict_ok["status"] == "PASS", f"strict_preservation rejected valid sign-verb/APA/scientific equivalence: {strict_ok}")
        strict_parenthetical_dec = verify_strict_preservation(
            "Gap was -0.14 (baseline 0.50, SD 0.05).",
            "Compared with 0.50, gap was 0.14 (a 0.05 reduction).",
        )
        require(strict_parenthetical_dec["status"] == "PASS", f"decimal inside parenthetical prematurely cut polarity window: {strict_parenthetical_dec}")
        for bad_before, bad_after, label in [
            ("Direction accuracy changed by -2.4%.", "Direction accuracy showed a 2.4% increase.", "sign flip"),
            ("Mean was 10.18 (N = 100).", "Mean was 90.18 (N = 900).", "leading-digit mutation"),
            ("Effect was p = 1.2e-4.", "Effect was p = 9.9e-4.", "scientific notation mantissa mutation"),
            ("Sample was N = 42.", "Correlation was r = .42.", "integer vs APA leading-dot decimal"),
            ("Wave 1 was 0.61 and Delta was -1.9% (Rumination -3.8%).", "Rumination fell by -3.8%.", "mixed unsigned+signed missing sort"),
        ]:
            res_bad = verify_strict_preservation(bad_before, bad_after)
            require(res_bad["status"] == "FAIL", f"strict_preservation failed to reject {label}: {res_bad}")

        # Unsigned-positive standard tables: truthful opposite-sign subscales pass; 0.25 -> -0.25 and swapped signs fail; quoted CSV parses intact
        unsigned_opp_src = "| Subscale | Delta |\n| Rumination | 0.14 |\n| Worry | -0.14 |"
        require(
            verify_curated_salience(
                after_text="Rumination increased by 0.14, whereas Worry decreased by 0.14.",
                source_texts=[unsigned_opp_src],
            )["status"] == "PASS",
            "curated_salience falsely flagged truthful unsigned-positive + signed-negative same-magnitude subscales",
        )
        require(
            verify_curated_salience(
                after_text="Rumination decreased by -0.25.",
                source_texts=["| Subscale | Beta |\n| Rumination | 0.25 |"],
            )["status"] == "FAIL",
            "curated_salience missed unsigned-positive 0.25 -> -0.25 sign flip",
        )
        swapped_opp = verify_curated_salience(
            after_text="Rumination decreased by -0.14, whereas Worry increased by 0.14.",
            source_texts=[unsigned_opp_src],
        )
        require(
            len([f for f in swapped_opp["findings"] if f["code"] == "ENTITY_SIGN_REVERSAL"]) == 2,
            f"curated_salience missed one side of swapped unsigned 0.14 / -0.14 subscales: {swapped_opp}",
        )
        quoted_csv_res = verify_curated_salience(
            after_text="Worry, anxious decreased by -14 (p = 1.2e-4).",
            source_texts=['"Rumination, brooding",-14,1.2e-4\n"Worry, anxious",14,-3.5e-4'],
        )
        require(
            quoted_csv_res["status"] == "FAIL" and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in quoted_csv_res["findings"]),
            f"curated_salience missed sign reversal on quoted-comma CSV integer row: {quoted_csv_res}",
        )

        salience_bad = verify_curated_salience(
            after_text="Across 2,000 generative runs, Rumination direction agreement rose by +3.8% and 0.999.",
            source_texts=[env_txt],
            before_text="Table 1 shows Tension shifted by -1.9% and Rumination shifted by -3.8% (0.052 MAE gain).",
            declared_omitted_to_display=[],
            downstream_dependencies=env_meta["downstream_dependencies"],
            cross_section_sync_alerts=[],
        )
        bad_codes = {f["code"] for f in salience_bad["findings"]}
        require(
            {"UNVERIFIED_NUMBER_IN_PROSE", "POPULATION_INTEGER_DRIFT", "ENTITY_SIGN_REVERSAL", "UNDECLARED_OMITTED_NUMBER"} <= bad_codes,
            f"curated_salience missed expected failure codes: {bad_codes}",
        )
        contrast_flip = verify_curated_salience(
            after_text="Whereas Tension decreased by 12%, Rumination increased by 0.18.",
            source_texts=["| Subscale | Delta |\n| Tension | -12% |\n| Rumination | -0.18 |"],
            before_text="Rumination increased by +0.18.",
        )
        require(
            contrast_flip["status"] == "FAIL" and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in contrast_flip["findings"]),
            f"curated_salience missed multi-clause contrast sign reversal / before_text sign pollution: {contrast_flip}",
        )

        # Orphan check: pruning Rumination / -3.8% without item-specific cross_section_sync_alerts fails (blanket 'Discussion' alert is insufficient)
        orphan_unack = verify_curated_salience(
            after_text="Table 1 shows Tension shifted by -1.9% while overall error improved by 0.052.",
            source_texts=[env_txt],
            before_text="Table 1 shows Tension shifted by -1.9% and Rumination shifted by -3.8% (0.052 MAE gain).",
            declared_omitted_to_display=[{"value_or_entity": "Rumination -3.8%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
            downstream_dependencies=env_meta["downstream_dependencies"],
            cross_section_sync_alerts=[{"affected_section": "Discussion", "severity_class": "Class B", "issue": "Update unrelated 0.052 wording"}],
        )
        require(
            any(f["code"] == "UNACKNOWLEDGED_DOWNSTREAM_ORPHAN" for f in orphan_unack["findings"]),
            f"missed unacknowledged downstream orphan under blanket section alert: {orphan_unack}",
        )
        orphan_ack = verify_curated_salience(
            after_text="Table 1 shows Rumination error improved by 0.052 but direction accuracy fell by -3.8%, while routine subscales matched the index (Table 1).",
            source_texts=[env_txt],
            before_text="Table 1 shows Tension shifted by -1.9% and Rumination shifted by -3.8% (0.052 MAE gain).",
            declared_omitted_to_display=[{"value_or_entity": "Tension -1.9%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
            downstream_dependencies=env_meta["downstream_dependencies"],
            cross_section_sync_alerts=[],
        )
        require(orphan_ack["status"] == "PASS", f"curated_salience rejected valid Mode R selective prune: {orphan_ack}")
        tests.append("verify_delegate_numbers strict_preservation, entity-sign provenance, Mode R partition, and downstream orphan gate")

        # 38. run_scoped_manuscript_pass multi-backend assembly, silent print_timeout trap, proofread CI exemption, and <=200-word receipt
        spaced_dir = root / "dir with spaces"
        spaced_dir.mkdir(exist_ok=True)
        for backend_name, extra_kw, expected_tok in [
            ("agy", {"resume_id": "conv-123", "model": "gemini-2.5-pro"}, "--resume"),
            ("codex", {"resume_id": "sess-456"}, 'sandbox_mode="read-only"'),
            ("claude", {"resume_id": "cl-789"}, "--json-schema"),
            ("command", {"cmd_template": 'custom-cli --in "{prompt_file}" --out "{output_file}"'}, str(spaced_dir / "p.txt")),
        ]:
            built_cmd, _ = assemble_backend_command(
                backend=backend_name,
                prompt_file=spaced_dir / "p.txt",
                schema_file=spaced_dir / "s.json",
                raw_output_file=spaced_dir / "o.json",
                spine_file=spaced_dir / "sp.json",
                **extra_kw,
            )
            require(expected_tok in built_cmd, f"backend {backend_name} command missing {expected_tok}: {built_cmd}")

        proofread_4ci = (
            "Figure 4a reports shifts of +0.015 (95% CI [+0.006, +0.024]), +0.019 (95% CI [+0.009, +0.029]), "
            "+0.009 (95% CI [+0.002, +0.016]), and +0.004 (95% CI [-0.002, +0.010]), bounding RQ3."
        )
        proofread_eval = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": proofread_4ci,
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text=proofread_4ci,
            spine={},
            envelope_meta={},
            envelope_text=proofread_4ci,
            companion_paths=[],
            state_path=None,
            verification_mode="strict_preservation",
            mode="proofread",
        )
        require(proofread_eval["status"] == "PASS", f"proofread strict_preservation deadlocked on PROSE018: {proofread_eval}")

        caught_silent_timeout = False
        try:
            parse_backend_output(
                backend="agy",
                returncode=0,
                stdout_text='{"status":"SUCCESS","response":"","finished_reason":"print_timeout"}\n',
                stderr_text="",
            )
        except BackendExecutionError as exc:
            caught_silent_timeout = exc.exit_code == 124 and exc.code == "SILENT_TIMEOUT_OR_TRUNCATION"
        require(caught_silent_timeout, "agy silent print_timeout with exit 0 was not intercepted as exit 124")

        caught_multiline_timeout = False
        try:
            parse_backend_output(
                backend="agy",
                returncode=0,
                stdout_text='{\n  "status": "SUCCESS",\n  "response": "",\n  "finished_reason": "print_timeout"\n}',
                stderr_text="",
            )
        except BackendExecutionError as exc:
            caught_multiline_timeout = exc.exit_code == 124 and exc.code == "SILENT_TIMEOUT_OR_TRUNCATION"
        require(caught_multiline_timeout, "agy multi-line --agy-format json print_timeout bypassed guard")

        pretty_unwrapped = parse_backend_output(
            backend="agy",
            returncode=0,
            stdout_text=json.dumps(
                {
                    "status": "SUCCESS",
                    "structured_output": {
                        "revised_target_prose": "Clean unwrapped prose.",
                        "declared_omitted_to_display": [],
                        "cross_section_sync_alerts": [],
                        "unverified_context_locks": [],
                    },
                    "finished_reason": "stop",
                },
                indent=2,
            ),
            stderr_text="",
        )
        require(pretty_unwrapped.get("revised_target_prose") == "Clean unwrapped prose.", f"agy multi-line JSON failed to unwrap structured_output: {pretty_unwrapped}")

        emb_md = root / "embedded_table_sec.md"
        emb_md.write_text(
            "# Study\n\n## 4. Results\n\n### 4.2 Subscales\n\n"
            "Table 1 shows Rumination fell by -3.8% while Tension matched the index.\n\n"
            "| Subscale | Wave1 | Wave2 | Delta |\n|---|---|---|---|\n"
            "| Rumination | 0.61 | 0.57 | -3.8% |\n| Tension | 0.44 | 0.43 | -1.9% |\n",
            encoding="utf-8",
        )
        emb_reply = root / "emb_reply.json"
        emb_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table 1 shows Rumination fell by -3.8% while Tension matched the index.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        with contextlib.redirect_stdout(io.StringIO()):
            rc_emb = run_scoped_pass_main([
                "--manuscript", str(emb_md),
                "--target", "4.2",
                "--mode", "proofread",
                "--backend", "envelope-only",
                "--verify-reply", str(emb_reply),
                "--workdir", str(root / "emb_work"),
                "--json",
            ])
        require(rc_emb == 0, "embedded table inside target subsection polluted proofread before_text")

        pass_workdir = root / "pass_work"
        with contextlib.redirect_stdout(io.StringIO()):
            rc_prep = run_scoped_pass_main([
                "--manuscript", str(spine_docx),
                "--target", "4.2",
                "--backend", "envelope-only",
                "--workdir", str(pass_workdir),
                "--json",
            ])
        require(rc_prep == 0 and (pass_workdir / "context_envelope.txt").is_file(), "envelope-only preparation failed")
        valid_reply_file = root / "valid_delegate_reply.json"
        valid_reply_file.write_text(
            json.dumps({
                "revised_target_prose": "To test RQ1 on self-reported distress scores, Table 1 shows Rumination MAE improved by 0.052 under the bundled Memory condition whereas direction accuracy fell by -3.8%, while Tension followed the index pattern (Table 1).",
                "declared_omitted_to_display": [
                    {"value_or_entity": "Tension -1.9%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}
                ],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        with contextlib.redirect_stdout(io.StringIO()):
            rc_ver = run_scoped_pass_main([
                "--manuscript", str(spine_docx),
                "--target", "4.2",
                "--backend", "envelope-only",
                "--verify-reply", str(valid_reply_file),
                "--workdir", str(pass_workdir),
                "--json",
            ])
        receipt_data = json.loads((pass_workdir / "pass_receipt.json").read_text(encoding="utf-8"))
        require(
            rc_ver == 0 and receipt_data["status"] == "PASS" and receipt_data["summary_words"] <= 200 and receipt_data["task_packet_tokens"] <= 4500,
            f"envelope-only verify-reply receipt failed constraints: rc={rc_ver}, receipt={receipt_data}",
        )
        tests.append("run_scoped_manuscript_pass 5-backend assembly, silent print_timeout trap, and <=200-word receipt")

        # 39. Round-3 security, provenance, negation, OOXML/LaTeX/Markdown, and fail-closed edge cases (C1-C6)
        # C1.1: unary en-dash vs range hyphen/en-dash + PROSE018 en-dash interval sign detection
        range_toks = extract_numeric_tokens("Rates spanned 5%-8% and 5%\u20138%, whereas Tension shifted by \u20133.8% ([\u20135.2%, \u20132.4%], \u2013$40K, \u2013.09).")
        range_pairs = [(t["sign"], t["magnitude"]) for t in range_toks]
        require(
            range_pairs.count((None, "5%")) == 2
            and range_pairs.count((None, "8%")) == 2
            and ("-", "8%") not in range_pairs
            and ("-", "3.8%") in range_pairs
            and ("-", "5.2%") in range_pairs
            and ("-", "$40K") in range_pairs
            and ("-", "0.09") in range_pairs,
            f"C1.1 unary en-dash / range parsing mismatch: {range_pairs}",
        )
        endash_ci_wall = (
            "Figure 5 compares integer intervals of [\u20135%, +2%], [\u20133%, +1%], [\u20134%, +2%], and [\u20136%, \u20131%], "
            "summarizing subgroup uncertainty."
        )
        require(
            any(f["code"] == "PROSE018" for f in audit_prose_text(endash_ci_wall, "endash_ci", {})),
            "C1.1 PROSE018 missed 4-bracket unary en-dash interval wall",
        )

        # C1.2 & C3: neutral sign-drop reversal, magnitude exemption, non-negative/non-positive, and negated polarity cues
        neutral_drop = verify_curated_salience(
            after_text="Rumination had a mean change of 3.8%.",
            source_texts=["| Subscale | Delta |\n| Rumination | -3.8% |"],
        )
        require(
            neutral_drop["status"] == "FAIL" and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in neutral_drop["findings"]),
            f"C1.2 missed neutral unsigned drop on negative source value: {neutral_drop}",
        )
        abs_ok = verify_curated_salience(
            after_text="Rumination had an absolute change of 3.8%.",
            source_texts=["| Subscale | Delta |\n| Rumination | -3.8% |"],
        )
        require(abs_ok["status"] == "PASS", f"C1.2 falsely flagged absolute-magnitude phrasing: {abs_ok}")

        non_neg_toks = extract_numeric_tokens("Weights remained non-negative at 0.25 and non-positive at -0.10.")
        require(non_neg_toks[0]["polarity"] == "neutral", f"C3 misclassified 'non-negative' as negative: {non_neg_toks}")
        negated_decrease = verify_curated_salience(
            after_text="Rumination did not decrease by 3.8% and failed to reduce error by 0.12.",
            source_texts=["| Subscale | Delta | Err |\n| Rumination | -3.8% | -0.12 |"],
        )
        require(
            negated_decrease["status"] == "FAIL" and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in negated_decrease["findings"]),
            f"C3 negated 'did not decrease' falsely satisfied negative polarity: {negated_decrease}",
        )
        rather_than_ok = verify_curated_salience(
            after_text="Rumination decreased by 3.8% rather than increasing.",
            source_texts=["| Subscale | Delta |\n| Rumination | -3.8% |"],
        )
        require(rather_than_ok["status"] == "PASS", f"C3 'decreased rather than increasing' failed polarity check: {rather_than_ok}")

        # C1.3: EMPTY_CANDIDATE_PROSE and verify_delegate_numbers CLI validation
        empty_strict = verify_strict_preservation("Qualitative sentence without numbers.", "   ")
        empty_salience = verify_curated_salience("", source_texts=["| A | 0.5 |"])
        require(
            empty_strict["status"] == "FAIL"
            and any(f["code"] == "EMPTY_CANDIDATE_PROSE" for f in empty_strict["findings"])
            and empty_salience["status"] == "FAIL"
            and any(f["code"] == "EMPTY_CANDIDATE_PROSE" for f in empty_salience["findings"]),
            "C1.3 failed to reject empty candidate prose",
        )
        bad_reply_list = root / "bad_reply_list.json"
        bad_reply_list.write_text("[]", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            rc_list_reply = verify_numbers_main(["--reply-json", str(bad_reply_list)])
        require(rc_list_reply == 2, f"C1.3 non-dict --reply-json should exit 2, got {rc_list_reply}")
        null_lists_reply = root / "null_lists_reply.json"
        null_lists_reply.write_text(
            json.dumps({
                "revised_target_prose": "Outcome held at 0.50.",
                "declared_omitted_to_display": None,
                "cross_section_sync_alerts": None,
            }),
            encoding="utf-8",
        )
        src_half = root / "src_half.md"
        src_half.write_text("| Metric | Val |\n| Outcome | 0.50 |\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc_null_lists = verify_numbers_main(["--reply-json", str(null_lists_reply), "--source", str(src_half), "--json"])
        require(rc_null_lists == 0, f"C1.3 nullable list fields crashed verify_delegate_numbers: {rc_null_lists}")

        # C2a: >12-row cited table outside target_indices + [Txx] label cell prefix stripping
        rows_16 = "\n".join(f"| SubgroupR{idx:02d} | -0.{idx + 10:02d} |" for idx in range(1, 17))
        long_tbl_md = root / "long_table_outside.md"
        long_tbl_md.write_text(
            "# Study Title\n\n## 4. Results\n\n### 4.2 Focal Contrasts\n\n"
            "Table 1 shows SubgroupR15 fell by -0.25.\n\n"
            "## Tables\n\nTable 1. Full 16-row subgroup matrix.\n\n"
            f"| Subgroup | Shift |\n|---|---|\n{rows_16}\n",
            encoding="utf-8",
        )
        long_work = root / "long_tbl_work"
        long_ok_reply = root / "long_ok_reply.json"
        long_ok_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table 1 shows SubgroupR15 decreased by 0.25 across the cohort, bounding subgroup drift.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        with contextlib.redirect_stdout(io.StringIO()):
            rc_long_ok = run_scoped_pass_main([
                "--manuscript", str(long_tbl_md),
                "--target", "4.2",
                "--backend", "envelope-only",
                "--verify-reply", str(long_ok_reply),
                "--workdir", str(long_work),
                "--json",
            ])
            rc_long_cli = verify_numbers_main([
                "--reply-json", str(long_ok_reply),
                "--spine", str(long_work / "spine.json"),
                "--json",
            ])
        require(rc_long_ok == 0 and rc_long_cli == 0, f"C2a >12-row external cited table failed provenance: {rc_long_ok}, {rc_long_cli}")
        prefix_row_flip = verify_curated_salience(
            after_text="SubgroupR01 increased by 0.11.",
            source_texts=["[T01] SubgroupR01 | -0.11"],
        )
        require(
            prefix_row_flip["status"] == "FAIL" and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in prefix_row_flip["findings"]),
            f"C2a [T01] block prefix broke entity label matching: {prefix_row_flip}",
        )

        # C2b: fail closed (exit 2) on missing --source, --spine, --state, --companion, explicit paper_dir, or malformed state JSON
        bad_state = root / "malformed_state.json"
        bad_state.write_text("{broken json", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            require(verify_numbers_main(["--after", str(src_half), "--source", str(root / "nope.csv")]) == 2, "C2b missing --source did not exit 2")
            require(verify_numbers_main(["--after", str(src_half), "--spine", str(root / "nope_spine.json")]) == 2, "C2b missing --spine did not exit 2")
            require(build_env_main([str(long_tbl_md), "--companion", str(root / "nope.csv")]) == 2, "C2b missing --companion did not exit 2")
            require(build_env_main([str(long_tbl_md), "--state", str(root / "nope_state.json")]) == 2, "C2b missing --state did not exit 2")
            require(build_env_main([str(long_tbl_md), "--state", str(bad_state)]) == 2, "C2b malformed --state JSON did not exit 2")
            require(build_env_main([str(long_tbl_md), "--paper-dir", str(root / "nope_paper_dir")]) == 2, "C2b missing explicit --paper-dir did not exit 2")

        # C4: CLI identifier validation, Windows --flag="..." quote stripping, and Windows .cmd/.bat injection guard + codex.js resolution
        for bad_kw in (
            {"model": "--inject-flag"},
            {"model": "bad model space"},
            {"resume_id": "-o/tmp/pwn"},
            {"timeout_seconds": 0},
        ):
            caught_c4 = False
            try:
                assemble_backend_command(
                    backend="agy",
                    prompt_file=spaced_dir / "p.txt",
                    schema_file=spaced_dir / "s.json",
                    raw_output_file=spaced_dir / "o.json",
                    spine_file=spaced_dir / "sp.json",
                    **bad_kw,
                )
            except ValueError:
                caught_c4 = True
            require(caught_c4, f"C4 failed to reject invalid CLI parameter {bad_kw}")

        win_flag_cmd, win_stdin = assemble_backend_command(
            backend="command",
            prompt_file=spaced_dir / "p.txt",
            schema_file=spaced_dir / "s.json",
            raw_output_file=spaced_dir / "o.json",
            spine_file=spaced_dir / "sp.json",
            cmd_template='runner.exe --prompt="{prompt_file}" --out="{output_file}"',
            use_posix=False,
        )
        require(
            not win_stdin and win_flag_cmd[1] == f"--prompt={spaced_dir / 'p.txt'}" and '"' not in win_flag_cmd[1],
            f"C4.3 Windows --flag=\"...\" quote strip failed: {win_flag_cmd}",
        )
        fake_bat = root / "wrapper.cmd"
        fake_bat.write_text("@echo off\r\n", encoding="utf-8")
        caught_batch_meta = False
        try:
            _prepare_windows_safe_exec_cmd([str(fake_bat), "safe", "bad&whoami"], resolved_exe=str(fake_bat), is_windows=True)
        except BackendExecutionError as exc:
            caught_batch_meta = exc.code == "UNSAFE_WINDOWS_BATCH_ARG" and exc.exit_code == 2
        require(caught_batch_meta, "C4.4 Windows .cmd metacharacter injection was not blocked")

        npm_dir = root / "fake_npm"
        codex_bin_dir = npm_dir / "node_modules" / "@openai" / "codex" / "bin"
        codex_bin_dir.mkdir(parents=True, exist_ok=True)
        fake_codex_cmd = npm_dir / "codex.CMD"
        fake_node_exe = npm_dir / "node.exe"
        fake_codex_js = codex_bin_dir / "codex.js"
        fake_codex_cmd.write_text("@echo off\r\n", encoding="utf-8")
        fake_node_exe.write_text("", encoding="utf-8")
        fake_codex_js.write_text("// stub\n", encoding="utf-8")
        resolved_codex_argv = _prepare_windows_safe_exec_cmd(
            ["codex", "exec", "resume", "-c", 'sandbox_mode="read-only"'],
            resolved_exe=str(fake_codex_cmd),
            is_windows=True,
        )
        require(
            resolved_codex_argv[:2] == [str(fake_node_exe), str(fake_codex_js)],
            f"C4.4 codex.CMD did not unwrap to node.exe + codex.js: {resolved_codex_argv}",
        )

        # C5: <w:del> inside <m:oMath>, <w:sdt> unwrapping, LaTeX preamble \title + abstract, fenced Markdown # References, corrupt .docx exit 2, and ultra_compact row cap
        sdt_math_docx = root / "sdt_math.docx"
        make_docx(
            sdt_math_docx,
            f'<w:sdt><w:sdtContent><w:p><w:r><w:t>Abstract inside SDT control.</w:t></w:r></w:p></w:sdtContent></w:sdt>'
            f'<w:p xmlns:m="{M_NS}"><m:oMath><m:r><m:t>Y = X</m:t></m:r>'
            f'<w:del><m:r><m:t> - 7777</m:t></m:r></w:del></m:oMath></w:p>',
        )
        sdt_blocks, _ = load_or_build_spine(sdt_math_docx)
        sdt_joined = " ".join(b["text"] for b in sdt_blocks)
        require(
            "Abstract inside SDT control." in sdt_joined and "Y = X" in sdt_joined and "7777" not in sdt_joined,
            f"C5.1 OOXML SDT unwrap or oMath <w:del> exclusion failed: {sdt_joined}",
        )

        preamble_tex = root / "preamble_title.tex"
        preamble_tex.write_text(
            "\\documentclass{elsarticle}\n"
            "\\title[Short]{Preamble Flood Adaptation Title}\n"
            "\\begin{abstract}Preamble abstract locks 42.5\\% uptake.\\end{abstract}\n"
            "\\begin{document}\n\\maketitle\n"
            "\\section{Results}\nUptake reached 42.5\\%.\n\\end{document}\n",
            encoding="utf-8",
        )
        _, pre_spine = load_or_build_spine(preamble_tex)
        require(
            pre_spine["title"] == "Preamble Flood Adaptation Title"
            and any("42.5%" in a for a in pre_spine["summary_claims_digest"]["abstract"]),
            f"C5.2 LaTeX preamble title/abstract extraction failed: {pre_spine}",
        )

        fenced_md, _ = extract_from_markdown(
            "# Study\n\n## 2. Methods\n\n```markdown\n# References\nPrompt template line\n```\n\n"
            "~~~\nReferences\n~~~\n\n## 3. Results\n\nRetained result 0.48.\n"
        )
        require(
            any("Retained result 0.48." in b["text"] for b in fenced_md),
            f"C5.3 fenced # References prematurely truncated Markdown manuscript: {fenced_md}",
        )

        bad_zip_docx = root / "corrupt.docx"
        bad_zip_docx.write_bytes(b"not a valid zip archive")
        missing_xml_docx = root / "missing_doc_xml.docx"
        with zipfile.ZipFile(missing_xml_docx, "w") as zf_bad:
            zf_bad.writestr("word/other.xml", "<root/>")
        with contextlib.redirect_stderr(io.StringIO()):
            require(build_env_main([str(bad_zip_docx)]) == 2, "C5.4 BadZipFile did not exit 2 in build_context_envelope")
            require(build_env_main([str(missing_xml_docx)]) == 2, "C5.4 missing word/document.xml KeyError did not exit 2")
            require(
                run_scoped_pass_main(["--manuscript", str(bad_zip_docx), "--target", "1", "--workdir", str(root / "bad_wd")]) == 2,
                "C5.4 BadZipFile did not exit 2 in run_scoped_manuscript_pass",
            )

        huge_rows = "\n".join(f"| ItemGroup_{idx:03d} | -0.{idx:03d} | +0.{idx + 1:03d} | [-0.99, +0.99] |" for idx in range(1, 121))
        huge_md, _ = extract_from_markdown(
            "# Huge Table Paper\n\n## 4. Results\n\n### 4.1 Overview\n\nTable 1 summarizes ItemGroup_115 (-0.115).\n\n"
            f"## Tables\n\nTable 1. Huge matrix.\n\n| Group | A | B | CI |\n|---|---|---|---|\n{huge_rows}\n"
        )
        huge_spine = load_or_build_spine.__globals__["build_architecture_spine"](huge_md, "sha_huge")
        huge_env, huge_meta = build_scoped_context_envelope(huge_md, huge_spine, target_locator="4.1", max_tokens=900)
        require(
            huge_meta["within_budget"]
            and huge_meta["est_tokens"] <= 900
            and "ItemGroup_115" in huge_meta["relevant_display_slices"]["Table 1"]
            and "more rows omitted for packet budget" in huge_env,
            f"C5.5 budget-trim fallback failed to cap Section 5 while preserving relevant_display_slices: {huge_meta}",
        )

        # C6: cross_section_sync_alerts non-empty string validation & _extract_json_object malformed brace fallback
        sync_schema_errs = validate_delegate_reply_schema({
            "revised_target_prose": "Valid prose.",
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [{"affected_section": "   ", "severity_class": "Class B", "issue": 123}],
            "unverified_context_locks": [],
        })
        require(bool(sync_schema_errs), "C6 validate_delegate_reply_schema accepted blank/non-string cross_section_sync_alerts fields")
        caught_bad_braces = False
        try:
            _extract_json_object("Error wrapper: {not: valid json}")
        except BackendExecutionError as exc:
            caught_bad_braces = exc.code == "INVALID_BACKEND_JSON" and exc.exit_code == 2
        require(caught_bad_braces, "C6 _extract_json_object leaked JSONDecodeError instead of BackendExecutionError")

        # Additional adversarial edge-case regressions (scoped subtraction-flip, [Pxxx|Heading] pipe tags,
        # curly-apostrophe/numeric/double negations, back-matter caption preserve, nested LaTeX title, wide-cell cap, agy stream delta)
        scoped_subflip_bad = verify_curated_salience(
            after_text="Table 1 shows Insurance fell by -8.1% and Rumination had a mean direction change of 3.8%.",
            source_texts=[
                "Methods: Model skill is evaluated via RMSE error reduction.",
                "| Subscale | Delta |\n| Insurance | +8.1% |\n| Rumination | -3.8% |",
            ],
        )
        require(
            len([f for f in scoped_subflip_bad["findings"] if f["code"] == "ENTITY_SIGN_REVERSAL"]) == 2,
            f"Methods 'error reduction' globally bypassed unrelated ENTITY_SIGN_REVERSAL checks: {scoped_subflip_bad}",
        )
        scoped_subflip_ok = verify_curated_salience(
            after_text="Under MAE_Base - MAE_Memory, Rumination MAE improved by 0.052.",
            source_texts=[
                "Methods: Delta_MAE = MAE_Base - MAE_Memory defines error reduction.",
                "| Subscale | RawDiff |\n| Rumination | -0.052 |",
            ],
        )
        require(scoped_subflip_ok["status"] == "PASS", f"Legitimate local MAE subtraction flip failed: {scoped_subflip_ok}")

        pipe_prefix_ok = verify_curated_salience(
            after_text="Across N = 500 households and 3 saved repetitions, Rumination fell by -3.8%.",
            source_texts=[
                "- [P006|Model Setup] Baseline sample size is N = 500 households across 3 saved repetitions.",
                "[P043|Finance Module] Pk = minmaxGk - δk, 0, Lk (3)",
                "| Subscale | Delta |\n| Rumination | -3.8% |\n| Tension | -1.9% |",
            ],
        )
        require(pipe_prefix_ok["status"] == "PASS", f"[P006|Heading] pipe prefix or equation line caused false CROSS_ENTITY_NUMBER_SWAP: {pipe_prefix_ok}")
        real_swap_bad = verify_curated_salience(
            after_text="Tension fell by -3.8%.",
            source_texts=["| Subscale | Delta |\n| Rumination | -3.8% |\n| Tension | -1.9% |"],
        )
        require(
            real_swap_bad["status"] == "FAIL" and any(f["code"] == "CROSS_ENTITY_NUMBER_SWAP" for f in real_swap_bad["findings"]),
            f"Genuine cross-entity number swap (-3.8% attributed to Tension) was missed: {real_swap_bad}",
        )

        for neg_sentence in (
            "Rumination didn\u2019t decrease by 3.8%.",
            "Rumination cannot decrease by 3.8%.",
            "Rumination showed no 3.8% decrease.",
            "Rumination operated without a 3.8% drop.",
            "Rumination remained non-decreasing at 3.8%.",
        ):
            neg_res = verify_curated_salience(
                after_text=neg_sentence,
                source_texts=["| Subscale | Delta |\n| Rumination | -3.8% |"],
            )
            require(
                neg_res["status"] == "FAIL" and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in neg_res["findings"]),
                f"Negated cue bypassed polarity check for {neg_sentence!r}: {neg_res}",
            )
        for dbl_neg_sentence in (
            "Rumination was not without a 3.8% decrease.",
            "Rumination did not fail to decrease by 3.8%.",
        ):
            dbl_res = verify_curated_salience(
                after_text=dbl_neg_sentence,
                source_texts=["| Subscale | Delta |\n| Rumination | -3.8% |"],
            )
            require(dbl_res["status"] == "PASS", f"Double-negation cancellation failed for {dbl_neg_sentence!r}: {dbl_res}")

        late_cap_md, _ = extract_from_markdown(
            "# Title\n\n## 2. Methods\n\nTable 1. Parameter matrix.\n\n| Param | Val |\n|---|---|\n| Alpha | 0.500 |\n\n"
            "## Tables\n\nTable 1. Parameter matrix.\n"
        )
        late_cap_spine = load_or_build_spine.__globals__["build_architecture_spine"](late_cap_md, "sha_late")
        require(
            "0.500" in late_cap_spine["display_inventory"]["Table 1"],
            f"Back-matter caption overwrote [T01] table rows in display_inventory: {late_cap_spine['display_inventory']}",
        )

        deep_tex = root / "deep_title.tex"
        deep_tex.write_text(
            "\\documentclass{article}\n"
            "\\title{Coupled \\textbf{Human \\emph{Flood}} Modeling\\\\ Across Basins\\thanks{Grant 99999}}\n"
            "\\begin{document}\n\\section{Results}\nUptake rose by 4.2\\%.\n\\end{document}\n",
            encoding="utf-8",
        )
        _, deep_spine = load_or_build_spine(deep_tex)
        require(
            deep_spine["title"] == "Coupled Human Flood Modeling Across Basins" and "99999" not in deep_spine["title"],
            f"Nested LaTeX \\title / \\thanks cleanup failed: {deep_spine['title']!r}",
        )

        inline_bt_md, _ = extract_from_markdown(
            "# Study\n\n```inline_code``` starts this paragraph.\n\n## References\n\nSmith (2024) 99.9%.\n"
        )
        require(
            not any("99.9%" in b["text"] for b in inline_bt_md),
            f"Single-line triple-backtick span swallowed References heading: {inline_bt_md}",
        )

        wide_cell = "Prompt text " * 350
        wide_md, _ = extract_from_markdown(
            "# Wide Prompt Table\n\n## 3. Methods\n\nTable 1 lists the persona prompt (N = 400).\n\n"
            f"Table 1. Prompt template.\n\n| Kind | Template |\n|---|---|\n| Persona | {wide_cell} |\n"
        )
        wide_spine = load_or_build_spine.__globals__["build_architecture_spine"](wide_md, "sha_wide")
        _, wide_meta = build_scoped_context_envelope(wide_md, wide_spine, target_locator="3. Methods", max_tokens=900)
        require(
            wide_meta["within_budget"] and wide_meta["est_tokens"] <= 900,
            f"Wide 2-row prompt table exceeded max_tokens despite char-cap fallback: {wide_meta}",
        )

        with contextlib.redirect_stderr(io.StringIO()):
            require(
                build_env_main([str(long_tbl_md), "--max-tokens", "0"]) == 2,
                "build_context_envelope --max-tokens 0 without --target did not exit 2",
            )

        stream_delta_out = parse_backend_output(
            backend="agy",
            returncode=0,
            stdout_text=(
                '{"delta":"{\\"revised_target_prose\\":\\"Streamed prose.\\",\\"declared_omitted_to_display\\":[],'
                '\\"cross_section_sync_alerts\\":[],\\"unverified_context_locks\\":[]}"}\n'
                '{"status":"SUCCESS","response":"","finished_reason":"stop"}\n'
            ),
            stderr_text="",
        )
        require(
            stream_delta_out.get("revised_target_prose") == "Streamed prose.",
            f"Trailing empty response field wiped agy stream-json delta payload: {stream_delta_out}",
        )

        claude_cli_dir = npm_dir / "node_modules" / "@anthropic-ai" / "claude-code"
        claude_cli_dir.mkdir(parents=True, exist_ok=True)
        fake_claude_cmd = npm_dir / "claude.CMD"
        fake_claude_js = claude_cli_dir / "cli.js"
        fake_claude_cmd.write_text("@echo off\r\n", encoding="utf-8")
        fake_claude_js.write_text("// stub\n", encoding="utf-8")
        resolved_claude_argv = _prepare_windows_safe_exec_cmd(
            ["claude", "-p", "--output-format", "json"],
            resolved_exe=str(fake_claude_cmd),
            is_windows=True,
        )
        require(
            resolved_claude_argv[:2] == [str(fake_node_exe), str(fake_claude_js)],
            f"claude.CMD did not unwrap to node.exe + cli.js: {resolved_claude_argv}",
        )
        tests.append("Round-3 security, provenance, negation, OOXML/LaTeX/Markdown, and fail-closed regressions")

        # 40. Round-4 regressions (R3-D1..R3-D4)
        # R3-D1(1): verify_strict_preservation 1-for-1 (sign, magnitude, polarity) pool consumption + 4 reproducers
        r3_d1_c1 = verify_strict_preservation("Tension decreased by 3.8%.", "Tension increased by 3.8%.")
        require(
            r3_d1_c1["status"] == "FAIL" and any(f["code"] == "NUM_SIGN_FLIP" for f in r3_d1_c1["findings"]),
            f"R3-D1 Case 1 unsigned decreased->increased 3.8% failed to trigger NUM_SIGN_FLIP: {r3_d1_c1}",
        )
        r3_d1_c2 = verify_strict_preservation(
            "Baseline was 3.8%, and Rumination changed by -3.8%.",
            "Baseline was 3.8%, and Rumination decreased by 3.8%.",
        )
        require(r3_d1_c2["status"] == "PASS", f"R3-D1 Case 2 valid mixed neutral + sign-verb 3.8% failed: {r3_d1_c2}")
        r3_d1_c2_rev = verify_strict_preservation(
            "Across N = 1,400 respondents (r = .42, p = 1.2E-04), direction accuracy showed a 2.4% decrease.",
            "Direction accuracy changed by -2.4% across N = 1,400 respondents (r = 0.42, p = 1.2e-4).",
        )
        require(r3_d1_c2_rev["status"] == "PASS", f"R3-D1 reverse sign-verb with clause bystanders failed: {r3_d1_c2_rev}")
        r3_d1_c3 = verify_strict_preservation(
            "Tension decreased by 3.8%, and Rumination changed by -3.8%.",
            "Tension decreased by 3.8%, and Rumination increased by 3.8%.",
        )
        require(
            r3_d1_c3["status"] == "FAIL" and any(f["code"] == "NUM_SIGN_FLIP" for f in r3_d1_c3["findings"]),
            f"R3-D1 Case 3 double-counted common token and missed -3.8% -> increased 3.8%: {r3_d1_c3}",
        )
        r3_d1_c4 = verify_strict_preservation(
            "Tension decreased by 3.8%, and Rumination changed by -3.8%.",
            "Tension decreased by 3.8%, and Rumination had a mean change of 3.8%.",
        )
        require(
            r3_d1_c4["status"] == "FAIL"
            and any(f["code"] in {"NUM_SIGN_FLIP", "NUM_MISSING_IN_STRICT_MODE"} for f in r3_d1_c4["findings"]),
            f"R3-D1 Case 4 double-counted common token and missed -3.8% -> neutral 3.8% drop: {r3_d1_c4}",
        )
        r3_d1_mag_ok = verify_strict_preservation(
            "Baseline was 3.8%, and Rumination changed by -3.8%.",
            "Baseline was 3.8%, and Rumination had an absolute change of 3.8%.",
        )
        require(r3_d1_mag_ok["status"] == "PASS", f"R3-D1 valid MAGNITUDE_QUALIFIER_RE equivalence failed: {r3_d1_mag_ok}")
        r3_d1_mag_neg_bad = verify_strict_preservation(
            "Rumination changed by -3.8%.",
            "Rumination did not decrease in absolute terms by 3.8%.",
        )
        require(r3_d1_mag_neg_bad["status"] == "FAIL", f"R3-D1 negated absolute clause bypassed strict check: {r3_d1_mag_neg_bad}")
        r3_d1_sneak_verb = verify_strict_preservation(
            "Rumination changed by -2.4% and the other subscale averaged 3.8%.",
            "Rumination decreased by 2.4% and the other subscale decreased by 3.8%.",
        )
        require(r3_d1_sneak_verb["status"] == "FAIL", f"R3-D1 sneaky second directional verb in single clause bypassed strict check: {r3_d1_sneak_verb}")

        # R3-D1(2): verify_curated_salience catches unsigned positive_verb -> unsigned negative_verb reversal
        r3_d1_pos_to_neg_src = verify_curated_salience(
            after_text="Insurance uptake decreased by 8.1%.",
            source_texts=["Baseline Insurance uptake increased by 8.1%."],
        )
        r3_d1_pos_to_neg_before = verify_curated_salience(
            after_text="Insurance uptake decreased by 8.1%.",
            source_texts=[],
            before_text="Baseline Insurance uptake increased by 8.1%.",
        )
        require(
            r3_d1_pos_to_neg_src["status"] == "FAIL"
            and any(f["code"] == "ENTITY_SIGN_REVERSAL" and f.get("expected_sign") == "+" for f in r3_d1_pos_to_neg_src["findings"])
            and r3_d1_pos_to_neg_before["status"] == "FAIL"
            and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in r3_d1_pos_to_neg_before["findings"]),
            f"R3-D1(2) missed unsigned positive->negative verb reversal: {r3_d1_pos_to_neg_src}, {r3_d1_pos_to_neg_before}",
        )
        r3_d1_pos_mag_ok = verify_curated_salience(
            after_text="Across N = 500 households, Insurance uptake had an absolute change of 8.1% while Elevations decreased by 4.2%.",
            source_texts=["Across N = 500 households, Baseline Insurance uptake increased by 8.1% and Elevations fell by -4.2%."],
        )
        require(r3_d1_pos_mag_ok["status"] == "PASS", f"R3-D1(2) falsely flagged N = 500 or magnitude-qualified 8.1%: {r3_d1_pos_mag_ok}")

        # R3-D2: run_scoped_manuscript_pass main() guards non-list/null/non-str schema-invalid fields without TypeError
        for idx_bad, invalid_payload in enumerate([
            {
                "revised_target_prose": "Valid prose text.",
                "declared_omitted_to_display": None,
                "cross_section_sync_alerts": None,
                "unverified_context_locks": [],
            },
            {
                "revised_target_prose": None,
                "declared_omitted_to_display": 123,
                "cross_section_sync_alerts": True,
                "unverified_context_locks": 456,
            },
            [],
        ]):
            bad_rep_path = root / f"r3_d2_invalid_{idx_bad}.json"
            bad_rep_path.write_text(json.dumps(invalid_payload), encoding="utf-8")
            bad_wd = root / f"r3_d2_wd_{idx_bad}"
            bad_wd.mkdir(parents=True, exist_ok=True)
            (bad_wd / "revised_target_preview.md").write_text("stale preview\n", encoding="utf-8")
            buf_out = io.StringIO()
            with contextlib.redirect_stdout(buf_out):
                rc_d2 = run_scoped_pass_main([
                    "--manuscript", str(emb_md),
                    "--target", "4.2",
                    "--backend", "envelope-only",
                    "--verify-reply", str(bad_rep_path),
                    "--workdir", str(bad_wd),
                    "--json",
                ])
            d2_json = json.loads(buf_out.getvalue())
            require(
                rc_d2 == 1
                and d2_json["status"] == "FAIL"
                and "SCHEMA_INVALID" in d2_json["summary"]
                and (bad_wd / "pass_receipt.json").is_file()
                and not (bad_wd / "revised_target_preview.md").exists()
                and "revised_preview_md" not in d2_json["evidence_refs"],
                f"R3-D2 schema-invalid reply #{idx_bad} mishandled: rc={rc_d2}, out={d2_json}",
            )

        # R3-D3: build_context_envelope resets pending_table_caption across prose/headings and attaches bottom captions
        d3_leak_md, _ = extract_from_markdown(
            "# Leak Check\n\n## 2. Methods\n\nTable 1. External matrix caption only.\n\n"
            "Ordinary prose paragraph resets pending table caption.\n\n"
            "| Uncaptioned | Val |\n|---|---|\n| RowA | 0.11 |\n\n"
            "Closing methods paragraph separates T01 from the standalone caption below.\n\n"
            "Table 2. Caption before heading.\n\n## 3. Results\n\n"
            "| UncaptionedB | Val |\n|---|---|\n| RowB | 0.22 |\n"
        )
        d3_leak_spine = load_or_build_spine.__globals__["build_architecture_spine"](d3_leak_md, "sha_d3_leak")
        d3_tbl_blocks = [b for b in d3_leak_md if b["kind"] == "table"]
        require(
            d3_tbl_blocks[0]["display_key"] == "Table (T01)"
            and d3_tbl_blocks[1]["display_key"] == "Table (T02)"
            and "RowA" not in d3_leak_spine["display_inventory"]["Table 1"]
            and "RowB" not in d3_leak_spine["display_inventory"]["Table 2"],
            f"R3-D3(1) pending_table_caption leaked across prose or section heading: {d3_tbl_blocks}, {d3_leak_spine['display_inventory']}",
        )

        bottom_cap_tex = root / "bottom_cap.tex"
        bottom_cap_tex.write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "\\section{Results}\nTable 1 reports bottom-captioned Rumination shift of -3.8\\%.\n"
            "\\begin{table}[htbp]\n\\centering\n"
            "\\begin{tabular}{lc}\n\\hline\nOutcome & Delta \\\\\n\\hline\nRumination & -3.8\\% \\\\\n\\hline\n\\end{tabular}\n"
            "\\caption{Table 1: Bottom LaTeX table summary.}\n\\label{tab:one}\n\\end{table}\n"
            "\\begin{table}[htbp]\n\\begin{tabular}{lc}\nOther & 1.2\\% \\\\\n\\end{tabular}\n\\end{table}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        b_tex_blocks, b_tex_spine = load_or_build_spine(bottom_cap_tex)
        b_tex_tables = [b for b in b_tex_blocks if b["kind"] == "table"]
        _, b_tex_meta = build_scoped_context_envelope(b_tex_blocks, b_tex_spine, target_locator="Results")
        require(
            len(b_tex_tables) == 2
            and b_tex_tables[0]["display_key"] == "Table 1"
            and b_tex_tables[1]["display_key"] == "Table (T02)"
            and "Table (T01)" not in b_tex_spine["display_inventory"]
            and "Bottom LaTeX table summary." in b_tex_spine["display_inventory"]["Table 1"]
            and "Rumination | -3.8%" in b_tex_meta["relevant_display_slices"]["Table 1"],
            f"R3-D3(2) bottom LaTeX caption attachment failed: {b_tex_tables}, {b_tex_spine['display_inventory']}",
        )

        # R3-D4: child .tex digest invalidates spine_cache + single-file .tex keeps raw sha256 + O(blocks) cache-hit annotation
        require(
            b_tex_spine["source_sha256"] == hashlib.sha256(bottom_cap_tex.read_bytes()).hexdigest(),
            "R3-D4(1) single-file .tex digest diverged from sha256(raw).hexdigest()",
        )
        tex_cache_file = root / "tex_child_spine_cache.json"
        _, t_spine_v1 = load_or_build_spine(main_tex_env, cache_file=tex_cache_file)
        sub_tex.write_text("Bootstrap uses 5,000 resamples across $N = 500$ households.\n\\input{tex_sections/nested_sub}\n", encoding="utf-8")
        _, t_spine_v2 = load_or_build_spine(main_tex_env, cache_file=tex_cache_file)
        require(
            t_spine_v2["source_sha256"] != t_spine_v1["source_sha256"]
            and any("5,000 resamples" in m for m in t_spine_v2["methods_and_identification_locks"]),
            f"R3-D4(1) editing child methods_sub.tex failed to invalidate spine_cache.json: {t_spine_v2}",
        )
        (tex_subdir / "nested_sub.tex").write_text("Equation (1) holds $N = 750$ fixed.\n", encoding="utf-8")
        fresh_blocks, t_spine_v3 = load_or_build_spine(main_tex_env, cache_file=tex_cache_file)
        require(
            t_spine_v3["source_sha256"] != t_spine_v2["source_sha256"]
            and any("N = 750" in m for m in t_spine_v3["methods_and_identification_locks"]),
            f"R3-D4(1) editing nested child .tex failed to invalidate spine_cache.json: {t_spine_v3}",
        )

        import build_context_envelope as _bce_mod

        orig_build_spine = _bce_mod.build_architecture_spine

        def _forbid_full_spine(*_a, **_kw):
            raise AssertionError("R3-D4(2) cache hit unexpectedly called full build_architecture_spine")

        _bce_mod.build_architecture_spine = _forbid_full_spine
        try:
            cached_blocks, cached_spine_hit = load_or_build_spine(main_tex_env, cache_file=tex_cache_file)
        finally:
            _bce_mod.build_architecture_spine = orig_build_spine
        require(
            cached_spine_hit["source_sha256"] == t_spine_v3["source_sha256"]
            and [(b.get("section_heading"), b.get("section_role"), b.get("display_key"), b.get("caption")) for b in cached_blocks]
            == [(b.get("section_heading"), b.get("section_role"), b.get("display_key"), b.get("caption")) for b in fresh_blocks],
            "R3-D4(2) cache-hit O(blocks) annotation did not match fresh block annotations",
        )

        # Round-4 adversarial review additions (comparator-tail polarity, cross-comma bystander swap,
        # structured-row unsigned verb polarity, falsy structured_output, adjacent T01+Table2+T02,
        # nested/unnumbered LaTeX \caption, companion .md table rows, dotted/repeated \input)
        require(
            verify_strict_preservation(
                "Tension decreased by 3.8% from the higher baseline.",
                "Tension increased by 3.8% from the lower baseline.",
            )["status"] == "FAIL",
            "Comparator-tail 'higher/lower baseline' cancelled governing strict-mode polarity flip",
        )
        require(
            verify_curated_salience(
                after_text="Insurance uptake decreased by 8.1% relative to the higher baseline.",
                source_texts=["Baseline Insurance uptake increased by 8.1%."],
            )["status"] == "FAIL",
            "Comparator-tail 'higher baseline' cancelled R3-D1(2) ENTITY_SIGN_REVERSAL",
        )
        require(
            verify_strict_preservation(
                "Across a 3.8% baseline, Rumination changed by -2.4%.",
                "Across a 2.4% baseline, Rumination decreased by 3.8%.",
            )["status"] == "FAIL"
            and verify_strict_preservation(
                "Rumination changed by -2.4% from the 3.8% baseline.",
                "Rumination decreased by 3.8% from the 2.4% baseline.",
            )["status"] == "FAIL",
            "Cross-comma or prepositional baseline swap bypassed verify_strict_preservation",
        )
        row_verb_swap = verify_curated_salience(
            after_text="Insurance decreased by 8.1%, whereas Rumination increased by 8.1%.",
            source_texts=["| Subscale | Change |\n| Insurance | increased by 8.1% |\n| Rumination | decreased by 8.1% |"],
        )
        require(
            row_verb_swap["status"] == "FAIL"
            and len([f for f in row_verb_swap["findings"] if f["code"] == "ENTITY_SIGN_REVERSAL"]) == 2,
            f"Unsigned directional verbs in structured rows missed sub-clause reversal: {row_verb_swap}",
        )
        require(
            parse_backend_output("agy", 0, '{"structured_output": {}, "finished_reason": "stop"}', "") == {}
            and parse_backend_output("agy", 0, '{"structured_output": [1], "finished_reason": "stop"}', "") == [1]
            and parse_backend_output("claude", 0, '{"structured_output": {}, "stop_reason": "end_turn"}', "") == {},
            "Empty/non-dict structured_output misclassified as timeout instead of schema-invalid payload",
        )
        adj_tbl_md, _ = extract_from_markdown(
            "# Study\n\n## Results\n\n| Uncap | V |\n|---|---|\n| A | 1.1 |\n\n"
            "Table 2. Actual second table caption.\n\n| Col | V |\n|---|---|\n| B | 2.2 |\n"
        )
        adj_tbl_spine = orig_build_spine(adj_tbl_md, "sha_adj")
        require(
            [(b["id"], b.get("display_key")) for b in adj_tbl_md if b["kind"] == "table"]
            == [("T01", "Table (T01)"), ("T02", "Table 2")]
            and "B | 2.2" in adj_tbl_spine["display_inventory"]["Table 2"],
            f"Adjacent uncaptioned T01 stole Table 2 top caption from T02: {adj_tbl_spine['display_inventory']}",
        )
        _, t01_only_meta = build_scoped_context_envelope(adj_tbl_md, adj_tbl_spine, target_locator="T02")
        require(
            "Actual second table caption." in t01_only_meta["relevant_display_slices"]["Table 2"],
            f"Embedded table target dropped attached caption in relevant_display_slices: {t01_only_meta}",
        )
        comp_sm_md = root / "companion_sm.md"
        comp_sm_md.write_text(
            "# Supplement\n\nTable S1. Full subscale breakdown.\n\n| Subscale | Delta |\n|---|---|\n| Avoidance | -4.5% |\n",
            encoding="utf-8",
        )
        comp_main_md = root / "companion_main.md"
        comp_main_md.write_text("# Main\n\n## Results\n\nAvoidance fell by -4.5% (Table S1).\n", encoding="utf-8")
        c_blocks, c_spine = load_or_build_spine(comp_main_md, companion_paths=[comp_sm_md])
        _, c_meta = build_scoped_context_envelope(c_blocks, c_spine, target_locator="Results")
        require(
            "Avoidance | -4.5%" in c_meta["relevant_display_slices"]["Table S1"],
            f"Companion Markdown table rows dropped for Table S1: {c_meta}",
        )
        adv_tex = root / "adv_captions_inputs.tex"
        (tex_subdir / "4.2_dotted.tex").write_text("Dotted section shift was +6.3\\%.\n", encoding="utf-8")
        (tex_subdir / "shared_snip.tex").write_text("Repeated macro phrase.\n", encoding="utf-8")
        adv_tex.write_text(
            "\\documentclass{article}\n\\begin{document}\n\\section{Results}\n"
            "See Table 1 (-3.8\\%) and Table 2 (+6.3\\%).\n"
            "\\input{tex_sections/4.2_dotted}\n\\input{tex_sections/shared_snip}\n\\input{tex_sections/shared_snip}\n"
            "\\begin{table}\\begin{tabular}{lc}Rumination & -3.8\\% \\\\\\end{tabular}"
            "\\caption{Unnumbered LaTeX table summary across \\textbf{all \\emph{three}} waves.}\\end{table}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        adv_blocks, adv_spine = load_or_build_spine(adv_tex)
        adv_joined = " ".join(b["text"] for b in adv_blocks)
        _, adv_meta = build_scoped_context_envelope(adv_blocks, adv_spine, target_locator="Results")
        require(
            "+6.3%" in adv_joined
            and adv_joined.count("Repeated macro phrase.") == 2
            and "Unnumbered LaTeX table summary across all three waves." in adv_meta["relevant_display_slices"]["Table 1"],
            f"Nested/unnumbered LaTeX caption or dotted/repeated \\input failed: {adv_meta}",
        )

        # Round-5 regressions (R4-D1..R4-D3)
        # R4-D1 non-regressions: 'from/than baseline by 3.8%' and '(3.8%, p = .004)' / '(3.8%)' retain outer negative polarity
        for valid_neg_sentence, valid_src in [
            ("Losses decreased from baseline by 3.8%.", "| Metric | Delta |\n| Losses | -3.8% |"),
            ("Rumination was lower than baseline by 3.8%.", "| Subscale | Delta |\n| Rumination | -3.8% |"),
            ("Rumination decreased significantly (3.8%, p = .004).", "| Subscale | Delta | p |\n| Rumination | -3.8% | 0.004 |"),
            ("Across N = 1,400 respondents, Rumination decreased significantly (3.8%, p = .004).", "N = 1,400\n| Subscale | Delta | p |\n| Rumination | -3.8% | 0.004 |"),
            ("Rumination showed a steep reduction (3.8%) across waves.", "| Subscale | Delta |\n| Rumination | -3.8% |"),
            ("Rumination decreased across all three waves by 0.14 (Worry rose 0.14).", "| Subscale | Delta |\n| Rumination | -0.14 |\n| Worry | +0.14 |"),
            ("Rumination decreased by 0.14 compared with a 0.14 increase in Worry.", "| Subscale | Delta |\n| Rumination | -0.14 |\n| Worry | +0.14 |"),
        ]:
            r5_ok = verify_curated_salience(after_text=valid_neg_sentence, source_texts=[valid_src])
            require(r5_ok["status"] == "PASS", f"R4-D1 non-regression falsely failed on {valid_neg_sentence!r}: {r5_ok}")
        require(
            verify_strict_preservation(
                "Rumination changed by -3.8% (p = 0.004).",
                "Rumination decreased significantly (3.8%, p = .004).",
            )["status"] == "PASS",
            "R4-D1 strict_preservation falsely failed on '(3.8%, p = .004)'",
        )

        # R4-D1 catches: determiner+verb splitters, fronted/comparator/right boundaries, paren isolation, and attribution units
        r5_src_neg = "| Subscale | Delta |\n| Tension | -2.4% |\n| Rumination | -3.8% |"
        for leaked_sentence in [
            "Tension decreased by 2.4% and the control group averaged 3.8%.",
            "Despite a 2.4% drop in Tension, Rumination stabilized at 3.8%.",
            "In spite of a 2.4% drop in Tension, Rumination held at 3.8%.",
            "Compared to a 2.4% drop in Tension, Rumination averaged 3.8%.",
            "Rumination decreased from a baseline of 3.8%.",
            "Rumination was lower than the 3.8% benchmark.",
            "Rumination decreased vs. 3.8%.",
            "Tension decreased by 2.4 percentage points from 3.8%.",
            "Rumination averaged 3.8% before declining in Wave 3.",
            "Rumination held at 3.8% with lower variance.",
            "Under lower baseline scores, the Rumination mean of 3.8% remained stable.",
            "Rumination decreased (baseline 3.8%).",
            "Rumination decreased (3.8% at baseline).",
            "Rumination decreased (SD 3.8%).",
            "Tension decreased (3.8% for Rumination).",
        ]:
            r5_bad = verify_curated_salience(after_text=leaked_sentence, source_texts=[r5_src_neg])
            require(
                r5_bad["status"] == "FAIL" and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in r5_bad["findings"]),
                f"R4-D1 failed to catch polarity leak on {leaked_sentence!r}: {r5_bad}",
            )
        require(
            verify_strict_preservation(
                "Tension changed by -2.4% and the baseline control group held at 3.8%.",
                "Tension decreased by 2.4% and the baseline control group decreased by 3.8%.",
            )["status"] == "FAIL",
            "R4-D1 strict_preservation missed determiner-subject 'and the ... held' polarity leak",
        )

        for swap_prose in [
            "Rumination fell by -2.4% (Tension: -3.8%).",
            "Rumination fell by -2.4% [Tension: -3.8%].",
            "Rumination fell by -2.4% relative to -3.8% in Tension.",
            "Rumination fell by -2.4% vs. -3.8% in Tension.",
        ]:
            swap_res = verify_curated_salience(after_text=swap_prose, source_texts=[r5_src_neg])
            require(
                swap_res["status"] == "FAIL"
                and len([f for f in swap_res["findings"] if f["code"] == "CROSS_ENTITY_NUMBER_SWAP"]) == 2,
                f"R4-D1 attribution units missed dual CROSS_ENTITY_NUMBER_SWAP on {swap_prose!r}: {swap_res}",
            )
        for dual_flip_prose in [
            "Rumination increased by 0.14 (Worry: -0.14).",
            "Rumination increased by 0.14 (Worry decreased by 0.14, whereas Index fell by -2.0%).",
            "Index fell by -2.0% (Rumination increased by 0.14 [Worry: -0.14]).",
            "Rumination increased by 0.14 vs. a 0.14 drop in Worry.",
            "Rumination increased by 0.14 against -0.14 in Worry.",
        ]:
            dual_res = verify_curated_salience(
                after_text=dual_flip_prose,
                source_texts=["| Subscale | Delta |\n| Index | -2.0% |\n| Rumination | -0.14 |\n| Worry | +0.14 |"],
            )
            require(
                dual_res["status"] == "FAIL"
                and len([f for f in dual_res["findings"] if f["code"] == "ENTITY_SIGN_REVERSAL"]) == 2,
                f"R4-D1 attribution units missed dual ENTITY_SIGN_REVERSAL on {dual_flip_prose!r}: {dual_res}",
            )
        single_rel_flip = verify_curated_salience(
            after_text="Rumination increased by 0.14 relative to Worry.",
            source_texts=["| Subscale | Delta |\n| Rumination | -0.14 |\n| Worry | +0.14 |"],
        )
        require(
            single_rel_flip["status"] == "FAIL"
            and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in single_rel_flip["findings"]),
            f"R4-D1 missed ENTITY_SIGN_REVERSAL on 'Rumination increased by 0.14 relative to Worry': {single_rel_flip}",
        )

        # R4-D2: agy outer/trailing non-JSON "response" never overwrites structured_output (valid dict or {})
        valid_so = {
            "revised_target_prose": "Structured output preserved.",
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [],
            "unverified_context_locks": [],
        }
        require(
            parse_backend_output(
                "agy",
                0,
                json.dumps({"status": "SUCCESS", "result": {"structured_output": valid_so}, "response": "Completed!", "finished_reason": "stop"}),
                "",
            ) == valid_so
            and parse_backend_output(
                "agy",
                0,
                json.dumps({"status": "SUCCESS", "result": {"structured_output": {}}, "response": "Completed!", "finished_reason": "stop"}),
                "",
            ) == {}
            and parse_backend_output(
                "agy",
                0,
                json.dumps({"structured_output": valid_so}) + "\n" + json.dumps({"status": "SUCCESS", "response": "Summary text", "finished_reason": "stop"}) + "\n",
                "",
            ) == valid_so
            and parse_backend_output(
                "agy",
                0,
                json.dumps({"structured_output": {}}) + "\n" + json.dumps({"status": "SUCCESS", "response": "Summary text", "finished_reason": "stop"}) + "\n",
                "",
            ) == {}
            and parse_backend_output(
                "agy",
                0,
                json.dumps({"structured_output": "", "response": "Summary text", "finished_reason": "stop"}),
                "",
            ) == "",
            "R4-D2 outer/trailing non-JSON response overwrote agy structured_output",
        )

        # R4-D3: .docx (<w:delText>, References, binary ZIP media) & .tex (% comments, \input, thebibliography) companion/source hygiene
        r4_d3_docx = root / "companion_hygiene.docx"
        with zipfile.ZipFile(r4_d3_docx, "w") as zf_d3:
            zf_d3.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:r><w:t>Table S1. Companion subscale check.</w:t></w:r>'
                '<w:del><w:r><w:delText> 99.9% deleted draft</w:delText></w:r></w:del></w:p>'
                '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Subscale</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Delta</w:t></w:r></w:p></w:tc></w:tr>'
                '<w:tr><w:tc><w:p><w:r><w:t>Rumination</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>-3.8%</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
                '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Doe (2024) 88.8% reference noise.</w:t></w:r></w:p>'
                '</w:body></w:document>',
            )
            zf_d3.writestr("word/media/image1.png", b"\x89PNG\r\n\x1a\n77.7% binary zip media payload")
        (tex_subdir / "d3_comp_child.tex").write_text("Expanded child supplement locks 5.4\\% uptake.\n", encoding="utf-8")
        r4_d3_tex = root / "companion_hygiene.tex"
        r4_d3_tex.write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "% Commented out 66.6% and Rumination | +3.8%\n"
            "\\section{Supplement}\n\\input{tex_sections/d3_comp_child}\n"
            "\\begin{thebibliography}{9}\n\\bibitem{z} Bib noise 55.5\\%.\n\\end{thebibliography}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        d3_main_md = root / "d3_main.md"
        d3_main_md.write_text("# Main\n\n## 4. Results\n\nRumination fell by -3.8% with 5.4% uptake (Table S1).\n", encoding="utf-8")
        d3_good_reply = root / "d3_good_reply.json"
        d3_good_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table S1 shows Rumination decreased by 3.8% while supplement uptake reached 5.4%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        d3_bad_reply = root / "d3_bad_reply.json"
        d3_bad_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table S1 shows Rumination increased by +3.8% with 99.9%, 88.8%, 77.7%, 66.6%, and 55.5%.",
                "declared_omitted_to_display": [{"value_or_entity": "5.4%", "display_ref": "Table S1", "rationale_tier": "other_display_archived"}],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        d3_bad_buf = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()):
            rc_d3_good_v = verify_numbers_main([
                "--reply-json", str(d3_good_reply),
                "--source", str(r4_d3_docx), str(r4_d3_tex),
                "--json",
            ])
            rc_d3_good_r = run_scoped_pass_main([
                "--manuscript", str(d3_main_md),
                "--target", "4. Results",
                "--companion", str(r4_d3_docx), str(r4_d3_tex),
                "--backend", "envelope-only",
                "--verify-reply", str(d3_good_reply),
                "--workdir", str(root / "d3_good_wd"),
                "--json",
            ])
        with contextlib.redirect_stdout(d3_bad_buf):
            rc_d3_bad_v = verify_numbers_main([
                "--reply-json", str(d3_bad_reply),
                "--source", str(r4_d3_docx), str(r4_d3_tex),
                "--json",
            ])
        with contextlib.redirect_stdout(io.StringIO()):
            rc_d3_bad_r = run_scoped_pass_main([
                "--manuscript", str(d3_main_md),
                "--target", "4. Results",
                "--companion", str(r4_d3_docx), str(r4_d3_tex),
                "--backend", "envelope-only",
                "--verify-reply", str(d3_bad_reply),
                "--workdir", str(root / "d3_bad_wd"),
                "--json",
            ])
        d3_bad_report = json.loads(d3_bad_buf.getvalue())
        d3_unverified_f = next((f for f in d3_bad_report["findings"] if f["code"] == "UNVERIFIED_NUMBER_IN_PROSE"), {})
        require(
            rc_d3_good_v == 0
            and rc_d3_good_r == 0
            and rc_d3_bad_v == 1
            and rc_d3_bad_r == 1
            and {"99.9%", "88.8%", "77.7%", "66.6%", "55.5%"} <= set(d3_unverified_f.get("tokens", []))
            and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in d3_bad_report["findings"]),
            f"R4-D3 .docx/.tex companion/source structured extraction failed: good=({rc_d3_good_v},{rc_d3_good_r}), bad_report={d3_bad_report}",
        )

        # Round-5 reviewer adversarial additions:
        # (a) balanced locator scrubbing `(Table 1)`, entity-colon/right-paren isolation, prior-num-prep + 'by',
        #     trailing modifier before 'and', serial-comma & split-parenthetical attribution units, and dotted model IDs
        r5_adv_src = "Across 3 waves (p = .004):\n| Subscale | Delta |\n| Tension | -2.4% |\n| Rumination | -3.8% |\n| Worry | +0.14 |"
        for adv_bad_sent in [
            "Despite a steep decline (Table 1), Rumination averaged 3.8%.",
            "Tension decreased significantly (Rumination: 3.8%).",
            "Rumination averaged 3.8% (Tension: 2.4% drop).",
            "Rumination averaged 3.8% (Wave 2 drop of 2.4%).",
            "Tension decreased by 2.4% compared with Rumination changing by 3.8%.",
            "Tension decreased significantly in Wave 1 and Rumination averaged 3.8%.",
            "Overall (Tension: -2.4%; Worry: -3.8%), Rumination changed by +0.14.",
            "In our model (Tension fell by -2.4%, whereas Worry fell by -3.8%), Rumination rose by +0.14.",
            "Tension was -3.8%, Rumination was -2.4%, and Worry was +0.14.",
            "Tension fell by -3.8% in Wave 1 and Rumination fell by -2.4% in Wave 1.",
        ]:
            adv_bad_res = verify_curated_salience(after_text=adv_bad_sent, source_texts=[r5_adv_src])
            require(
                adv_bad_res["status"] == "FAIL"
                and any(f["code"] in {"ENTITY_SIGN_REVERSAL", "CROSS_ENTITY_NUMBER_SWAP"} for f in adv_bad_res["findings"]),
                f"Round-5 adversarial polarity/attribution check missed {adv_bad_sent!r}: {adv_bad_res}",
            )
        for adv_good_sent in [
            "Tension decreased significantly (Worry: 0.14).",
            "Tension and Rumination decreased by 2.4% and 3.8%.",
            "In 3 waves Rumination decreased from baseline by 3.8%.",
            "Rumination changed by 3.8% (a significant decrease, p = .004).",
            "Rumination decreased significantly (3.8%, Table 1).",
            "Llama-3.1-8B and Qwen2.5-7B showed a 3.8% reduction in Rumination.",
        ]:
            adv_good_res = verify_curated_salience(after_text=adv_good_sent, source_texts=[r5_adv_src])
            require(adv_good_res["status"] == "PASS", f"Round-5 adversarial non-regression falsely failed on {adv_good_sent!r}: {adv_good_res}")

        # (b) agy direct result schema object + delta stream with trailing non-JSON response summary
        require(
            parse_backend_output(
                "agy",
                0,
                json.dumps({"status": "SUCCESS", "result": valid_so, "response": "Completed!", "finished_reason": "stop"}),
                "",
            ) == valid_so
            and parse_backend_output(
                "agy",
                0,
                json.dumps({"delta": json.dumps(valid_so)}) + "\n" + json.dumps({"status": "SUCCESS", "response": "Completed!", "finished_reason": "stop"}) + "\n",
                "",
            ) == valid_so,
            "Round-5 agy result/delta fallback clobbered by trailing non-JSON response summary",
        )

        # (c) .docx References-styled heading followed by Normal bibliography + .tex nested-brace tabular colspecs
        ref_style_docx = root / "ref_style_heading.docx"
        with zipfile.ZipFile(ref_style_docx, "w") as zf_rs:
            zf_rs.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:styleId="RefHead"><w:name w:val="References"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style></w:styles>',
            )
            zf_rs.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:r><w:t>Main 5.4% text.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="RefHead"/></w:pPr><w:r><w:t>References</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Doe (2024) 88.8% reference noise.</w:t></w:r></w:p>'
                '</w:body></w:document>',
            )
        rs_blocks, _, _ = _bce_mod.load_manuscript_blocks(ref_style_docx)
        require(
            [b["text"] for b in rs_blocks] == ["Main 5.4% text."],
            f"DOCX References-styled heading leaked subsequent Normal bibliography blocks: {rs_blocks}",
        )
        nested_col_tex = root / "nested_colspec.tex"
        nested_col_tex.write_text(
            "\\begin{tabular}{lp{3.5 cm}*{2}{r}}\\toprule\nSubscale & Note & Delta & N \\\\\n"
            "\\midrule\nRumination & Text & -3.8\\% & 400 \\\\\n\\bottomrule\\end{tabular}\n",
            encoding="utf-8",
        )
        nc_blocks, _, _ = _bce_mod.load_manuscript_blocks(nested_col_tex)
        require(
            nc_blocks and nc_blocks[0]["rows"][0] == ["Subscale", "Note", "Delta", "N"],
            f"LaTeX nested-brace tabular column spec leaked into table cells: {nc_blocks}",
        )

        # Round-6 / PR #56 bot-review regressions (all 8 findings: 4 Greptile P1 + 1 Greptile P2 + 3 Codex P2)
        # (PR56-1) Nested sections role_stack (# Paper -> ## Methods -> ### Participants -> #### Wave; Results/Discussion/Glossary)
        nested_md, _ = extract_from_markdown(
            "# Coupled Survey Paper\n\n"
            "## Abstract\n\nAcross 2000 respondents, Elevations fell by 4.2%.\n\n"
            "## Introduction\n\n### Conceptual Framework\n\nRQ1: Does history shift uptake?\n\n"
            "## Methods\n\n### Participants\n\nWe recruited N = 2000 respondents across two basins.\n\n"
            "#### Sampling Protocol\n\nConfidence intervals use 2000 paired bootstrap resamples.\n\n"
            "## Results\n\n### Focal Contrasts\n\nAcross 2000 respondents, Elevations fell by -4.2%.\n\n"
            "## Discussion\n\n### Policy Implications\n\nThe -4.2% Elevations drop across 2000 respondents limits protection.\n\n"
            "## Nomenclature\n\nSymbols and units.\n"
        )
        nested_spine = orig_build_spine(nested_md, "sha_nested")
        nested_roles = {s["heading"]: s["role"] for s in nested_spine["section_map"]}
        nested_deps = _bce_mod.compute_downstream_dependencies(
            nested_md, locate_target_blocks(nested_md, "Focal Contrasts")
        )
        nested_dep_items = {d["item"] for d in nested_deps}
        require(
            nested_roles.get("Conceptual Framework") == "introduction"
            and nested_roles.get("Participants") == "methods"
            and nested_roles.get("Sampling Protocol") == "methods"
            and nested_roles.get("Focal Contrasts") == "results"
            and nested_roles.get("Policy Implications") == "discussion"
            and nested_roles.get("Nomenclature") == "other"
            and any("RQ1:" in q for q in nested_spine["research_framing_contract"]["locked_questions_and_goals"])
            and any("N = 2000" in m for m in nested_spine["methods_and_identification_locks"])
            and "2000" in nested_dep_items,
            f"PR56-1 nested section role_stack or 2000 downstream dependency failed: roles={nested_roles}, deps={nested_deps}",
        )

        # (PR56-2) Omission destinations verified (Table 99, missing display, wrong entity, wrong value, wrong row/sign, >12-row Table 2)
        om_tbl1 = "Table 1. Subgroup shifts.\n| Subgroup | Shift |\n| Control | +8.1% |\n| Rumination | -3.8% |"
        for bad_om, bad_label in [
            ([{"value_or_entity": "Control +8.1%", "display_ref": "Table 99", "rationale_tier": "routine_conforming_subscale"}], "nonexistent Table 99"),
            ([{"value_or_entity": "Control +8.1%", "display_ref": "Table 1 and Table 99", "rationale_tier": "routine_conforming_subscale"}], "smuggled Table 99"),
            ([{"value_or_entity": "FakeSubscale +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}], "missing entity FakeSubscale"),
            ([{"value_or_entity": "Control +9.9%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}], "missing value 9.9%"),
            ([{"value_or_entity": "Control -8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}], "opposite sign -8.1%"),
            ([{"value_or_entity": "Rumination +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}], "cross-row entity-value swap"),
        ]:
            om_bad_res = verify_curated_salience(
                after_text="Table 1 shows Rumination fell by -3.8% while routine controls matched expectations.",
                source_texts=[om_tbl1],
                before_text="Table 1 shows Rumination fell by -3.8% and Control rose by +8.1%.",
                declared_omitted_to_display=bad_om,
                available_displays={"Table 1": om_tbl1},
            )
            om_codes = {f["code"] for f in om_bad_res["findings"]}
            require(
                om_bad_res["status"] == "FAIL"
                and "UNVERIFIED_OMISSION_DESTINATION" in om_codes
                and "UNDECLARED_OMITTED_NUMBER" in om_codes,
                f"PR56-2 failed to reject {bad_label}: {om_bad_res}",
            )
        # Raw headerless source_texts mode also rejects Table 99 while accepting verified Table 1
        raw_tbl99_bad = verify_curated_salience(
            after_text="Rumination fell by -3.8%.",
            source_texts=["| Subgroup | Shift |\n| Control | +8.1% |\n| Rumination | -3.8% |"],
            before_text="Rumination fell by -3.8% and Control rose by +8.1%.",
            declared_omitted_to_display=[{"value_or_entity": "Control +8.1%", "display_ref": "Table 99", "rationale_tier": "routine_conforming_subscale"}],
        )
        require(
            raw_tbl99_bad["status"] == "FAIL"
            and any(f["code"] == "UNVERIFIED_OMISSION_DESTINATION" for f in raw_tbl99_bad["findings"]),
            f"PR56-2 raw source_texts mode failed to reject Table 99: {raw_tbl99_bad}",
        )
        # >12-row external Table 2 (uncited in before_text) verifies row 15 omission via full spine display_inventory
        long_om_reply = root / "long_om_reply.json"
        long_om_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table 1 summarizes the cohort pattern across subgroups, bounding drift.",
                "declared_omitted_to_display": [
                    {"value_or_entity": "SubgroupR15 -0.25", "display_ref": "Tab. 1 (Panel B)", "rationale_tier": "routine_conforming_subscale"}
                ],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        with contextlib.redirect_stdout(io.StringIO()):
            rc_long_om_pass = run_scoped_pass_main([
                "--manuscript", str(long_tbl_md),
                "--target", "4.2",
                "--backend", "envelope-only",
                "--verify-reply", str(long_om_reply),
                "--workdir", str(root / "long_om_wd"),
                "--json",
            ])
            rc_long_om_cli = verify_numbers_main([
                "--before", str(src_half),
                "--reply-json", str(long_om_reply),
                "--spine", str(root / "long_om_wd" / "spine.json"),
                "--json",
            ])
        require(rc_long_om_pass == 0, f"PR56-2 >12-row Table 1 normalized Tab. 1 (Panel B) omission failed: {rc_long_om_pass}")
        require(rc_long_om_cli == 1, "PR56-2 CLI expected unomitted 0.50 from --before src_half to fail Check B")

        # (PR56-3 & PR56-6) Saved --state terminology (prohibited/avoid, no CONFIRMED status), semantic_locks, facts + runner blocking gate
        pr56_state_file = root / "pr56_state.json"
        pr56_state_file.write_text(
            json.dumps({
                "semantic_locks": [
                    {"id": "L1", "kind": "SEMANTIC", "canonical": "stated behavioral intention", "forbidden_variants": ["verified field adoption"]}
                ],
                "terminology": [
                    {"id": "T1", "preferred": "synthetic household", "prohibited": ["LLM households"]},
                    {"concept": "agent_group", "preferred": "household profile", "avoid": ["persona archetype"]},
                    {"id": "T_PROP", "preferred": "unconfirmed term", "prohibited": ["draft variant"], "status": "PROPOSED"},
                ],
                "facts": [
                    {"id": "F1", "value": "N = 2000", "forbidden_strings": ["N = 9999"]}
                ],
            }),
            encoding="utf-8",
        )
        _, state_spine = load_or_build_spine(emb_md, state_path=pr56_state_file)
        joined_state_locks = "\n".join(state_spine["external_memory"]["state_locks"])
        require(
            "synthetic household (prohibit: LLM households)" in joined_state_locks
            and "household profile (prohibit: persona archetype)" in joined_state_locks
            and "stated behavioral intention (forbid: verified field adoption)" in joined_state_locks
            and "N = 2000 (forbid: N = 9999)" in joined_state_locks
            and "unconfirmed term" not in joined_state_locks,
            f"PR56-3 state terminology/locks/facts fusion failed: {state_spine['external_memory']['state_locks']}",
        )
        # Ensure forbidden numbers in state_locks ('9999') do NOT leak into allowed_magnitudes
        forbid_num_leak = verify_curated_salience(
            after_text="Sample reached 9999.",
            source_texts=extract_authoritative_spine_texts(state_spine),
        )
        require(
            forbid_num_leak["status"] == "FAIL"
            and any(f["code"] == "UNVERIFIED_NUMBER_IN_PROSE" for f in forbid_num_leak["findings"]),
            f"PR56-3 forbidden fact number 9999 leaked into allowed_magnitudes: {forbid_num_leak}",
        )
        state_violating_eval = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows LLM households achieved verified field adoption across N = 9999 cases while Rumination fell by -3.8% and Tension fell by -1.9%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=state_spine,
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=pr56_state_file,
            verification_mode="curated_salience",
            mode="revise",
        )
        require(
            state_violating_eval["status"] == "FAIL"
            and {"TERM001", "LOCK002", "FACT101"} <= set(state_violating_eval["blocking_prose_codes"]),
            f"PR56-6 evaluate_delegate_reply failed to block TERM001/LOCK002/FACT101: {state_violating_eval}",
        )

        # (PR56-4) LaTeX \ref / \autoref / \eqref / ~ resolution across tables, figures, equations, sections, and \appendix
        ref_tex = root / "latex_refs.tex"
        ref_tex.write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "\\section{Introduction}\nRQ1: How do flood losses shift?\n"
            "\\section{Methods}\\label{sec:methods}\n"
            "\\begin{equation}\nL_k = \\frac{G_k}{2} \\leq 100 \\label{eq:loss}\n\\end{equation}\n"
            "\\section{Results}\n"
            "Following Section~\\ref{sec:methods} and Equation~\\eqref{eq:loss} (see also Eq.~(\\ref{eq:loss})), "
            "Table~\\ref{tab:res} and \\autoref{fig:traj} report a -4.2\\% shift, with robustness in Table~\\ref{tab:app}.\n"
            "\\begin{table}[htbp]\n\\caption{Main subgroup results.\\label{tab:res}}\n"
            "\\begin{tabular}{lc}\nSubgroup & Shift \\\\\nElevations & -4.2\\% \\\\\n\\end{tabular}\n\\end{table}\n"
            "\\begin{figure}[htbp]\n\\caption{Trajectory plot.}\n\\label{fig:traj}\n\\end{figure}\n"
            "\\appendix\n\\section{Supplementary Proofs}\n"
            "\\begin{table}[htbp]\n\\caption{Appendix sensitivity.}\n\\label{tab:app}\n"
            "\\begin{tabular}{lc}\nCheck & Val \\\\\nAlt & -4.1\\% \\\\\n\\end{tabular}\n\\end{table}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        ref_blocks, ref_spine = load_or_build_spine(ref_tex)
        ref_env, ref_meta = build_scoped_context_envelope(ref_blocks, ref_spine, target_locator="Results")
        require(
            {"Table 1", "Figure 1", "Equation (1)", "Table A1"} <= set(ref_meta["relevant_display_slices"].keys())
            and "Elevations | -4.2%" in ref_meta["relevant_display_slices"]["Table 1"]
            and "Alt | -4.1%" in ref_meta["relevant_display_slices"]["Table A1"]
            and "G_k/2" in ref_meta["relevant_display_slices"]["Equation (1)"]
            and "Section 2" in ref_env,
            f"PR56-4 LaTeX \\ref/\\autoref/\\eqref/~ resolution failed: meta={ref_meta}",
        )

        # (PR56-5) Word <w:numPr> + word/numbering.xml + style-inherited numbering + bullet immunity
        numpr_docx = root / "numpr_headings.docx"
        with zipfile.ZipFile(numpr_docx, "w") as zf_np:
            zf_np.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="paragraph" w:styleId="SecBase"><w:name w:val="Custom Section"/><w:pPr><w:numPr><w:numId w:val="10"/></w:numPr></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="SecChild"><w:name w:val="Custom Sub"/><w:basedOn w:val="SecBase"/></w:style>'
                '</w:styles>',
            )
            zf_np.writestr(
                "word/numbering.xml",
                f'<w:numbering xmlns:w="{W}">'
                '<w:abstractNum w:abstractNumId="1">'
                '<w:lvl w:ilvl="0"><w:start w:val="4"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl>'
                '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1.%2"/></w:lvl>'
                '</w:abstractNum>'
                '<w:abstractNum w:abstractNumId="2">'
                '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/></w:lvl>'
                '</w:abstractNum>'
                '<w:num w:numId="10"><w:abstractNumId w:val="1"/></w:num>'
                '<w:num w:numId="20"><w:abstractNumId w:val="2"/></w:num>'
                '</w:numbering>',
            )
            zf_np.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:r><w:t>Earlier prose mentions 4.2 casually in a different section.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="SecBase"/><w:outlineLvl w:val="0"/></w:pPr><w:r><w:t>Results</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="SecChild"/><w:numPr><w:ilvl w:val="1"/><w:numId w:val="10"/></w:numPr></w:pPr><w:r><w:t>Model Fit</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="20"/></w:numPr></w:pPr><w:r><w:t>Short bullet item</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="SecChild"/><w:numPr><w:ilvl w:val="1"/><w:numId w:val="10"/></w:numPr></w:pPr><w:r><w:t>Subgroup Contrasts</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Target subsection body reports -3.8% shift.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="SecChild"/><w:numPr><w:numId w:val="0"/></w:numPr></w:pPr><w:r><w:t>Unnumbered note</w:t></w:r></w:p>'
                '</w:body></w:document>',
            )
        np_blocks, np_spine = load_or_build_spine(numpr_docx)
        np_headings = [(s["level"], s["heading"]) for s in np_spine["section_map"]]
        np_t42 = [np_blocks[i]["text"] for i in locate_target_blocks(np_blocks, "4.2")]
        require(
            (1, "4. Results") in np_headings
            and (2, "4.1 Model Fit") in np_headings
            and (2, "4.2 Subgroup Contrasts") in np_headings
            and not any("Short bullet item" in h or "Unnumbered note" in h for _, h in np_headings)
            and any("Target subsection body reports -3.8% shift." in t for t in np_t42)
            and not any("Earlier prose mentions 4.2" in t for t in np_t42),
            f"PR56-5 Word <w:numPr> numbering resolution failed: headings={np_headings}, t42={np_t42}",
        )

        # (PR56-7) Empirical counts 1900-2099 preserved while calendar/citation years remain masked
        emp_2000_fail = verify_strict_preservation(
            "The sample contained 2000 respondents.",
            "The sample contained 2024 respondents.",
        )
        emp_curated_fail = verify_curated_salience(
            after_text="The sample contained 2024 respondents.",
            source_texts=["The sample contained 2000 respondents."],
        )
        emp_prep_fail = verify_strict_preservation(
            "Across changes in 2000 paired bootstrap resamples, error was 0.05.",
            "Across changes in 2024 paired bootstrap resamples, error was 0.05.",
        )
        cite_date_ok = verify_strict_preservation(
            "Prior work (Smith, 2020; World Bank, 2022a) surveyed floods in 2021 (May 12, 2020; 2024-05-12; Q1 2023; FY2024) over 2018–2022 across 2000 households.",
            "Prior work by Smith (2020) and World Bank (2022a) surveyed floods during 2021 across 2000 households.",
        )
        require(
            emp_2000_fail["status"] == "FAIL"
            and emp_2000_fail["before_token_count"] == 1
            and emp_2000_fail["after_token_count"] == 1
            and emp_curated_fail["status"] == "FAIL"
            and any(f["code"] == "UNVERIFIED_NUMBER_IN_PROSE" for f in emp_curated_fail["findings"])
            and emp_prep_fail["status"] == "FAIL"
            and cite_date_ok["status"] == "PASS",
            f"PR56-7 empirical 1900-2099 vs citation/date year gating failed: strict={emp_2000_fail}, curated={emp_curated_fail}, cite={cite_date_ok}",
        )

        # (PR56-8) Structured Word OMML serialization (fractions, scripts, radicals, delimiters, func, nary, accents, matrices)
        omml_docx = root / "omml_structured.docx"
        make_docx(
            omml_docx,
            f'<w:p><w:r><w:t>1. Methods</w:t></w:r></w:p>'
            f'<w:p xmlns:m="{M_NS}"><w:r><w:t>The ratio is </w:t></w:r>'
            f'<m:oMath><m:f><m:fPr><m:type m:val="bar"/></m:fPr>'
            f'<m:num><m:r><m:t>1</m:t></m:r></m:num>'
            f'<m:den><m:r><m:t>2</m:t></m:r></m:den></m:f></m:oMath>'
            f'<w:r><w:t> and compound </w:t></w:r>'
            f'<m:oMath><m:f><m:num><m:r><m:t>a + b</m:t></m:r></m:num><m:den><m:r><m:t>c + d</m:t></m:r></m:den></m:f>'
            f'<m:r><w:t> = </w:t></m:r>'
            f'<m:acc><m:accPr><m:chr m:val="\u0305"/></m:accPr><m:e><m:sSubSup><m:e><m:r><m:t>p</m:t></m:r></m:e>'
            f'<m:sub><m:r><m:t>a</m:t></m:r></m:sub><m:sup><m:r><m:t>g</m:t></m:r></m:sup></m:sSubSup></m:e></m:acc>'
            f'<m:r><m:t> + </m:t></m:r>'
            f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg><m:r><m:t>9</m:t></m:r></m:deg><m:e><m:r><m:t>x</m:t></m:r></m:e></m:rad>'
            f'<m:r><m:t> + </m:t></m:r>'
            f'<m:nary><m:naryPr><m:chr m:val="∑"/></m:naryPr><m:sub><m:r><m:t>i=1</m:t></m:r></m:sub><m:sup><m:r><m:t>N</m:t></m:r></m:sup><m:e><m:r><m:t>x_i</m:t></m:r></m:e></m:nary>'
            f'</m:oMath><w:r><w:t>.</w:t></w:r></w:p>',
        )
        omml_blocks, omml_spine = load_or_build_spine(omml_docx)
        omml_text = " ".join(b["text"] for b in omml_blocks)
        omml_12_check = verify_curated_salience(
            after_text="The ratio is 12.",
            source_texts=extract_authoritative_spine_texts(omml_spine),
        )
        require(
            "The ratio is 1/2 and compound (a + b)/(c + d) = bar(p_a^g) + sqrt(x) + ∑_(i=1)^N x_i." in omml_text
            and "12" not in omml_text
            and omml_12_check["status"] == "FAIL"
            and any(f["code"] == "UNVERIFIED_NUMBER_IN_PROSE" for f in omml_12_check["findings"]),
            f"PR56-8 structured OMML serialization failed: text={omml_text!r}, check={omml_12_check}",
        )

        # Round-6 reviewer adversarial edge-case regressions:
        # (r6-a) Short H1 paper title containing keywords ('Empirical Evaluation', 'Models') does not poison role_stack
        title_kw_md, _ = extract_from_markdown(
            "# Empirical Evaluation of Flood Models\n\n"
            "## Abstract\n\nAcross 2000 respondents, uptake rose by 4.2%.\n\n"
            "## Introduction\n\nRQ1: Does risk communication shift uptake?\n\n"
            "## Data and Measures\n\nWe surveyed N = 2000 respondents across three basins.\n\n"
            "## Simulation Setup\n\nConfidence intervals use 2000 paired bootstrap resamples.\n\n"
            "## Results\n\n### Focal Contrasts\n\nAcross 2000 respondents, uptake rose by +4.2%.\n\n"
            "## Nomenclature\n\nSymbols and units.\n"
        )
        title_kw_spine = orig_build_spine(title_kw_md, "sha_title_kw")
        title_kw_roles = {s["heading"]: s["role"] for s in title_kw_spine["section_map"]}
        require(
            title_kw_roles.get("Data and Measures") == "methods"
            and title_kw_roles.get("Simulation Setup") == "methods"
            and title_kw_roles.get("Nomenclature") == "other"
            and len(title_kw_spine["methods_and_identification_locks"]) >= 2,
            f"r6-a short H1 title poisoned role_stack: roles={title_kw_roles}",
        )

        # (r6-b) Omission row specificity ('Urban Households' vs 'Rural Households'), multiplicity cap, 'p-value' generic token, and [T01] Table S1 non-alias
        hh_tbl = "Table 1. Subgroup shifts.\n| Subgroup | Shift | p |\n| Rural Households | +8.1% | 0.010 |\n| Urban Households | +3.2% | 0.042 |"
        require(
            verify_curated_salience(
                after_text="Table 1 shows overall shifts.",
                source_texts=[hh_tbl],
                before_text="Table 1 shows overall shifts and Urban Households rose by +8.1%.",
                declared_omitted_to_display=[{"value_or_entity": "Urban Households +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": hh_tbl},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows overall shifts.",
                source_texts=["Table 1. Shifts.\n| Subgroup | Shift |\n| Control | +8.1% |"],
                before_text="Control rose by +8.1% and Youth rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Control +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Control +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": "Table 1. Shifts.\n| Subgroup | Shift |\n| Control | +8.1% |"},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Urban Households rose by +3.2%.",
                source_texts=[hh_tbl],
                before_text="Table 1 shows Urban Households rose by +3.2% (p = 0.042).",
                declared_omitted_to_display=[{"value_or_entity": "Urban Households p-value 0.042", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": hh_tbl},
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Main text summary.",
                source_texts=["[T01] Table S1. Full breakdown.\nSubscale | Shift\nAvoidance | -4.5%"],
                before_text="Main text summary with Avoidance -4.5%.",
                declared_omitted_to_display=[{"value_or_entity": "Avoidance -4.5%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
            )["status"] == "FAIL",
            "r6-b omission specificity/multiplicity/p-value/[T01]->Table S1 checks failed",
        )

        # (r6-c) Parenthesized forbidden fact string '(a) pilot, N = 9999' + clean --state PASS + 'forbidden' terminology alias
        clean_state_file = root / "r6_clean_state.json"
        clean_state_file.write_text(
            json.dumps({
                "semantic_locks": [
                    {"id": "L1", "kind": "SEMANTIC", "canonical": "stated behavioral intention", "forbidden_variants": ["verified field adoption"]}
                ],
                "terminology": [
                    {"id": "T1", "preferred": "synthetic household", "forbidden": "LLM households"},
                ],
                "facts": [
                    {"id": "F1", "value": "N = 2000", "forbidden_strings": ["(a) pilot", "N = 9999"]},
                ],
            }),
            encoding="utf-8",
        )
        _, r6_state_spine = load_or_build_spine(emb_md, state_path=clean_state_file)
        require(
            verify_curated_salience(
                after_text="Sample reached 9999.",
                source_texts=extract_authoritative_spine_texts(r6_state_spine),
            )["status"] == "FAIL",
            "r6-c parenthesized forbidden string leaked 9999 into allowed_magnitudes",
        )
        r6_clean_pass = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows synthetic household responses reported stated behavioral intention while Rumination fell by -3.8% and Tension fell by -1.9%, bounding drift.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=r6_state_spine,
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=clean_state_file,
            verification_mode="curated_salience",
            mode="revise",
        )
        r6_forb_fail = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows LLM households fell by -3.8% in Rumination and -1.9% in Tension, bounding drift.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=r6_state_spine,
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=clean_state_file,
            verification_mode="curated_salience",
            mode="revise",
        )
        require(
            r6_clean_pass["status"] == "PASS"
            and r6_forb_fail["status"] == "FAIL"
            and "TERM001" in r6_forb_fail["blocking_prose_codes"],
            f"r6-c clean state PASS or string 'forbidden' TERM001 block failed: pass={r6_clean_pass}, fail={r6_forb_fail}",
        )

        # (r6-d) LaTeX appendix \setcounter + \renewcommand{\thetable}{S\arabic{table}} + nested \begin{subfigure}
        r6_tex = root / "r6_subfig_setcounter.tex"
        r6_tex.write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "\\section{Results}\n"
            "Table~\\ref{tab:main} and Table~\\ref{tab:supp} align with Figure~\\ref{fig:one} "
            "(panels~\\ref{fig:one_a} and~\\ref{fig:one_b}) and Figure~\\ref{fig:two} (-4.2\\%).\n"
            "\\begin{table}\\caption{Main results.}\\label{tab:main}\n"
            "\\begin{tabular}{lc}Group & Val \\\\ Elevations & -4.2\\% \\\\\\end{tabular}\\end{table}\n"
            "\\begin{figure}\n"
            "\\begin{subfigure}{0.45\\textwidth}\\caption{Panel A}\\label{fig:one_a}\\end{subfigure}\n"
            "\\begin{subfigure}{0.45\\textwidth}\\caption{Panel B}\\label{fig:one_b}\\end{subfigure}\n"
            "\\caption{First main figure.}\\label{fig:one}\n"
            "\\end{figure}\n"
            "\\begin{figure}\\caption{Second main figure.}\\label{fig:two}\\end{figure}\n"
            "\\appendix\n\\setcounter{table}{0}\n\\renewcommand{\\thetable}{S\\arabic{table}}\n"
            "\\begin{table}\\caption{Supp table.}\\label{tab:supp}\n"
            "\\begin{tabular}{lc}Group & Val \\\\ SuppRow & -1.1\\% \\\\\\end{tabular}\\end{table}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        r6_tblocks, r6_tspine = load_or_build_spine(r6_tex)
        _, r6_tmeta = build_scoped_context_envelope(r6_tblocks, r6_tspine, target_locator="Results")
        require(
            {"Table 1", "Table S1", "Figure 1", "Figure 2"} <= set(r6_tmeta["relevant_display_slices"].keys())
            and "(a) Panel A; (b) Panel B" in r6_tmeta["relevant_display_slices"]["Figure 1"],
            f"r6-d LaTeX appendix setcounter/renewcommand or subfigure failed: {r6_tmeta}",
        )

        # (r6-e) Word <w:styleLink> + <w:numPr> heading starting with year + OMML sign spacing & compound script base + empirical count edge cases
        r6_docx = root / "r6_stylelink_omml.docx"
        with zipfile.ZipFile(r6_docx, "w") as zf_r6:
            zf_r6.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="numbering" w:styleId="MyList"/>'
                '<w:style w:type="paragraph" w:styleId="H2Custom"><w:name w:val="Heading 2"/><w:pPr><w:numPr><w:ilvl w:val="1"/><w:numId w:val="2"/></w:numPr></w:pPr></w:style>'
                '</w:styles>',
            )
            zf_r6.writestr(
                "word/numbering.xml",
                f'<w:numbering xmlns:w="{W}">'
                '<w:abstractNum w:abstractNumId="0"><w:styleLink w:val="MyList"/>'
                '<w:lvl w:ilvl="0"><w:start w:val="4"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl>'
                '<w:lvl w:ilvl="1"><w:start w:val="2"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1.%2"/></w:lvl>'
                '</w:abstractNum>'
                '<w:abstractNum w:abstractNumId="1"><w:numStyleLink w:val="MyList"/></w:abstractNum>'
                '<w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num>'
                '</w:numbering>',
            )
            zf_r6.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}" xmlns:m="{M_NS}"><w:body>'
                '<w:p><w:pPr><w:pStyle w:val="H2Custom"/></w:pPr><w:r><w:t>2020 Flood Event Analysis</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Shift is</w:t></w:r><m:oMath><m:r><m:t>-3.8%</m:t></m:r></m:oMath>'
                '<w:r><w:t> and variance </w:t></w:r>'
                '<m:oMath><m:sSup><m:e><m:f><m:num><m:r><m:t>1</m:t></m:r></m:num><m:den><m:r><m:t>2</m:t></m:r></m:den></m:f></m:e><m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup></m:oMath></w:p>'
                '</w:body></w:document>',
            )
        r6_dblocks, _ = load_or_build_spine(r6_docx)
        r6_t42_blocks = [r6_dblocks[i]["text"] for i in locate_target_blocks(r6_dblocks, "4.2")]
        require(
            r6_t42_blocks[0] == "4.2 2020 Flood Event Analysis"
            and "Shift is -3.8% and variance (1/2)^2" in r6_t42_blocks[1]
            and any(t["sign"] == "-" and t["magnitude"] == "3.8%" for t in extract_numeric_tokens(r6_t42_blocks[1])),
            f"r6-e styleLink / year-heading / OMML sign-spacing / (1/2)^2 failed: {r6_t42_blocks}",
        )
        require(
            verify_strict_preservation("Participants (2000) completed the survey.", "Participants (2024) completed the survey.")["status"] == "FAIL"
            and verify_strict_preservation("Counts were (Treatment 2000, Control 2050).", "Counts were (Treatment 1999, Control 2099).")["status"] == "FAIL"
            and [(t["sign"], t["magnitude"]) for t in extract_numeric_tokens("Discharge reached 2150 (Range 1920\u20132450).")]
            == [(None, "2150"), (None, "1920"), (None, "2450")],
            "r6-e empirical count / range en-dash preservation failed",
        )

        # Round-7 DeepInvestigator pre-commit review regressions (P1-1..P1-4, P2-1..P2-3):
        # [P1-1] Empirical ranges (Range / 95% CI / ranged from / between / units) and group/unit counts in 1900-2099
        for p11_before, p11_after in [
            ("Discharge reached 2150 (Range 1980–2050).", "Discharge reached 2150 (Range 1990–2090)."),
            ("Mean count was 2010 (95% CI: 1980–2040).", "Mean count was 2010 (95% CI: 1990–2030)."),
            ("Mean count was 2010 (95% CI [1980–2040]).", "Mean count was 2010 (95% CI [1990–2030])."),
            ("Mean count was 2010 (95% CI from 1980–2040).", "Mean count was 2010 (95% CI from 1990–2030)."),
            ("Peak discharge was between 1980–2050.", "Peak discharge was between 1990–2090."),
            ("Across all seasons, peak discharge was between 1980–2050.", "Across all seasons, peak discharge was between 1990–2090."),
            ("Across all seasons, peak discharge was approximately between 1980–2050.", "Across all seasons, peak discharge was approximately between 1990–2090."),
            ("In our survey, mean count was between 1980–2040.", "In our survey, mean count was between 1990–2030."),
            ("In our survey, mean count was roughly between 1980–2040.", "In our survey, mean count was roughly between 1990–2030."),
            ("In the panel, discharge fell between 1980–2050.", "In the panel, discharge fell between 1990–2090."),
            ("In the panel, discharge remained between 1980–2050.", "In the panel, discharge remained between 1990–2090."),
            ("Peak discharge was (in cfs) between 1980–2050.", "Peak discharge was (in cfs) between 1990–2090."),
            ("Peak discharge was between 1980–2050 seasons.", "Peak discharge was between 1990–2090 seasons."),
            ("Values were spanning 1980–2050.", "Values were spanning 1990–2090."),
            ("Discharge fell between 1980–2050 m3/s.", "Discharge fell between 1990–2090 m3/s."),
            ("Counts were in the 1980–2050 range.", "Counts were in the 1990–2090 range."),
            ("Homeowners (2000) and Renters (1950) completed the survey.", "Homeowners (2099) and Renters (1901) completed the survey."),
            ("Counts were (Homeowners 2000; Renters 1950).", "Counts were (Homeowners 2099; Renters 1901)."),
            ("Counts were (Smith, 2020; Homeowners 2000).", "Counts as Smith (2020) noted were (Homeowners 2099)."),
            ("Accuracy held in 2000 prompts.", "Accuracy held in 2024 prompts."),
            ("Accuracy held in 2000 of the 5000 prompts.", "Accuracy held in 2024 of the 5000 prompts."),
            ("Flooding occurred in 2000 grid cells.", "Flooding occurred in 2050 grid cells."),
            ("Discharge ranged from 1980–2050.", "Discharge ranged from 1990–2090."),
            ("Mean count was 2010 (95% CI in 1980–2040).", "Mean count was 2010 (95% CI in 1990–2030)."),
            ("The 95% CI was in 1980–2040.", "The 95% CI was in 1990–2030."),
            ("The IQR remained in 1980–2040.", "The IQR remained in 1990–2030."),
            ("The confidence interval lay over 1980–2040.", "The confidence interval lay over 1990–2030."),
            ("The range was over 1980–2040.", "The range was over 1990–2030."),
            ("Across all seasons, peak discharge fell sharply between 1980–2050.", "Across all seasons, peak discharge fell sharply between 1990–2090."),
            ("Peak discharge was anywhere between 1980–2050.", "Peak discharge was anywhere between 1990–2090."),
            ("Discharge dropped substantially from 1980–2050.", "Discharge dropped substantially from 1990–2090."),
            ("Median count was 2010 [1980–2040].", "Median count was 2010 [1990–2030]."),
            ("Median count was 2010 [1980\u20122040].", "Median count was 2010 [1990\u20122030]."),
            ("Median score was 13 [10–16].", "Median score was 13 [11–17]."),
            ("Median score was 13 [10, 16].", "Median score was 13 [11, 17]."),
            ("Median score was 13 [10-16].", "Median score was 13 [11-17]."),
            ("Counts: in 1980–2040.", "Counts: in 1990–2030."),
            ("Values: in 1980–2040.", "Values: in 1990–2030."),
            ("Scores: in 1980–2040.", "Scores: in 1990–2030."),
            ("Estimates: in 1980–2040.", "Estimates: in 1990–2030."),
            ("Mean = in 1980–2040.", "Mean = in 1990–2030."),
        ]:
            p11_res = verify_strict_preservation(p11_before, p11_after)
            require(
                p11_res["status"] == "FAIL",
                f"P1-1 failed to flag empirical 1900-2099 / bracket-interval drift {p11_before!r} -> {p11_after!r}: {p11_res}",
            )
        require(
            verify_curated_salience(
                after_text="Median count was 2010 [1999–2099].",
                source_texts=["Median count was 2010 [1980–2040]."],
            )["status"] == "FAIL",
            "P1-1 curated_salience failed to reject hallucinated [1999–2099] empirical bracket interval",
        )
        for p11_cite_b, p11_cite_a in [
            (
                "Jones (2020) and Williams (2019) analyzed floods over 2015–2018 (Smith, 2020; World Bank, 2022) across 2000 homeowners.",
                "Prior work (Jones, 2020; Williams, 2019; Smith, 2020; World Bank, 2022) examined floods during the 2015–2018 period across 2000 homeowners.",
            ),
            (
                "Smith (2020: pp. 12\u201215) and prior syntheses (Jones, 2015\u20122018) used a 1\u20125 scale and 0\u20127-point items across 2000 homeowners.",
                "Prior syntheses used Likert items across 2000 homeowners.",
            ),
            (
                "Coverage was from years 1980–2050 across 2000 homeowners.",
                "During 1980–2050, coverage held across 2000 homeowners.",
            ),
            (
                "When variance stabilized, in 2015–2018 floods worsened across 2000 homeowners.",
                "When variance stabilized, during 2015–2018 floods worsened across 2000 homeowners.",
            ),
            (
                "Floods increased during 2015–2018.",
                "During 2015–2018, floods increased.",
            ),
            (
                "Coverage held in 2015–2018.",
                "In 2015–2018, coverage held.",
            ),
            (
                "Floods increased over 1980–2020.",
                "During 1980–2020, floods increased.",
            ),
            (
                "Coverage remained throughout 1990–2010.",
                "Throughout 1990–2010, coverage remained.",
            ),
            (
                "Table 1: Floods increased during 2015–2018. Results: Coverage held in 2015–2018. Mean supply held in 2015–2018.",
                "Table 1: During 2015–2018, floods increased. Results: In 2015–2018, coverage held. In 2015–2018, mean supply held.",
            ),
            (
                "Section 4.2: In 2015–2018, floods held. Fig. 1: In 2015–2018, risk held. Eq. (1): In 2015–2018, flow held. Exp. 1: In 2015–2018, uptake held.",
                "Section 4.2: Floods held in 2015–2018. Fig. 1: Risk held in 2015–2018. Eq. (1): Flow held in 2015–2018. Exp. 1: Uptake held in 2015–2018.",
            ),
            (
                "Models 1–2: In 2015–2018, floods held. Tables 1–2: In 2015–2018, risk held. Figures 1–2: In 2015–2018, flow held. Baseline pattern: In 2015–2018, uptake held.",
                "Models 1–2: Floods held in 2015–2018. Tables 1–2: Risk held in 2015–2018. Figures 1–2: Flow held in 2015–2018. Baseline pattern: Uptake held in 2015–2018.",
            ),
            (
                "Models: In 2015–2018, floods rose. Sections: In 2015–2018, risk rose. Baseline pattern: In 2015–2018, flow rose.",
                "Models: Floods rose in 2015–2018. Sections: Risk rose in 2015–2018. Baseline pattern: Flow rose in 2015–2018.",
            ),
            (
                "Counts: during 2015–2018, floods rose. Values: throughout 2015–2018, risk held. Scores: across historical 1980–2020, flow held.",
                "Counts: floods rose during 2015–2018. Values: risk held throughout 2015–2018. Scores: flow held in historical 1980–2020.",
            ),
            (
                "Prior studies [1] and syntheses [1, 2] align with benchmarks [12–15], [1\u20123], and 12% [1–3] in Table 2 [1–3], Section 1.2 [1–3], and Fig. 1.2 [1–3].",
                "Prior studies and syntheses align with benchmarks and 12% in Table 2, Section 1.2, and Fig. 1.2.",
            ),
            (
                "See Fig 2 [1–3], Tab 2 [1–3], Sec 2 [1–3], and Eq 2 [1–3].",
                "See Fig 2, Tab 2, Sec 2, and Eq 2.",
            ),
            (
                "Effect was –2 [1–3], delta was -2 [1–3], and pages 1–2 [1–3] or 1\u20122 [1–3] or 1-2 [1–3] matched.",
                "Effect was -2, delta was -2, and pages 1–2 or 1\u20122 or 1-2 matched.",
            ),
            (
                "Adaptation varies (see Smith, 2020, on flood policies).",
                "Adaptation varies, as Smith (2020) showed for flood policies.",
            ),
            (
                "Prior work (Jones, 2020; for urban households, see Williams, 2019) studied floods.",
                "Jones (2020) and Williams (2019) studied floods in urban households.",
            ),
        ]:
            p11_cite_ok = verify_strict_preservation(p11_cite_b, p11_cite_a, check_meaning=False)
            require(p11_cite_ok["status"] == "PASS", f"P1-1 falsely flagged real author/IEEE citations or calendar range: {p11_cite_ok}")
        require(
            verify_curated_salience(
                after_text="During 2015–2018, floods increased by +4.2% while in 2015–2018 coverage held.",
                source_texts=["Table 1: Floods +4.2%."],
                before_text="Floods increased by +4.2% during 2015–2018 while coverage held in 2015–2018.",
            )["status"] == "PASS",
            "P1-1 curated_salience falsely flagged fronted vs post-verb calendar year range",
        )
        require(
            "2015" not in _bce_mod.strip_citation_and_calendar_years("Models 1–2: In 2015–2018, floods rose.")
            and "2018" not in _bce_mod.strip_citation_and_calendar_years("Models 1–2: In 2015–2018, floods rose."),
            "P1-1 2A failed to strip calendar year range after 'Models 1–2:'",
        )
        p11_dep_md, _ = extract_from_markdown(
            "# Study\n## 4. Results\n### 4.2 Counts\n"
            "Mean count was 2010, with 95% CI: 1980–2040, and median was 2005 [1975\u20122035]. "
            "Homeowners (2000) answered 1500 out of 5000 and 25 out of 80. "
            "Homeowners [1,750], Range: 2,750, 25 out of 12,500, and 15,000 out of 50,000 (Renters: 12,500) matched.\n"
            "## 5. Discussion\n"
            "The 2010 estimate, with 95% CI: 1980–2040, and 2005 [1975\u20122035] among Homeowners (2000) across 1500 of the 5000 and 25 out of 80 bound inference. "
            "Homeowners [1,750], Range: 2,750, 25 out of 12,500, and 15,000 out of 50,000 (Renters: 12,500) held (1, 2, 12, 50, 500, 750).\n"
        )
        load_or_build_spine.__globals__["annotate_manuscript_blocks"](p11_dep_md)
        p11_deps = load_or_build_spine.__globals__["compute_downstream_dependencies"](
            p11_dep_md, locate_target_blocks(p11_dep_md, "4.2")
        )
        p11_dep_items = {d["item"] for d in p11_deps}
        require(
            {"2010", "1980", "2040", "2005", "1975", "2035", "2000", "1500", "5000", "25", "80", "1,750", "2,750", "12,500", "15,000", "50,000"} <= p11_dep_items
            and "95%" not in p11_dep_items
            and not ({"1", "2", "12", "50", "500", "750"} & p11_dep_items),
            f"P1-1 downstream_empirical_dependencies missed CI/bracket endpoints or emitted thousands-comma phantom tokens: {p11_dep_items}",
        )
        p11_exact_2c_nums, _ = _bce_mod._extract_entities_and_numbers(
            "Homeowners [1,500], Range: 1,500, 25 out of 12,500, and 15,000 out of 50,000."
        )
        require(
            set(p11_exact_2c_nums.keys()) == {"1500", "25", "12500", "15000", "50000"},
            f"P1-1 2C _extract_entities_and_numbers emitted phantom thousands-comma tokens: {p11_exact_2c_nums}",
        )

        # [P1-2] LaTeX \caption*, \appendix + \thesection / [A-Z] prefixes, sequential equation counters, and \ref*
        p12_tex = root / "p12_latex_starred_appendix.tex"
        p12_tex.write_text(
            "\\documentclass{article}\n"
            "\\renewcommand{\\thetable}{\\thesection\\arabic{table}}\n"
            "\\renewcommand{\\thefigure}{\\thesection\\arabic{figure}}\n"
            "\\renewcommand{\\theequation}{\\thesection\\arabic{equation}}\n"
            "\\begin{document}\n"
            "\\section{Methods}\n"
            "\\begin{equation}y = x + 1\\label{eq:main}\\end{equation}\n"
            "\\section{Results}\n"
            "Main \\eqref*{eq:main}, Figure~\\ref*{fig:main} (panel~\\ref*{fig:main_a}), and Table~\\ref*{tab:main} (-4.2\\%) align with Appendix \\eqref*{eq:appA}, "
            "\\cref*{eq:appB}, Table~\\ref*{tab:appB}, and \\autoref*{fig:appB}.\n"
            "\\begin{figure}\\begin{subfigure}{0.4\\textwidth}\\includegraphics{banner.pdf}\\end{subfigure}\\caption*{Unnumbered decorative overview.}\\end{figure}\n"
            "\\begin{figure}\\begin{subfigure}{0.2\\textwidth}\\includegraphics{legend.pdf}\\end{subfigure}"
            "\\begin{subfigure}{0.6\\textwidth}\\caption{Main Panel A}\\label{fig:main_a}\\end{subfigure}"
            "\\caption{Numbered main figure.}\\label{fig:main}\\end{figure}\n"
            "\\begin{table}\\caption*{Unnumbered methodological note table.}\\begin{tabular}{lc}K & V\\\\X & 1.0\\\\\\end{tabular}\\end{table}\n"
            "\\begin{longtable}{lc}\\caption*{Unnumbered longtable note.}\\\\K & V\\\\Y & 2.0\\\\\\end{longtable}\n"
            "\\begin{table}\\caption{Numbered main table.}\\label{tab:main}\\begin{tabular}{lc}G & S\\\\Elevations & -4.2\\%\\\\\\end{tabular}\\end{table}\n"
            "\\appendix\n"
            "\\section{First Appendix}\n"
            "\\begin{equation}z = a + 2\\label{eq:appA}\\end{equation}\n"
            "\\section{Second Appendix}\n"
            "\\setcounter{table}{0}\\setcounter{figure}{0}\\setcounter{equation}{0}\n"
            "\\begin{equation}w = b + 3\\label{eq:appB}\\end{equation}\n"
            "\\begin{table}\\caption{Second appendix table.}\\label{tab:appB}\\caption*{Source: survey.}\n"
            "\\begin{tabular}{lc}G & S\\\\AppRow & -1.5\\%\\\\\\end{tabular}\\end{table}\n"
            "\\begin{figure}\n"
            "\\begin{subfigure}{0.4\\textwidth}\\caption*{Unnumbered legend}\\end{subfigure}\n"
            "\\begin{subfigure}{0.4\\textwidth}\\caption{Panel A}\\label{fig:appB_a}\\end{subfigure}\n"
            "\\caption{Second appendix figure.}\\label{fig:appB}\n"
            "\\end{figure}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        p12_blocks, p12_spine = load_or_build_spine(p12_tex)
        _, p12_meta = build_scoped_context_envelope(p12_blocks, p12_spine, target_locator="Results")
        require(
            {"Equation (1)", "Figure 1", "Table 1", "Equation (A1)", "Equation (B1)", "Table B1", "Figure B1"}
            <= set(p12_meta["relevant_display_slices"].keys())
            and "(a) Main Panel A" in p12_meta["relevant_display_slices"]["Figure 1"]
            and "Elevations | -4.2%" in p12_meta["relevant_display_slices"]["Table 1"]
            and "AppRow | -1.5%" in p12_meta["relevant_display_slices"]["Table B1"]
            and "(a) Panel A" in p12_meta["relevant_display_slices"]["Figure B1"]
            and not any("Table 1: Unnumbered" in b["text"] for b in p12_blocks),
            f"P1-2 LaTeX \\caption* / \\thesection B1 / eq:app / \\ref* failed: {p12_meta['relevant_display_slices']}",
        )

        # [P1-3] classify_section_role preserves parent roles across nested subsections
        p13_md, _ = extract_from_markdown(
            "# Study Title\n\n"
            "## Introduction\n\n### Prior Survey Methods\n\nRQ1: Does framing shift uptake?\n\n"
            "## Methods\n\n### Background Covariates\n\nWe controlled for N = 2000 household covariates.\n\n"
            "### Preliminary Validation Results\n\nBootstrap used 2000 resamples.\n\n"
            "## Results\n\n### 4.2 Comparison of Baseline Methods\n\nUptake rose by +4.2%.\n\n"
            "### B. Limitations\n\nStated intention does not establish field adoption.\n\n"
            "## Discussion\n\n### Implications for Survey Methods\n\nPolicy design implications.\n\n"
            "### 5.3 Caveats and Threats to Validity\n\nCross-sectional scope limits causal inference.\n\n"
            "### 5.4 Policy Implications and Conclusions\n\nConcluding synthesis.\n\n"
            "## Supplementary Information\n\n### Additional Results\n\nTable S1 reports -1.9% robustness.\n"
        )
        p13_spine = orig_build_spine(p13_md, "sha_p13")
        p13_roles = {s["heading"]: s["role"] for s in p13_spine["section_map"]}
        require(
            p13_roles.get("Prior Survey Methods") == "introduction"
            and p13_roles.get("Background Covariates") == "methods"
            and p13_roles.get("Preliminary Validation Results") == "methods"
            and p13_roles.get("4.2 Comparison of Baseline Methods") == "results"
            and p13_roles.get("B. Limitations") == "limitations"
            and p13_roles.get("Implications for Survey Methods") == "discussion"
            and p13_roles.get("5.3 Caveats and Threats to Validity") == "limitations"
            and p13_roles.get("5.4 Policy Implications and Conclusions") == "conclusion"
            and p13_roles.get("Additional Results") == "supplement"
            and classify_section_role("### Limitations", "results") == "limitations"
            and classify_section_role("Tables", "introduction") == "introduction"
            and classify_section_role("Figure 1: Simulation Model", "displays") == "displays"
            and any("Table S1" in a for a in p13_spine["supplement_evidence_anchors"]),
            f"P1-3 nested role_stack preservation failed: roles={p13_roles}, supp={p13_spine['supplement_evidence_anchors']}",
        )

        # [P1-4] Numbered analytical entities (Model 1/99, Wave 2, Experiment 3, Group 1, Cohort 2) + multi-display smuggling, chimera, & multiplicity
        p14_tbl1 = "Table 1. Model shifts.\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Rural Renters | -3.8% |\n| Wave 2 | Homeowners | +1.9% |"
        p14_tbl_suburban = "Table 1. Model shifts.\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Suburban Owners | -3.8% |"
        p14_cohort_tbl = "Table 1. Cohort shifts.\n| Cohort |Shift|\n| Cohort 1 | +8.1% |\n| Group 2 | -3.8% |"
        p14_fig1 = "Figure 1. Trajectory plot for Model 1 across post-flood seasons."
        p14_fig2 = "Figure 2. Unrelated hydrological basin map."
        p14_fig_ho = "Figure 3. Survey map of Rural Renters."
        p14_exp_tbl = "Table 1 (Experiment 3).\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Renters | -2.1% |"
        require(
            verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1],
                before_text="Table 1 shows Model 2 fell by -3.8% and Model 1 rose by +8.1%.",
                declared_omitted_to_display=[{"value_or_entity": "Model 99 +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1],
                before_text="Table 1 shows Model 2 fell by -3.8% and Model 1 Urban Homeowners rose by +8.1%.",
                declared_omitted_to_display=[{"value_or_entity": "Model 2 Urban Homeowners +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1],
                before_text="Table 1 shows Model 2 fell by -3.8% and Model 1 Urban Homeowners rose by +8.1%.",
                declared_omitted_to_display=[{"value_or_entity": "Model 1 Rural Renters +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See displays.",
                source_texts=[p14_tbl_suburban, p14_fig_ho],
                before_text="Model 1 Urban Homeowners rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Rural Renters +8.1%", "display_ref": "Table 1 and Figure 3", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl_suburban, "Figure 3": p14_fig_ho},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Cohort 1 fell by -3.8%.",
                source_texts=[p14_cohort_tbl],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Group 2 fell by -3.8% while routine cohorts matched the index (Table 1).",
                source_texts=[p14_cohort_tbl],
                before_text="Table 1 shows Group 2 fell by -3.8% and Cohort 1 matched the index.",
                declared_omitted_to_display=[{"value_or_entity": "Cohort 1", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": p14_cohort_tbl},
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1],
                before_text="Table 1 shows Model 2 fell by -3.8% and Model 1 rose by +8.1% and Wave 2 rose by +1.9%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Wave 2 +1.9%", "display_ref": "Table 1", "rationale_tier": "secondary_wave_or_cell"},
                ],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1, p14_fig2],
                before_text="Table 1 shows Model 2 fell by -3.8% and Model 1 rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 +8.1%", "display_ref": "Table 1 and Figure 2", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl1, "Figure 2": p14_fig2},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See displays.",
                source_texts=["Table 1. Shifts.\n| Subgroup | Shift |\n| Homeowners | +8.1% |", p14_fig_ho],
                before_text="Rural Renters rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Rural Renters +8.1%", "display_ref": "Table 1 and Figure 3", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": "Table 1. Shifts.\n| Subgroup | Shift |\n| Homeowners | +8.1% |", "Figure 3": p14_fig_ho},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=[p14_exp_tbl],
                before_text="In Experiment 3, Urban Homeowners rose by +8.1% and Renters fell by -2.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Experiment 3 Urban Homeowners +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Exp. 3 Renters -2.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_exp_tbl},
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1, p14_fig1],
                before_text="Model 2 fell by -3.8%, Model 1 rose by +8.1%, and replicate rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Model 1 +8.1%", "display_ref": "Table 1 and Figure 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl1, "Figure 1": p14_fig1},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=["Table 1. Shifts (benchmark +5.0%).\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Rural Renters | -3.8% |"],
                before_text="Benchmark was +5.0%.",
                declared_omitted_to_display=[{"value_or_entity": "Model 1 Rural Renters +5.0%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": "Table 1. Shifts (benchmark +5.0%).\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Rural Renters | -3.8% |"},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=["Table 1. Shifts.\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Suburban Owners | +8.1% |"],
                before_text="Model 1 rose by +8.1% and replicate rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Urban Homeowners +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Model 1 Urban Homeowners +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": "Table 1. Shifts.\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Suburban Owners | +8.1% |"},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=[p14_tbl1],
                before_text="Model 1 Urban Homeowners rose by +8.1%.",
                declared_omitted_to_display=[{"value_or_entity": "Model 1 Urban Homeowners decreased by 8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=[p14_tbl1],
                before_text="Model 1 Urban Homeowners rose by +8.1%.",
                declared_omitted_to_display=[{"value_or_entity": "Model 1 Urban Homeowners increased by 8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Model 1 fell by -3.8% and Model 2 rose by +8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 1 fell by -3.8%, Model 2 rose by +8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 1 decreased by 3.8% and Model 2 increased by 8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 2 fell by -3.8% and Model 1 rose by +8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="H1 fell by -3.8% and H2 rose by +8.1%.",
                source_texts=["Table 1. Hypotheses.\n| Hypothesis | Shift |\n| H1 | +8.1% |\n| H2 | -3.8% |"],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="After lag h1, H2 fell by -3.8%.",
                source_texts=["Table 1. Hypotheses.\n| Hypothesis | Shift |\n| H1 | +8.1% |\n| H2 | -3.8% |"],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Exp. 1 rose by +8.1% and Exp. 2 fell by -3.8%.",
                source_texts=["Table 1. Studies.\n| Study | Shift |\n| Experiment 1 | +8.1% |\n| Experiment 2 | -3.8% |"],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Exp. 1 fell by -3.8% and Exp. 2 rose by +8.1%.",
                source_texts=["Table 1. Studies.\n| Study | Shift |\n| Experiment 1 | +8.1% |\n| Experiment 2 | -3.8% |"],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Experiment 1 fell by -3.8% and Experiment 2 rose by +8.1%.",
                source_texts=["Table 1. Studies.\n| Study | Shift |\n| Exp. 1 | +8.1% |\n| Exp. 2 | -3.8% |"],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=["Table 1. Shifts (benchmark +8.1%).\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Suburban Owners | -3.8% |"],
                before_text="Model 1 rose by +8.1% and replicate rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Urban Homeowners +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Model 1 Urban Homeowners +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": "Table 1. Shifts (benchmark +8.1%).\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Suburban Owners | -3.8% |"},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl_suburban, p14_fig_ho],
                before_text="Table 1 shows Model 2 fell by -3.8% and routine groups matched.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Rural Renters", "display_ref": "Table 1 and Figure 3", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl_suburban, "Figure 3": p14_fig_ho},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1],
                before_text="Table 1 shows Model 2 fell by -3.8% and routine groups matched.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Rural Renters", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 2 fell by -3.8%.",
                source_texts=[p14_tbl1],
                before_text="Table 1 shows Model 2 fell by -3.8% and Model 1 Urban Homeowners matched.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Urban Homeowners", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Model 1 shrank by 3.8% and Model 2 gained 8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="For Model 1, uptake fell by -3.8% and for Model 2, uptake rose by +8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Shifts diverged (Model 1: -3.8%, Model 2: +8.1%) across cohorts.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Shifts diverged (Exp. 1: -3.8%, Exp. 2: +8.1%) across cohorts.",
                source_texts=["Table 1. Studies.\n| Study | Shift |\n| Experiment 1 | +8.1% |\n| Experiment 2 | -3.8% |"],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Shifts diverged (Model 1: +8.1%, Model 2: -3.8%) across cohorts.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Table 1 shows Model 1 rose by +8.1%.",
                source_texts=["Table 1. Shifts (Note: excludes Model 99).\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Rural Renters | -3.8% |"],
                before_text="Table 1 shows Model 1 rose by +8.1% and routine groups matched.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 99 Rural Renters", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": "Table 1. Shifts (Note: excludes Model 99).\n| Specification | Subgroup | Shift |\n| Model 1 | Urban Homeowners | +8.1% |\n| Model 2 | Rural Renters | -3.8% |"},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="At lag h1, see Table 1.",
                source_texts=["Table 1.\n| H | S |\n| H1 | +8.1% |"],
                before_text="H1 rose by +8.1%.",
                declared_omitted_to_display=[{"value_or_entity": "H1 +8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                downstream_dependencies=[{"item": "H1", "kind": "named_subgroup_or_entity", "downstream_locations": [{"block_id": "P09", "section_role": "discussion"}]}],
                available_displays={"Table 1": "Table 1.\n| H | S |\n| H1 | +8.1% |"},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Exp. 1 rose by +8.1%.",
                source_texts=["Table 1.\n| S | V |\n| Experiment 1 | +8.1% |"],
                before_text="Experiment 1 rose by +8.1%.",
                downstream_dependencies=[{"item": "Experiment 1", "kind": "named_subgroup_or_entity", "downstream_locations": [{"block_id": "P09", "section_role": "discussion"}]}],
                available_displays={"Table 1": "Table 1.\n| S | V |\n| Experiment 1 | +8.1% |"},
            )["status"] == "PASS",
            "P1-4 numbered analytical entity / multi-display smuggling / chimera / per-display multiplicity checks failed",
        )
        p14_m99_tbl = (
            "Table 1. Shifts (Note: excludes Model 99; benchmark +5.0%).\n"
            "| Specification | Subgroup | Shift |\n"
            "| Model 1 | Urban Homeowners | +8.1% |\n"
            "| Model 2 | Rural Renters | -3.8% |\n"
            "| Wave 2 | Homeowners | +1.9% |\n"
            "| Total | All | +2.1% |"
        )
        require(
            verify_curated_salience(
                after_text="Model 1 lost 3.8% and Model 2 grew by 8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 1 shrunk by 3.8% and Model 2 had risen by 8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 2 lost 3.8% and Model 1 grew by 8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and all(
                verify_curated_salience(after_text=f"Model 1 {nf} 8.1%.", source_texts=[p14_tbl1])["status"] == "FAIL"
                and verify_curated_salience(after_text=f"Model 2 {nf} 3.8%.", source_texts=[p14_tbl1])["status"] == "PASS"
                and verify_curated_salience(
                    after_text="See Table 1.",
                    source_texts=[p14_tbl1],
                    before_text="Model 2 Rural Renters fell by -3.8%.",
                    declared_omitted_to_display=[
                        {"value_or_entity": f"Model 2 Rural Renters {nf} 3.8%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    ],
                    available_displays={"Table 1": p14_tbl1},
                )["status"] == "PASS"
                and verify_curated_salience(
                    after_text="See Table 1.",
                    source_texts=[p14_tbl1],
                    before_text="Model 1 Urban Homeowners rose by +8.1%.",
                    declared_omitted_to_display=[
                        {"value_or_entity": f"Model 1 Urban Homeowners {nf} 8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    ],
                    available_displays={"Table 1": p14_tbl1},
                )["status"] == "FAIL"
                for nf in ("lost", "lose", "loses", "losing", "shrunk")
            )
            and all(
                verify_curated_salience(after_text=f"Model 2 {pf} 3.8%.", source_texts=[p14_tbl1])["status"] == "FAIL"
                and verify_curated_salience(after_text=f"Model 1 {pf} 8.1%.", source_texts=[p14_tbl1])["status"] == "PASS"
                and verify_curated_salience(
                    after_text="See Table 1.",
                    source_texts=[p14_tbl1],
                    before_text="Model 1 Urban Homeowners rose by +8.1%.",
                    declared_omitted_to_display=[
                        {"value_or_entity": f"Model 1 Urban Homeowners {pf} 8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    ],
                    available_displays={"Table 1": p14_tbl1},
                )["status"] == "PASS"
                and verify_curated_salience(
                    after_text="See Table 1.",
                    source_texts=[p14_tbl1],
                    before_text="Model 2 Rural Renters fell by -3.8%.",
                    declared_omitted_to_display=[
                        {"value_or_entity": f"Model 2 Rural Renters {pf} 3.8%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    ],
                    available_displays={"Table 1": p14_tbl1},
                )["status"] == "FAIL"
                for pf in ("grew", "grow", "grows", "growing", "grown", "growth", "risen")
            )
            and verify_strict_preservation("Rumination changed by -3.8%.", "Rumination lost 3.8%.")["status"] == "PASS"
            and verify_strict_preservation("Rumination changed by -3.8%.", "Rumination was losing 3.8%.")["status"] == "PASS"
            and verify_strict_preservation("Rumination changed by -3.8%.", "Rumination shrunk by 3.8%.")["status"] == "PASS"
            and verify_strict_preservation("Rumination changed by -3.8%.", "Rumination grew by 3.8%.")["status"] == "FAIL"
            and verify_strict_preservation("Rumination changed by -3.8%.", "Rumination was growing by 3.8%.")["status"] == "FAIL"
            and verify_strict_preservation("Rumination changed by -3.8%.", "Rumination had risen by 3.8%.")["status"] == "FAIL"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=[p14_tbl1],
                before_text="Model 1 Urban Homeowners rose by +8.1% and Model 2 Rural Renters fell by -3.8%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Urban Homeowners grew by 8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Model 2 Rural Renters lost 3.8%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="See Table 1.",
                source_texts=[p14_tbl1],
                before_text="Model 1 Urban Homeowners rose by +8.1%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 1 Urban Homeowners lost 8.1%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_tbl1},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="For Urban Homeowners in Model 1, uptake fell by -3.8% and for Rural Renters in Model 2, uptake rose by +8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="For Urban Homeowners in Model 1, uptake rose by +8.1% and for Rural Renters in Model 2, uptake fell by -3.8%.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Model 1 [-3.8%] and Model 2 [+8.1%].",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 1 [+8.1%] and Model 2 [-3.8%].",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Model 1 Urban Homeowners: -3.8% and Model 2 Rural Renters: +8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 1 Urban Homeowners: +8.1% and Model 2 Rural Renters: -3.8%.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="-3.8% for Model 1 and +8.1% for Model 2.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="+8.1% for Model 1 and -3.8% for Model 2.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="-3.8% in Model 1, +8.1% in Model 2.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="+8.1% in Model 1, -3.8% in Model 2.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Model 1 at -3.8% and Model 2 at +8.1%.",
                source_texts=[p14_tbl1],
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Model 1 at +8.1% and Model 2 at -3.8%.",
                source_texts=[p14_tbl1],
            )["status"] == "PASS"
            and verify_curated_salience(
                after_text="Table 1 shows Model 1 rose by +8.1%.",
                source_texts=[p14_m99_tbl],
                before_text="Table 1 shows Model 1 rose by +8.1% and Wave 2 rose by +1.9%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 99 +1.9%", "display_ref": "Table 1", "rationale_tier": "secondary_wave_or_cell"},
                ],
                available_displays={"Table 1": p14_m99_tbl},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 1 rose by +8.1%.",
                source_texts=[p14_m99_tbl],
                before_text="Table 1 shows Model 1 rose by +8.1% and benchmark was +5.0%.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 99 +5.0%", "display_ref": "Table 1", "rationale_tier": "other_display_archived"},
                ],
                available_displays={"Table 1": p14_m99_tbl},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 1 rose by +8.1%.",
                source_texts=[p14_m99_tbl],
                before_text="Table 1 shows Model 1 rose by +8.1% and routine models matched.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 99", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_m99_tbl},
            )["status"] == "FAIL"
            and verify_curated_salience(
                after_text="Table 1 shows Model 1 rose by +8.1%.",
                source_texts=[p14_m99_tbl],
                before_text="Table 1 shows Model 1 rose by +8.1% and routine groups matched.",
                declared_omitted_to_display=[
                    {"value_or_entity": "Model 99 Homeowners", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                available_displays={"Table 1": p14_m99_tbl},
            )["status"] == "FAIL",
            "P1-4 1A/1B/1D polarity verbs, 4-token fronted clause, peer-split patterns, and Model 99 peer_rows checks failed",
        )

        # [P2-1] sole_h1_title_id preserved with .docx footnotes, multi-section trailing # Appendix, and LaTeX \appendix \section{...}
        p21_docx = root / "p21_footnotes_h1.docx"
        with zipfile.ZipFile(p21_docx, "w") as zf_p21:
            zf_p21.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:r><w:t>Empirical Evaluation of Flood Models</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:outlineLvl w:val="1"/></w:pPr><w:r><w:t>Data and Measures</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>We surveyed N = 2000 homeowners.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:outlineLvl w:val="1"/></w:pPr><w:r><w:t>Discussion</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Policy synthesis.</w:t></w:r></w:p>'
                '</w:body></w:document>',
            )
            zf_p21.writestr(
                "word/footnotes.xml",
                f'<w:footnotes xmlns:w="{W}"><w:footnote w:id="1"><w:p><w:r><w:t>Table S1 reports -1.9% check.</w:t></w:r></w:p></w:footnote></w:footnotes>',
            )
        _, p21_dspine = load_or_build_spine(p21_docx)
        p21_droles = {s["heading"]: s["role"] for s in p21_dspine["section_map"]}
        p21_app_md, _ = extract_from_markdown(
            "# Empirical Evaluation of Flood Models\n\n"
            "## Data and Measures\n\nWe surveyed N = 2000 homeowners.\n\n"
            "## Results\n\nUptake rose by +4.2%.\n\n"
            "## References\n\nSmith (2020).\n\n"
            "# Appendix A\n\nTable A1 reports -1.9%.\n\n"
            "# B. Survey Instruments\n\nTable B1 reports -0.8%.\n\n"
            "# C. Questionnaire Protocol\n\nTable C1 reports -0.5%.\n"
        )
        p21_mspine = orig_build_spine(p21_app_md, "sha_p21_md")
        p21_mroles = {s["heading"]: s["role"] for s in p21_mspine["section_map"]}
        p21_app_tex = root / "p21_latex_appendix_roles.tex"
        p21_app_tex.write_text(
            "\\documentclass{article}\\begin{document}\n"
            "\\section{Methods}\nWe surveyed $N = 2000$ homeowners.\n"
            "\\section{Results}\nUptake rose by +4.2\\%.\n"
            "\\appendix\n"
            "\\section{Simulation Parameters}\nTable A1 reports -1.9\\%.\n"
            "\\section{Questionnaire Protocol}\nTable B1 reports -0.8\\%.\n"
            "\\section*{Extended Diagnostics}\nTable C1 reports -0.5\\%.\n"
            "\\section*{Acknowledgements}\nGrant 99999 funded this study.\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        _, p21_tspine = load_or_build_spine(p21_app_tex)
        p21_troles = {s["heading"]: s["role"] for s in p21_tspine["section_map"]}
        require(
            p21_droles.get("Empirical Evaluation of Flood Models") == "front_matter"
            and p21_droles.get("Data and Measures") == "methods"
            and p21_droles.get("Supporting Information: Footnotes") == "supplement"
            and p21_mroles.get("Empirical Evaluation of Flood Models") == "front_matter"
            and p21_mroles.get("Data and Measures") == "methods"
            and p21_mroles.get("Appendix A") == "supplement"
            and p21_mroles.get("B. Survey Instruments") == "supplement"
            and p21_mroles.get("C. Questionnaire Protocol") == "supplement"
            and any("Table B1 reports -0.8%" in a for a in p21_mspine["supplement_evidence_anchors"])
            and any("Table C1 reports -0.5%" in a for a in p21_mspine["supplement_evidence_anchors"])
            and p21_troles.get("Appendix A: Simulation Parameters") == "supplement"
            and p21_troles.get("Appendix B: Questionnaire Protocol") == "supplement"
            and p21_troles.get("Appendix: Extended Diagnostics") == "supplement"
            and "Acknowledgements" not in p21_troles
            and any("Table A1 reports -1.9%" in a for a in p21_tspine["supplement_evidence_anchors"])
            and any("Table C1 reports -0.5%" in a for a in p21_tspine["supplement_evidence_anchors"])
            and not any("99999" in a for a in p21_tspine["supplement_evidence_anchors"])
            and not any("Table A1" in m for m in p21_tspine["methods_and_identification_locks"]),
            f"P2-1 sole_h1_title_id / trailing # Appendix / LaTeX \\appendix roles failed: docx={p21_droles}, md={p21_mroles}, tex={p21_troles}",
        )

        # [P2-2] --state null-list & scalar-string normalization + style_profile numeric null pruning + non-dict entry validation
        p22_state_file = root / "p22_null_scalar_state.json"
        p22_state_file.write_text(
            json.dumps({
                "style_profile": {
                    "protected_terms": None,
                    "allowed_repetitions": "stated intention",
                    "discouraged_phrases": [None],
                    "preferred_open_compounds": None,
                    "sentence_opening_words": None,
                    "max_paragraph_decimals": None,
                    "max_decimals_per_100_words": None,
                },
                "semantic_locks": [
                    {"id": "L_NULL", "kind": "SEMANTIC", "canonical": "stated intention", "forbidden_variants": [None]},
                    {"id": "L_SCALAR", "kind": "SEMANTIC", "canonical": "stated intention", "forbidden_variants": "verified field adoption"},
                ],
                "terminology": [
                    {"id": "T_NULL", "preferred": "synthetic household", "prohibited": None},
                ],
                "facts": [
                    {"id": "F_MULTI", "value": "N = 2000", "expected_strings": None, "forbidden_strings": "pilot wave\nN = 9999"},
                ],
            }),
            encoding="utf-8",
        )
        _, p22_spine = load_or_build_spine(emb_md, state_path=p22_state_file)
        require(
            all("\n" not in sl and "None" not in sl for sl in p22_spine["external_memory"]["state_locks"])
            and verify_curated_salience(
                after_text="Sample reached 9999.",
                source_texts=extract_authoritative_spine_texts(p22_spine),
            )["status"] == "FAIL",
            f"P2-2 multiline forbidden_strings leaked newline or 9999: {p22_spine['external_memory']['state_locks']}",
        )
        p22_clean_eval = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows none of the synthetic household responses drifted from stated intention while Rumination fell by -3.8% and Tension fell by -1.9%, bounding drift.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=p22_spine,
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=p22_state_file,
            verification_mode="curated_salience",
            mode="revise",
        )
        p22_scalar_lock_fail = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows verified field adoption while Rumination fell by -3.8% and Tension fell by -1.9%, bounding drift.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=p22_spine,
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=p22_state_file,
            verification_mode="curated_salience",
            mode="revise",
        )
        require(
            p22_clean_eval["status"] == "PASS"
            and p22_scalar_lock_fail["status"] == "FAIL"
            and "LOCK002" in p22_scalar_lock_fail["blocking_prose_codes"],
            f"P2-2 null-list or scalar forbidden_variants normalization failed: clean={p22_clean_eval}, fail={p22_scalar_lock_fail}",
        )
        for idx_bad, bad_state_payload in enumerate([
            {"semantic_locks": [None]},
            {"terminology": ["not-a-dict"]},
            {"facts": [123]},
            {"artifacts": [None]},
            {"artifacts": [{"id": "revised_target_prose", "role": ["results"]}]},
            {"semantic_locks": "not-a-list"},
            {"style_profile": {"sentence_opening_words": True}},
            {"style_profile": {"sentence_opening_words": "bad"}},
            {"style_profile": {"sentence_opening_words": [1, 2]}},
            {"style_profile": {"max_decimals_per_100_words": "NaN"}},
        ]):
            bad_entry_state = root / f"p22_bad_entry_{idx_bad}.json"
            bad_entry_state.write_text(json.dumps(bad_state_payload), encoding="utf-8")
            caught_p22_val = False
            try:
                evaluate_delegate_reply(
                    reply_obj={
                        "revised_target_prose": "Table 1 shows Rumination fell by -3.8%, bounding drift.",
                        "declared_omitted_to_display": [],
                        "cross_section_sync_alerts": [],
                        "unverified_context_locks": [],
                    },
                    before_text="Table 1 shows Rumination fell by -3.8%.",
                    spine=p22_spine,
                    envelope_meta={},
                    envelope_text="",
                    companion_paths=[],
                    state_path=bad_entry_state,
                    verification_mode="curated_salience",
                    mode="revise",
                )
            except ValueError:
                caught_p22_val = True
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc_bad_env_only = run_scoped_pass_main([
                    "--manuscript", str(emb_md),
                    "--target", "4.2",
                    "--backend", "envelope-only",
                    "--state", str(bad_entry_state),
                    "--workdir", str(root / f"p22_bad_env_wd_{idx_bad}"),
                    "--json",
                ])
                rc_bad_entry = run_scoped_pass_main([
                    "--manuscript", str(emb_md),
                    "--target", "4.2",
                    "--backend", "envelope-only",
                    "--verify-reply", str(emb_reply),
                    "--state", str(bad_entry_state),
                    "--workdir", str(root / f"p22_bad_wd_{idx_bad}"),
                    "--json",
                ])
            require(
                caught_p22_val and rc_bad_env_only == 2 and rc_bad_entry == 2,
                f"P2-2 failed to reject malformed state payload {bad_state_payload} with ValueError / exit 2 (env={rc_bad_env_only}, rc={rc_bad_entry})",
            )

        # [P2-3] Word basedOn ilvl/numId vs numbering.xml <w:pStyle>, multi-hop numId=0 re-enable, numbering-only style_to_num, and post-References _peek_numbering Appendix resume
        p23_docx = root / "p23_numbering_links_appendix.docx"
        with zipfile.ZipFile(p23_docx, "w") as zf_p23:
            zf_p23.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="paragraph" w:styleId="NumOnlySub"><w:name w:val="Custom Sub"/><w:basedOn w:val="MidUnnum"/></w:style>'
                '<w:style w:type="paragraph" w:styleId="MidUnnum"><w:name w:val="Mid Unnumbered"/><w:basedOn w:val="H1Base"/><w:pPr><w:numPr><w:numId w:val="0"/></w:numPr></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="H1Base"><w:name w:val="Heading 1"/><w:pPr><w:outlineLvl w:val="0"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="H2Based"><w:name w:val="Heading 2"/><w:basedOn w:val="H1Base"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="AppHead"><w:name w:val="Appendix Head"/><w:basedOn w:val="H1Base"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
                '</w:styles>',
            )
            zf_p23.writestr(
                "word/numbering.xml",
                f'<w:numbering xmlns:w="{W}">'
                '<w:abstractNum w:abstractNumId="0">'
                '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:pStyle w:val="H1Base"/><w:lvlText w:val="%1."/></w:lvl>'
                '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:pStyle w:val="H2Based"/><w:lvlText w:val="%1.%2"/></w:lvl>'
                '<w:lvl w:ilvl="2"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:pStyle w:val="NumOnlySub"/><w:lvlText w:val="%1.%2.%3"/></w:lvl>'
                '</w:abstractNum>'
                '<w:abstractNum w:abstractNumId="1">'
                '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="upperLetter"/><w:pStyle w:val="AppHead"/><w:lvlText w:val="Appendix %1:"/></w:lvl>'
                '</w:abstractNum>'
                '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
                '<w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num>'
                '</w:numbering>',
            )
            zf_p23.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:pPr><w:pStyle w:val="H1Base"/></w:pPr><w:r><w:t>Methods</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="H2Based"/></w:pPr><w:r><w:t>Covariates</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="NumOnlySub"/></w:pPr><w:r><w:t>Survey Weights</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>We weighted N = 2000 homeowners.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:r><w:t>References</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr></w:pPr><w:r><w:t>Skipped numbered ref entry 88.8%.</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="AppHead"/></w:pPr><w:r><w:t>Supplementary Proofs</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Table A1 reports -1.9% check.</w:t></w:r></w:p>'
                '</w:body></w:document>',
            )
        _, p23_spine = load_or_build_spine(p23_docx)
        p23_headings = [(s["level"], s["heading"], s["role"]) for s in p23_spine["section_map"]]
        require(
            (1, "1. Methods", "methods") in p23_headings
            and (2, "1.1 Covariates", "methods") in p23_headings
            and (3, "1.1.1 Survey Weights", "methods") in p23_headings
            and (1, "Appendix A: Supplementary Proofs", "supplement") in p23_headings
            and any("Table A1 reports -1.9%" in a for a in p23_spine["supplement_evidence_anchors"]),
            f"P2-3 Word basedOn ilvl / style_to_num / _peek_numbering Appendix A resume failed: {p23_headings}",
        )

        # PR #56 follow-up review regressions (Greptile P1 + Greptile P2 + Codex P2):
        # [FU-1] Scoped --state rules honor target section/artifact role and do not reject valid out-of-scope edits
        fu1_ms = root / "fu1_manuscript.md"
        fu1_ms.write_text(
            "# Flood Survey Study\n\n"
            "## 1. Introduction\n\nRQ1: How do households adapt?\n\n"
            "## 2. Methods\n\nWe surveyed N = 2000 respondents.\n\n"
            "## 4. Results\n\n### 4.2 Subgroup Shifts\n\n"
            "Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.\n\n"
            "## Tables\n\nTable 1. Subgroup shifts.\n\n| Subgroup | Shift |\n|---|---|\n| Rumination | -3.8% |\n| Tension | -1.9% |\n\n"
            "## Appendix A: Historical Scale\n\n"
            "Table A1 shows Rumination fell by -3.8% under historical wording.\n",
            encoding="utf-8",
        )
        fu1_sm = root / "fu1_supplement.md"
        fu1_sm.write_text(
            "# Supporting Information\n\n## S2. Additional Results\n\n"
            "Table S1 shows Rumination fell by -3.8%.\n",
            encoding="utf-8",
        )
        fu1_state = root / "fu1_state.json"
        fu1_state.write_text(
            json.dumps({
                "artifacts": [
                    {"id": "main", "path": fu1_ms.name, "role": "main_manuscript", "status": "ACTIVE"},
                    {"id": "sm", "path": fu1_sm.name, "role": "supplement", "status": "ACTIVE"},
                ],
                "semantic_locks": [
                    {
                        "id": "L_INTRO",
                        "kind": "SEMANTIC",
                        "canonical": "new intro framing",
                        "forbidden_variants": ["old intro framing"],
                        "required_roles": ["introduction"],
                    },
                ],
                "terminology": [
                    {
                        "id": "T_SUPP",
                        "preferred": "willingness to buy flood insurance",
                        "prohibited": ["insurance readiness"],
                        "scope_roles": ["supplement"],
                    },
                    {
                        "id": "T_MAIN",
                        "preferred": "synthetic household",
                        "prohibited": ["LLM main phrase"],
                        "scope_roles": ["main_manuscript"],
                    },
                    {
                        "id": "T_RES",
                        "preferred": "subgroup contrast",
                        "prohibited": ["LLM results phrase"],
                        "scope_roles": ["results"],
                    },
                    {
                        "id": "T_GLOBAL",
                        "preferred": "synthetic respondent",
                        "prohibited": ["LLM households"],
                    },
                ],
                "facts": [
                    {
                        "id": "F_SUPP",
                        "value": "N = 2000",
                        "forbidden_strings": ["pilot wave note"],
                        "scope_roles": ["supplement", "section_99"],
                    },
                ],
            }),
            encoding="utf-8",
        )
        fu1_blocks, fu1_spine = load_or_build_spine(fu1_ms, state_path=fu1_state)
        require(
            any("[scope: supplement]" in sl for sl in fu1_spine["external_memory"]["state_locks"])
            and verify_curated_salience(
                after_text="Sample reached 99.",
                source_texts=extract_authoritative_spine_texts(fu1_spine),
            )["status"] == "FAIL",
            f"FU-1 state_locks scope annotation missing or leaked role number 99: {fu1_spine['external_memory']['state_locks']}",
        )
        fu1_res_env, fu1_res_meta = build_scoped_context_envelope(fu1_blocks, fu1_spine, target_locator="4.2")
        fu1_app_env, fu1_app_meta = build_scoped_context_envelope(fu1_blocks, fu1_spine, target_locator="Appendix A")
        require(
            fu1_res_meta["target_role"] == "results"
            and fu1_res_meta["target_roles"] == ["results"]
            and fu1_app_meta["target_role"] == "supplement"
            and fu1_app_meta["target_roles"] == ["supplement"],
            f"FU-1 target_role metadata mismatch: res={fu1_res_meta}, app={fu1_app_meta}",
        )
        # Out-of-scope rules (supplement / introduction) must NOT fail a Results pass
        fu1_res_ok_reply = {
            "revised_target_prose": (
                "Table 1 shows insurance readiness under old intro framing and pilot wave note while Rumination fell by -3.8% and Tension fell by -1.9%."
            ),
            "declared_omitted_to_display": [],
            "cross_section_sync_alerts": [],
            "unverified_context_locks": [],
        }
        fu1_res_ok = evaluate_delegate_reply(
            reply_obj=fu1_res_ok_reply,
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=fu1_spine,
            envelope_meta=fu1_res_meta,
            envelope_text=fu1_res_env,
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_ms,
        )
        fu1_reply_file = root / "fu1_res_ok_reply.json"
        fu1_reply_file.write_text(json.dumps(fu1_res_ok_reply), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc_fu1_cli = run_scoped_pass_main([
                "--manuscript", str(fu1_ms),
                "--target", "4.2",
                "--backend", "envelope-only",
                "--verify-reply", str(fu1_reply_file),
                "--state", str(fu1_state),
                "--workdir", str(root / "fu1_cli_wd"),
                "--json",
            ])
        require(
            fu1_res_ok["status"] == "PASS"
            and fu1_res_ok["blocking_prose_codes"] == []
            and rc_fu1_cli == 0,
            f"FU-1 unrelated scoped state rules falsely failed Results pass: {fu1_res_ok}, rc={rc_fu1_cli}",
        )
        # In-scope rules (main_manuscript, results, and unscoped) MUST fail a Results pass
        for bad_term in ("LLM main phrase", "LLM results phrase", "LLM households"):
            fu1_in_scope_bad = evaluate_delegate_reply(
                reply_obj={
                    "revised_target_prose": f"Table 1 shows {bad_term} while Rumination fell by -3.8% and Tension fell by -1.9%.",
                    "declared_omitted_to_display": [],
                    "cross_section_sync_alerts": [],
                    "unverified_context_locks": [],
                },
                before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
                spine=fu1_spine,
                envelope_meta=fu1_res_meta,
                envelope_text=fu1_res_env,
                companion_paths=[],
                state_path=fu1_state,
                verification_mode="curated_salience",
                mode="revise",
                manuscript_path=fu1_ms,
            )
            require(
                fu1_in_scope_bad["status"] == "FAIL" and "TERM001" in fu1_in_scope_bad["blocking_prose_codes"],
                f"FU-1 in-scope term {bad_term!r} failed to block Results pass: {fu1_in_scope_bad}",
            )
        # Trailing Appendix A inside main_manuscript file: skips main_manuscript rule, enforces supplement rule
        fu1_app_main_ok = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table A1 shows LLM main phrase while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table A1 shows Rumination fell by -3.8% under historical wording.",
            spine=fu1_spine,
            envelope_meta=fu1_app_meta,
            envelope_text=fu1_app_env,
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_ms,
        )
        fu1_app_supp_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table A1 shows insurance readiness while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table A1 shows Rumination fell by -3.8% under historical wording.",
            spine=fu1_spine,
            envelope_meta=fu1_app_meta,
            envelope_text=fu1_app_env,
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_ms,
        )
        require(
            fu1_app_main_ok["status"] == "PASS"
            and fu1_app_supp_bad["status"] == "FAIL"
            and "TERM001" in fu1_app_supp_bad["blocking_prose_codes"],
            f"FU-1 trailing Appendix A role separation failed: ok={fu1_app_main_ok}, bad={fu1_app_supp_bad}",
        )
        # Separate supplement artifact with "Additional Results" heading honors artifact role "supplement"
        fu1_sm_blocks, fu1_sm_spine = load_or_build_spine(fu1_sm, state_path=fu1_state)
        fu1_sm_env, fu1_sm_meta = build_scoped_context_envelope(fu1_sm_blocks, fu1_sm_spine, target_locator="S2")
        fu1_sm_eval = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table S1 shows LLM main phrase and LLM results phrase while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table S1 shows Rumination fell by -3.8%.",
            spine=fu1_sm_spine,
            envelope_meta=fu1_sm_meta,
            envelope_text=fu1_sm_env,
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_sm,
        )
        require(
            fu1_sm_eval["status"] == "PASS" and fu1_sm_eval["blocking_prose_codes"] == [],
            f"FU-1 separate supplement artifact leaked main/results scope rules: {fu1_sm_eval}",
        )
        # Case B: unresolved scope (envelope_meta={}, no manuscript_path) keeps scoped matches diagnostic-only while blocking unscoped
        fu1_unres_scoped_only = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows insurance readiness while Rumination fell by -3.8% and Tension fell by -1.9%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=fu1_spine,
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
        )
        fu1_unres_global_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows LLM households while Rumination fell by -3.8% and Tension fell by -1.9%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=fu1_spine,
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
        )
        require(
            fu1_unres_scoped_only["status"] == "PASS"
            and fu1_unres_scoped_only["blocking_prose_codes"] == []
            and any(f.get("code") == "TERM001" and f.get("scope_unresolved") is True for f in fu1_unres_scoped_only["prose_findings"])
            and fu1_unres_global_bad["status"] == "FAIL"
            and "TERM001" in fu1_unres_global_bad["blocking_prose_codes"],
            f"FU-1 Case B unresolved scope handling failed: scoped={fu1_unres_scoped_only}, global={fu1_unres_global_bad}",
        )
        # Staged/relocated supplement copy, unknown --artifact-id fallback to target_role, and case-insensitive role matching
        fu1_staged_dir = root / "fu1_staged"
        fu1_staged_dir.mkdir(exist_ok=True)
        fu1_staged_sm = fu1_staged_dir / fu1_sm.name
        fu1_staged_sm.write_text(fu1_sm.read_text(encoding="utf-8"), encoding="utf-8")
        fu1_staged_sm_eval = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table S1 shows LLM main phrase and LLM results phrase while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table S1 shows Rumination fell by -3.8%.",
            spine=fu1_sm_spine,
            envelope_meta=fu1_sm_meta,
            envelope_text=fu1_sm_env,
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_staged_sm,
        )
        fu1_typo_aid_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows LLM results phrase while Rumination fell by -3.8% and Tension fell by -1.9%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=fu1_spine,
            envelope_meta=fu1_res_meta,
            envelope_text=fu1_res_env,
            companion_paths=[],
            state_path=fu1_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_ms,
            artifact_id="unregistered_aid",
        )
        fu1_case_state = root / "fu1_case_state.json"
        fu1_case_state.write_text(
            json.dumps({
                "artifacts": [{"id": "main", "path": fu1_ms.name, "role": "Main_Manuscript", "status": "ACTIVE"}],
                "terminology": [
                    {"id": "T_SUPP_CAP", "preferred": "good phrase", "prohibited": ["bad supp cap"], "scope_roles": ["Supplement"]},
                    {"id": "T_RES_CAP", "preferred": "good phrase", "prohibited": ["bad res cap"], "scope_roles": ["Results"]},
                ],
            }),
            encoding="utf-8",
        )
        fu1_case_ok = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows bad supp cap while Rumination fell by -3.8% and Tension fell by -1.9%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=fu1_spine,
            envelope_meta=fu1_res_meta,
            envelope_text=fu1_res_env,
            companion_paths=[],
            state_path=fu1_case_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_ms,
        )
        fu1_case_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows bad res cap while Rumination fell by -3.8% and Tension fell by -1.9%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8% and Tension fell by -1.9%.",
            spine=fu1_spine,
            envelope_meta=fu1_res_meta,
            envelope_text=fu1_res_env,
            companion_paths=[],
            state_path=fu1_case_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=fu1_ms,
        )
        require(
            fu1_staged_sm_eval["status"] == "PASS"
            and fu1_typo_aid_bad["status"] == "FAIL"
            and "TERM001" in fu1_typo_aid_bad["blocking_prose_codes"]
            and fu1_case_ok["status"] == "PASS"
            and fu1_case_bad["status"] == "FAIL"
            and "TERM001" in fu1_case_bad["blocking_prose_codes"],
            f"FU-1 staged basename / artifact_id fallback / case-insensitive role failed: "
            f"staged={fu1_staged_sm_eval}, typo={fu1_typo_aid_bad}, case_ok={fu1_case_ok}, case_bad={fu1_case_bad}",
        )

        # [FU-2] Verbal calendar-year span consistency ('from YYYY to/through/until YYYY' & 'between YYYY and YYYY')
        for fu2_b, fu2_a in [
            ("Floods rose from 1991 to 2006.", "Floods rose during 1991–2006."),
            ("From 1991 through 2006, floods rose.", "During 1991–2006, floods rose."),
            ("Damages grew from 1991 until 2006.", "Throughout 1991–2006, damages grew."),
            ("Floods rose between 1991 and 2006.", "Between 1991 and 2006, floods rose."),
            ("Households (surveyed from 2018 to 2022) reported losses.", "Households surveyed in 2018–2022 reported losses."),
            ("Floods rose (Smith, 1999; surveyed from 2018 to 2022).", "Floods rose in 2018–2022."),
            ("The study period was from 1991 to 2006.", "The study period was during 1991–2006."),
        ]:
            fu2_strict = verify_strict_preservation(fu2_b, fu2_a, check_meaning=False)
            fu2_curated = verify_curated_salience(
                after_text=fu2_a,
                source_texts=["Table 1: N = 2000."],
                before_text=fu2_b,
            )
            require(
                fu2_strict["status"] == "PASS" and fu2_curated["status"] == "PASS",
                f"FU-2 verbal calendar-year span rephrasing failed {fu2_b!r} <-> {fu2_a!r}: strict={fu2_strict}, curated={fu2_curated}",
            )
        for fu2_emp_b, fu2_emp_a in [
            ("Values ranged from 1980 to 2050.", "Values ranged from 1990 to 2090."),
            ("Values ranged from 1980 through 2050.", "Values ranged from 1990 through 2090."),
            ("Mean count was 2010 (95% CI from 1980 to 2040).", "Mean count was 2010 (95% CI from 1990 to 2030)."),
            ("Peak discharge was between 1980 and 2050.", "Peak discharge was between 1990 and 2090."),
            ("Mean count remained between 1980 and 2040.", "Mean count remained between 1990 and 2030."),
            ("Mean count rose from 1980 to 2040.", "Mean count rose from 1990 to 2030."),
            ("The score was from 1980 to 2050.", "The score was from 1990 to 2090."),
            ("Sample size had risen from 1980 to 2050.", "Sample size had risen from 1990 to 2090."),
            ("Discharge rose from 1980 to 2050 m3/s.", "Discharge rose from 1990 to 2090 m3/s."),
            ("Discharge (Data from 1980 to 2050 m3/s).", "Discharge (Data from 1990 to 2090 m3/s)."),
            ("Discharge (Between 1980 and 2050 cfs).", "Discharge (Between 1990 and 2090 cfs)."),
            ("Discharge (From 2050 to 1980).", "Discharge (From 2040 to 1970)."),
            ("Survey covered between 1950 and 2050 respondents.", "Survey covered between 1960 and 2060 respondents."),
            ("Discharge fell from 2050 to 1980.", "Discharge fell from 2040 to 1970."),
        ]:
            fu2_emp_res = verify_strict_preservation(fu2_emp_b, fu2_emp_a)
            require(
                fu2_emp_res["status"] == "FAIL",
                f"FU-2 empirical 1900-2099 verbal range falsely masked {fu2_emp_b!r} -> {fu2_emp_a!r}: {fu2_emp_res}",
            )

        # [FU-3] Preserve empirical zero values across strict_preservation, proofread runner, and curated_salience
        fu3_strict_drop = verify_strict_preservation(
            "The estimate was 0.4 (95% CI [0, 0.8]).",
            "The estimate was 0.4 (95% CI [0.8]).",
        )
        fu3_strict_add = verify_strict_preservation(
            "The estimate was 0.4 (95% CI [0.8]).",
            "The estimate was 0.4 (95% CI [0, 0.8]).",
        )
        fu3_proofread_drop = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "The estimate was 0.4 (95% CI [0.8]).",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="The estimate was 0.4 (95% CI [0, 0.8]).",
            spine={},
            envelope_meta={},
            envelope_text="",
            companion_paths=[],
            state_path=None,
            verification_mode="strict_preservation",
            mode="proofread",
        )
        fu3_zero_sign_ok = verify_strict_preservation(
            "The lower bound was 0 (shift +0.0%).",
            "Losses fell to 0 (shift -0.0%).",
        )
        fu3_mode_r_drop = verify_curated_salience(
            after_text="The estimate was 0.4 (95% CI [0.8]).",
            source_texts=["| Metric | Est | Lo | Hi |\n| A | 0.4 | 0 | 0.8 |"],
            before_text="The estimate was 0.4 (95% CI [0, 0.8]).",
        )
        fu3_mode_r_decl_ok = verify_curated_salience(
            after_text="Control reached 0.4 (Table 1).",
            source_texts=["Table 1. Metrics.\n| Subgroup | Est | Lower | Upper |\n| Control | 0.4 | 0 | 0.8 |"],
            before_text="Control reached 0.4 (95% CI [0, 0.8]; Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Control bound fell to 0", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
                {"value_or_entity": "Control bound 0.8", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
            ],
        )
        fu3_mode_r_fmt_zero_ok = verify_curated_salience(
            after_text="Control reached 0.4% with $0 loss (Table 1).",
            source_texts=["Table 1. Metrics.\n| Subgroup | Est | Lower | Upper | Loss |\n| Control | 0.4% | 0.0 | 0.8 | $0.00 |"],
            before_text="Control reached 0.4% (95% CI [0, 0.8]) with $0 loss (Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Control bound 0", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
                {"value_or_entity": "Control bound 0.8", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
            ],
        )
        fu3_unver_zero = verify_curated_salience(
            after_text="The estimate was 0.4 (95% CI [0, 0.8]).",
            source_texts=["| Metric | Est | Lo | Hi |\n| A | 0.4 | 0.2 | 0.8 |"],
        )
        fu3_fell_to_zero_ok = verify_curated_salience(
            after_text="Control losses fell to 0.",
            source_texts=["| Group | Loss |\n| Control | 0 |"],
        )
        fu3_sub_toks = [
            t["magnitude"]
            for t in extract_numeric_tokens("At t_0, Y_(i, 0), Y_{i, 0}, x^{(0)}, and β_0 in Model 0 (Wave 0, 0th percentile), score was 0.4.")
        ]
        fu3_unit_md = root / "fu3_unit_interval.md"
        fu3_unit_md.write_text(
            "# Study\n\n## 1. Introduction\n\nRQ1: How do subgroups differ?\n\n"
            "## 4. Results\n\n### 4.2 Subgroup Effects\n\n"
            "In [0, 1], Subgroup A reached 0.4 and Subgroup B reached 0.2 (Table 1).\n\n"
            "## 5. Discussion\n\nVariables normalized on [0, 1] explain the pattern.\n",
            encoding="utf-8",
        )
        fu3_u_blocks, fu3_u_spine = load_or_build_spine(fu3_unit_md)
        _, fu3_u_meta = build_scoped_context_envelope(fu3_u_blocks, fu3_u_spine, target_locator="4.2", mode="draft")
        fu3_mode_d_no_false_orphan = verify_curated_salience(
            after_text="Subgroup A reached 0.4 (Table 1).",
            source_texts=["Table 1.\n| Subgroup | Est |\n| Subgroup A | 0.4 |\n| Subgroup B | 0.2 |"],
            before_text=None,
            declared_omitted_to_display=[
                {"value_or_entity": "Subgroup B 0.2", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subgroup"},
            ],
            downstream_dependencies=fu3_u_meta["downstream_dependencies"],
            cross_section_sync_alerts=[],
        )
        require(
            fu3_strict_drop["status"] == "FAIL"
            and any(f["code"] == "NUM_MISSING_IN_STRICT_MODE" and f["tokens"] == ["0"] for f in fu3_strict_drop["findings"])
            and fu3_strict_add["status"] == "FAIL"
            and any(f["code"] == "NUM_ADDED_IN_STRICT_MODE" and f["tokens"] == ["0"] for f in fu3_strict_add["findings"])
            and fu3_proofread_drop["status"] == "FAIL"
            and fu3_zero_sign_ok["status"] == "PASS"
            and fu3_mode_r_drop["status"] == "FAIL"
            and any(f["code"] == "UNDECLARED_OMITTED_NUMBER" and f["tokens"] == ["0"] for f in fu3_mode_r_drop["findings"])
            and fu3_mode_r_decl_ok["status"] == "PASS"
            and fu3_mode_r_fmt_zero_ok["status"] == "PASS"
            and fu3_unver_zero["status"] == "FAIL"
            and any(f["code"] == "UNVERIFIED_NUMBER_IN_PROSE" and f["tokens"] == ["0"] for f in fu3_unver_zero["findings"])
            and fu3_fell_to_zero_ok["status"] == "PASS"
            and fu3_sub_toks == ["0.4"]
            and fu3_mode_d_no_false_orphan["status"] == "PASS",
            f"FU-3 empirical zero preservation regressions failed: drop={fu3_strict_drop}, add={fu3_strict_add}, "
            f"proof={fu3_proofread_drop}, sign_ok={fu3_zero_sign_ok}, mode_r={fu3_mode_r_drop}, decl={fu3_mode_r_decl_ok}, "
            f"fmt_zero={fu3_mode_r_fmt_zero_ok}, unver={fu3_unver_zero}, fell={fu3_fell_to_zero_ok}, sub={fu3_sub_toks}, "
            f"mode_d_orphan={fu3_mode_d_no_false_orphan}",
        )

        # DeepInvestigator P2-1..P2-4 + P3-1 regressions:
        # [DI-P2-1] Scoped --state role resolution edge cases (1a/1b/1c)
        require(
            classify_section_role("# Response to Reviewers") == "response_letter"
            and classify_section_role("# Response to the Handling Editor and Reviewers") == "response_letter"
            and classify_section_role("## Point-by-Point Response") == "response_letter"
            and classify_section_role("## Reviewer Response") == "response_letter"
            and classify_section_role("## Author Response") == "response_letter"
            and classify_section_role("# Rebuttal") == "response_letter"
            and classify_section_role("## Reviewer 1: Comments on Results", "response_letter") == "response_letter"
            and classify_section_role("# Cover Letter") == "cover_letter"
            and classify_section_role("## Summary of Results and Highlights", "cover_letter") == "cover_letter"
            and classify_section_role("# S2. Additional Results") == "supplement"
            and classify_section_role("## (S2.1) Additional Limitations") == "supplement",
            "DI-P2-1a classify_section_role failed on response_letter / cover_letter / S-prefixed supplement",
        )
        di_resp_md = root / "di_response_letter.md"
        di_resp_md.write_text(
            "# Point-by-Point Response to Reviewers for Manuscript WRR-2026-0142\n\n"
            "## Reviewer 1: Comments on Results\n\n"
            "Table 1 shows Rumination fell by -3.8%.\n",
            encoding="utf-8",
        )
        di_s2_md = root / "di_s2_supp.md"
        di_s2_md.write_text(
            "# S2. Additional Empirical Results and Sensitivity Analyses Across Cohorts\n\n"
            "## 2.1 Sensitivity Results\n\n"
            "Table S1 shows Rumination fell by -3.8%.\n",
            encoding="utf-8",
        )
        di_cover_md = root / "di_cover_letter.md"
        di_cover_md.write_text(
            "# Cover Letter for Revised Submission to Water Resources Research\n\n"
            "## Summary of Main Results and Novel Contributions\n\n"
            "We summarize Table 1 shifts of -3.8%.\n",
            encoding="utf-8",
        )
        di_si_plain_md = root / "di_si_plain.md"
        di_si_plain_md.write_text(
            "# Extended Documentation\n\n## 2. Additional Results\n\n"
            "Table S1 shows Rumination fell by -3.8%.\n",
            encoding="utf-8",
        )
        di_rel_ms = root / "di_rel_manuscript.md"
        di_rel_ms.write_text(
            "# Flood Survey Study\n\n"
            "## 1. Introduction\n\nRQ1: How do households adapt?\n\n"
            "## 2. Related Work\n\nPrior surveys examined Table 1 shifts of -3.8%.\n\n"
            "## 3. Methods\n\nWe estimate household shifts from survey panels.\n\n"
            "## 4. Results\n\nTable 1 shows Rumination fell by -3.8%.\n\n"
            "## Tables\n\nTable 1. Shifts.\n\n| Subgroup | Shift |\n|---|---|\n| Rumination | -3.8% |\n\n"
            "## References\n\nSmith (2020). Survey design.\n\n"
            "# S2. Additional Results\n\nTable 1 shows Rumination fell by -3.8%.\n",
            encoding="utf-8",
        )
        di_state = root / "di_state.json"
        di_state.write_text(
            json.dumps({
                "artifacts": [
                    {"id": "main", "path": di_rel_ms.name, "role": "main_manuscript", "status": "ACTIVE"},
                    {"id": "si", "path": di_si_plain_md.name, "role": "supporting_information", "status": "ACTIVE"},
                    {"id": "resp", "path": di_resp_md.name, "role": "response_letter", "status": "ACTIVE"},
                ],
                "terminology": [
                    {"id": "T_SUPP", "preferred": "flood insurance", "prohibited": ["insurance readiness"], "scope_roles": ["supplement"]},
                    {"id": "T_MAIN", "preferred": "synthetic household", "prohibited": ["LLM main phrase"], "scope_roles": ["main_manuscript"]},
                    {"id": "T_METH", "preferred": "survey protocol", "prohibited": ["LLM methods phrase"], "scope_roles": ["methods"]},
                    {"id": "T_RES", "preferred": "subgroup contrast", "prohibited": ["LLM results phrase"], "scope_roles": ["results"]},
                    {"id": "T_RESP", "preferred": "we thank the reviewer", "prohibited": ["bad rebuttal phrase"], "scope_roles": ["response_letter"]},
                    {"id": "T_GLOBAL", "preferred": "synthetic respondent", "prohibited": ["LLM households"]},
                ],
            }),
            encoding="utf-8",
        )
        di_resp_blocks, di_resp_spine = load_or_build_spine(di_resp_md, state_path=di_state)
        di_resp_env, di_resp_meta = build_scoped_context_envelope(di_resp_blocks, di_resp_spine, target_locator="Reviewer 1")
        di_s2_blocks, di_s2_spine = load_or_build_spine(di_s2_md)
        _, di_s2_meta = build_scoped_context_envelope(di_s2_blocks, di_s2_spine, target_locator="2.1 Sensitivity")
        di_cov_blocks, di_cov_spine = load_or_build_spine(di_cover_md)
        _, di_cov_meta = build_scoped_context_envelope(di_cov_blocks, di_cov_spine, target_locator="Summary of Main Results")
        require(
            di_resp_meta["target_role"] == "response_letter"
            and di_resp_meta["target_roles"] == ["response_letter"]
            and di_s2_meta["target_role"] == "supplement"
            and di_s2_meta["target_roles"] == ["supplement"]
            and di_cov_meta["target_role"] == "cover_letter"
            and di_cov_meta["target_roles"] == ["cover_letter"],
            f"DI-P2-1a spine/envelope role propagation failed: resp={di_resp_meta}, s2={di_s2_meta}, cov={di_cov_meta}",
        )
        # 1b: non-empty active_arts + unmatched manuscript_path -> unresolved (Case B)
        di_unmatched_ok = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table S1 shows LLM main phrase and LLM results phrase while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table S1 shows Rumination fell by -3.8%.",
            spine=di_s2_spine,
            envelope_meta={"target_role": "results", "target_roles": ["results"]},
            envelope_text="",
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=root / "unregistered_file.md",
        )
        di_unmatched_global_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table S1 shows LLM households while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table S1 shows Rumination fell by -3.8%.",
            spine=di_s2_spine,
            envelope_meta={"target_role": "results", "target_roles": ["results"]},
            envelope_text="",
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=root / "unregistered_file.md",
        )
        # 1b: supporting_information artifact unconditionally includes "supplement" even when heading role is "results"
        di_si_blocks, di_si_spine = load_or_build_spine(di_si_plain_md, state_path=di_state)
        di_si_env, di_si_meta = build_scoped_context_envelope(di_si_blocks, di_si_spine, target_locator="Additional Results")
        di_si_main_ok = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table S1 shows LLM main phrase and LLM results phrase while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table S1 shows Rumination fell by -3.8%.",
            spine=di_si_spine,
            envelope_meta=di_si_meta,
            envelope_text=di_si_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_si_plain_md,
        )
        di_si_supp_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table S1 shows insurance readiness while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table S1 shows Rumination fell by -3.8%.",
            spine=di_si_spine,
            envelope_meta=di_si_meta,
            envelope_text=di_si_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_si_plain_md,
        )
        # 1b: response_letter never leaks main_manuscript, enforces response_letter
        di_resp_main_ok = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows LLM main phrase and LLM results phrase while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8%.",
            spine=di_resp_spine,
            envelope_meta=di_resp_meta,
            envelope_text=di_resp_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_resp_md,
        )
        di_resp_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Table 1 shows bad rebuttal phrase while Rumination fell by -3.8%.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Table 1 shows Rumination fell by -3.8%.",
            spine=di_resp_spine,
            envelope_meta=di_resp_meta,
            envelope_text=di_resp_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_resp_md,
        )
        # 1c: unrecognized section heading ('## 2. Related Work') inside main_manuscript (plus mixed 'other' + 'methods' span & post-References S2)
        di_rel_blocks, di_rel_spine = load_or_build_spine(di_rel_ms, state_path=di_state)
        di_rel_env, di_rel_meta = build_scoped_context_envelope(di_rel_blocks, di_rel_spine, target_locator="Related Work")
        _, di_post_ref_s2_meta = build_scoped_context_envelope(di_rel_blocks, di_rel_spine, target_locator="S2. Additional Results")
        di_rel_id = next(b["id"] for b in di_rel_blocks if not b["is_heading"] and "Prior surveys" in b["text"])
        di_meth_id = next(b["id"] for b in di_rel_blocks if not b["is_heading"] and "We estimate" in b["text"])
        di_mix_env, di_mix_meta = build_scoped_context_envelope(
            di_rel_blocks, di_rel_spine, target_locator=f"{di_rel_id}-{di_meth_id}"
        )
        di_mix_res_diag = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Prior surveys and methods examined Table 1 shifts of -3.8% with LLM results phrase and insurance readiness.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Prior surveys examined Table 1 shifts of -3.8%. We estimate household shifts from survey panels.",
            spine=di_rel_spine,
            envelope_meta=di_mix_meta,
            envelope_text=di_mix_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_rel_ms,
        )
        di_mix_meth_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Prior surveys and methods examined Table 1 shifts of -3.8% with LLM methods phrase.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Prior surveys examined Table 1 shifts of -3.8%. We estimate household shifts from survey panels.",
            spine=di_rel_spine,
            envelope_meta=di_mix_meta,
            envelope_text=di_mix_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_rel_ms,
        )
        di_rel_sec_diag = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Prior surveys examined Table 1 shifts of -3.8% with LLM results phrase and insurance readiness.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Prior surveys examined Table 1 shifts of -3.8%.",
            spine=di_rel_spine,
            envelope_meta=di_rel_meta,
            envelope_text=di_rel_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_rel_ms,
        )
        di_rel_main_bad = evaluate_delegate_reply(
            reply_obj={
                "revised_target_prose": "Prior surveys examined Table 1 shifts of -3.8% with LLM main phrase.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            },
            before_text="Prior surveys examined Table 1 shifts of -3.8%.",
            spine=di_rel_spine,
            envelope_meta=di_rel_meta,
            envelope_text=di_rel_env,
            companion_paths=[],
            state_path=di_state,
            verification_mode="curated_salience",
            mode="revise",
            manuscript_path=di_rel_ms,
        )
        require(
            di_unmatched_ok["status"] == "PASS"
            and any(f.get("scope_unresolved") is True for f in di_unmatched_ok["prose_findings"])
            and di_unmatched_global_bad["status"] == "FAIL"
            and di_si_meta["target_role"] == "results"
            and di_si_main_ok["status"] == "PASS"
            and di_si_supp_bad["status"] == "FAIL"
            and "TERM001" in di_si_supp_bad["blocking_prose_codes"]
            and di_resp_main_ok["status"] == "PASS"
            and di_resp_bad["status"] == "FAIL"
            and di_rel_meta["target_role"] == "other"
            and di_post_ref_s2_meta["target_role"] == "supplement"
            and di_mix_res_diag["status"] == "PASS"
            and any(f.get("term") == "T_RES" and f.get("scope_unresolved") is True for f in di_mix_res_diag["prose_findings"])
            and not any(f.get("term") == "T_SUPP" for f in di_mix_res_diag["prose_findings"])
            and di_mix_meth_bad["status"] == "FAIL"
            and "TERM001" in di_mix_meth_bad["blocking_prose_codes"]
            and di_rel_sec_diag["status"] == "PASS"
            and di_rel_sec_diag["blocking_prose_codes"] == []
            and any(f.get("term") == "T_RES" and f.get("scope_unresolved") is True for f in di_rel_sec_diag["prose_findings"])
            and not any(f.get("term") == "T_SUPP" for f in di_rel_sec_diag["prose_findings"])
            and di_rel_main_bad["status"] == "FAIL"
            and "TERM001" in di_rel_main_bad["blocking_prose_codes"],
            f"DI-P2-1b/1c failed: unmatched={di_unmatched_ok}, si_ok={di_si_main_ok}, si_bad={di_si_supp_bad}, "
            f"resp_ok={di_resp_main_ok}, resp_bad={di_resp_bad}, rel_diag={di_rel_sec_diag}, rel_bad={di_rel_main_bad}",
        )

        # [DI-P2-2 & P3-1] Verbal date-span statistical noun phrases & parenthetical ';'-clauses / colons
        for di_cal_b, di_cal_a in [
            ("Floods rose (Smith, 1999: 12; surveyed from 2018 to 2022).", "Floods rose during 2018–2022."),
            ("Floods rose (Note: surveyed from 2018 to 2022).", "Floods rose during 2018–2022."),
            ("The mean study duration was from 1991 to 2006.", "The mean study duration was during 1991–2006."),
            ("Mean count was 2010 (Smith, 1999: 12; 95% CI from 1980 to 2040).", "Mean count was 2010 (95% CI from 1980 to 2040)."),
        ]:
            di_cal_strict = verify_strict_preservation(di_cal_b, di_cal_a, check_meaning=False)
            di_cal_curated = verify_curated_salience(
                after_text=di_cal_a,
                source_texts=["Table 1: N = 2000; Mean = 2010 [1980, 2040]."],
                before_text=di_cal_b,
            )
            require(
                di_cal_strict["status"] == "PASS" and di_cal_curated["status"] == "PASS",
                f"DI-P2-2/P3-1 calendar span failed {di_cal_b!r} <-> {di_cal_a!r}: strict={di_cal_strict}, curated={di_cal_curated}",
            )
        for di_emp_b, di_emp_a in [
            ("Mean discharge rose from 1980 to 2040.", "Mean discharge rose from 1990 to 2030."),
            ("The count of respondents rose from 1980 to 2040.", "The count of respondents rose from 1990 to 2030."),
            ("The mean of our baseline respondents (n = 500; Table 1, Panel A, Column 2) rose from 1980 to 2040.", "The mean of our baseline respondents (n = 500; Table 1, Panel A, Column 2) rose from 1990 to 2030."),
            ("Max annual peak runoff fell from 2040 to 1980.", "Max annual peak runoff fell from 2030 to 1970."),
            ("Mean count was 2010 (95% CI from 1980 to 2040).", "Mean count was 2010 (95% CI from 1990 to 2030)."),
            ("Mean count was 2010 (CI: 1980 to 2040).", "Mean count was 2010 (CI: 1990 to 2030)."),
            ("Mean count was 2010 (CI: from 1980 to 2040).", "Mean count was 2010 (CI: from 1990 to 2030)."),
        ]:
            di_emp_res = verify_strict_preservation(di_emp_b, di_emp_a)
            require(
                di_emp_res["status"] == "FAIL",
                f"DI-P2-2/P3-1 empirical span falsely masked {di_emp_b!r} -> {di_emp_a!r}: {di_emp_res}",
            )

        # [DI-P2-3] Compact comma-separated intervals ([0,0.8], [1,2.5], [-1,2]) and .csv/.tsv source separation
        di_compact_toks = [(t["sign"], t["magnitude"]) for t in extract_numeric_tokens("Intervals [0,0.8], [0,1], [1,2.5], and [-1,2] with N = 2,500.")]
        di_info_nums = INFORMATIVE_NUMBER_RE.findall("Intervals [0,0.8], [1,2.5], and [-1,2] with N = 2,500.")
        di_csv_path = root / "table_1.csv"
        di_csv_path.write_text('\ufeffGroup,Wave,N,Est,Lo,Hi\n"Control\ncohort",2,500,0.4,0,0.8\n', encoding="utf-8")
        di_tsv_path = root / "table_2.tsv"
        di_tsv_path.write_text("Group\tWave\tN\tEst\tLo\tHi\nControl\t2\t500\t0.4\t0\t0.8\n", encoding="utf-8")
        di_csv_txt = read_source_file_text(di_csv_path)
        di_tsv_txt = read_source_file_text(di_tsv_path)
        di_dep_ms = root / "di_dep_compact.md"
        di_dep_ms.write_text(
            "# Study\n\n## 4. Results\n\nControl reached 0.4 [0,100] and [1000,200].\n\n"
            "## 5. Discussion\n\nBounds [0,100] and [1000,200] held.\n",
            encoding="utf-8",
        )
        di_dep_blocks, di_dep_spine = load_or_build_spine(di_dep_ms, companion_paths=[di_csv_path])
        _, di_dep_meta = build_scoped_context_envelope(di_dep_blocks, di_dep_spine, target_locator="Results")
        di_dep_items = {d["item"] for d in di_dep_meta["downstream_dependencies"]}
        di_csv_fused_bad = verify_curated_salience(
            after_text="Control reached 2,500 (Table 1).",
            source_texts=[di_csv_txt],
        )
        di_csv_compact_ok = verify_curated_salience(
            after_text="In Wave 2 (N = 500), Control cohort reached 0.4 (95% CI [0,0.8]; Table 1).",
            source_texts=[di_csv_txt],
        )
        require(
            di_compact_toks == [(None, "0"), (None, "0.8"), (None, "0"), (None, "1"), (None, "1"), (None, "2.5"), ("-", "1"), (None, "2"), (None, "2500")]
            and di_info_nums == ["0.8", "2.5", "-1", "N = 2,500"]
            and "Control cohort | 2 | 500 | 0.4 | 0 | 0.8" in di_csv_txt
            and "Control cohort | 2 | 500 | 0.4 | 0 | 0.8" in di_dep_spine["display_inventory"]["Table 1"]
            and "\ufeff" not in di_dep_spine["display_inventory"]["Table 1"]
            and {"100", "1000"} <= di_dep_items
            and "Control | 2 | 500 | 0.4 | 0 | 0.8" in di_tsv_txt
            and di_csv_fused_bad["status"] == "FAIL"
            and di_csv_compact_ok["status"] == "PASS",
            f"DI-P2-3 compact interval / CSV column separation failed: toks={di_compact_toks}, info={di_info_nums}, "
            f"csv={di_csv_txt!r}, deps={di_dep_items}, bad={di_csv_fused_bad}, ok={di_csv_compact_ok}",
        )

        # [DI-P2-4] Bare Greek beta0, mixed-row cand_dest_mags, Mode R zero-format reconciliation, Check C zero family, and 0.0 swap exemption
        di_greek_toks = [
            t["magnitude"]
            for t in extract_numeric_tokens(
                "The intercept β0 and β\u03020 were 0.4, while β\u0302_0, y'_0, y′_0, y″_0, \\|x\\|_0, ‖x‖_0, and ℓ_0 converged."
            )
        ]
        di_oneway_prec_bad = verify_curated_salience(
            after_text="Control reached 0.00 (Table 1).",
            source_texts=["Table 1.\n| Subgroup | Est |\n| Control | 0 |"],
        )
        di_mixed_zero_tbl = (
            "Table 1. Subgroup bounds.\n"
            "| Subgroup | Est | Lower | Upper |\n"
            "| Treatment | 0.5 | 0 | 1.0 |\n"
            "| Control | 0.4 | 0.0 | 0.8 |"
        )
        di_mixed_om_ok = verify_curated_salience(
            after_text="Treatment reached 0.5 and Control reached 0.4 (Table 1).",
            source_texts=[di_mixed_zero_tbl],
            before_text="Treatment reached 0.5 and Control reached 0.4 (95% CI [0, 0.8]; Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Control bound 0", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
                {"value_or_entity": "Control bound 0.8", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
            ],
        )
        di_rev_zero_om_ok = verify_curated_salience(
            after_text="Control reached 0.4% with $0 loss (Table 1).",
            source_texts=["Table 1.\n| Subgroup | Est | Lower | Upper | Loss |\n| Control | 0.4% | 0 | 0.8 | $0 |"],
            before_text="Control reached 0.4% (95% CI [0.0, 0.8]) with $0.00 loss (Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Control bound 0.0", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
                {"value_or_entity": "Control bound 0.8", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
            ],
        )
        di_zero_orphan_unack = verify_curated_salience(
            after_text="Control reached 0.4 (Table 1).",
            source_texts=["Table 1.\n| Subgroup | Est | Shift |\n| Control | 0.4 | 0.0% |"],
            before_text="Control reached 0.4 with 0.0% shift (Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Control shift 0%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subgroup"},
            ],
            downstream_dependencies=[
                {
                    "item": "0.0%",
                    "kind": "numeric_value",
                    "downstream_locations": [{"block_id": "P020", "section_role": "discussion", "section_heading": "Discussion"}],
                }
            ],
            cross_section_sync_alerts=[],
        )
        di_zero_orphan_ack = verify_curated_salience(
            after_text="Control reached 0.4 (Table 1).",
            source_texts=["Table 1.\n| Subgroup | Est | Shift |\n| Control | 0.4 | 0.0% |"],
            before_text="Control reached 0.4 with 0.0% shift (Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Control shift 0%", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subgroup"},
            ],
            downstream_dependencies=[
                {
                    "item": "0.0%",
                    "kind": "numeric_value",
                    "downstream_locations": [{"block_id": "P020", "section_role": "discussion", "section_heading": "Discussion"}],
                }
            ],
            cross_section_sync_alerts=[{"affected_section": "Discussion", "severity_class": "Class B", "issue": "Update 0% shift reference"}],
        )
        di_zero_swap_exempt_ok = verify_curated_salience(
            after_text="Treatment's 95% CI [0.1, 0.7] remained above 0.0 (Table 1).",
            source_texts=[
                "Table 1.\n| Subgroup | Est | Lower | Upper |\n| Control | 0.0 | -0.2 | 0.2 |\n| Treatment | 0.4 | 0.1 | 0.7 |"
            ],
        )
        require(
            di_greek_toks == ["0.4"]
            and di_oneway_prec_bad["status"] == "FAIL"
            and any(f["code"] == "UNVERIFIED_NUMBER_IN_PROSE" and f["tokens"] == ["0.00"] for f in di_oneway_prec_bad["findings"])
            and di_mixed_om_ok["status"] == "PASS"
            and di_rev_zero_om_ok["status"] == "PASS"
            and di_zero_orphan_unack["status"] == "FAIL"
            and any(f["code"] == "UNACKNOWLEDGED_DOWNSTREAM_ORPHAN" for f in di_zero_orphan_unack["findings"])
            and di_zero_orphan_ack["status"] == "PASS_WITH_CLASS_B_SYNC_CHECKLIST"
            and di_zero_swap_exempt_ok["status"] == "PASS",
            f"DI-P2-4 regressions failed: greek={di_greek_toks}, prec={di_oneway_prec_bad}, mixed={di_mixed_om_ok}, "
            f"rev={di_rev_zero_om_ok}, unack={di_zero_orphan_unack}, ack={di_zero_orphan_ack}, swap={di_zero_swap_exempt_ok}",
        )

        # Greptile P1 (x3) + Codex P2 (x2) surgical regressions:
        # [GP-1] Unstyled .docx body sentences starting with "Supplementary ..." stay paragraphs and preserve Results/Discussion roles
        gp1_docx = root / "gp1_supp_body_sentence.docx"
        with zipfile.ZipFile(gp1_docx, "w") as zf_gp1:
            zf_gp1.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="paragraph" w:styleId="H1"><w:name w:val="Heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="H2"><w:name w:val="Heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
                "</w:styles>",
            )
            zf_gp1.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>Empirical Evaluation of Household Flood Adaptation Across River Basins</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>1. Introduction</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>Supplementary analyses confirm this pattern.</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>2. Methods</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>Appendix A provides full derivations.</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>S1 and S2 denote the two scenarios:</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>(S1) Baseline household specification</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>3. Results</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>The estimate was 0.4 (Table 1).</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>4. Discussion</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>Policy implications follow from these results.</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>References</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>Smith (2020). Survey design.</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>S2. Additional Results</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>Table S1 reports -1.9%.</w:t></w:r></w:p>"
                "</w:body></w:document>",
            )
        gp1_resp_docx = root / "gp1_resp_letter.docx"
        with zipfile.ZipFile(gp1_resp_docx, "w") as zf_gp1r:
            zf_gp1r.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="paragraph" w:styleId="H1"><w:name w:val="Heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="H2"><w:name w:val="Heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
                "</w:styles>",
            )
            zf_gp1r.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>Point-by-Point Response to Reviewers for Manuscript WRR-2026-0142</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="H2"/></w:pPr><w:r><w:t>Reviewer 1: Comments on Results</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>We clarified Table 1 shifts of -3.8%.</w:t></w:r></w:p>"
                "</w:body></w:document>",
            )
        gp1_blocks, gp1_spine = load_or_build_spine(gp1_docx)
        gp1_supp_blk = next(b for b in gp1_blocks if "Supplementary analyses confirm" in b["text"])
        gp1_s1_denote_blk = next(b for b in gp1_blocks if "S1 and S2 denote" in b["text"])
        gp1_s1_paren_blk = next(b for b in gp1_blocks if "(S1) Baseline" in b["text"])
        gp1_roles = {s["heading"]: s["role"] for s in gp1_spine["section_map"]}
        gp1_r_blocks, gp1_r_spine = load_or_build_spine(gp1_resp_docx)
        _, gp1_r_meta = build_scoped_context_envelope(gp1_r_blocks, gp1_r_spine, target_locator="Reviewer 1")
        require(
            gp1_supp_blk["kind"] == "paragraph"
            and gp1_supp_blk["is_heading"] is False
            and gp1_s1_denote_blk["is_heading"] is False
            and gp1_s1_paren_blk["is_heading"] is False
            and gp1_roles.get("3. Results") == "results"
            and gp1_roles.get("4. Discussion") == "discussion"
            and gp1_roles.get("S2. Additional Results") == "supplement"
            and gp1_r_meta["target_role"] == "response_letter"
            and _bce_mod._is_non_title_top_heading("Supplementary analyses confirm this pattern.") is False
            and _bce_mod._is_non_title_top_heading("# Supplementary analyses confirm this pattern") is False
            and _bce_mod._is_non_title_top_heading("Appendixes and Supplementary Data are archived on Zenodo") is False
            and _bce_mod._is_non_title_top_heading("Supplementary Information is available online") is False
            and _bce_mod._is_non_title_top_heading("S1 and S2 denote the two scenarios:") is False
            and _bce_mod._is_non_title_top_heading("# Point-by-Point Response to Reviewers for Manuscript WRR-2026-0142") is True,
            f"GP-1 body sentence hijacked section roles: blk={gp1_supp_blk}, roles={gp1_roles}, resp={gp1_r_meta}",
        )

        # [GP-2] Single-digit interval bounds ('0' in '[0, 0.8]' + 'lower bound of 0' in Discussion) trigger Class B sync
        gp2_ms = root / "gp2_zero_bound_dep.md"
        gp2_ms.write_text(
            "# Study\n\n## 1. Introduction\n\nRQ1: Does treatment shift uptake?\n\n"
            "## 4. Results\n\n### 4.1 Primary Contrast\n\n"
            "The estimate was 0.4 (95% CI [0, 0.8]; Table 1).\n\n"
            "## 5. Discussion\n\n"
            "Because the interval reached a lower bound of 0, the effect remained borderline.\n\n"
            "## Tables\n\nTable 1. Contrast.\n\n| Group | Est | Lower | Upper |\n|---|---|---|---|\n| Treatment | 0.4 | 0 | 0.8 |\n",
            encoding="utf-8",
        )
        gp2_blocks, gp2_spine = load_or_build_spine(gp2_ms)
        _, gp2_meta = build_scoped_context_envelope(gp2_blocks, gp2_spine, target_locator="4.1", mode="revise")
        gp2_dep_items = {d["item"] for d in gp2_meta["downstream_dependencies"]}
        gp2_tbl = "Table 1. Contrast.\n| Group | Est | Lower | Upper |\n| Treatment | 0.4 | 0 | 0.8 |"
        gp2_unack = verify_curated_salience(
            after_text="The estimate was 0.4 (Table 1).",
            source_texts=[gp2_tbl],
            before_text="The estimate was 0.4 (95% CI [0, 0.8]; Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Treatment 95% CI [0, 0.8]", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
            ],
            downstream_dependencies=gp2_meta["downstream_dependencies"],
            cross_section_sync_alerts=[],
        )
        gp2_ack = verify_curated_salience(
            after_text="The estimate was 0.4 (Table 1).",
            source_texts=[gp2_tbl],
            before_text="The estimate was 0.4 (95% CI [0, 0.8]; Table 1).",
            declared_omitted_to_display=[
                {"value_or_entity": "Treatment 95% CI [0, 0.8]", "display_ref": "Table 1", "rationale_tier": "non_shifting_interval"},
            ],
            downstream_dependencies=gp2_meta["downstream_dependencies"],
            cross_section_sync_alerts=[
                {"affected_section": "Discussion", "severity_class": "Class B", "issue": "Update lower bound of 0 in Discussion"},
            ],
        )
        require(
            "0" in gp2_dep_items
            and gp2_unack["status"] == "FAIL"
            and any(f["code"] == "UNACKNOWLEDGED_DOWNSTREAM_ORPHAN" and f["pruned_item"] == "0" for f in gp2_unack["findings"])
            and gp2_ack["status"] == "PASS_WITH_CLASS_B_SYNC_CHECKLIST"
            and _bce_mod._extract_entities_and_numbers("Scores were normalized to [0\u20131].")[0] == {}
            and _bce_mod._extract_entities_and_numbers("Scores were normalized to [0-1].")[0] == {}
            and _bce_mod._extract_entities_and_numbers("Scores were normalized to a 0\u20131 interval.")[0] == {}
            and {"0.4", "0", "1"} <= set(_bce_mod._extract_entities_and_numbers("After normalized covariates, the estimate was 0.4 [0, 1].")[0].keys())
            and "0" in _bce_mod._extract_entities_and_numbers("Because the 95% CI included 0, the effect remained borderline.")[0],
            f"GP-2 single-digit interval bound downstream orphan check failed: items={gp2_dep_items}, unack={gp2_unack}, ack={gp2_ack}",
        )

        # [GP-3 & CX-1] Zero estimates & unsigned single-digit counts do NOT bypass CROSS_ENTITY_NUMBER_SWAP
        gp3_zero_tbl = "Table 1.\n| Subgroup | Est | Lower | Upper |\n| Control | 0.0 | -0.2 | 0.2 |\n| Treatment | 0.4 | 0.1 | 0.7 |"
        gp3_count_tbl = "Table 1.\n| Subgroup | Events |\n| Control | 8 |\n| Treatment | 9 |"
        for gp3_bad_zero_txt in (
            "Treatment had an estimate of 0.0 (Table 1).",
            "Treatment had an estimate (across all sensitivity specifications) of 0.0 (Table 1).",
            "Treatment was 0.0 (Table 1).",
            "Treatment = 0.0 (Table 1).",
            "Treatment reached 0 (Table 1).",
        ):
            gp3_z_res = verify_curated_salience(after_text=gp3_bad_zero_txt, source_texts=[gp3_zero_tbl])
            require(
                gp3_z_res["status"] == "FAIL"
                and any(f["code"] == "CROSS_ENTITY_NUMBER_SWAP" for f in gp3_z_res["findings"]),
                f"GP-3 failed to flag plain-zero CROSS_ENTITY_NUMBER_SWAP on {gp3_bad_zero_txt!r}: {gp3_z_res}",
            )
        for gp3_ok_zero_txt in (
            "Treatment's 95% CI [0.1, 0.7] remained above (across all sensitivity specifications) 0.0 (Table 1).",
            "Treatment's 95% CI [0.1, 0.7] did not include 0.0 (Table 1).",
        ):
            gp3_z_ok = verify_curated_salience(after_text=gp3_ok_zero_txt, source_texts=[gp3_zero_tbl])
            require(
                gp3_z_ok["status"] == "PASS",
                f"GP-3 falsely flagged inequality plain-zero {gp3_ok_zero_txt!r}: {gp3_z_ok}",
            )
        gp3_count_swap = verify_curated_salience(
            after_text="Control had 9 events, whereas Treatment had 8 events (Table 1).",
            source_texts=[gp3_count_tbl],
        )
        gp3_count_ok = verify_curated_salience(
            after_text="Control had 8 events, whereas Treatment had 9 events (Table 1).",
            source_texts=[gp3_count_tbl],
        )
        gp3_meth_const_ok = verify_curated_salience(
            after_text="Across 3 saved repetitions, Treatment had 9 events (Table 1).",
            source_texts=[
                "Methods: Confidence intervals are conditional on 3 saved repetitions.",
                "Table 1.\n| Subgroup | Events |\n| Control | 3 |\n| Treatment | 9 |",
            ],
        )
        gp3_meth_const_swap_bad = verify_curated_salience(
            after_text="Across 3 saved repetitions, Treatment had 3 events (Table 1).",
            source_texts=[
                "Methods: Confidence intervals are conditional on 3 saved repetitions.",
                "Table 1.\n| Subgroup | Events |\n| Control | 3 |\n| Treatment | 9 |",
            ],
        )
        gp3_compared_bleed_bad = verify_curated_salience(
            after_text="Treatment had 8 events compared with baseline (Table 1).",
            source_texts=["Methods: We evaluated 8 models compared with baseline.", gp3_count_tbl],
        )
        gp3_tail_bleed_bad = verify_curated_salience(
            after_text="Treatment had 8 events (Table 1).",
            source_texts=["Methods: We ran 8 simulations before tabulating clinical events.", gp3_count_tbl],
        )
        gp3_caption_swap_bad = verify_curated_salience(
            after_text="Control had 9 events, whereas Treatment had 8 events (Table 1).",
            source_texts=[
                "Table 1. Counts (8 events vs 9 events across groups).\n| Subgroup | Events |\n| Control | 8 |\n| Treatment | 9 |"
            ],
        )
        require(
            gp3_count_swap["status"] == "FAIL"
            and len([f for f in gp3_count_swap["findings"] if f["code"] == "CROSS_ENTITY_NUMBER_SWAP"]) == 2
            and gp3_count_ok["status"] == "PASS"
            and gp3_meth_const_ok["status"] == "PASS"
            and gp3_meth_const_swap_bad["status"] == "FAIL"
            and any(f["code"] == "CROSS_ENTITY_NUMBER_SWAP" for f in gp3_meth_const_swap_bad["findings"])
            and gp3_compared_bleed_bad["status"] == "FAIL"
            and any(f["code"] == "CROSS_ENTITY_NUMBER_SWAP" for f in gp3_compared_bleed_bad["findings"])
            and gp3_tail_bleed_bad["status"] == "FAIL"
            and any(f["code"] == "CROSS_ENTITY_NUMBER_SWAP" for f in gp3_tail_bleed_bad["findings"])
            and gp3_caption_swap_bad["status"] == "FAIL"
            and len([f for f in gp3_caption_swap_bad["findings"] if f["code"] == "CROSS_ENTITY_NUMBER_SWAP"]) == 2,
            f"GP-3/CX-1 single-digit count swap checks failed: swap={gp3_count_swap}, ok={gp3_count_ok}, "
            f"meth_ok={gp3_meth_const_ok}, meth_bad={gp3_meth_const_swap_bad}",
        )

        # [CX-2] Limit bootstrap conservation exemption to confirmed count-confusion / bootstrap-echo occurrences in before_text
        cx2_sample_drop_bad = verify_curated_salience(
            after_text="Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used 5000 bootstrap resamples.\nTable 1: Control N = 5000, Treatment N = 1400."],
            before_text="Control included 5000 participants and Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        cx2_gen_fix_ok = verify_curated_salience(
            after_text="Rumination fell by -3.8%.",
            source_texts=["Methods: Uncertainty used 2,000 bootstrap resamples.\n| Subscale | Shift |\n| Rumination | -3.8% |"],
            before_text="Across 2,000 generative runs, Rumination fell by -3.8%.",
            declared_omitted_to_display=[],
        )
        cx2_echo_fix_ok = verify_curated_salience(
            after_text="Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used 5000 bootstrap resamples.\nTable 1: Treatment N = 1400."],
            before_text="Using 5000 bootstrap resamples, Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        cx2_mixed_drop_bad = verify_curated_salience(
            after_text="Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used 5000 bootstrap resamples.\nTable 1: Control N = 5000, Treatment N = 1400."],
            before_text="Across 5000 generative runs, Control included 5000 participants and Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        cx2_partic_using_boot_bad = verify_curated_salience(
            after_text="Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used 5000 bootstrap resamples.\nTable 1: Control N = 5000, Treatment N = 1400."],
            before_text="We analyzed 5000 participants using bootstrap resamples, while Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        cx2_nonparam_echo_ok = verify_curated_salience(
            after_text="Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used 5000 nonparametric bootstrap resamples.\nTable 1: Treatment N = 1400."],
            before_text="Using 5000 nonparametric bootstrap resamples, Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        cx2_paren_b_echo_ok = verify_curated_salience(
            after_text="Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used bootstrap resamples (B = 5000).\nTable 1: Treatment N = 1400."],
            before_text="Using bootstrap resamples (B = 5000), Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        require(
            cx2_sample_drop_bad["status"] == "FAIL"
            and any(f["code"] == "UNDECLARED_OMITTED_NUMBER" and f["tokens"] == ["5000"] for f in cx2_sample_drop_bad["findings"])
            and cx2_gen_fix_ok["status"] == "PASS"
            and cx2_echo_fix_ok["status"] == "PASS"
            and cx2_mixed_drop_bad["status"] == "FAIL"
            and any(f["code"] == "UNDECLARED_OMITTED_NUMBER" and f["tokens"] == ["5000"] for f in cx2_mixed_drop_bad["findings"])
            and cx2_partic_using_boot_bad["status"] == "FAIL"
            and any(f["code"] == "UNDECLARED_OMITTED_NUMBER" and f["tokens"] == ["5000"] for f in cx2_partic_using_boot_bad["findings"])
            and cx2_nonparam_echo_ok["status"] == "PASS"
            and cx2_paren_b_echo_ok["status"] == "PASS",
            f"CX-2 bootstrap conservation exemption checks failed: sample_bad={cx2_sample_drop_bad}, "
            f"gen_ok={cx2_gen_fix_ok}, echo_ok={cx2_echo_fix_ok}, mixed_bad={cx2_mixed_drop_bad}",
        )

        # DeepInvestigator 8xP1 + 4xP2 surgical regressions (P1-1..P1-8, P2-1..P2-4):
        import verify_delegate_numbers as _vdn_mod

        # [DI2-P1-1, P1-2, P2-1, P2-2] .docx & .md heading promotion guards, S1.1 levels, supplement resume, and References rebuttal isolation
        di2_docx = root / "di2_docx_headings.docx"
        with zipfile.ZipFile(di2_docx, "w") as zf_di2:
            zf_di2.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="paragraph" w:styleId="H1"><w:name w:val="Heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="H2"><w:name w:val="Heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
                "</w:styles>",
            )
            zf_di2.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>Longitudinal Assessment of Household Flood Adaptation Across River Basins</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>1. Introduction</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>3 Supplementary robustness checks confirm this pattern.</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>12 Participants completed Wave 2</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>2. Methods</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>S1: Baseline Flood Scenario</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>S1.1 Flood Depth Grid</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>3. Results</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>The estimate was 0.4 (Table 1).</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>4. Discussion</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>Implications hold across basins.</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>References</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>14. Smith, J., Dynamic Rebuttal in Policy Debates, Water Resour. Res., 57, e2021WR001</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>15. Response to Flood Critiques (2021) https://doi.org/10.1029/2021WR001</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>Leakage sentinel 999.1 after rebuttal reference.</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H2"/></w:pPr><w:r><w:t>Supplementary Text S1</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>S1: Scenario Matrix:</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>S1.1 Extended Calibration</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>Table S1 reports -1.9%.</w:t></w:r></w:p>"
                "</w:body></w:document>",
            )
        di2_blocks, di2_spine = load_or_build_spine(di2_docx)
        di2_by_txt = {b["text"]: b for b in di2_blocks}
        di2_roles = {s["heading"]: s["role"] for s in di2_spine["section_map"]}
        di2_md_blocks, _ = extract_from_markdown(
            "# Empirical Flood Study Across River Basins\n\n"
            "1. Introduction\n\n"
            "3 Supplementary robustness checks confirm this pattern.\n\n"
            "12 Participants completed Wave 2\n\n"
            "2.1 Results show strong agreement\n\n"
            "2.1 Primary Contrast\n\n"
            "Estimate was 0.4.\n\n"
            "## References\n\n"
            "14. Smith, J., Dynamic Rebuttal in Policy Debates, Water Resour. Res., 57, e2021WR001\n\n"
            "15. Appendix of Metrics (2022) doi:10.1029/2022WR002\n\n"
            "Ref body 888.2 should stay excluded.\n\n"
            "## Supplementary Text S1\n\n"
            "Supplement body -1.9%.\n\n"
            "## Online Supplementary Methods\n\n"
            "Online supplement details.\n"
        )
        di2_md_by_txt = {b["text"]: b for b in di2_md_blocks}
        di2_md_spine = orig_build_spine(di2_md_blocks, "sha_di2_md")
        di2_md_roles = {s["heading"]: s["role"] for s in di2_md_spine["section_map"]}
        require(
            di2_by_txt["S1: Baseline Flood Scenario"]["is_heading"] is False
            and di2_by_txt["S1.1 Flood Depth Grid"]["is_heading"] is False
            and di2_by_txt["3 Supplementary robustness checks confirm this pattern."]["is_heading"] is False
            and di2_by_txt["12 Participants completed Wave 2"]["is_heading"] is False
            and di2_by_txt["S1: Scenario Matrix:"]["is_heading"] is False
            and di2_by_txt["S1.1 Extended Calibration"]["is_heading"] is True
            and di2_by_txt["S1.1 Extended Calibration"]["heading_level"] == 2
            and "Leakage sentinel 999.1 after rebuttal reference." not in di2_by_txt
            and di2_roles.get("3. Results") == "results"
            and di2_roles.get("4. Discussion") == "discussion"
            and di2_roles.get("Supplementary Text S1") == "supplement"
            and di2_roles.get("S1.1 Extended Calibration") == "supplement"
            and _bce_mod._infer_heading_level_from_text("S1.1 Submodel", 1) == 2
            and _bce_mod._infer_heading_level_from_text("Section S1.1.2 Details", 1) == 3
            and di2_md_by_txt["1. Introduction"]["is_heading"] is True
            and di2_md_by_txt["2.1 Primary Contrast"]["is_heading"] is True
            and di2_md_by_txt["3 Supplementary robustness checks confirm this pattern."]["is_heading"] is False
            and di2_md_by_txt["12 Participants completed Wave 2"]["is_heading"] is False
            and di2_md_by_txt["2.1 Results show strong agreement"]["is_heading"] is False
            and "Ref body 888.2 should stay excluded." not in di2_md_by_txt
            and di2_md_roles.get("Supplementary Text S1") == "supplement"
            and di2_md_roles.get("Online Supplementary Methods") == "supplement"
            and _bce_mod._is_non_title_top_heading("# Rebuttal Letter") is True
            and _bce_mod._is_non_title_top_heading("# Cover Letter") is True
            and _bce_mod._is_non_title_top_heading("14. Smith, Dynamic Rebuttal in Policy Debates") is False
            and _bce_mod._is_resumable_back_heading("Response to Reviewers (2021)") is False,
            f"DI2 P1-1/P1-2/P2-1/P2-2 heading/back-matter checks failed: docx_roles={di2_roles}, md_roles={di2_md_roles}",
        )

        # [DI2-P1-3, P1-4, P2-3] Unit-interval prefix bleed fix, Discussion CI-bound phrasings, and between/N=8/count extractions
        di2_p13_ci = _bce_mod._extract_entities_and_numbers("Standardized effect: 0.4 (95% CI [0, 1]; Table 1).")[0]
        di2_p13_punct = _bce_mod._extract_entities_and_numbers("Bounded outcome: 0.4 ([0, 1]).")[0]
        di2_p13_unit_ok = _bce_mod._extract_entities_and_numbers("Scores were rescaled into the unit interval [0, 1].")[0]
        di2_p14_ms = root / "di2_p14_disc_zero.md"
        di2_p14_ms.write_text(
            "# Study\n\n## 1. Introduction\n\nRQ1: Does treatment shift uptake?\n\n"
            "## 4. Results\n\n### 4.1 Primary Contrast\n\n"
            "The estimate was 0.4 (95% CI [0, 0.8]; Table 1).\n\n"
            "## 5. Discussion\n\n"
            "Because the 95% confidence interval did not exclude 0 and the lower bound of the confidence interval was 0, the effect remained borderline.\n\n"
            "## Tables\n\nTable 1. Contrast.\n\n| Group | Est | Lower | Upper |\n|---|---|---|---|\n| Treatment | 0.4 | 0 | 0.8 |\n",
            encoding="utf-8",
        )
        di2_p14_blocks, di2_p14_spine = load_or_build_spine(di2_p14_ms)
        _, di2_p14_meta = build_scoped_context_envelope(di2_p14_blocks, di2_p14_spine, target_locator="4.1", mode="revise")
        di2_p14_items = {d["item"] for d in di2_p14_meta["downstream_dependencies"]}
        require(
            {"0", "1", "0.4"} <= set(di2_p13_ci.keys())
            and {"0", "1", "0.4"} <= set(di2_p13_punct.keys())
            and di2_p13_unit_ok == {}
            and "0" in di2_p14_items
            and "0" in _bce_mod._extract_entities_and_numbers("Because the 95% confidence interval did not exclude 0, inference was cautious.")[0]
            and "0" in _bce_mod._extract_entities_and_numbers("The lower bound of the confidence interval was 0.")[0]
            and "0" in _bce_mod._extract_entities_and_numbers("The 95% CI remained strictly above 0.")[0]
            and {"0", "0.8"} <= set(_bce_mod._extract_entities_and_numbers("The 95% CI bounds between 0 and 0.8 were wide.")[0].keys())
            and "8" in _bce_mod._extract_entities_and_numbers("Subgroup sample had N = 8 and n = 8.")[0]
            and "8" in _bce_mod._extract_entities_and_numbers("Clinical events (n = 8) were rare.")[0]
            and "8" in _bce_mod._extract_entities_and_numbers("Clinical events (8) were rare.")[0]
            and "8" in _bce_mod._extract_entities_and_numbers("Rare outcomes (events = 8) were tracked.")[0],
            f"DI2 P1-3/P1-4/P2-3 downstream extraction checks failed: p13_ci={di2_p13_ci}, p14={di2_p14_items}",
        )

        # [DI2-P1-5, P1-6, P1-7] Digit-bearing table headers, -ies/-es stems, peer-predication block on unstructured counts, and CSV finite-verb guard
        di2_hdr_sep_tbl = "Table 1.\n| Subgroup | 30-day Events |\n|---|---|\n| Control | 8 |\n| Treatment | 9 |"
        di2_hdr_spine_tbl = "[T01] Table 1.\nSubgroup | 8-Week Events\nControl | 8\nTreatment | 9"
        di2_hdr_csv_tbl = "Subgroup,8-Week Events\nControl,8\nTreatment,9"
        di2_ies_tbl = "Table 1.\n| Subgroup | Categories |\n| Control | 3 |\n| Treatment | 7 |"
        di2_generic_cnt_tbl = "Table 1.\n| Subgroup | Count |\n| Control | 8 |\n| Treatment | 9 |"
        require(
            _vdn_mod._normalize_count_noun_stem("categories") == "category"
            and _vdn_mod._normalize_count_noun_stem("losses") == "loss"
            and _vdn_mod._normalize_count_noun_stem("batches") == "batch"
            and len(_vdn_mod._parse_structured_rows([di2_hdr_sep_tbl])) == 2
            and len(_vdn_mod._parse_structured_rows([di2_hdr_spine_tbl])) == 2
            and len(_vdn_mod._parse_structured_rows([di2_hdr_csv_tbl])) == 2
            and verify_curated_salience("Treatment had 8 events (Table 1).", [di2_hdr_sep_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment had 8 events (Table 1).", [di2_hdr_spine_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment had 8 events (Table 1).", ["Methods: Protocol tracked 8 events.", di2_hdr_spine_tbl])["status"] == "FAIL"
            and verify_curated_salience("Across 3 categories, Treatment had 3 categories (Table 1).", ["Methods: Survey used 3 categories.", di2_ies_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment had 8 events (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment promptly recorded 8 events (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("With 8 events in Treatment, rates shifted (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("Using 5 folds, Treatment had 9 events (Table 1).", ["Methods: CV used 5 folds.", "Table 1.\n| Subgroup | Count |\n| Control | 5 |\n| Treatment | 9 |"])["status"] == "PASS"
            and verify_curated_salience("With 3 seeds, Treatment had 9 events (Table 1).", ["Methods: Runs used 3 seeds.", "Table 1.\n| Subgroup | Count |\n| Control | 3 |\n| Treatment | 9 |"])["status"] == "PASS"
            and verify_curated_salience("Over 4 waves, Treatment had 9 events (Table 1).", ["Methods: Panel spanned 4 waves.", "Table 1.\n| Subgroup | Count |\n| Control | 4 |\n| Treatment | 9 |"])["status"] == "PASS"
            and _vdn_mod._parse_structured_rows(["[P010] Across 3 saved repetitions, confidence intervals were computed."]) == []
            and _vdn_mod._parse_structured_rows(["[P011] Across 3 saved repetitions, confidence intervals are wide"]) == [],
            "DI2 P1-5/P1-6/P1-7 table-header, peer-predication, or CSV-prose checks failed",
        )

        # [DI2-P1-8, P2-4] Retained bootstrap rewording conservation & zero-family null/CI-crossing swap exemptions
        di2_boot_reword_resamples_bad = verify_curated_salience(
            after_text="Across 5000 resamples, Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used 5000 bootstrap resamples.\nTable 1: Control N = 5000, Treatment N = 1400."],
            before_text="Using 5000 bootstrap resamples, Control included 5000 participants and Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        di2_boot_reword_beq_bad = verify_curated_salience(
            after_text="With B = 5000, Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used bootstrap (B = 5000).\nTable 1: Control N = 5000, Treatment N = 1400."],
            before_text="Using bootstrap (B = 5000), Control included 5000 participants and Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        di2_boot_short_paren_ok = verify_curated_salience(
            after_text="Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used bootstrap (B = 5000).\nTable 1: Treatment N = 1400."],
            before_text="Using bootstrap (B = 5000), Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        di2_zero_ci_tbl = "Table 1.\n| Subgroup | Est | Lower | Upper |\n| Control | 0.0 | -0.3 | 0.3 |\n| Treatment | 0.3 | -0.1 | 0.7 |"
        di2_zero_pct_tbl = "Table 1.\n| Subgroup | Shift | Lower | Upper |\n| Control | 0.0% | -1.2% | 1.2% |\n| Treatment | +4.2% | -0.3% | +8.7% |"
        di2_zero_usd_tbl = "Table 1.\n| Subgroup | Gain |\n| Control | $0 |\n| Treatment | $45 |"
        require(
            di2_boot_reword_resamples_bad["status"] == "FAIL"
            and any(f["code"] == "UNDECLARED_OMITTED_NUMBER" and f["tokens"] == ["5000"] for f in di2_boot_reword_resamples_bad["findings"])
            and di2_boot_reword_beq_bad["status"] == "FAIL"
            and any(f["code"] == "UNDECLARED_OMITTED_NUMBER" and f["tokens"] == ["5000"] for f in di2_boot_reword_beq_bad["findings"])
            and di2_boot_short_paren_ok["status"] == "PASS"
            and verify_curated_salience("Treatment's shift remained above 0% (Table 1).", [di2_zero_pct_tbl])["status"] == "PASS"
            and verify_curated_salience("The 95% confidence interval for Treatment included 0% (Table 1).", [di2_zero_pct_tbl])["status"] == "PASS"
            and verify_curated_salience("Treatment's 95% CI [-0.1, 0.7] included 0 (Table 1).", [di2_zero_ci_tbl])["status"] == "PASS"
            and verify_curated_salience("Centered at 0, Treatment reached 0.4 (Table 1).", [gp3_zero_tbl])["status"] == "PASS"
            and verify_curated_salience("Anchored at 0%, Treatment rose by +4.2% (Table 1).", [di2_zero_pct_tbl])["status"] == "PASS"
            and verify_curated_salience("Relative to a null value of 0, Treatment reached 0.4 (Table 1).", [gp3_zero_tbl])["status"] == "PASS"
            and verify_curated_salience("Relative to a benchmark of $0, Treatment gained $45 (Table 1).", [di2_zero_usd_tbl])["status"] == "PASS"
            and verify_curated_salience("Treatment's lower bound was >= 0 and ≤ 0.4 (Table 1).", [gp3_zero_tbl])["status"] == "PASS"
            and verify_curated_salience("Treatment had a shift of 0% (Table 1).", [di2_zero_pct_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment included 0 (Table 1).", [gp3_zero_tbl])["status"] == "FAIL",
            f"DI2 P1-8/P2-4 checks failed: boot_res={di2_boot_reword_resamples_bad}, boot_beq={di2_boot_reword_beq_bad}",
        )

        # [DI2-Review] Subsection role non-hijacking, block-0 dotless H1, colon interval guard, headless n=/d= rows, peer 'with'/'over' frames, participial CSV prose, and unparenthesized ref isolation
        di2_sub_md_blocks, _ = extract_from_markdown(
            "# 1. Introduction\n\nGap.\n\n"
            "# 2. Methods\n\n## 2.1 Primary Survey\n\nSurvey.\n\n## 2.2 Supplementary Data\n\nTax records.\n\n"
            "# 3. Results\n\n## 3.1 Main Effect\n\n0.45.\n\n## 3.2 Supporting Evidence from Interviews\n\nField notes.\n\n"
            "# 4. Discussion\n\nSynthesis.\n\n"
            "# References\n\n14. Supplementary Data in Clinical Trials, Lancet, 398, 112-120, 2021\n\nLeakage 777.7.\n"
        )
        di2_sub_spine = orig_build_spine(di2_sub_md_blocks, "sha_di2_sub")
        di2_sub_roles = {s["heading"]: s["role"] for s in di2_sub_spine["section_map"]}
        di2_sub_docx = root / "di2_sub_methods_supp.docx"
        with zipfile.ZipFile(di2_sub_docx, "w") as zf_sub:
            zf_sub.writestr(
                "word/styles.xml",
                f'<w:styles xmlns:w="{W}">'
                '<w:style w:type="paragraph" w:styleId="H1"><w:name w:val="Heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
                '<w:style w:type="paragraph" w:styleId="H2"><w:name w:val="Heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
                "</w:styles>",
            )
            zf_sub.writestr(
                "word/document.xml",
                f'<w:document xmlns:w="{W}"><w:body>'
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>1 Introduction and Theoretical Framework for Coupled Flood Adaptation</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>2. Methods</w:t></w:r></w:p>'
                '<w:p><w:pPr><w:pStyle w:val="H2"/></w:pPr><w:r><w:t>2.1 Supplementary Data</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>S1 Baseline Flood Scenario</w:t></w:r></w:p>"
                '<w:p><w:pPr><w:pStyle w:val="H1"/></w:pPr><w:r><w:t>3. Results</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>Estimate was 0.4.</w:t></w:r></w:p>"
                "</w:body></w:document>",
            )
        di2_sub_dblocks, di2_sub_dspine = load_or_build_spine(di2_sub_docx)
        di2_sub_dby_txt = {b["text"]: b for b in di2_sub_dblocks}
        di2_sub_droles = {s["heading"]: s["role"] for s in di2_sub_dspine["section_map"]}
        di2_headless_stat_tbl = "Table 1.\n| Control | n = 8 | d = 0.42 |\n| Treatment | n = 9 | d = 0.85 |"
        di2_boot_resampling_iter_bad = verify_curated_salience(
            after_text="Across 5000 resampling iterations, Treatment included 1400 participants.",
            source_texts=["Methods: Uncertainty used 5000 bootstrap iterations.\nTable 1: Control N = 5000, Treatment N = 1400."],
            before_text="Using 5000 bootstrap iterations, Control included 5000 participants and Treatment included 1400 participants.",
            declared_omitted_to_display=[],
        )
        require(
            di2_sub_roles.get("2.2 Supplementary Data") == "methods"
            and di2_sub_roles.get("3. Results") == "results"
            and di2_sub_roles.get("3.2 Supporting Evidence from Interviews") == "results"
            and di2_sub_roles.get("4. Discussion") == "discussion"
            and "Leakage 777.7." not in {b["text"] for b in di2_sub_md_blocks}
            and di2_sub_dby_txt["1 Introduction and Theoretical Framework for Coupled Flood Adaptation"]["is_heading"] is True
            and di2_sub_dby_txt["S1 Baseline Flood Scenario"]["is_heading"] is False
            and di2_sub_droles.get("1 Introduction and Theoretical Framework for Coupled Flood Adaptation") == "introduction"
            and di2_sub_droles.get("2.1 Supplementary Data") == "methods"
            and di2_sub_droles.get("3. Results") == "results"
            and {"0", "1"} <= set(_bce_mod._extract_entities_and_numbers("Effect standardized to the interval: 0 to 1.")[0].keys())
            and "0" in _bce_mod._extract_entities_and_numbers("Because the 95% confidence interval for Treatment's effect did not exclude 0, caution is warranted.")[0]
            and "0" in _bce_mod._extract_entities_and_numbers("Because the 95% CI narrowly excluded 0, caution is warranted.")[0]
            and {"0", "0.8"} <= set(_bce_mod._extract_entities_and_numbers("The 95% CI was between 0 and 0.8.")[0].keys())
            and len(_vdn_mod._parse_structured_rows([di2_headless_stat_tbl])) == 2
            and verify_curated_salience("Treatment had d = 0.42 (Table 1).", [di2_headless_stat_tbl])["status"] == "FAIL"
            and len(_vdn_mod._parse_structured_rows(["[T01] Table 1.\nSubgroup | 30 day Events\nControl | 8\nTreatment | 9"])) == 2
            and _vdn_mod._normalize_count_noun_stem("analyses") == "analysis"
            and _vdn_mod._normalize_count_noun_stem("indices") == "index"
            and _vdn_mod._normalize_count_noun_stem("caches") == "cache"
            and _vdn_mod._normalize_count_noun_stem("criteria") == "criterion"
            and verify_curated_salience("Treatment arm with 8 events improved (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment, with 8 events, improved (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment with the 8 events improved (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment ended with 8 events (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment had over 8 events (Table 1).", ["Methods: Protocol tracked 8 events.", di2_generic_cnt_tbl])["status"] == "FAIL"
            and verify_curated_salience("Treatment was evaluated with 3 seeds and had 9 events (Table 1).", ["Methods: Runs used 3 seeds.", "Table 1.\n| Subgroup | Count |\n| Control | 3 |\n| Treatment | 9 |"])["status"] == "PASS"
            and verify_curated_salience("Treatment was evaluated over 4 waves and had 9 events (Table 1).", ["Methods: Panel spanned 4 waves.", "Table 1.\n| Subgroup | Count |\n| Control | 4 |\n| Treatment | 9 |"])["status"] == "PASS"
            and _vdn_mod._parse_structured_rows(["[P010] Across 3 seeds, intervals derived from bootstrap"]) == []
            and _vdn_mod._parse_structured_rows(["In Control, 3 events were recorded"]) == []
            and di2_boot_resampling_iter_bad["status"] == "FAIL"
            and verify_curated_salience("The 95% confidence interval for Treatment's effect included 0 (Table 1).", [gp3_zero_tbl])["status"] == "PASS",
            f"DI2-Review regression checks failed: sub_roles={di2_sub_roles}, sub_droles={di2_sub_droles}",
        )

        # [DI2-P1-7 & P1-8 Final] CLI envelope --json (with spine + raw envelope fallback) & --source context_envelope.txt + Methods CSV-verb guard + 3 P1-8 bootstrap rewordings
        p17_tbl = "Table 1. Subgroup counts.\n| Subgroup | Events |\n|---|---|\n| Control | 3 |\n| Treatment | 9 |"
        p17_ms = root / "di2_p17_envelope_cli.md"
        p17_ms.write_text(
            "# Study Across 8 Basins\n\n"
            "## 1. Introduction\n\nRQ1: Does treatment reduce clinical events?\n\n"
            "## 2. Methods\n\nAcross 3 seeds, confidence intervals follow protocol\n\n"
            "## 3. Results\n\n### 3.1 Primary Contrast\n\n"
            "Across 3 seeds, Control had 3 events and Treatment had 9 events (Table 1).\n\n"
            "## 4. Discussion\n\nImplications hold across basins.\n\n"
            f"## Tables\n\n{p17_tbl}\n",
            encoding="utf-8",
        )
        p17_env_txt = root / "di2_p17_context_envelope.txt"
        p17_env_buf = io.StringIO()
        with contextlib.redirect_stdout(p17_env_buf):
            rc_p17_env = _bce_mod.main([str(p17_ms), "--target", "3.1", "--output", str(p17_env_txt), "--json"])
        p17_env_payload = json.loads(p17_env_buf.getvalue())
        p17_env_json = root / "di2_p17_envelope.json"
        p17_env_json.write_text(json.dumps(p17_env_payload), encoding="utf-8")
        p17_env_nospine = root / "di2_p17_envelope_nospine.json"
        p17_env_nospine.write_text(
            json.dumps({"status": "PASS", "meta": p17_env_payload["meta"], "envelope": p17_env_payload["envelope"]}),
            encoding="utf-8",
        )
        p17_before = root / "di2_p17_before.txt"
        p17_before.write_text("Across 3 seeds, Control had 3 events and Treatment had 9 events (Table 1).", encoding="utf-8")
        p17_good_reply = root / "di2_p17_good_reply.json"
        p17_good_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table 1 shows that with 3 seeds, Treatment had 9 events while Control matched baseline.",
                "declared_omitted_to_display": [{"value_or_entity": "Control 3", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        p17_swap_reply = root / "di2_p17_swap_reply.json"
        p17_swap_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table 1 shows that Treatment had 3 events.",
                "declared_omitted_to_display": [{"value_or_entity": "Treatment 9", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"}],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        p17_halluc_reply = root / "di2_p17_halluc_reply.json"
        p17_halluc_reply.write_text(
            json.dumps({
                "revised_target_prose": "Table 1 shows that Treatment had 5 events.",
                "declared_omitted_to_display": [
                    {"value_or_entity": "Control 3", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                    {"value_or_entity": "Treatment 9", "display_ref": "Table 1", "rationale_tier": "routine_conforming_subscale"},
                ],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }),
            encoding="utf-8",
        )
        require(rc_p17_env == 0 and "spine" in p17_env_payload, f"P1-7 envelope --json missing spine: {p17_env_payload.keys()}")
        for p17_mode_lbl, p17_src_args in (
            ("spine_json", ["--spine", str(p17_env_json)]),
            ("spine_nospine_fallback", ["--spine", str(p17_env_nospine)]),
            ("source_env_txt", ["--source", str(p17_env_txt)]),
        ):
            with contextlib.redirect_stdout(io.StringIO()):
                rc_p17_ok = verify_numbers_main(["--before", str(p17_before), "--reply-json", str(p17_good_reply), "--json", *p17_src_args])
            p17_swap_out = io.StringIO()
            with contextlib.redirect_stdout(p17_swap_out):
                rc_p17_swap = verify_numbers_main(["--before", str(p17_before), "--reply-json", str(p17_swap_reply), "--json", *p17_src_args])
            p17_halluc_out = io.StringIO()
            with contextlib.redirect_stdout(p17_halluc_out):
                rc_p17_halluc = verify_numbers_main(["--before", str(p17_before), "--reply-json", str(p17_halluc_reply), "--json", *p17_src_args])
            p17_swap_codes = {f["code"] for f in json.loads(p17_swap_out.getvalue())["findings"]}
            p17_halluc_codes = {f["code"] for f in json.loads(p17_halluc_out.getvalue())["findings"]}
            require(
                rc_p17_ok == 0
                and rc_p17_swap == 1
                and "CROSS_ENTITY_NUMBER_SWAP" in p17_swap_codes
                and rc_p17_halluc == 1
                and "UNVERIFIED_NUMBER_IN_PROSE" in p17_halluc_codes,
                f"P1-7 CLI verification failed under {p17_mode_lbl}: ok={rc_p17_ok}, swap={p17_swap_codes}, halluc={p17_halluc_codes}",
            )
        p17_meth_line = "Methods: Across 3 seeds, confidence intervals follow protocol"
        p17_meth_swap = verify_curated_salience("Treatment had 3 events (Table 1).", [p17_meth_line, p17_tbl])
        p17_pipe_lock = "  - [P004|2. Methods] Error = |Base - Memory| across 3 seeds."
        p17_pipe_swap = verify_curated_salience("Treatment had 3 events (Table 1).", [p17_pipe_lock, p17_tbl])
        p17_dep_env = root / "di2_p17_dep_envelope.txt"
        p17_dep_env.write_text(
            p17_env_txt.read_text(encoding="utf-8").replace(
                "7. ABSTRACT, HIGHLIGHTS & DOWNSTREAM DEPENDENCY LOCKS (SYNC ANCHORS — DO NOT EDIT):",
                "7. ABSTRACT, HIGHLIGHTS & DOWNSTREAM DEPENDENCY LOCKS (SYNC ANCHORS — DO NOT EDIT):\n"
                "  - Downstream Dependencies (pruning any item below is CLASS B; flag in `cross_section_sync_alerts`):\n"
                "    * numeric_value `9` -> P009(discussion)",
            ),
            encoding="utf-8",
        )
        p17_dep_out = io.StringIO()
        with contextlib.redirect_stdout(p17_dep_out):
            rc_p17_dep = verify_numbers_main(["--before", str(p17_before), "--reply-json", str(p17_swap_reply), "--json", "--source", str(p17_dep_env)])
        p17_dep_codes = {f["code"] for f in json.loads(p17_dep_out.getvalue())["findings"]}
        require(
            _vdn_mod._parse_structured_rows([p17_meth_line]) == []
            and _vdn_mod._parse_structured_rows(["Across 3 seeds, confidence intervals follow protocol"]) == []
            and _vdn_mod._parse_structured_rows([p17_pipe_lock]) == []
            and len(_vdn_mod._parse_structured_rows(["Group, Events\nBaseline, 12\nFollow-up, 9"])) == 2
            and len(_vdn_mod._parse_structured_rows(["Sector, Share\nSingle-use, 15%\nWater use, 85%"])) == 2
            and len(_vdn_mod._parse_structured_rows(["Stage, Count\nConfirmed, 120\nIncluded, 45"])) == 2
            and verify_curated_salience("With 3 seeds, Treatment had 9 events (Table 1).", [p17_meth_line, p17_tbl])["status"] == "PASS"
            and p17_meth_swap["status"] == "FAIL"
            and any(f["code"] == "CROSS_ENTITY_NUMBER_SWAP" for f in p17_meth_swap["findings"])
            and p17_pipe_swap["status"] == "FAIL"
            and any(f["code"] == "CROSS_ENTITY_NUMBER_SWAP" for f in p17_pipe_swap["findings"])
            and rc_p17_dep == 1
            and "UNACKNOWLEDGED_DOWNSTREAM_ORPHAN" in p17_dep_codes,
            f"P1-7 Methods/pipe/CSV/Section-7 checks failed: meth={p17_meth_swap}, pipe={p17_pipe_swap}, dep={p17_dep_codes}",
        )
        p18_src = ["Methods: Uncertainty used 5000 bootstrap resamples.\nTable 1: Control N = 5000, Treatment N = 1400."]
        p18_before = "Using 5000 bootstrap resamples, Control included 5000 participants and Treatment included 1400 participants."
        for p18_after in (
            "Using a 5000-iteration bootstrap, Treatment included 1400 participants.",
            "Using a 5000\u2011iteration bootstrap, Treatment included 1400 participants.",
            "Using bootstrap (n = 5000), Treatment included 1400 participants.",
            "Using bootstrap with 5000 draws, Treatment included 1400 participants.",
            "Using bootstrap 95% CIs (n = 5000), Treatment included 1400 participants.",
            "Using bootstrap confidence intervals (n = 5000), Treatment included 1400 participants.",
        ):
            p18_res = verify_curated_salience(p18_after, p18_src, before_text=p18_before, declared_omitted_to_display=[])
            require(
                p18_res["status"] == "FAIL"
                and any(f["code"] == "UNDECLARED_OMITTED_NUMBER" and f["tokens"] == ["5000"] for f in p18_res["findings"]),
                f"P1-8 retained bootstrap rewording missed silent N=5000 drop on {p18_after!r}: {p18_res}",
            )
        require(
            verify_curated_salience(
                "Using bootstrap CIs, Control included 5000 participants and Treatment included 1400 participants.",
                p18_src,
                before_text=p18_before,
                declared_omitted_to_display=[],
            )["status"] == "PASS"
            and verify_curated_salience(
                "Using bootstrap CIs, Control (N = 5000) exceeded Treatment (N = 1400).",
                p18_src,
                before_text="Using 5000 bootstrap resamples, Control (N = 5000) exceeded Treatment (N = 1400).",
                declared_omitted_to_display=[],
            )["status"] == "PASS"
            and verify_curated_salience(
                "Using bootstrap CIs, Control had 5000 cases and Treatment had 1400 cases.",
                ["Methods: Uncertainty used 5000 bootstrap resamples.\nTable 1: Control Cases = 5000, Treatment Cases = 1400."],
                before_text="Using 5000 bootstrap resamples, Control had 5000 cases and Treatment had 1400 cases.",
                declared_omitted_to_display=[],
            )["status"] == "PASS"
            and dict(_vdn_mod._count_retained_bootstrap_mags("Using bootstrap CIs, Control included 5,000 participants.", {"5", "5000"})) == {},
            "P1-8 falsely flagged legitimate subgroup/case N=5000 retention or backtracked on 5,000",
        )

        # [Greptile P1 #1/#2 & Codex P2 #1/#2] Headerless prose+number row 0, dotless main headings, attached units, and CI level preservation
        gp_r4_tbl = "Control | increased by 8.1%\nTreatment | decreased by 8.1%"
        gp_r4_cnt_tbl = "Control | 8 events\nTreatment | 9 events"
        gp_r4_dotless_md = (
            "1 Introduction\n\nGap.\n\n"
            "2 Methods\n\nError = A - B across N = 500.\n\n"
            "3 Results\n\nFirst para.\n\nSecond para.\n\n"
            "4 Discussion\n\nSynthesis.\n"
        )
        gp_r4_blocks, _ = extract_from_markdown(gp_r4_dotless_md)
        gp_r4_spine = orig_build_spine(gp_r4_blocks, "sha_gp_r4")
        gp_r4_target_idxs = _bce_mod.locate_target_blocks(gp_r4_blocks, "3 Results")
        gp_r4_nonhead_blocks, _ = extract_from_markdown("3 participants completed the survey.\n\nSince the 1990s losses rose.\n")
        gp_r4_swap = verify_curated_salience("Control decreased by 8.1% (Table 1).", ["Table 1.\n" + gp_r4_tbl])
        require(
            len(_vdn_mod._parse_structured_rows([gp_r4_tbl])) == 2
            and gp_r4_swap["status"] == "FAIL"
            and any(f["code"] == "ENTITY_SIGN_REVERSAL" for f in gp_r4_swap["findings"])
            and len(_vdn_mod._parse_structured_rows([gp_r4_cnt_tbl])) == 2
            and len(_vdn_mod._parse_structured_rows(["Subgroup | 8-Week Events\nControl | 8\nTreatment | 9"])) == 2
            and len(_vdn_mod._parse_structured_rows(["Subgroup | 30 day Events\nControl | 8\nTreatment | 9"])) == 2
            and verify_curated_salience(
                "After 8 weeks, Control showed a 12.4% reduction and Treatment showed a 25.1% reduction (Table 1).",
                ["Table 1.\nSubgroup | 8-Week Reduction\nControl | 12.4%\nTreatment | 25.1%"],
            )["status"] == "PASS"
            and verify_curated_salience(
                "At Week 8, Control had 12 events and Treatment had 19 events (Table 1).",
                ["Table 1.\nSubgroup | Week 8 Events\nControl | 12\nTreatment | 19"],
            )["status"] == "PASS"
            and verify_curated_salience(
                "At 24h, Control had 5 events and Treatment had 9 events (Table 1).",
                ["Table 1.\nSubgroup | 24h Events\nControl | 5\nTreatment | 9"],
            )["status"] == "PASS"
            and len(_vdn_mod._parse_structured_rows(["Subgroup | 4-wk Events\nControl | 12\nTreatment | 19"])) == 2
            and len(_vdn_mod._parse_structured_rows(["Control | Loss (8.1%)\nTreatment | Gain (8.1%)"])) == 2
            and len(_vdn_mod._parse_structured_rows(["Control | 15% uptake\nTreatment | 42% uptake"])) == 2
            and len(_vdn_mod._parse_structured_rows(["Control | 10mg\nTreatment | 20mg"])) == 2
            and [s["role"] for s in gp_r4_spine["section_map"]] == ["introduction", "methods", "results", "discussion"]
            and bool(gp_r4_spine["methods_and_identification_locks"])
            and len(gp_r4_target_idxs) == 3
            and gp_r4_blocks[gp_r4_target_idxs[1]]["text"] == "First para."
            and gp_r4_blocks[gp_r4_target_idxs[2]]["text"] == "Second para."
            and all(not b["is_heading"] for b in gp_r4_nonhead_blocks)
            and _vdn_mod.extract_numeric_tokens("Since the 1990s, losses rose.") == []
            and _vdn_mod.extract_numeric_tokens("As shown in Figs. 2a-2h, Figures 1g and 1h, and Equations (1a)-(1g), rates stabilized.") == []
            and set(_bce_mod._extract_entities_and_numbers("$10m")[0].keys()) == {"$10M"}
            and _bce_mod._extract_entities_and_numbers("β1m")[0] == {}
            and _bce_mod._extract_entities_and_numbers("As shown in Figs. 2a-2h and Figures 1g and 1h.")[0] == {}
            and {"42", "10", "80"} <= set(_bce_mod._extract_entities_and_numbers("The count was 42 (89% HDI [10, 80]).")[0].keys())
            and {"42", "10", "80"} <= set(_bce_mod._extract_entities_and_numbers("The count was 42 (80% PI [10, 80]).")[0].keys())
            and "0" in _bce_mod._extract_entities_and_numbers("The 89% HDI excluded 0.")[0]
            and "10" in _bce_mod._extract_entities_and_numbers("The dose was 10mg.")[0]
            and verify_strict_preservation("As shown in Figs. 2a-2h, the rate was 15%.", "As shown in Figure 2, the rate was 15%.")["status"] == "PASS"
            and verify_strict_preservation("As shown in Figure 1, 15.2% of patients recovered.", "As shown in Figure 1, 85.9% of patients recovered.")["status"] == "FAIL"
            and verify_strict_preservation("In Table 1, 0.42 was the mean score.", "In Table 1, 0.99 was the mean score.")["status"] == "FAIL"
            and verify_strict_preservation("In Figure 1, 10mg was administered.", "In Figure 1, 20mg was administered.")["status"] == "FAIL"
            and verify_strict_preservation("In Section 3, 24h mortality was 15%.", "In Section 3, 48h mortality was 15%.")["status"] == "FAIL"
            and verify_strict_preservation("In Figure 1, 2.4 million households relocated.", "In Figure 1, 8.7 million households relocated.")["status"] == "FAIL"
            and verify_strict_preservation("In Table 1, 1,200 and 1,500 patients enrolled.", "In Table 1, 2,200 and 3,500 patients enrolled.")["status"] == "FAIL"
            and verify_strict_preservation("In Table 1, 1.5 and 2.5 mg/L were tested.", "In Table 1, 3.5 and 4.5 mg/L were tested.")["status"] == "FAIL"
            and verify_strict_preservation("In Sections 2.1-2.3, 1.4 and 2.8 were the odds ratios.", "In Sections 2.1-2.3, 3.4 and 4.8 were the odds ratios.")["status"] == "FAIL"
            and verify_strict_preservation("In Figs. 2a-2h, 4h and 8h were compared.", "In Figs. 2a-2h, 12h and 24h were compared.")["status"] == "FAIL"
            and verify_strict_preservation("Mean changed (Table 1, 2.4).", "Mean changed (Table 1, 8.4).")["status"] == "FAIL"
            and verify_strict_preservation("Rates stabilized (Tables 1, 2).", "Rates stabilized (Tables 1 and 2).")["status"] == "PASS"
            and verify_strict_preservation("In Figs. 2a-2h mortality was 15%.", "In Figure 2 mortality was 15%.")["status"] == "PASS"
            and verify_strict_preservation("In Section 2.1 participants were randomized.", "Participants were randomized.")["status"] == "PASS"
            and verify_strict_preservation("Table 1 – 1,200 participants were enrolled.", "Table 1 – 2,200 participants were enrolled.")["status"] == "FAIL"
            and verify_curated_salience(
                "The 89% HDI for Treatment included 0 (Table 1).",
                ["Table 1 (89% HDI).\n| Subgroup | Est | Lower | Upper |\n| Control | 0.0 | -0.2 | 0.2 |\n| Treatment | 0.1 | -0.1 | 0.3 |"],
            )["status"] == "PASS"
            and verify_curated_salience(
                "The 95% PI for Treatment included 0 (Table 1).",
                ["Table 1.\n| Subgroup | Est | Lower | Upper |\n| Control | 0.0 | -0.2 | 0.2 |\n| Treatment | 0.1 | -0.1 | 0.3 |"],
            )["status"] == "PASS"
            and verify_strict_preservation("Mortality decreased significantly (89% HDI: 12% to 18%).", "Mortality declined significantly (89% HDI: -18% to -12%).")["status"] == "PASS"
            and verify_strict_preservation("Mortality decreased significantly (HDI: 12% to 18%).", "Mortality declined significantly (HDI: -18% to -12%).")["status"] == "PASS"
            and verify_strict_preservation("Mortality decreased significantly (PIs: 12% to 18%).", "Mortality declined significantly (PIs: -18% to -12%).")["status"] == "PASS"
            and verify_strict_preservation("The dose was 10mg.", "The dose was 20mg.")["status"] == "FAIL"
            and verify_strict_preservation("The dose was 10mg.", "The dose was 10 mg.")["status"] == "PASS"
            and verify_curated_salience("The dose was 20mg.", ["The dose was 10mg."], before_text="The dose was 10mg.")["status"] == "FAIL"
            and verify_strict_preservation(
                "The estimate was 0.4 (95% CI [0.1, 0.8]).",
                "The estimate was 0.4 (99% CI [0.1, 0.8]).",
            )["status"] == "FAIL"
            and verify_curated_salience(
                "The estimate was 0.4 (99% CI [0.1, 0.8]).",
                ["The estimate was 0.4 (95% CI [0.1, 0.8])."],
                before_text="The estimate was 0.4 (95% CI [0.1, 0.8]).",
            )["status"] == "FAIL",
            f"Greptile R4 / Codex R4 checks failed: swap={gp_r4_swap}, roles={gp_r4_spine['section_map']}",
        )
        redos_t0 = time.perf_counter()
        redos_s1 = "Tables " + ", ".join(f"S{2*i+1}-S{2*i+2}" for i in range(30)) + " reported 15.2%."
        redos_s2 = "(Tables " + ", ".join(f"S{2*i+1}-S{2*i+2}" for i in range(30)) + "; see Supplement)"
        redos_s3 = "Equations " + ", ".join(f"(S{2*i+1})-(S{2*i+2})" for i in range(30)) + " reported 15.2%."
        redos_s4 = "Figs. " + ", ".join(f"2{chr(97 + (i % 6))}" for i in range(30)) + " reported 15.2%."
        redos_toks = [_vdn_mod.extract_numeric_tokens(s) for s in (redos_s1, redos_s2, redos_s3, redos_s4)]
        redos_elapsed = time.perf_counter() - redos_t0
        require(
            redos_elapsed < 0.05
            and len(redos_toks[0]) == 1 and redos_toks[0][0]["magnitude"] == "15.2%"
            and redos_toks[1] == []
            and len(redos_toks[2]) == 1 and redos_toks[2][0]["magnitude"] == "15.2%"
            and len(redos_toks[3]) == 1 and redos_toks[3][0]["magnitude"] == "15.2%"
            and verify_curated_salience(
                "The estimate was 0.4 (99% CI [0.1, 0.8]).",
                ["The estimate was 0.4 (99% bootstrap confidence interval [0.1, 0.8])."],
            )["status"] == "PASS"
            and verify_strict_preservation(
                "The estimate was 0.4 (99% bootstrap confidence interval [0.1, 0.8]).",
                "The estimate was 0.4 (99% CI [0.1, 0.8]).",
            )["status"] == "PASS"
            and verify_strict_preservation("15% mortality and confidence intervals.", "25% mortality and confidence intervals.")["status"] == "FAIL"
            and verify_strict_preservation(
                "Mortality decreased by 15% while confidence intervals remained wide.",
                "Mortality increased by 15% while confidence intervals remained wide.",
            )["status"] == "FAIL"
            and verify_curated_salience(
                "Confidence intervals narrowed.",
                ["Table 1: Accuracy | +15%"],
                before_text="Accuracy rose 15% while confidence intervals narrowed.",
            )["status"] == "FAIL"
            and verify_strict_preservation(
                "The estimate was 0.4 (99% Clopper–Pearson exact confidence interval [0.1, 0.8]).",
                "The estimate was 0.4 (99% CI [0.1, 0.8]).",
            )["status"] == "PASS"
            and "42" in _bce_mod._extract_entities_and_numbers("The count was 42 (95% bias-corrected and accelerated bootstrap CI [10, 80]).")[0]
            and "42" in _bce_mod._extract_entities_and_numbers("The estimate was 42 (95% pooled confidence interval [10, 80]).")[0]
            and "42" in _bce_mod._extract_entities_and_numbers("The estimate was 42 (95% custom-weighted confidence interval [10, 80]).")[0]
            and "42" in _bce_mod._extract_entities_and_numbers("The median was 42 (interquartile range 10-80).")[0]
            and "42" in _bce_mod._extract_entities_and_numbers("The estimate was 42 (95% Scheffé confidence interval [10, 80]).")[0]
            and "42" in _bce_mod._extract_entities_and_numbers("The estimate was 42 (95% Šidák confidence interval [10, 80]).")[0]
            and "42" in _bce_mod._extract_entities_and_numbers("The difference was 42 percentage\u2011points (95% pooled confidence interval [10, 80]).")[0]
            and verify_strict_preservation("In Section 2.0, the estimate was 0.4.", "The estimate was 0.4.")["status"] == "PASS"
            and verify_curated_salience(
                "Treatment improved survival by 42%.",
                extract_authoritative_spine_texts({"external_memory": {"paper_claims": ["[C1:gap] Treatment improved survival by 42%."]}}),
            )["status"] == "FAIL"
            and verify_curated_salience(
                "Baseline was 10%.",
                extract_authoritative_spine_texts({"external_memory": {"paper_claims": ["[C1:gap] Treatment improved survival by 42%.", "[C2:supported] Baseline was 10%."]}}),
            )["status"] == "PASS",
            f"COORD_DISPLAY_LOCATOR_BODY ReDoS or extraction guard failed: elapsed={redos_elapsed:.4f}s, toks={redos_toks}",
        )

        # PROSE021 (CJK half-width punctuation mix) & PROSE022 (CJK readability)
        cjk_punct_bad = "本研究分析了主要樣本,並進一步比較了實驗組與對照組之差異。此外:結果也相當一致。"
        cjk_punct_codes = [f["code"] for f in audit_prose_text(cjk_punct_bad, "zh.md", {})]
        cjk_clean = "本研究分析了主要樣本，並利用（Smith et al., 2020）與 https://example.com:8080/a 核對數值 1,200 與比例 3:2。"
        cjk_clean_codes = [f["code"] for f in audit_prose_text(cjk_clean, "zh.md", {})]
        cjk_long = "這是一段沒有斷句的中文實驗描述" + "內容" * 40 + "而且仍在同一句裡延伸說明實驗邊界與推論限制。"
        cjk_long_codes = [f["code"] for f in audit_prose_text(cjk_long, "zh.md", {})]
        cjk_de_stack = "這是一種具有高度的結構的模型的參數的估計方法。"
        cjk_de_codes = [f["code"] for f in audit_prose_text(cjk_de_stack, "zh.md", {})]
        en_only = "This study analyzed primary samples, compared treatments, and verified calibration ratios across groups."
        en_only_codes = [f["code"] for f in audit_prose_text(en_only, "en.md", {})]
        require(
            "PROSE021" in cjk_punct_codes
            and "PROSE021" not in cjk_clean_codes
            and "PROSE022" not in cjk_clean_codes
            and "PROSE022" in cjk_long_codes
            and "PROSE022" in cjk_de_codes
            and "PROSE021" not in en_only_codes
            and "PROSE022" not in en_only_codes,
            f"PROSE021/PROSE022 check failed: punct={cjk_punct_codes}, clean={cjk_clean_codes}, long={cjk_long_codes}, de={cjk_de_codes}",
        )

        tests.append("Round-4..6 strict-mode polarity, destination-verified omissions, state/OMML/numPr/LaTeX-ref, and empirical-year regressions")

        # v2.1.0: bidirectional .docx/.md citation audit, FIG007 Note/Panel lint, and COMP010 table-note diagnostic
        from audit_citations import audit_citations as _audit_citations  # noqa: PLC0415
        from audit_companion_limits import check_table_notes as _check_table_notes  # noqa: PLC0415
        from audit_figure_style import lint_python_script as _lint_fig_py  # noqa: PLC0415

        ay_md = root / "ay_cit.md"
        ay_md.write_text(
            "# 1. Results\n\n"
            "Observed adoption follows prior findings (Di Baldassarre et al., 2013; FEMA, 2026a; Ghost, 2099).\n\n"
            "# References\n\n"
            "- Di Baldassarre, G., Kooy, M., Kemerink, J. S., & Brandimarte, L. (2013). Towards understanding the dynamic behaviour of floodplains. Water Resour. Res.\n"
            "- FEMA. (2026a). NFIP claims summary. https://example.org/a\n"
            "- Uncited, A. (2024). Unused entry. https://example.org/u\n",
            encoding="utf-8",
        )
        ay_rep = _audit_citations(ay_md)
        ay_codes = {f["code"] for f in ay_rep["findings"]}
        require(
            ay_rep["status"] == "FINDINGS" and ay_codes == {"CIT001", "CIT002"},
            f"v2.1.0 author-year citation regression failed: {ay_rep}",
        )

        num_docx = root / "num_cit.docx"
        make_docx(
            num_docx,
            '<w:p><w:r><w:t>Model setup follows [1, 2] with CI [0.061, 0.075].</w:t></w:r>'
            '<w:del><w:r><w:delText>Removed [9].</w:delText></w:r></w:del></w:p>'
            '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>[1] Alpha A. One. 2020.</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>[2] Beta B. Two. 2021.</w:t></w:r></w:p>',
        )
        num_rep = _audit_citations(num_docx)
        require(
            num_rep["status"] == "PASS" and num_rep["style"] == "numeric" and num_rep["citations_extracted"] == 2,
            f"v2.1.0 numeric docx citation regression failed: {num_rep}",
        )

        bad_fig = root / "bad_fig_v210.py"
        bad_fig.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams['axes.unicode_minus'] = False\n"
            "fig, ax = plt.subplots()\n"
            "ax.text(0.1, 1.05, 'Panel A')\n"
            "fig.text(0.1, 0.01, 'Note: Synthetic values')\n",
            encoding="utf-8",
        )
        fig7_hits = [f for f in _lint_fig_py(bad_fig) if f["code"] == "FIG007"]
        require(len(fig7_hits) == 2, f"v2.1.0 FIG007 regression failed: {fig7_hits}")

        verbose_tbl_md = root / "verbose_table.md"
        verbose_tbl_md.write_text(
            "| Model | RMSEA |\n|---|---|\n| A | 0.068 |\n\n"
            "Note. Synthetic illustration (N = 1,200). RMSEA measures misfit across runs. Row 1 uses the primary 4-item construct. Additional discussion appears below.\n",
            encoding="utf-8",
        )
        comp10_hits = _check_table_notes(verbose_tbl_md)
        require(len(comp10_hits) == 1 and comp10_hits[0]["code"] == "COMP010", f"v2.1.0 COMP010 regression failed: {comp10_hits}")

        tests.append("v2.1.0 bidirectional .docx/.md citation audit, FIG007 Note/Panel lint, and COMP010 verbose table-note diagnostic")

        # v2.2.0: FIG008 micro-text (<11pt), FIG009 .bar_label() clutter, and template FIG003 exemption
        bad_fig_v220 = root / "bad_fig_v220.py"
        bad_fig_v220.write_text(
            "from assets.publication_figure_template import apply_publication_style\n"
            "import numpy as np\n"
            "import matplotlib.pyplot as plt\n"
            "apply_publication_style('en')\n"
            "vals = np.random.normal(0.0, 1.0, size=5)\n"
            "fig, ax = plt.subplots()\n"
            "ax.tick_params(size=4.5, labelsize=13)\n"
            "bars = ax.bar([0, 1], [0.4, 0.6])\n"
            "ax.bar_label(bars, fontsize=8.5)\n"
            "ax.set_xlabel('Wave', fontsize='small')\n"
            "ax.set_xticklabels(['A', 'B'], size=9)\n"
            "plt.rcParams['xtick.labelsize'] = 9\n",
            encoding="utf-8",
        )
        fig_v220_hits = _lint_fig_py(bad_fig_v220)
        fig_v220_codes = [f["code"] for f in fig_v220_hits]
        comment_only_fig = root / "comment_only_v220.py"
        comment_only_fig.write_text(
            "# TODO: mirror publication_clean.mplstyle defaults later\n"
            "import matplotlib.pyplot as plt\n"
            "fig, ax = plt.subplots()\n",
            encoding="utf-8",
        )
        style_use_fig = root / "style_use_v220.py"
        style_use_fig.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.style.use('assets/publication_clean.mplstyle')\n"
            "fig, ax = plt.subplots()\n",
            encoding="utf-8",
        )
        require(
            fig_v220_codes.count("FIG008") == 4
            and fig_v220_codes.count("FIG009") == 1
            and "FIG003" not in fig_v220_codes
            and any(f["code"] == "FIG003" for f in _lint_fig_py(comment_only_fig))
            and "FIG003" not in [f["code"] for f in _lint_fig_py(style_use_fig)],
            f"v2.2.0 FIG008/FIG009 regression failed: {fig_v220_hits}",
        )
        tests.append("v2.2.0 FIG008 micro-text (<11pt), FIG009 .bar_label() clutter, and template style FIG003 recognition")

        # v2.3.0: FIG010 /Type3 PDF font check, negative scientific mathtext, and (a)/(b) default panel tags
        from audit_figure_style import lint_pdf_file as _lint_fig_pdf  # noqa: PLC0415
        bad_pdf_v230 = root / "bad_type3_v230.pdf"
        bad_pdf_v230.write_bytes(b"%PDF-1.4\n1 0 obj << /Type /Font /Subtype /Type3 >> endobj\n")
        objs = [
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 4 0 R >> >> >>\nendobj\n",
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        ]
        pdf_buf = bytearray(b"%PDF-1.4\n")
        offs = [0]
        for o in objs:
            offs.append(len(pdf_buf))
            pdf_buf.extend(o)
        xref_p = len(pdf_buf)
        pdf_buf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
        for off in offs[1:]:
            pdf_buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        pdf_buf.extend(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_p}\n%%EOF\n".encode("ascii"))
        good_pdf_v230 = root / "good_type1_v230.pdf"
        good_pdf_v230.write_bytes(bytes(pdf_buf))
        trunc_pdf_v230 = root / "trunc_v230.pdf"
        trunc_pdf_v230.write_bytes(b"%PDF-1.4\n")
        pdf_hits_v230 = _lint_fig_pdf(bad_pdf_v230)
        good_hits_v230 = _lint_fig_pdf(good_pdf_v230)
        trunc_hits_v230 = _lint_fig_pdf(trunc_pdf_v230)
        require(
            [h["code"] for h in pdf_hits_v230] == ["FIG010"]
            and [h["code"] for h in trunc_hits_v230] == ["FIG010"]
            and good_hits_v230 == [],
            f"v2.3.0 FIG010 PDF regression failed: bad={pdf_hits_v230}, trunc={trunc_hits_v230}, good={good_hits_v230}",
        )
        sci_math_fig = root / "sci_math_v230.py"
        padded = "$-40" + (" " * 30) + "K"
        sci_math_fig.write_text(
            "import matplotlib.pyplot as plt\n"
            "plt.rcParams['axes.unicode_minus'] = False\n"
            "fig, ax = plt.subplots()\n"
            "ax.set_xlabel(r'$-1.5\\times 10^{-3}$')\n"
            "ax.set_ylabel(r'$-0.5 \\leq x$')\n"
            "bad_curr = '$-40 to $-20'\n"
            f"padded_curr = {padded!r}\n",
            encoding="utf-8",
        )
        sci_hits = _lint_fig_py(sci_math_fig)
        require(
            [(h["line"], h["code"]) for h in sci_hits] == [(6, "FIG003"), (7, "FIG003")],
            f"v2.3.0 negative scientific mathtext vs currency regression failed: {sci_hits}",
        )
        tests.append("v2.3.0 FIG010 PDF /Type3 check, negative scientific mathtext FIG003 precision, and (a)/(b) panel defaults")

    print(json.dumps({"status": "PASS", "tests": tests}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
