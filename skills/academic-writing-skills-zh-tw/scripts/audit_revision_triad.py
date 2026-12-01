#!/usr/bin/env python3
"""Audit the journal revision triad: Clean Revision, Track-Change Final, and Response Document."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from audit_companion_limits import extract_docx_accepted_report  # noqa: E402
from audit_docx_structure import inspect as inspect_docx  # noqa: E402


STAGES = ("working-draft", "final")

# Ordered from most specific (numbered pairs) to unnumbered editor/AE roles.
_LABEL_PATTERNS: list[tuple[re.Pattern[str], Any]] = [
    (
        re.compile(
            r"(?<![A-Za-z0-9])R(\d+)\s*[-–—.:#/\s]*C(?:omment)?\s*#?\s*(\d+)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        lambda m: f"R{int(m.group(1))}-C{int(m.group(2))}",
    ),
    (
        re.compile(
            r"(?<![A-Za-z0-9])R(\d+)[.-](\d+)(?!\.\d)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        lambda m: f"R{int(m.group(1))}-C{int(m.group(2))}",
    ),
    (
        re.compile(
            r"\bRev(?:iewer)?\.?\s*#?\s*(\d+)\s*[-–—,:;\s]+(?:(?:Major|Minor|Specific|General)\s+)?C(?:omment)?\s*#?\s*(\d+)\b",
            re.IGNORECASE,
        ),
        lambda m: f"R{int(m.group(1))}-C{int(m.group(2))}",
    ),
    (
        re.compile(
            r"\bRev(?:iewer)?\.?\s*#?\s*(\d+)\s*[-–—,:]\s*(\d+)\b",
            re.IGNORECASE,
        ),
        lambda m: f"R{int(m.group(1))}-C{int(m.group(2))}",
    ),
    (
        re.compile(
            r"\bC(?:omment)?\s*#?\s*(\d+)\s*[,;(\s-]+Rev(?:iewer)?\.?\s*#?\s*(\d+)\b\)?",
            re.IGNORECASE,
        ),
        lambda m: f"R{int(m.group(2))}-C{int(m.group(1))}",
    ),
    (
        re.compile(
            r"\b(?:Associate\s+Editor|AE)\s*[-–—.:#/\s]*(?:C(?:omment)?\s*#?\s*)?(\d+)\b",
            re.IGNORECASE,
        ),
        lambda m: f"AE-C{int(m.group(1))}",
    ),
    (
        re.compile(
            r"\bC(?:omment)?\s*#?\s*(\d+)\s*[,;(\s-]+(?:Associate\s+Editor|AE)\b\)?",
            re.IGNORECASE,
        ),
        lambda m: f"AE-C{int(m.group(1))}",
    ),
    (
        re.compile(
            r"\b(?:Editor(?:-in-Chief)?|Handling\s+Editor|EIC|ED)\s*[-–—.:#/\s]*(?:C(?:omment)?\s*#?\s*)?(\d+)\b",
            re.IGNORECASE,
        ),
        lambda m: f"ED-C{int(m.group(1))}",
    ),
    (
        re.compile(
            r"\bC(?:omment)?\s*#?\s*(\d+)\s*[,;(\s-]+(?:Editor(?:-in-Chief)?|Handling\s+Editor|EIC|ED)\b\)?",
            re.IGNORECASE,
        ),
        lambda m: f"ED-C{int(m.group(1))}",
    ),
    (
        re.compile(r"(?<![A-Za-z])(?:Associate\s+Editor|AE)(?![A-Za-z0-9])", re.IGNORECASE),
        lambda _m: "AE",
    ),
    (
        re.compile(
            r"(?:\[\s*ED\s*\]|(?<![A-Za-z])(?:Editor(?:-in-Chief)?|Handling\s+Editor|EIC)(?![A-Za-z0-9]))",
            re.IGNORECASE,
        ),
        lambda _m: "ED",
    ),
    (
        re.compile(r"\[\s*R(\d+)\s*\]", re.IGNORECASE),
        lambda m: f"R{int(m.group(1))}",
    ),
]

_SHORTHAND_CONT_RE = re.compile(
    r"^\s*(?:[,;/&]|\band\b)\s*C(?:omment)?\s*#?\s*(\d+)\b",
    re.IGNORECASE,
)
_SECTION_SPEAKER_RE = re.compile(
    r"^(?:#{1,6}\s*|\*\*|__|\[\s*)?"
    r"(?:(Rev(?:iewer)?\.?\s*#?\s*(\d+))|(Associate\s+Editor|AE)|(Editor(?:-in-Chief)?|Handling\s+Editor|EIC))"
    r"(?:\s*(?:\*\*|__|\]))?\s*[:\-–—.]?\s*$",
    re.IGNORECASE,
)
_BARE_COMMENT_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s*|\*\*|__|\[\s*)?(?:(?:Major|Minor|Specific|General)\s+)?C(?:omment)?\s*#?\s*(\d+)\b",
    re.IGNORECASE,
)
_EXPLICIT_QUOTE_PREFIX_RE = re.compile(
    r"^(?:>\s*|(?:Reviewer(?:\s*#?\d+)?|Comment(?:\s*#?\d+)?|Editor|Associate\s+Editor|AE|Critique|Question)\s*[:\-–—])",
    re.IGNORECASE,
)
_EXPLICIT_RESPONSE_PREFIX_RE = re.compile(
    r"^(?:Authors?['’]?s?\s+(?:Response|Reply)|Response|Reply|Answer|Action|Revision|Manuscript\s+Change)\s*[:\-–—]",
    re.IGNORECASE,
)
_INLINE_RESPONSE_SPLIT_RE = re.compile(
    r"(?:^|\s)(?:Authors?['’]?s?\s+(?:Response|Reply)|Response|Reply)\s*[:\-–—]\s*",
    re.IGNORECASE,
)
_NO_CHANGE_RE = re.compile(
    r"\b(?:"
    r"no\s+(?:manuscript|text)\s+change(?:s)?|"
    r"no\s+change(?:s)?\s+(?:to|in)\s+the\s+manuscript|"
    r"no\s+change(?:s)?\s+(?:was|were)?\s*(?:made|required|needed)|"
    r"no\s+revision(?:s)?\s+(?:was|were)?\s*(?:made|required|needed)|"
    r"no\s+edit(?:s)?\s+(?:was|were)?\s*(?:made|required|needed)|"
    r"unchanged\s+in\s+the\s+manuscript|"
    r"retained\s+without\s+change|"
    r"addressed\s+in\s+(?:the\s+)?response\s+only|"
    r"response\s+only|"
    r"(?:we\s+)?(?:respectfully\s+)?decline[ds]?"
    r")\b",
    re.IGNORECASE,
)
_FINAL_FUTURE_PROMISE_RE = re.compile(
    r"\b(?:"
    r"will\s+(?:revise|update|add|clarify|modify|edit|check|re-?run|perform|include|correct|expand|address|move|remove|replace)|"
    r"(?:plan|intend|going)\s+to\s+(?:revise|update|add|clarify|modify|edit|check|re-?run|perform|include|correct|expand|address)|"
    r"to\s+be\s+(?:revised|updated|added|clarified|checked|completed|inserted|verified)"
    r")\b",
    re.IGNORECASE,
)
_FINAL_PLACEHOLDER_LOCATOR_RE = re.compile(
    r"(?:"
    r"\bLines?\s*(?:XX+|XXX+|\?\?+|TBD|TODO)\b|"
    r"\b(?:pp?\.|pages?|sections?|figs?\.|figures?|tables?)\s*(?:XX+|XXX+|\?\?+)\b|"
    r"\b(?:TODO|TBD|FIXME)\b|"
    r"\[(?:INSERT|ADD|CHECK|CITATION|LINE)[^\]]*\]"
    r")",
    re.IGNORECASE,
)


def parse_comment_labels(text: str) -> list[str]:
    """Extract normalized comment IDs (preserving order, supporting multi-ID boxes)."""
    if not text or not text.strip():
        return []
    hits: list[tuple[int, int, str]] = []

    def overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e, _ in hits)

    # Pass 1: match all full reviewer/editor label patterns before shorthand continuations.
    for pattern, formatter in _LABEL_PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if overlaps(start, end):
                continue
            hits.append((start, end, formatter(match)))

    # Pass 2: expand shorthand continuations like "[R1-C1, C2, C3]" without stealing full labels.
    shorthand_hits: list[tuple[int, int, str]] = []
    for _, end, label in sorted(hits, key=lambda item: item[0]):
        if "-C" not in label:
            continue
        prefix = label.split("-", 1)[0]
        cursor = end
        while True:
            cont = _SHORTHAND_CONT_RE.match(text[cursor:])
            if not cont:
                break
            c_start = cursor + cont.start(1)
            c_end = cursor + cont.end(1)
            if overlaps(c_start, c_end) or any(not (c_end <= s or c_start >= e) for s, e, _ in shorthand_hits):
                break
            shorthand_hits.append((c_start, c_end, f"{prefix}-C{int(cont.group(1))}"))
            cursor += cont.end()

    hits.extend(shorthand_hits)
    hits.sort(key=lambda item: item[0])
    seen: set[str] = set()
    ordered: list[str] = []
    for _, _, label in hits:
        if label not in seen:
            seen.add(label)
            ordered.append(label)
    return ordered


def normalize_comment_label(raw: str) -> str | None:
    """Normalize a single comment label variant to canonical form (e.g. R2-C1, AE, ED)."""
    labels = parse_comment_labels(raw.strip())
    return labels[0] if labels else None


def _strip_md_wrapper(text: str) -> str:
    cleaned = re.sub(r"^(?:#{1,6}\s*)+", "", text.strip())
    return re.sub(r"^(?:\*\*|__|[*_])+|(?:\*\*|__|[*_])+$", "", cleaned).strip()


def _is_quoted_paragraph(para: str) -> bool:
    s = para.strip()
    if s.startswith(">"):
        return True
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "“" and s[-1] == "”")):
        return True
    return False


def _load_response_paragraphs(path: Path) -> list[str]:
    if path.suffix.lower() == ".docx":
        return extract_docx_accepted_report(path)["paragraphs"]
    raw = path.read_text(encoding="utf-8")
    paragraphs: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            paragraphs.append(" ".join(buf).strip())
            buf.clear()

    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        if stripped.startswith(">") or stripped.startswith("#"):
            flush()
            paragraphs.append(stripped)
            continue
        if _BARE_COMMENT_HEADING_RE.match(stripped) or parse_comment_labels(stripped[:80]):
            if _EXPLICIT_RESPONSE_PREFIX_RE.match(_strip_md_wrapper(stripped)):
                flush()
                buf.append(stripped)
                continue
            if not buf:
                buf.append(stripped)
                continue
            # Start a new paragraph when a new label/heading begins cleanly.
            if re.match(r"^(?:\*\*|__|\[\s*)?(?:R\d+|Rev|Comment|AE|Associate|Editor)", stripped, re.I):
                flush()
                buf.append(stripped)
                continue
        buf.append(stripped)
    flush()
    return paragraphs


def _detect_section_speaker(para: str) -> str | None:
    match = _SECTION_SPEAKER_RE.match(para.strip())
    if not match:
        return None
    if match.group(2):
        return f"R{int(match.group(2))}"
    if match.group(3):
        return "AE"
    if match.group(4):
        return "ED"
    return None


def _detect_entry_ids(para: str, current_speaker: str | None) -> tuple[list[str], str]:
    """Detect whether a paragraph opens one or more response entries and return (ids, remainder)."""
    cleaned = _strip_md_wrapper(para)
    if _EXPLICIT_RESPONSE_PREFIX_RE.match(cleaned):
        return [], para
    if para.lstrip().startswith(">"):
        return [], para
    # Check explicit labels only near the start of the paragraph (heading/label position).
    head = cleaned[:120]
    head_labels = parse_comment_labels(head)
    if head_labels:
        # Ensure the label is actually at the heading/lead of the paragraph, not mid-prose.
        lead_probe = re.match(
            r"^(?:\[\s*)?(?:R\d+|Rev(?:iewer)?|C(?:omment)?|Associate\s+Editor|AE|Editor|Handling\s+Editor|EIC|ED)\b",
            cleaned,
            re.IGNORECASE,
        )
        if lead_probe:
            return head_labels, cleaned
    if current_speaker:
        bare = _BARE_COMMENT_HEADING_RE.match(cleaned)
        if bare:
            return [f"{current_speaker}-C{int(bare.group(1))}"], cleaned
    return [], para


def _classify_entry_paragraphs(
    raw_paras: list[str],
) -> tuple[list[str], list[str]]:
    """Separate verbatim reviewer quotes from author response paragraphs within one entry."""
    reviewer_quotes: list[str] = []
    author_responses: list[str] = []

    # Expand any single paragraph that combines quote + inline "Response: ..."
    expanded: list[tuple[str, str | None]] = []
    for idx, para in enumerate(raw_paras):
        split_match = _INLINE_RESPONSE_SPLIT_RE.search(para)
        if split_match and not _EXPLICIT_RESPONSE_PREFIX_RE.match(_strip_md_wrapper(para)):
            before = para[:split_match.start()].strip()
            after = para[split_match.start():].strip()
            if before:
                expanded.append((before, "quote"))
            if after:
                expanded.append((after, "response"))
        else:
            expanded.append((para, None))

    has_explicit_response = any(
        forced == "response" or _EXPLICIT_RESPONSE_PREFIX_RE.match(_strip_md_wrapper(p))
        for p, forced in expanded
    )

    seen_response = False
    for idx, (para, forced) in enumerate(expanded):
        stripped = _strip_md_wrapper(para)
        if forced == "quote" or _is_quoted_paragraph(para):
            reviewer_quotes.append(para)
            continue
        if forced == "response" or _EXPLICIT_RESPONSE_PREFIX_RE.match(stripped):
            seen_response = True
            author_responses.append(para)
            continue
        if has_explicit_response:
            if seen_response:
                author_responses.append(para)
            else:
                reviewer_quotes.append(para)
            continue
        if _EXPLICIT_QUOTE_PREFIX_RE.match(stripped):
            reviewer_quotes.append(para)
            continue
        # First paragraph is pure label/quote header if another paragraph follows without explicit Response:.
        if idx == 0 and len(expanded) > 1 and parse_comment_labels(stripped[:120]):
            # Check if the header line itself carries substantive quote text after the label.
            remainder = re.sub(
                r"^(?:\[[^\]]+\]|(?:Reviewer|Comment|R\d+|AE|Editor)[^:.\n]{0,40}[:.])\s*",
                "",
                stripped,
                count=1,
                flags=re.IGNORECASE,
            ).strip()
            if remainder:
                reviewer_quotes.append(para)
            continue
        author_responses.append(para)

    return reviewer_quotes, author_responses


def parse_response_document(path: Path) -> dict[str, Any]:
    """Parse a response document (.md, .txt, or .docx) into entries, quotes, and author responses."""
    paragraphs = _load_response_paragraphs(path)
    entries: list[dict[str, Any]] = []
    current_speaker: str | None = None
    preamble_paras: list[str] = []

    active_ids: list[str] | None = None
    active_raw_paras: list[str] = []
    active_start = 0

    def flush_entry() -> None:
        nonlocal active_ids, active_raw_paras, active_start
        if not active_ids:
            return
        quotes, responses = _classify_entry_paragraphs(active_raw_paras)
        combined_author = "\n".join(responses)
        # Derive no_manuscript_change strictly from author response paragraphs, never verbatim reviewer quotes.
        no_change = bool(combined_author.strip()) and bool(_NO_CHANGE_RE.search(combined_author))
        for cid in active_ids:
            entries.append({
                "id": cid,
                "start_paragraph": active_start,
                "reviewer_quotes": list(quotes),
                "author_responses": list(responses),
                "no_manuscript_change": no_change,
            })
        active_ids = None
        active_raw_paras = []
        active_start = 0

    for idx, para in enumerate(paragraphs, start=1):
        speaker = _detect_section_speaker(para)
        if speaker is not None:
            flush_entry()
            current_speaker = speaker
            continue
        ids, _ = _detect_entry_ids(para, current_speaker)
        if ids:
            flush_entry()
            active_ids = ids
            active_start = idx
            active_raw_paras = [para]
            # Update current_speaker from explicit R<n>/AE/ED prefix if present.
            if ids[0].startswith("R") and ids[0][1:].split("-", 1)[0].isdigit():
                current_speaker = ids[0].split("-", 1)[0]
            elif ids[0].startswith("AE"):
                current_speaker = "AE"
            elif ids[0].startswith("ED"):
                current_speaker = "ED"
            continue
        if active_ids is not None:
            active_raw_paras.append(para)
        elif current_speaker in {"AE", "ED"} and (
            _EXPLICIT_RESPONSE_PREFIX_RE.match(_strip_md_wrapper(para))
            or _EXPLICIT_QUOTE_PREFIX_RE.match(_strip_md_wrapper(para))
            or _is_quoted_paragraph(para)
        ):
            active_ids = [current_speaker]
            active_start = idx
            active_raw_paras = [para]
        else:
            preamble_paras.append(para)

    flush_entry()

    # Classify preamble paragraphs as well (e.g. opening revision summary) for final-stage promise checks.
    preamble_quotes, preamble_responses = _classify_entry_paragraphs(preamble_paras) if preamble_paras else ([], [])
    return {
        "path": str(path),
        "paragraph_count": len(paragraphs),
        "entries": entries,
        "preamble_quotes": preamble_quotes,
        "preamble_responses": preamble_responses,
    }


def check_final_response_promises(
    response_parsed: dict[str, Any], stage: str = "final"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Check author response paragraphs (never verbatim reviewer quotes) for final-stage promises/placeholders."""
    if stage not in STAGES:
        raise ValueError(f"unsupported stage: {stage!r}")
    findings: list[dict[str, Any]] = []
    draft_items: list[dict[str, Any]] = []

    scoped_blocks: list[tuple[str, list[str]]] = [
        ("preamble", response_parsed.get("preamble_responses", []))
    ]
    for entry in response_parsed.get("entries", []):
        resp_list = [p for p in entry.get("author_responses", []) if isinstance(p, str) and p.strip()]
        if not resp_list:
            unanswered = {
                "code": "TRIAD_UNANSWERED_ENTRY",
                "entry_id": entry["id"],
                "message": f"response entry {entry['id']} has no author response paragraph",
            }
            if stage == "final":
                findings.append(unanswered)
            else:
                draft_items.append(unanswered)
        scoped_blocks.append((entry["id"], resp_list))

    for entry_id, resp_paras in scoped_blocks:
        for para in resp_paras:
            for match in _FINAL_FUTURE_PROMISE_RE.finditer(para):
                item = {
                    "code": "TRIAD_FINAL_UNFULFILLED_PROMISE",
                    "entry_id": entry_id,
                    "match": match.group(0),
                    "excerpt": para[:160],
                    "message": f"author response for {entry_id} retains future-tense promise '{match.group(0)}' in final stage",
                }
                if stage == "final":
                    findings.append(item)
                else:
                    draft_items.append(item)
            for match in _FINAL_PLACEHOLDER_LOCATOR_RE.finditer(para):
                item = {
                    "code": "TRIAD_FINAL_PLACEHOLDER_LOCATOR",
                    "entry_id": entry_id,
                    "match": match.group(0),
                    "excerpt": para[:160],
                    "message": f"author response for {entry_id} retains placeholder locator '{match.group(0)}' in final stage",
                }
                if stage == "final":
                    findings.append(item)
                else:
                    draft_items.append(item)

    return findings, draft_items


def _summarize_paragraph_mismatches(
    clean_paras: list[str], tc_paras: list[str], limit: int = 10
) -> list[dict[str, Any]]:
    matcher = difflib.SequenceMatcher(None, clean_paras, tc_paras)
    mismatches: list[dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        mismatches.append({
            "op": tag,
            "clean_range": [i1 + 1, i2],
            "track_change_range": [j1 + 1, j2],
            "clean_excerpt": " | ".join(clean_paras[i1:i2])[:200],
            "track_change_excerpt": " | ".join(tc_paras[j1:j2])[:200],
        })
        if len(mismatches) >= limit:
            break
    return mismatches


def audit_revision_triad(
    clean_revision: Path | None = None,
    track_change_final: Path | None = None,
    response_doc: Path | None = None,
    stage: str = "final",
) -> dict[str, Any]:
    """Run triad checks across Clean Revision, Track-Change Final, and Response Document."""
    if stage not in STAGES:
        raise ValueError(f"unsupported stage: {stage!r}")

    findings: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    clean_struct: dict[str, Any] | None = None
    tc_struct: dict[str, Any] | None = None
    clean_accepted: dict[str, Any] | None = None
    tc_accepted: dict[str, Any] | None = None
    response_parsed: dict[str, Any] | None = None

    if clean_revision is not None:
        try:
            clean_struct = inspect_docx(clean_revision)
        except (OSError, zipfile.BadZipFile) as exc:
            errors.append({"artifact": str(clean_revision), "error": str(exc)})
        else:
            if clean_struct["blocked"] or clean_struct["xml_parse_errors"] or clean_struct["missing_required_parts"]:
                errors.append({
                    "artifact": str(clean_revision),
                    "error": "Clean Revision has XML parse errors or missing required parts",
                    "xml_parse_errors": clean_struct["xml_parse_errors"],
                    "missing_required_parts": clean_struct["missing_required_parts"],
                })
            clean_tracked_total = (
                clean_struct["tracked_changes"]
                + clean_struct.get("rPrChange_count", 0)
                + clean_struct.get("pPrChange_count", 0)
            )
            if clean_tracked_total > 0:
                findings.append({
                    "code": "TRIAD_CLEAN_HAS_TRACKED_CHANGES",
                    "artifact": str(clean_revision),
                    "count": clean_tracked_total,
                    "tracked_changes": clean_struct["tracked_changes"],
                    "rPrChange_count": clean_struct.get("rPrChange_count", 0),
                    "pPrChange_count": clean_struct.get("pPrChange_count", 0),
                    "message": (
                        f"Clean Revision contains {clean_tracked_total} tracked change(s) "
                        f"(text/move={clean_struct['tracked_changes']}, "
                        f"rPrChange={clean_struct.get('rPrChange_count', 0)}, "
                        f"pPrChange={clean_struct.get('pPrChange_count', 0)})"
                    ),
                })
            if clean_struct["comment_anchors"]["invalid_anchor_ids"]:
                findings.append({
                    "code": "TRIAD_INVALID_COMMENT_ANCHORS",
                    "artifact": str(clean_revision),
                    "ids": clean_struct["comment_anchors"]["invalid_anchor_ids"],
                    "message": f"Clean Revision has invalid/dangling comment anchors: {clean_struct['comment_anchors']['invalid_anchor_ids']}",
                })
            if clean_struct["placeholders"]:
                findings.append({
                    "code": "TRIAD_CLEAN_PLACEHOLDERS",
                    "artifact": str(clean_revision),
                    "placeholders": clean_struct["placeholders"],
                    "message": f"Clean Revision contains placeholders: {clean_struct['placeholders']}",
                })

    if track_change_final is not None:
        try:
            tc_struct = inspect_docx(track_change_final)
        except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
            errors.append({"artifact": str(track_change_final), "error": str(exc)})
        else:
            if tc_struct["blocked"] or tc_struct["xml_parse_errors"] or tc_struct["missing_required_parts"]:
                errors.append({
                    "artifact": str(track_change_final),
                    "error": "Track-Change Final has XML parse errors or missing required parts",
                    "xml_parse_errors": tc_struct["xml_parse_errors"],
                    "missing_required_parts": tc_struct["missing_required_parts"],
                })
            if tc_struct["comment_anchors"]["invalid_anchor_ids"]:
                findings.append({
                    "code": "TRIAD_INVALID_COMMENT_ANCHORS",
                    "artifact": str(track_change_final),
                    "ids": tc_struct["comment_anchors"]["invalid_anchor_ids"],
                    "message": f"Track-Change Final has invalid/dangling comment anchors: {tc_struct['comment_anchors']['invalid_anchor_ids']}",
                })

    parity_summary: dict[str, Any] = {"checked": False}
    if clean_revision is not None and track_change_final is not None and not errors:
        try:
            clean_accepted = extract_docx_accepted_report(clean_revision)
        except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
            errors.append({"artifact": str(clean_revision), "error": str(exc)})
        try:
            tc_accepted = extract_docx_accepted_report(track_change_final)
        except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
            errors.append({"artifact": str(track_change_final), "error": str(exc)})
        if clean_accepted is not None and tc_accepted is not None:
            match = clean_accepted["paragraphs"] == tc_accepted["paragraphs"]
            mismatches = [] if match else _summarize_paragraph_mismatches(
                clean_accepted["paragraphs"], tc_accepted["paragraphs"]
            )
            parity_summary = {
                "checked": True,
                "match": match,
                "clean_paragraph_count": len(clean_accepted["paragraphs"]),
                "track_change_paragraph_count": len(tc_accepted["paragraphs"]),
                "clean_covered_parts": clean_accepted["covered_parts"],
                "clean_unverified_parts": clean_accepted["unverified_parts"],
                "track_change_covered_parts": tc_accepted["covered_parts"],
                "track_change_unverified_parts": tc_accepted["unverified_parts"],
                "covered_parts": sorted(set(clean_accepted["covered_parts"]) | set(tc_accepted["covered_parts"])),
                "unverified_parts": sorted(set(clean_accepted["unverified_parts"]) | set(tc_accepted["unverified_parts"])),
                "mismatches": mismatches,
            }
            if not match:
                findings.append({
                    "code": "TRIAD_ACCEPTED_TEXT_MISMATCH",
                    "mismatches": mismatches,
                    "covered_parts": parity_summary["covered_parts"],
                    "unverified_parts": parity_summary["unverified_parts"],
                    "message": "Clean Revision accepted text differs from Track-Change Final accepted text",
                })

    reconciliation: dict[str, Any] = {"checked": False}
    draft_items: list[dict[str, Any]] = []
    if response_doc is not None:
        try:
            response_parsed = parse_response_document(response_doc)
        except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
            errors.append({"artifact": str(response_doc), "error": str(exc)})
        else:
            stage_findings, draft_items = check_final_response_promises(response_parsed, stage=stage)
            findings.extend(stage_findings)

            if clean_struct is not None and not errors:
                clean_label_map: dict[str, list[str]] = {}
                unlabeled_clean: list[dict[str, str]] = []
                for comment in clean_struct["comments"]:
                    if comment.get("is_reply"):
                        continue
                    labels = parse_comment_labels(comment.get("text", ""))
                    if not labels:
                        unlabeled_clean.append({
                            "comment_id": comment["id"],
                            "author": comment["author"],
                            "text": comment["text"][:120],
                        })
                        continue
                    for label in labels:
                        clean_label_map.setdefault(label, []).append(comment["id"])

                for item in unlabeled_clean:
                    findings.append({
                        "code": "TRIAD_UNLABELED_MARGIN_COMMENT",
                        "artifact": str(clean_revision),
                        "comment_id": item["comment_id"],
                        "message": f"Clean Revision comment {item['comment_id']} has no parseable reviewer/editor label",
                    })

                response_ids = {entry["id"] for entry in response_parsed["entries"]}
                clean_ids = set(clean_label_map)
                matched_ids: list[str] = []
                exempt_no_change_ids: list[str] = []
                missing_in_clean: list[str] = []

                seen_resp: set[str] = set()
                for entry in response_parsed["entries"]:
                    eid = entry["id"]
                    if eid in clean_ids:
                        if eid not in seen_resp:
                            matched_ids.append(eid)
                    elif entry["no_manuscript_change"]:
                        if eid not in seen_resp:
                            exempt_no_change_ids.append(eid)
                    else:
                        if eid not in seen_resp:
                            missing_in_clean.append(eid)
                            findings.append({
                                "code": "TRIAD_MISSING_MARGIN_LABEL",
                                "id": eid,
                                "message": (
                                    f"Response Document ID '{eid}' has no matching margin comment in Clean Revision "
                                    "and is not marked as 'no manuscript change' or 'declined'"
                                ),
                            })
                    seen_resp.add(eid)

                orphan_in_clean = sorted(clean_ids - response_ids)
                for cid in orphan_in_clean:
                    findings.append({
                        "code": "TRIAD_ORPHAN_MARGIN_LABEL",
                        "id": cid,
                        "message": f"Clean Revision margin label '{cid}' has no matching entry in Response Document",
                    })

                reconciliation = {
                    "checked": True,
                    "clean_labels": sorted(clean_ids),
                    "response_ids": sorted(response_ids),
                    "matched_ids": sorted(matched_ids),
                    "exempt_no_change_ids": sorted(exempt_no_change_ids),
                    "missing_in_clean": sorted(missing_in_clean),
                    "orphan_in_clean": orphan_in_clean,
                    "unlabeled_clean_comments": unlabeled_clean,
                }

    status = "BLOCKED" if errors else ("FINDINGS" if findings else "PASS")
    return {
        "status": status,
        "stage": stage,
        "findings": findings,
        "errors": errors,
        "accepted_text_parity": parity_summary,
        "comment_reconciliation": reconciliation,
        "draft_pending_items": draft_items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean-revision", "--clean", type=Path, dest="clean_revision")
    parser.add_argument("--track-change-final", "--track-change", "--tracked", type=Path, dest="track_change_final")
    parser.add_argument("--response", "--response-doc", type=Path, dest="response_doc")
    parser.add_argument("--stage", choices=STAGES, default="final")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    result = audit_revision_triad(
        clean_revision=args.clean_revision.expanduser().resolve() if args.clean_revision else None,
        track_change_final=args.track_change_final.expanduser().resolve() if args.track_change_final else None,
        response_doc=args.response_doc.expanduser().resolve() if args.response_doc else None,
        stage=args.stage,
    )
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['status']} (stage={result['stage']}): {len(result['findings'])} finding(s), {len(result['errors'])} error(s)")
        for err in result["errors"]:
            print(f"ERROR {err.get('artifact', '')}: {err.get('error', '')}")
        for item in result["findings"]:
            print(f"{item['code']}: {item['message']}")
    if result["errors"]:
        return 2
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
