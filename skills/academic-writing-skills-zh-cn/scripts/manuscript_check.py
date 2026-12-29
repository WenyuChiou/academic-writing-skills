#!/usr/bin/env python3
"""Unified one-command manuscript doctor for .docx, .tex, .md, and .txt files.

Automatically routes prose, structural OOXML, table/caption, LaTeX/BibTeX,
state/consistency, and revision-triad audits by file extension and --stage.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
import sys
from typing import Any
from xml.etree import ElementTree as ET
import zipfile

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from audit_analysis_report import evaluate_analysis_audit  # noqa: E402
from audit_citations import audit_citations  # noqa: E402
from audit_companion_limits import (  # noqa: E402
    _extract_cite_keys_from_tex,
    check_abstract,
    check_caption_duplicates_and_order,
    check_caption_sync,
    check_csv_table,
    check_docx_tables,
    check_highlights,
    check_latex_citations,
    check_latex_tables,
    check_table_notes,
    check_text_formatting,
    extract_caption_occurrences,
    extract_docx_accepted_report,
)
from audit_docx_structure import inspect as inspect_docx  # noqa: E402
from audit_manuscript_state import audit as audit_state_records, load_state  # noqa: E402
from audit_prose_patterns import audit_text as audit_prose_text, clean_latex_prose  # noqa: E402
from audit_reader_flow import reader_lines, reader_review  # noqa: E402
from audit_revision_coherence import compare as compare_revision, expand_inputs, read_manuscript, structure_cues  # noqa: E402
from audit_revision_triad import audit_revision_triad  # noqa: E402
from audit_text_consistency import audit as audit_state_consistency, expand_text_macros, tex_project_files  # noqa: E402

DIAGNOSTIC_PROSE_CODES = frozenset({
    "PROSE002", "PROSE004", "PROSE005", "PROSE006", "PROSE007", "PROSE008",
    "PROSE009", "PROSE010", "PROSE012", "PROSE013", "PROSE014", "PROSE015",
    "PROSE019", "PROSE020", "PROSE021", "PROSE022",
})


# Unfinished text that must not reach a journal, in any file format.
PLACEHOLDER_RE = re.compile(
    r"\b(?:TODO|TBD|FIXME)\b|\[(?:INSERT|ADD|CHECK|CITATION|CITE|REF)\b[^\]]*\]|\bXX+(?:\.X+)?\s?\\?%|"
    r"\b(?:Figure|Fig\.|Table|Section|Eq\.)\s*[?]{2}|\\todo\b(?:\[[^\]]*\])?\{|\blorem ipsum\b|"
    r"[\[【（(](?:待補|待补|待填|待確認|待确认|待查)[^\]】）)]{0,20}[\]】）)]", re.IGNORECASE)
_DISPLAY_MENTION_RE = re.compile(
    r"\b(Figure|Fig\.|Table)\s+(\d{1,2})(?![\d.]*\d)|"
    r"(?<![代地發发報报年附量視视意])(圖|图|表)\s*(\d{1,2})(?![\d.]*\d)(?!\s*[個个處处項项年月日次種种張张幅公%])", re.IGNORECASE)
# "表2 各組的平均降幅（公尺）" is a caption; "表2 列出各組的平均降幅" is a sentence.
_ZH_CAPTION_REST = re.compile(
    r"[*_]*\s+(?!(?:列出|列示|顯示|显示|呈現|呈现|說明|说明|比較了|比较了|整理了|彙整了|汇总了|是|為|为|中|與|与|和|及|的|則|则|也|可)\w*)[^\s|]")


def _strip_code_and_comments(raw: str, suffix: str) -> str:
    if suffix == ".tex":
        return re.sub(r"(?<!\\)%.*", "", raw)
    raw = re.sub(r"^\s{0,3}(```|~~~).*?^\s{0,3}\1[^\n]*$", "", raw, flags=re.M | re.S)
    return re.sub(r"`[^`\n]*`|<!--.*?-->", "", raw, flags=re.S)


def _missing_display_captions(raw: str) -> list[str]:
    """Numbered figures and tables that the text mentions but no line captions."""
    captioned, mentioned = set(), []
    for line in raw.splitlines():
        for index, match in enumerate(_DISPLAY_MENTION_RE.finditer(line)):
            word = (match[1] or match[3]).lower()
            key = ("table" if word in {"table", "表"} else "figure", match[2] or match[4])
            before, after = line[:match.start()], line[match.end():]
            if index == 0 and not re.search(r"\w", before) and (
                    re.match(r"[*_]*\s*(?:[.:：|。、]|$|[\u4e00-\u9fff ]+$)", after) or match[3] and _ZH_CAPTION_REST.match(after)):
                captioned.add(key)
            elif not re.match(r"\s+(?:of|in)\s+[A-Z(]", after):   # a table of another paper
                mentioned.append(key)
    return [f"{kind} {number}" for kind, number in dict.fromkeys(mentioned) if (kind, number) not in captioned]


def _latex_reference_findings(files: list[Path], missing: list[str], bib_path: Path | None) -> tuple[list[dict[str, Any]], str]:
    """Undefined \\ref and \\cite keys. Returns findings and how citations were checked."""
    text = "\n".join(_strip_code_and_comments(f.read_text(encoding="utf-8-sig"), ".tex") for f in files)
    artifact, findings = files[0].name, []
    for name in missing:
        findings.append({"code": "TEX003", "artifact": artifact, "match": name, "severity": "diagnostic",
                         "message": f"\\input file '{name}' was not found, so its content was not checked"})
    labels = set(re.findall(r"\\label\s*\{([^}]+)\}", text)) | set(re.findall(r"\blabel\s*=\s*\{?([\w:.-]+)", text))
    if not missing and not re.search(r"\\externaldocument\b", text):
        used = [key.strip() for group in re.findall(r"\\(?:auto|page|name|eq|[cC]|v)?ref\*?\s*\{([^}]+)\}", text)
                for key in group.split(",")]
        for key in dict.fromkeys(used):
            if key and key not in labels and "#" not in key:
                findings.append({"code": "TEX001", "artifact": artifact, "match": key,
                                 "message": f"\\ref{{{key}}} has no matching \\label; the PDF will show an undefined reference"})
    bibs = [bib_path] if bib_path is not None else []
    if bib_path is None:
        named = [n.strip() for g in re.findall(r"\\(?:bibliography|addbibresource)\s*(?:\[[^\]]*\])?\{([^}]+)\}", text)
                 for n in g.split(",")]
        for name in named:
            target = files[0].parent / (name if name.endswith(".bib") else name + ".bib")
            if target.is_file():
                bibs.append(target)
        if len(bibs) < len(named):
            bibs = []
    items = set(re.findall(r"\\bibitem\s*(?:\[[^\]]*\])?\{([^}]+)\}", text))
    if bibs:
        findings += check_latex_citations(files, bibs)
        return findings, "bib"
    if items:
        cited, _all = _extract_cite_keys_from_tex(text)
        for key in sorted(cited - items):
            findings.append({"code": "COMP008", "artifact": artifact, "key": key, "match": key,
                             "message": f"LaTeX citation key '{key}' has no \\bibitem"})
        return findings, "bibitem"
    if _extract_cite_keys_from_tex(text)[0]:
        findings.append({"code": "TEX002", "artifact": artifact, "severity": "diagnostic",
                         "message": "Citations were NOT checked: no readable .bib file was found. Pass it with --bib"})
    return findings, "none"


def _is_diagnostic(item: dict[str, Any]) -> bool:
    return item.get("severity") == "diagnostic" or item.get("code") in DIAGNOSTIC_PROSE_CODES


def _append_findings(
    items: list[dict[str, Any]],
    blocking: list[dict[str, Any]],
    diagnostics: list[dict[str, Any]],
) -> None:
    for item in items:
        if _is_diagnostic(item):
            diagnostics.append(item)
        else:
            blocking.append(item)


def _supplement_checks(
    paths: list[Path], reserved: list[Path],
) -> dict[Path, list[dict[str, Any]]]:
    """Check independent text extracts without assuming a complete caption list."""
    results = {}
    for supplied in paths:
        path = supplied.expanduser().resolve()
        if not path.is_file():
            raise ValueError(f"Supplement file not found: {path}")
        if path.suffix.lower() not in {".txt", ".md", ".markdown", ".tex"}:
            raise ValueError(f"Unsupported supplement format: {path}")
        if any(path.samefile(other) for other in [*reserved, *results]):
            raise ValueError(f"Duplicate supplement or conflicting file role: {path}")
        try:
            text = path.read_text(encoding="utf-8-sig")
            if not text.strip() or "\x00" in text:
                raise ValueError(f"Expected non-empty supplement text: {path}")
            results[path] = check_text_formatting(path)
        except (OSError, UnicodeDecodeError) as exc:
            raise ValueError(f"Cannot read supplement {path}: {exc}") from exc
    return results


def run_manuscript_check(
    manuscript: Path,
    *,
    stage: str = "draft",
    state_path: Path | None = None,
    project_root: Path | None = None,
    companions: list[Path] | None = None,
    supplements: list[Path] | None = None,
    response_path: Path | None = None,
    tracked_path: Path | None = None,
    bib_path: Path | None = None,
    citation_style: str = "auto",
    highlights_path: Path | None = None,
    abstract_path: Path | None = None,
    analysis_audit_path: Path | None = None,
    require_analysis_audit: bool = False,
    analysis_waiver: str | None = None,
    analysis_accept_warn: list[str] | str | None = None,
    baseline_path: Path | None = None,
) -> dict[str, Any]:
    """Run applicable deterministic manuscript checks and return a unified report."""
    ms_path = manuscript.expanduser().resolve()
    if not ms_path.is_file():
        return {
            "status": "ERROR",
            "manuscript": str(ms_path),
            "stage": stage,
            "error": f"Manuscript file not found: {ms_path}",
            "checks_run": [],
            "blocking_findings": [],
            "diagnostic_findings": [],
        }

    other_inputs = [ms_path]
    for extra_label, extra_path in (
        ("state", state_path),
        ("response", response_path),
        ("tracked", tracked_path),
        ("bib", bib_path),
        ("highlights", highlights_path),
        ("abstract", abstract_path),
        ("baseline", baseline_path),
    ):
        if extra_path is None:
            continue
        resolved_extra = extra_path.expanduser().resolve()
        other_inputs.append(resolved_extra)
        if not resolved_extra.is_file():
            return {
                "status": "ERROR",
                "manuscript": str(ms_path),
                "stage": stage,
                "error": f"--{extra_label} file not found: {extra_path}",
                "checks_run": [],
                "blocking_findings": [],
                "diagnostic_findings": [],
            }

    companion_paths = [p.expanduser().resolve() for p in (companions or [])]
    for comp in companion_paths:
        if not comp.is_file():
            return {
                "status": "ERROR",
                "manuscript": str(ms_path),
                "stage": stage,
                "error": f"Companion file not found: {comp}",
                "checks_run": [],
                "blocking_findings": [],
                "diagnostic_findings": [],
            }

    if project_root is not None and not project_root.expanduser().resolve().is_dir():
        return {
            "status": "ERROR",
            "manuscript": str(ms_path),
            "stage": stage,
            "error": f"--project-root directory not found: {project_root}",
            "checks_run": [],
            "blocking_findings": [],
            "diagnostic_findings": [],
        }

    checks_run: list[str] = []
    blocking: list[dict[str, Any]] = []
    diagnostics: list[dict[str, Any]] = []
    metadata: dict[str, Any] = {}
    state_obj: dict[str, Any] = {}

    if state_path is not None:
        resolved_state = state_path.expanduser().resolve()
        effective_root = project_root.expanduser().resolve() if project_root is not None else resolved_state.parent
        try:
            state_obj = load_state(resolved_state)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return {
                "status": "ERROR",
                "manuscript": str(ms_path),
                "stage": stage,
                "error": f"Invalid state JSON ({resolved_state}): {exc}",
                "checks_run": checks_run,
                "blocking_findings": [],
                "diagnostic_findings": [],
            }
        checks_run.extend(["state", "consistency"])
        state_findings = audit_state_records(state_obj, effective_root)
        for sf in state_findings:
            if sf.get("blocker"):
                blocking.append(sf)
            else:
                diagnostics.append(sf)
        _append_findings(audit_state_consistency(state_obj, effective_root), blocking, diagnostics)

    suffix = ms_path.suffix.lower()
    artifact_label = ms_path.name
    prose_text = ""
    reader_text = None

    if suffix == ".docx":
        try:
            docx_report = inspect_docx(ms_path)
            reader_breaks: dict[int, str] = {}
            accepted_report = extract_docx_accepted_report(ms_path, reader_breaks=reader_breaks)
            table_findings = check_docx_tables(ms_path)
            caption_findings = check_caption_duplicates_and_order(extract_caption_occurrences(ms_path))
        except (OSError, zipfile.BadZipFile, ET.ParseError) as exc:
            return {
                "status": "ERROR",
                "manuscript": str(ms_path),
                "stage": stage,
                "error": f"Unreadable or corrupt .docx: {exc}",
                "checks_run": checks_run,
                "blocking_findings": [],
                "diagnostic_findings": [],
            }

        if docx_report["xml_parse_errors"] or docx_report["missing_required_parts"]:
            return {
                "status": "ERROR",
                "manuscript": str(ms_path),
                "stage": stage,
                "error": "Corrupt .docx OOXML parts detected",
                "xml_parse_errors": docx_report["xml_parse_errors"],
                "missing_required_parts": docx_report["missing_required_parts"],
                "checks_run": checks_run,
                "blocking_findings": [],
                "diagnostic_findings": [],
            }

        checks_run.extend(["docx_structure", "docx_tables", "caption_order", "prose"])
        metadata["docx"] = {
            "tracked_changes": docx_report["tracked_changes"],
            "comments": docx_report["counts"]["comments"],
            "placeholders": len(docx_report["placeholders"]),
            "unverified_parts": accepted_report["unverified_parts"],
        }
        tracked_total = (
            docx_report["tracked_changes"]
            + docx_report.get("rPrChange_count", 0)
            + docx_report.get("pPrChange_count", 0)
        )
        if stage == "submission" and tracked_total > 0:
            blocking.append({
                "code": "DOCX001",
                "artifact": artifact_label,
                "message": f"Clean submission check found {tracked_total} unaccepted tracked change(s)",
            })
        if stage == "submission" and docx_report["counts"]["comments"] > 0:
            blocking.append({
                "code": "DOCX002",
                "artifact": artifact_label,
                "message": f"Clean submission check found {docx_report['counts']['comments']} unresolved comment(s)",
            })
        if docx_report["placeholders"]:
            blocking.append({
                "code": "DOCX003",
                "artifact": artifact_label,
                "message": f"Manuscript contains placeholder marker(s): {', '.join(docx_report['placeholders'][:5])}",
            })
        if docx_report["orphan_reply_para_ids"] or docx_report["orphan_parent_para_ids"]:
            blocking.append({
                "code": "DOCX004",
                "artifact": artifact_label,
                "message": "Broken parent-linked comment replies in word/commentsExtended.xml",
            })
        if docx_report["comment_anchors"]["invalid_anchor_ids"]:
            blocking.append({
                "code": "DOCX005",
                "artifact": artifact_label,
                "message": f"Invalid comment anchors: {', '.join(docx_report['comment_anchors']['invalid_anchor_ids'])}",
            })

        if stage != "submission":   # a repeating header row is a finishing touch, not a drafting problem
            table_findings = [{**f, "severity": "diagnostic"} if "tblHeader" in f["message"] else f for f in table_findings]
        _append_findings(table_findings, blocking, diagnostics)
        _append_findings(caption_findings, blocking, diagnostics)
        _append_findings(check_table_notes(ms_path), blocking, diagnostics)
        prose_text = "\n\n".join(accepted_report["paragraphs"])
        reader_text = "\n\n".join(
            reader_breaks.get(idx, para) for idx, para in enumerate(accepted_report["paragraphs"])
        )

    elif suffix == ".tex":
        try:
            tex_files, tex_missing = tex_project_files(ms_path)
            other_inputs.extend(tex_files[1:])
            raw_tex = expand_text_macros(
                expand_inputs(ms_path.read_text(encoding="utf-8-sig"), ms_path.parent, (ms_path.resolve(),)))
        except (OSError, UnicodeDecodeError) as exc:
            return {
                "status": "ERROR",
                "manuscript": str(ms_path),
                "stage": stage,
                "error": f"Unreadable .tex file: {exc}",
                "checks_run": checks_run,
                "blocking_findings": [],
                "diagnostic_findings": [],
            }
        checks_run.extend(["prose", "text_formatting", "latex_tables", "caption_order"])
        prose_text = clean_latex_prose(raw_tex)
        reader_text = clean_latex_prose(raw_tex, reader_boundaries=True)
        for part in tex_files:
            _append_findings(check_text_formatting(part), blocking, diagnostics)
            _append_findings(check_latex_tables(part), blocking, diagnostics)
            _append_findings(check_table_notes(part), blocking, diagnostics)
        _append_findings(check_caption_duplicates_and_order(extract_caption_occurrences(ms_path)), blocking, diagnostics)
        tex_findings, citation_source = _latex_reference_findings(
            tex_files, tex_missing, bib_path.expanduser().resolve() if bib_path is not None else None)
        checks_run.append("latex_references")
        if citation_source != "none":
            checks_run.append("latex_citations")
        _append_findings(tex_findings, blocking, diagnostics)
        if len(tex_files) > 1:
            metadata["latex_files"] = [f.name for f in tex_files]

    else:
        try:
            prose_text = ms_path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            return {
                "status": "ERROR",
                "manuscript": str(ms_path),
                "stage": stage,
                "error": f"Unreadable text file: {exc}",
                "checks_run": checks_run,
                "blocking_findings": [],
                "diagnostic_findings": [],
            }
        checks_run.extend(["prose", "text_formatting", "caption_order"])
        _append_findings(check_text_formatting(ms_path), blocking, diagnostics)
        _append_findings(check_table_notes(ms_path), blocking, diagnostics)
        _append_findings(check_caption_duplicates_and_order(extract_caption_occurrences(ms_path)), blocking, diagnostics)

    try:
        supplement_checks = _supplement_checks(supplements or [], other_inputs + companion_paths)
    except (ValueError, OSError, RuntimeError) as exc:
        return {
            "status": "ERROR",
            "manuscript": str(ms_path),
            "stage": stage,
            "error": f"--supplement: {exc}",
            "checks_run": [],
            "blocking_findings": [],
            "diagnostic_findings": [],
        }

    if not prose_text.strip():
        return {
            "status": "ERROR",
            "manuscript": str(ms_path),
            "stage": stage,
            "error": "No prose was found, so nothing was checked",
            "checks_run": checks_run,
            "blocking_findings": [],
            "diagnostic_findings": [],
        }
    visible = _strip_code_and_comments(raw_tex if suffix == ".tex" else prose_text, suffix)
    found = list(dict.fromkeys(m[0].strip() for m in PLACEHOLDER_RE.finditer(visible)))
    if suffix == ".docx":   # DOCX003 already covers its own markers
        found = [item for item in found if item not in docx_report["placeholders"]]
    if found:
        (blocking if stage == "submission" else diagnostics).append({
            "code": "TEXT001", "artifact": artifact_label, "match": ", ".join(found[:5]),
            "message": "Unfinished placeholder text"})
    if suffix != ".tex":
        absent = _missing_display_captions(visible)
        if absent:
            diagnostics.append({
                "code": "TEXT002", "severity": "diagnostic", "artifact": artifact_label, "match": ", ".join(absent[:8]),
                "message": "The text mentions figures or tables that have no caption in this file; confirm they exist"})

    if suffix in {".docx", ".md", ".markdown", ".txt"}:
        cit_report = audit_citations(ms_path, style=citation_style)
        if cit_report["status"] == "ERROR":
            blocking.append({
                "code": "CIT000",
                "artifact": artifact_label,
                "message": cit_report.get("error", "Citation audit error"),
            })
        elif cit_report["status"] == "SKIPPED_NO_REFERENCES":
            cited = {" ".join(m[0].split()) for m in re.finditer(
                r"\([^()]*\b[^\W\d_][^()]*,\s*(?:19|20)\d{2}[a-z]?[^()]*\)"
                r"|\b[A-Z][\w'’-]+(?:\s+(?:and|&)\s+[A-Z][\w'’-]+|\s+et\s+al\.)?\s+\((?:19|20)\d{2}[a-z]?\)"
                r"|[\u4e00-\u9fff]{2,}\s*[（(](?:19|20)\d{2}[a-z]?[）)]", prose_text)}
            if len(cited) >= 2:
                diagnostics.append({
                    "code": "TEXT003", "severity": "diagnostic", "artifact": artifact_label, "match": "; ".join(sorted(cited)[:3]),
                    "message": f"{len(cited)} author-year citations found but no reference list in this file, so citations were not checked"})
        else:
            checks_run.append("citations")
            metadata["citations"] = {
                "style": cit_report["style"],
                "references_count": cit_report["references_count"],
                "citations_extracted": cit_report["citations_extracted"],
            }
            cit_findings: list[dict[str, Any]] = []
            for item in cit_report["findings"]:
                entry = dict(item)
                if stage == "submission" and entry.get("code") == "CIT002":
                    entry["severity"] = "error"
                cit_findings.append(entry)
            _append_findings(cit_findings, blocking, diagnostics)

    if prose_text.strip():
        _append_findings(audit_prose_text(prose_text, artifact_label, state_obj), blocking, diagnostics)

    # Structure and revision cues ask for a reading; they never block and never certify logic.
    try:
        checks_run.append("structure")
        current_text = read_manuscript(ms_path)
        cues = structure_cues(current_text)
        if baseline_path is not None:
            checks_run.append("revision_coherence")
            revision = compare_revision(read_manuscript(baseline_path.expanduser().resolve()), current_text)
            metadata["revision_coherence"] = {k: revision[k] for k in ("language_support", "changed_paragraphs", "sentences", "reread")}
            known = {(cue["code"], cue["at"]["search"]) for cue in revision["cues"]}
            cues = revision["cues"] + [cue for cue in cues if (cue["code"], cue["at"]["search"]) not in known]
    except (OSError, UnicodeDecodeError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        return {
            "status": "ERROR",
            "manuscript": str(ms_path),
            "stage": stage,
            "error": f"Structure check could not read the manuscript or --baseline file: {exc}",
            "checks_run": checks_run,
            "blocking_findings": [],
            "diagnostic_findings": [],
        }
    diagnostics[:0] = ({**cue, "severity": "diagnostic", "artifact": artifact_label, "match": cue["at"]["search"]}
                       for cue in cues)   # contradictions first, style cues after

    if highlights_path is not None:
        checks_run.append("highlights")
        _append_findings(check_highlights(highlights_path.expanduser().resolve()), blocking, diagnostics)
    if abstract_path is not None:
        checks_run.append("abstract")
        _append_findings(check_abstract(abstract_path.expanduser().resolve()), blocking, diagnostics)

    for comp in companion_paths:
        csuf = comp.suffix.lower()
        if csuf == ".csv":
            checks_run.append(f"csv:{comp.name}")
            _append_findings(check_csv_table(comp), blocking, diagnostics)
        elif csuf == ".docx":
            checks_run.append(f"companion_docx:{comp.name}")
            _append_findings(check_docx_tables(comp), blocking, diagnostics)
            _append_findings(check_caption_sync(ms_path, comp), blocking, diagnostics)
        else:
            checks_run.append(f"companion_text:{comp.name}")
            _append_findings(check_text_formatting(comp), blocking, diagnostics)
            _append_findings(check_caption_sync(ms_path, comp), blocking, diagnostics)

    for path, findings in supplement_checks.items():
        checks_run.append(f"supplement_text:{path.name}")
        _append_findings(findings, blocking, diagnostics)

    if response_path is not None:
        checks_run.append("revision_triad")
        triad_stage = "final" if stage == "submission" else "working-draft"
        triad = audit_revision_triad(
            clean_revision=ms_path if suffix == ".docx" else None,
            track_change_final=tracked_path.expanduser().resolve() if tracked_path else None,
            response_doc=response_path.expanduser().resolve(),
            stage=triad_stage,
        )
        for err in triad.get("errors", []):
            blocking.append({
                "code": "TRIAD_ERROR",
                "artifact": err.get("artifact", response_path.name),
                "message": err.get("error", "Revision triad inspection error"),
            })
        _append_findings(triad.get("findings", []), blocking, diagnostics)

    aa_findings, aa_meta = evaluate_analysis_audit(
        stage=stage,
        explicit_audit_path=analysis_audit_path,
        explicit_project_root=project_root,
        state_obj=state_obj if state_path is not None else None,
        require_analysis_audit=require_analysis_audit,
        analysis_waiver=analysis_waiver,
        accept_warn_codes=analysis_accept_warn,
    )
    metadata["analysis_audit"] = aa_meta
    if aa_meta.get("status") in {"passed", "failed"}:
        checks_run.append("analysis_audit")
    blocking.extend(aa_findings)

    if blocking:
        status = "FINDINGS"
    elif diagnostics:
        status = "PASS_WITH_DIAGNOSTICS"
    else:
        status = "PASS"

    review = reader_review(prose_text if reader_text is None else reader_text, unit=artifact_label)
    recommended_next = (
        "Resolve blocking findings, then re-run manuscript_check.py."
        if blocking
        else (
            "Review diagnostic style/cadence/punctuation signals in context before final delivery."
            if diagnostics
            else (
                "Deterministic checks clean; proceed to four-pass / submission review."
                if stage != "submission"
                else "Deterministic checks clean; run final visual page-by-page inspection before upload."
            )
        )
    )

    recommended_next += " Read the argument in order and report actual review coverage separately."
    if review["signals"]:
        recommended_next = "Inspect the located reader cues in context. " + recommended_next
    return {
        "status": status,
        "reader_review": review,
        "manuscript": str(ms_path),
        "stage": stage,
        "checks_run": checks_run,
        "blocking_count": len(blocking),
        "diagnostic_count": len(diagnostics),
        "blocking_findings": blocking,
        "diagnostic_findings": diagnostics,
        "metadata": metadata,
        "recommended_next": recommended_next,
    }


def _format_human_summary(report: dict[str, Any]) -> str:
    if report["status"] == "ERROR":
        return f"ERROR: {report.get('error', 'Unknown error')}"
    lines = [
        f"STATUS: {report['status']}",
        f"Manuscript: {report['manuscript']} (stage={report['stage']})",
        f"Checks run: {', '.join(report['checks_run'])}",
        f"Summary: {report['blocking_count']} blocking finding(s), {report['diagnostic_count']} diagnostic signal(s)",
    ]
    if report["blocking_findings"]:
        lines.append("")
        lines.append("Blocking findings (top 10):")
        for item in report["blocking_findings"][:10]:
            art = item.get("artifact", "")
            mt = item.get("match", "")
            loc = f"{art} | {mt}" if (art and mt and mt not in art) else (art or mt)
            lines.append(f"  - [{item.get('code', 'FINDING')}] {item.get('message', '')} ({loc})")
    if report["diagnostic_findings"]:
        lines.append("")
        hidden = len(report["diagnostic_findings"]) - 10
        lines.append(f"Diagnostics (top 10, inspect in context{f'; {hidden} more with --json' if hidden > 0 else ''}):")
        for item in report["diagnostic_findings"][:10]:
            loc = item.get("match") or item.get("artifact", "")
            lines.append(f"  - [{item.get('code', 'DIAG')}] {item.get('message', '')} ({loc})")
    revision = report.get("metadata", {}).get("revision_coherence")
    if revision and revision["reread"]:
        lines.append("")
        lines.append("Reread these unchanged sentences against the edit (more with audit_revision_coherence.py compare):")
        for group in revision["reread"][:6]:
            lines.append(f"  Edit in P{group['edited_paragraph']}:")
            lines.extend(f"    - P{at['paragraph']} s{at['sentence']} \"{at['search']}\"" for at in group["reread"][:4])
    lines.append("")
    lines.extend(reader_lines(report["reader_review"]))
    lines.append(f"Next: {report['recommended_next']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path, help="Path to .docx, .tex, .md, or .txt manuscript")
    parser.add_argument("--stage", choices=("draft", "revision", "submission"), default="draft")
    parser.add_argument("--baseline", type=Path, default=None,
                        help="Manuscript before this revision; locates logic the edit may have broken")
    parser.add_argument("--state", type=Path, default=None, help="Optional manuscript_state.json")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="Optional project root for resolving relative artifact paths in --state (defaults to state directory)",
    )
    parser.add_argument("--companion", type=Path, nargs="*", action="extend", default=[],
                        help="CSV tables or complete standalone captions to compare with the manuscript")
    parser.add_argument("--supplement", type=Path, nargs="+", action="extend", default=[], metavar="PATH",
                        help="Independent UTF-8 .txt/.md/.markdown/.tex files (formatting only, no caption sync)")
    parser.add_argument("--response", type=Path, default=None, help="Optional response-to-reviewers .docx/.md")
    parser.add_argument("--tracked", type=Path, default=None, help="Optional track-changes .docx for triad checks")
    parser.add_argument("--bib", type=Path, default=None, help="Optional .bib file for .tex citation reconciliation")
    parser.add_argument(
        "--citation-style",
        choices=("auto", "author-year", "numeric"),
        default="auto",
        help="In-text citation reconciliation style for .docx/.md/.txt (default: auto)",
    )
    parser.add_argument("--highlights", type=Path, default=None, help="Optional Highlights file")
    parser.add_argument("--abstract", type=Path, default=None, help="Optional standalone Abstract file")
    parser.add_argument("--analysis-audit", type=Path, default=None, help="Optional .research/analysis_audit.json snapshot report")
    parser.add_argument("--require-analysis-audit", action="store_true", help="Fail closed if analysis_audit.json is missing (unless waived)")
    parser.add_argument("--analysis-waiver", type=str, default=None, help="Explicit non-empirical waiver matching 'not-applicable: <reason>'")
    parser.add_argument("--analysis-accept-warn", type=str, default=None, help="Comma-separated WARN codes explicitly accepted from analysis_audit.json")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON report")
    args = parser.parse_args(argv)

    report = run_manuscript_check(
        args.manuscript,
        stage=args.stage,
        state_path=args.state,
        project_root=args.project_root,
        companions=args.companion,
        supplements=args.supplement,
        response_path=args.response,
        tracked_path=args.tracked,
        bib_path=args.bib,
        citation_style=args.citation_style,
        highlights_path=args.highlights,
        abstract_path=args.abstract,
        analysis_audit_path=args.analysis_audit,
        require_analysis_audit=args.require_analysis_audit,
        analysis_waiver=args.analysis_waiver,
        analysis_accept_warn=args.analysis_accept_warn,
        baseline_path=args.baseline,
    )
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(_format_human_summary(report))
    if report["status"] == "ERROR":
        return 2
    if report["status"] == "FINDINGS":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
