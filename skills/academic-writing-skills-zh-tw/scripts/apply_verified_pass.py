#!/usr/bin/env python3
"""Fail-closed write-back of a PASS*-verified Agent A -> Agent B scoped pass.

Refuses any write unless pass_receipt.json is PASS*, live manuscript SHA-256
and mutable block hashes match pass_manifest.json, zero frozen blocks are
touched, and (for .docx) inline OOXML structures (math, fields, comments,
prior tracked changes, drawings) are not silently flattened.
"""

from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from typing import Any
from xml.etree import ElementTree as ET
import zipfile

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from audit_docx_structure import inspect as inspect_docx  # noqa: E402
from audit_text_consistency import tex_project_files, text_macro_definitions  # noqa: E402
from build_context_envelope import (  # noqa: E402
    M_NS,
    W_NS,
    _extract_ooxml_text,
    _iter_unwrapped_ooxml_children,
    _local_tag,
    compute_block_sha256,
    load_manuscript_blocks,
)

XML_NS = "http://www.w3.org/XML/1998/namespace"
UNSAFE_INLINE_LOCAL_TAGS = frozenset({
    "oMath",
    "oMathPara",
    "fldChar",
    "fldSimple",
    "instrText",
    "commentRangeStart",
    "commentRangeEnd",
    "commentReference",
    "footnoteReference",
    "endnoteReference",
    "sym",
    "object",
    "del",
    "ins",
    "moveFrom",
    "moveTo",
    "drawing",
    "pict",
    "hyperlink",
})
DEFAULT_XML_NAMESPACES = {
    "w": W_NS,
    "m": M_NS,
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "w15": "http://schemas.microsoft.com/office/word/2012/wordml",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}


class ApplyPassError(RuntimeError):
    """Structured fail-closed write-back error."""

    def __init__(self, code: str, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


def _register_ooxml_namespaces(raw_xml: bytes) -> None:
    for prefix, uri in DEFAULT_XML_NAMESPACES.items():
        ET.register_namespace(prefix, uri)
    head = raw_xml[:8192].decode("utf-8", errors="ignore")
    for prefix, uri in re.findall(r'xmlns:([A-Za-z0-9_.-]+)=["\']([^"\']+)["\']', head):
        ET.register_namespace(prefix, uri)


def _sha256_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _verify_receipt_manifest_hash(receipt: dict[str, Any], manifest_file: Path) -> None:
    refs = receipt.get("evidence_refs")
    if not isinstance(refs, dict):
        raise ApplyPassError("MISSING_EVIDENCE_REFS", "pass_receipt.json is missing evidence_refs", exit_code=1)
    pm_ref = refs.get("pass_manifest")
    if not isinstance(pm_ref, dict) or not isinstance(pm_ref.get("sha256"), str):
        raise ApplyPassError(
            "MISSING_MANIFEST_RECEIPT_HASH",
            "pass_receipt.json evidence_refs is missing pass_manifest sha256",
            exit_code=1,
        )
    if _sha256_file(manifest_file) != pm_ref["sha256"]:
        raise ApplyPassError(
            "RECEIPT_HASH_MISMATCH",
            "pass_manifest.json SHA-256 does not match pass_receipt.json evidence_refs",
            exit_code=1,
        )


def _resolve_verified_reply_path(receipt: dict[str, Any], workdir: Path) -> Path:
    refs = receipt.get("evidence_refs") or {}
    for key in ("verified_reply_input", "parsed_reply"):
        entry = refs.get(key)
        if isinstance(entry, dict) and entry.get("path"):
            cand = Path(str(entry["path"])).expanduser().resolve()
            if not cand.is_file():
                raise ApplyPassError(
                    "MISSING_VERIFIED_REPLY",
                    f"Receipt {key} file is missing on disk: {cand}",
                    exit_code=1,
                )
            expected_sha = entry.get("sha256")
            if not isinstance(expected_sha, str) or not expected_sha:
                raise ApplyPassError(
                    "MISSING_REPLY_RECEIPT_HASH",
                    f"Receipt evidence_refs.{key} is missing sha256 digest",
                    exit_code=1,
                )
            if _sha256_file(cand) != expected_sha:
                raise ApplyPassError(
                    "RECEIPT_HASH_MISMATCH",
                    f"Verified reply file {cand.name} was modified after pass_receipt.json was issued",
                    exit_code=1,
                )
            return cand
    raise ApplyPassError(
        "MISSING_VERIFIED_REPLY",
        f"No verified reply entry recorded in {workdir / 'pass_receipt.json'} evidence_refs",
        exit_code=1,
    )


def _find_unsafe_inline_tags(p_elem: ET.Element) -> list[str]:
    found: set[str] = set()
    for node in p_elem.iter():
        if node is p_elem:
            continue
        local = _local_tag(node.tag)
        if local in UNSAFE_INLINE_LOCAL_TAGS:
            found.add(local)
    return sorted(found)


def _max_docx_revision_id(doc_root: ET.Element) -> int:
    max_id = 0
    w_id_attr = f"{{{W_NS}}}id"
    for node in doc_root.iter():
        val = node.attrib.get(w_id_attr) or node.attrib.get("id")
        if val and val.isdigit():
            max_id = max(max_id, int(val))
    return max_id


_POINT_TAGS = frozenset({"bookmarkStart", "bookmarkEnd", "permStart", "permEnd"})


def _paragraph_characters(p_elem: ET.Element) -> tuple[list[tuple[str, int]], list[ET.Element | None], list[tuple[int, ET.Element]]]:
    """Visible characters with their run format, the formats, and markers such as bookmarks with their position."""
    chars: list[tuple[str, int]] = []
    formats: list[ET.Element | None] = []
    keys: dict[bytes, int] = {}
    points: list[tuple[int, ET.Element]] = []

    def walk(node: ET.Element, fmt: int) -> None:
        local = _local_tag(node.tag)
        if local in {"pPr", "rPr", "del", "moveFrom", "delText", "instrText", "sdtPr", "sdtEndPr", "proofErr"}:
            return
        if local in _POINT_TAGS:
            points.append((len(chars), node))
            return
        if local == "r":
            r_pr = node.find(f"./{{{W_NS}}}rPr")
            key = ET.tostring(r_pr) if r_pr is not None and len(r_pr) else b""
            if key not in keys:
                keys[key] = len(formats)
                formats.append(r_pr if key else None)
            fmt = keys[key]
        if local == "t":
            chars.extend((c, fmt) for c in node.text or "")
        elif local in {"tab", "br", "cr"}:
            chars.append((" ", fmt))
        for child in node:
            walk(child, fmt)

    for child in p_elem:
        walk(child, 0)
    return chars, formats or [None], points


def _plan_paragraph(p_elem: ET.Element, old_text: str, new_text: str) -> dict[str, Any]:
    """Segments (kind, text, format) that turn the old paragraph into the new one while unchanged words keep their look."""
    chars, formats, points = _paragraph_characters(p_elem)
    # The manuscript reader joins white space, so do the same and keep marker positions in step.
    joined: list[tuple[str, int]] = []
    moved: list[int] = []
    for char, fmt in chars:
        moved.append(len(joined))
        if char.isspace():
            if not joined or joined[-1][0] == " ":
                continue
            char = " "
        joined.append((char, fmt))
    moved.append(len(joined))
    while joined and joined[-1][0] == " ":
        joined.pop()
    points = [(min(moved[at], len(joined)), node) for at, node in points]
    if "".join(c for c, _ in joined) != old_text:   # e.g. equations written as text after --allow-flatten
        first = joined[0][1] if joined else 0
        joined = [(c, first) for c in old_text]
        points = [(0, node) for _, node in points]

    counts: dict[int, int] = {}
    for _, fmt in joined:
        counts[fmt] = counts.get(fmt, 0) + 1
    base = max(counts, key=counts.get, default=0)

    pattern = re.compile(r"\s+|[\u3400-\u9fff]|[^\W\u3400-\u9fff]+|[^\w\s]")
    old_tokens: list[tuple[int, int]] = []
    for match in pattern.finditer(old_text):   # a superscript glued to a word is a token of its own
        start = match.start()
        for k in range(match.start() + 1, match.end() + 1):
            if k == match.end() or joined[k][1] != joined[k - 1][1]:
                old_tokens.append((start, k))
                start = k
    edges = {a for a, _ in old_tokens}
    old_words = {old_text[a:b] for a, b in old_tokens}
    # An unchanged word is split as it stands at that place: H2O may have a subscript once and be all italic later.
    before, after = list(pattern.finditer(old_text)), list(pattern.finditer(new_text))
    pieces: dict[int, list[str]] = {}
    stayed: set[int] = set()
    for i, j, size in SequenceMatcher(None, [m[0] for m in before], [m[0] for m in after], autojunk=False).get_matching_blocks():
        for k in range(size):
            start, end = before[i + k].span()
            pieces[j + k] = [old_text[x:y] for x, y in old_tokens if start <= x and y <= end]
            stayed.add(i + k)
    # A word that moved takes its look along, if every old copy that did not stay looks the same.
    looks: dict[str, set[tuple[int, ...]]] = {}
    for i, match in enumerate(before):
        if i not in stayed and not match[0].isspace():
            looks.setdefault(match[0], set()).add(tuple(joined[k][1] for k in range(*match.span())))
    moved_look = {word: next(iter(found)) for word, found in looks.items() if len(found) == 1 and set(next(iter(found))) != {base}}
    new_tokens: list[str] = []
    for position, match in enumerate(after):
        word = match[0]
        if position in pieces:
            new_tokens += pieces[position]
            continue
        if word in moved_look:
            new_tokens.append(word)
            continue
        cut = next((n for n in range(len(word) - 1, 0, -1)
                    if word not in old_words and word[:n] in old_words and word[n:] in old_words
                    and any(old_text.startswith(word, a) and a + n in edges for a in edges)), None)
        new_tokens += [word[:cut], word[cut:]] if cut else [word]

    segments: list[tuple[str, str, int, int]] = []   # kind, text, format, old position
    lost: list[str] = []
    old_values = [old_text[a:b] for a, b in old_tokens]
    codes: list[tuple[str, int, int, int, int]] = []
    matched = SequenceMatcher(None, old_values, new_tokens, autojunk=False).get_opcodes()
    for n, (op, i1, i2, j1, j2) in enumerate(matched):
        # One readable change instead of two around a shared space.
        gap = op == "equal" and 0 < n < len(matched) - 1 and not "".join(old_values[i1:i2]).strip()
        if codes and (gap or op != "equal") and codes[-1][0] != "equal":
            codes[-1] = ("replace", codes[-1][1], i2, codes[-1][3], j2)
        else:
            codes.append((op, i1, i2, j1, j2))

    def runs(a: int, b: int, kind: str) -> list[tuple[str, str, int, int]]:
        found, start = [], a
        for k in range(a + 1, b + 1):
            if k == b or joined[k][1] != joined[k - 1][1]:
                found.append((kind, old_text[start:k], joined[start][1], start))
                start = k
        return found

    for op, i1, i2, j1, j2 in codes:
        a = old_tokens[i1][0] if i1 < len(old_tokens) else len(old_text)
        b = old_tokens[i2 - 1][1] if i2 > i1 else a
        if op == "equal":
            segments += runs(a, b, "keep")
            continue
        fmt = base
        if i2 > i1:
            segments += runs(a, b, "delete")
            used = {joined[k][1] for k in range(a, b) if not joined[k][0].isspace()}
            if len(used) == 1:
                fmt = used.pop()
            elif j2 > j1:
                lost += [text for _, text, f, _ in runs(a, b, "delete") if f != base and text.strip()]
        elif 0 < a < len(joined) and joined[a - 1][1] == joined[a][1]:
            fmt = joined[a][1]
        if j2 > j1:
            styled: list[tuple[str, int]] = []
            for word in new_tokens[j1:j2]:
                look = moved_look.get(word, (fmt,) * len(word))
                for char, char_fmt in zip(word, look):
                    if styled and styled[-1][1] == char_fmt:
                        styled[-1] = (styled[-1][0] + char, char_fmt)
                    else:
                        styled.append((char, char_fmt))
            segments += [("insert", text, char_fmt, b) for text, char_fmt in styled]
    for kind, text, fmt, _ in segments:   # formatting that moved with its word is not lost
        if kind == "insert" and fmt != base and text in lost:
            lost.remove(text)
    return {"segments": segments, "formats": formats, "points": points, "lost_formatting": lost}


def _rewrite_paragraph(p_elem: ET.Element, plan: dict[str, Any], *, docx_mode: str, author: str,
                       timestamp: str, next_rev_id: int) -> int:
    p_pr = p_elem.find(f"./{{{W_NS}}}pPr")
    for existing in list(p_elem):
        if existing is not p_pr:
            p_elem.remove(existing)
    points = list(plan["points"])

    def add_run(parent: ET.Element, text: str, fmt: int, tag: str) -> None:
        run = ET.SubElement(parent, f"{{{W_NS}}}r")
        if plan["formats"][fmt] is not None:
            run.append(copy.deepcopy(plan["formats"][fmt]))
        node = ET.SubElement(run, f"{{{W_NS}}}{tag}")
        node.set(f"{{{XML_NS}}}space", "preserve")
        node.text = text

    def place(until: int) -> None:
        while points and points[0][0] <= until:
            p_elem.append(points.pop(0)[1])

    for kind, text, fmt, at in plan["segments"]:
        place(at)
        if kind == "insert" and docx_mode == "clean-replace" or kind == "keep":
            while kind == "keep" and points and points[0][0] < at + len(text):   # a marker inside this run
                cut = points[0][0] - at
                add_run(p_elem, text[:cut], fmt, "t")
                text, at = text[cut:], at + cut
                place(at)
            add_run(p_elem, text, fmt, "t")
        elif docx_mode != "clean-replace":
            change = ET.SubElement(p_elem, f"{{{W_NS}}}{'del' if kind == 'delete' else 'ins'}", {
                f"{{{W_NS}}}id": str(next_rev_id), f"{{{W_NS}}}author": author, f"{{{W_NS}}}date": timestamp})
            next_rev_id += 1
            add_run(change, text, fmt, "delText" if kind == "delete" else "t")
    place(10 ** 9)
    return next_rev_id


def _apply_docx_edits(
    *,
    ms_path: Path,
    out_path: Path,
    replacements: list[dict[str, Any]],
    docx_mode: str,
    author: str,
    allow_flatten: bool,
    dry_run: bool,
) -> dict[str, Any]:
    with zipfile.ZipFile(ms_path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            raise ApplyPassError("MISSING_DOCUMENT_XML", f"{ms_path} is missing word/document.xml", exit_code=2)
        raw_doc_xml = zf.read("word/document.xml")
        all_entries = [(info, zf.read(info.filename)) for info in zf.infolist()]

    _register_ooxml_namespaces(raw_doc_xml)
    doc_root = ET.fromstring(raw_doc_xml)
    body = doc_root.find(f"./{{{W_NS}}}body")
    if body is None:
        raise ApplyPassError("MISSING_DOCUMENT_BODY", f"{ms_path} has no w:body element", exit_code=2)

    unwrapped_children = _iter_unwrapped_ooxml_children(body)
    stats: dict[str, int] = {"omath_count": 0}
    next_rev_id = _max_docx_revision_id(doc_root) + 1
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    planned: list[dict[str, Any]] = []
    formatting_notes: list[str] = []

    for rep in replacements:
        child_idx = rep.get("xml_child_index")
        if not isinstance(child_idx, int) or child_idx < 0 or child_idx >= len(unwrapped_children):
            raise ApplyPassError(
                "DOCX_BLOCK_LOCATOR_INVALID",
                f"Block {rep['block_id']} lacks a valid xml_child_index ({child_idx!r})",
                exit_code=1,
            )
        p_elem = unwrapped_children[child_idx]
        if _local_tag(p_elem.tag) != "p":
            raise ApplyPassError(
                "DOCX_BLOCK_TYPE_MISMATCH",
                f"Block {rep['block_id']} xml_child_index={child_idx} is {_local_tag(p_elem.tag)}, expected p",
                exit_code=1,
            )
        live_para_text = _extract_ooxml_text(p_elem, stats)
        if compute_block_sha256(live_para_text) != rep["before_sha256"]:
            raise ApplyPassError(
                "DOCX_PARAGRAPH_HASH_MISMATCH",
                f"Live paragraph XML text for {rep['block_id']} does not match manifest before_sha256",
                exit_code=1,
            )
        unsafe = _find_unsafe_inline_tags(p_elem)
        if unsafe and not allow_flatten:
            raise ApplyPassError(
                "UNSAFE_INLINE_XML",
                f"Block {rep['block_id']} contains inline OOXML tags {unsafe}; pass --allow-flatten to overwrite",
                exit_code=1,
            )
        plan = _plan_paragraph(p_elem, rep["old_text"], rep["new_text"])
        if plan["lost_formatting"]:
            formatting_notes.append(
                f"{rep['block_id']}: check the formatting of {', '.join(repr(x) for x in plan['lost_formatting'][:6])}")
        planned.append({
            "block_id": rep["block_id"],
            "xml_child_index": child_idx,
            "before_sha256": rep["before_sha256"],
            "after_sha256": compute_block_sha256(rep["new_text"]),
            "unsafe_tags": unsafe,
            "lost_formatting": plan["lost_formatting"],
        })
        if dry_run:
            continue

        next_rev_id = _rewrite_paragraph(p_elem, plan, docx_mode=docx_mode, author=author,
                                         timestamp=timestamp, next_rev_id=next_rev_id)

    if dry_run:
        return {"applied_blocks": planned, "docx_inspection": None, "formatting_notes": formatting_notes}

    updated_xml = ET.tostring(doc_root, encoding="utf-8", xml_declaration=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f".{out_path.name}.tmp")
    try:
        with zipfile.ZipFile(tmp_path, "w") as out_zf:
            for info, raw in all_entries:
                out_info = copy.copy(info)
                data = updated_xml if info.filename == "word/document.xml" else raw
                out_zf.writestr(out_info, data)
        inspection = inspect_docx(tmp_path)
        if inspection["blocked"] or inspection["xml_parse_errors"] or inspection["missing_required_parts"]:
            raise ApplyPassError(
                "POST_WRITE_DOCX_INVALID",
                f"Staged .docx failed audit_docx_structure inspection before replace: {inspection['xml_parse_errors']}",
                exit_code=2,
            )
        tmp_path.replace(out_path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return {
        "applied_blocks": planned,
        "formatting_notes": formatting_notes,
        "docx_inspection": {
            "status": inspection["status"],
            "tracked_changes": inspection["tracked_changes"],
            "revision_authors": inspection["revision_authors"],
        },
    }


def _apply_text_edits(
    *,
    ms_path: Path,
    out_path: Path,
    replacements: list[dict[str, Any]],
    dry_run: bool,
) -> dict[str, Any]:
    raw_bytes = ms_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    raw_text = raw_bytes.decode("utf-8").replace("\r\n", "\n")
    updated = raw_text
    planned: list[dict[str, Any]] = []

    for rep in replacements:
        old_text = rep["old_text"]
        new_text = rep["new_text"]
        # One sentence per line and wrapped lines are the same paragraph; a blank line is not crossed.
        flexible = re.compile(r"(?:[ \t]+|[ \t]*\n[ \t]*)".join(map(re.escape, old_text.split())))
        if updated.count(old_text) != 1 and old_text.split():
            spans = [m[0] for m in flexible.finditer(updated)]
            if len(spans) == 1:
                old_text = spans[0]
        matches = updated.count(old_text)
        if matches == 1 and ms_path.suffix.lower() == ".tex":
            # The same words in an included file may be the paragraph that was meant.
            others = [part.name for part in tex_project_files(ms_path)[0][1:]
                      if flexible.search(re.sub(r"(?<!\\)%.*", "", part.read_text(encoding="utf-8-sig").replace("\r\n", "\n")))]
            if others:
                raise ApplyPassError(
                    "AMBIGUOUS_SOURCE_MATCH",
                    f"Block text for {rep['block_id']} is in {ms_path.name} and in {', '.join(others)}; "
                    "run the pass on the file that holds the paragraph",
                    exit_code=1,
                )
        if matches == 0:
            reason = "it may contain markup that the reader removes"
            if ms_path.suffix.lower() == ".tex":
                reason = ("the paragraph contains LaTeX commands, math, or escaped characters that the verified text does not have, "
                          "so replacing it would delete them")
                for part in tex_project_files(ms_path)[0][1:]:
                    if flexible.search(part.read_text(encoding="utf-8-sig").replace("\r\n", "\n")):
                        reason = f"it is in the included file {part.name}; run the pass on that file"
                        break
            raise ApplyPassError(
                "SOURCE_SPAN_NOT_FOUND",
                f"Block {rep['block_id']} was not found verbatim in {ms_path.name}: {reason}. Nothing was changed. "
                "Otherwise edit the source by hand from the verified reply and keep its commands.",
                exit_code=1,
            )
        if ms_path.suffix.lower() == ".tex" and matches == 1:
            spot = updated.index(old_text)
            for start, end, _kind, name, _value in text_macro_definitions(updated):
                if start < spot + len(old_text) and spot < end:
                    raise ApplyPassError(
                        "SOURCE_SPAN_IN_MACRO",
                        f"The text of {rep['block_id']} is defined in \\{name}, which other places may use. Nothing was changed. "
                        "Edit the definition by hand if every use should change.",
                        exit_code=1,
                    )
        if ms_path.suffix.lower() == ".tex":   # an unescaped % would comment out the rest of the line
            new_text = re.sub(r"(?<!\\)([%&#])", r"\\\1", new_text)
        if matches > 1:
            raise ApplyPassError(
                "AMBIGUOUS_SOURCE_MATCH",
                f"Block text for {rep['block_id']} matched {matches} times in {ms_path.name}; refusing ambiguous replacement",
                exit_code=1,
            )
        updated = updated.replace(old_text, new_text, 1)
        planned.append({
            "block_id": rep["block_id"],
            "before_sha256": rep["before_sha256"],
            "after_sha256": compute_block_sha256(new_text),
        })

    if not dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = out_path.with_name(f".{out_path.name}.tmp")
        try:
            payload = updated.replace("\n", eol).encode("utf-8")
            tmp_path.write_bytes(payload)
            tmp_path.replace(out_path)
        finally:
            tmp_path.unlink(missing_ok=True)
    return {"applied_blocks": planned}


def apply_verified_pass(
    *,
    manuscript: Path,
    workdir: Path,
    output: Path | None = None,
    in_place: bool = False,
    force: bool = False,
    docx_mode: str = "track-changes",
    author: str = "Academic Writing Skills",
    allow_flatten: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    ms_path = manuscript.expanduser().resolve()
    wd_path = workdir.expanduser().resolve()
    if not ms_path.is_file():
        raise ApplyPassError("MISSING_MANUSCRIPT", f"Manuscript not found: {ms_path}", exit_code=2)
    if not wd_path.is_dir():
        raise ApplyPassError("MISSING_WORKDIR", f"Workdir not found: {wd_path}", exit_code=2)
    if in_place and output is not None:
        raise ApplyPassError("INVALID_ARGS", "Use either --in-place or --output, not both", exit_code=2)

    receipt_file = wd_path / "pass_receipt.json"
    manifest_file = wd_path / "pass_manifest.json"
    if not receipt_file.is_file():
        raise ApplyPassError("MISSING_RECEIPT", f"Missing {receipt_file}", exit_code=1)
    if not manifest_file.is_file():
        raise ApplyPassError("MISSING_MANIFEST", f"Missing {manifest_file}", exit_code=1)

    receipt = json.loads(receipt_file.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))

    r_status = str(receipt.get("status", ""))
    if not r_status.startswith("PASS"):
        raise ApplyPassError(
            "NON_PASS_RECEIPT",
            f"Refusing apply because pass_receipt status is {r_status!r}, expected PASS*",
            exit_code=1,
        )
    if manifest.get("schema") != "pass_manifest.v1" or not isinstance(manifest.get("blocks"), list):
        raise ApplyPassError("INVALID_MANIFEST", "pass_manifest.json does not match pass_manifest.v1", exit_code=1)
    _verify_receipt_manifest_hash(receipt, manifest_file)

    blocks, live_source_sha, _ = load_manuscript_blocks(ms_path)
    if live_source_sha != manifest.get("source_sha256"):
        raise ApplyPassError(
            "SOURCE_SHA_MISMATCH",
            "Manuscript changed on disk since pass_manifest.json was created; re-run prepare/verify pass",
            exit_code=1,
        )

    blocks_by_id = {b["id"]: b for b in blocks}
    manifest_by_id: dict[str, dict[str, Any]] = {
        entry["block_id"]: entry
        for entry in manifest["blocks"]
        if isinstance(entry, dict) and isinstance(entry.get("block_id"), str)
    }

    for bid, entry in manifest_by_id.items():
        live_blk = blocks_by_id.get(bid)
        if live_blk is None or compute_block_sha256(live_blk["text"]) != entry.get("before_sha256"):
            raise ApplyPassError("STALE_BLOCK_HASH", f"Live block {bid} hash mismatch against manifest", exit_code=1)

    reply_path = _resolve_verified_reply_path(receipt, wd_path)
    reply_obj = json.loads(reply_path.read_text(encoding="utf-8"))
    if not isinstance(reply_obj, dict):
        raise ApplyPassError("INVALID_REPLY_PAYLOAD", "Verified reply JSON must be an object", exit_code=1)
    mutable_entries = [m for m in manifest["blocks"] if isinstance(m, dict) and m.get("mode") == "mutable"]

    replacements: list[dict[str, Any]] = []
    if "revised_blocks" in reply_obj:
        rblocks = reply_obj["revised_blocks"]
        if not isinstance(rblocks, list) or not rblocks:
            raise ApplyPassError("INVALID_REPLY_PAYLOAD", "revised_blocks must be a non-empty list", exit_code=1)
        for item in rblocks:
            if not isinstance(item, dict) or not isinstance(item.get("block_id"), str) or not isinstance(item.get("revised_prose"), str):
                raise ApplyPassError(
                    "INVALID_REPLY_PAYLOAD",
                    "Each revised_blocks entry must provide string block_id and revised_prose",
                    exit_code=1,
                )
            bid = item["block_id"]
            if not item["revised_prose"].strip():
                raise ApplyPassError("EMPTY_REPLACEMENT", f"Block {bid} revised_prose is empty", exit_code=1)
            entry = manifest_by_id.get(bid)
            if entry is None:
                raise ApplyPassError("EXTRA_BLOCK_ID", f"Reply block {bid} is not in pass_manifest", exit_code=1)
            if entry.get("mode") != "mutable":
                raise ApplyPassError("FROZEN_BLOCK_TOUCHED", f"Reply attempted to edit frozen block {bid}", exit_code=1)
            live_blk = blocks_by_id[bid]
            replacements.append({
                "block_id": bid,
                "old_text": live_blk["text"],
                "new_text": item["revised_prose"],
                "before_sha256": entry["before_sha256"],
                "xml_child_index": live_blk.get("xml_child_index"),
            })
    else:
        raw_prose = reply_obj.get("revised_target_prose")
        if not isinstance(raw_prose, str) or not raw_prose.strip() or not mutable_entries:
            raise ApplyPassError("EMPTY_REPLACEMENT", "Reply contains no revised prose or manifest has no mutable blocks", exit_code=1)
        prose = raw_prose.strip()
        if len(mutable_entries) == 1:
            entry = mutable_entries[0]
            live_blk = blocks_by_id[entry["block_id"]]
            replacements.append({
                "block_id": entry["block_id"],
                "old_text": live_blk["text"],
                "new_text": prose,
                "before_sha256": entry["before_sha256"],
                "xml_child_index": live_blk.get("xml_child_index"),
            })
        else:
            split_paras = [p.strip() for p in re.split(r"\n\s*\n", prose) if p.strip()]
            if len(split_paras) != len(mutable_entries):
                raise ApplyPassError(
                    "MULTI_PARAGRAPH_TARGET_AMBIGUOUS",
                    f"Target has {len(mutable_entries)} mutable blocks but single-block reply has {len(split_paras)} paragraph(s); use --target-blocks",
                    exit_code=1,
                )
            for entry, new_p in zip(mutable_entries, split_paras):
                live_blk = blocks_by_id[entry["block_id"]]
                replacements.append({
                    "block_id": entry["block_id"],
                    "old_text": live_blk["text"],
                    "new_text": new_p,
                    "before_sha256": entry["before_sha256"],
                    "xml_child_index": live_blk.get("xml_child_index"),
                })

    if in_place:
        target_out = ms_path
    elif output is not None:
        target_out = output.expanduser().resolve()
    else:
        target_out = ms_path.with_name(f"{ms_path.stem}.revised{ms_path.suffix}")

    if not dry_run and not in_place and target_out.exists() and not force:
        raise ApplyPassError(
            "OUTPUT_EXISTS",
            f"Refusing to overwrite existing output {target_out}; pass --force or a fresh --output",
            exit_code=1,
        )

    suffix = ms_path.suffix.lower()
    if suffix == ".docx":
        details = _apply_docx_edits(
            ms_path=ms_path,
            out_path=target_out,
            replacements=replacements,
            docx_mode=docx_mode,
            author=author,
            allow_flatten=allow_flatten,
            dry_run=dry_run,
        )
    else:
        details = _apply_text_edits(
            ms_path=ms_path,
            out_path=target_out,
            replacements=replacements,
            dry_run=dry_run,
        )

    return {
        "status": "DRY_RUN" if dry_run else "APPLIED",
        "manuscript": str(ms_path),
        "output": str(target_out),
        "docx_mode": docx_mode if suffix == ".docx" else None,
        "blocks_updated": len(replacements),
        **details,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manuscript", type=Path, required=True, help="Original .docx, .tex, or .md manuscript")
    parser.add_argument("--workdir", type=Path, required=True, help="Verified pass workdir")
    parser.add_argument("--output", type=Path, default=None, help="Output file path (default: <stem>.revised<suffix>)")
    parser.add_argument("--in-place", action="store_true", help="Write back directly into --manuscript")
    parser.add_argument("--force", action="store_true", help="Allow overwriting existing --output file")
    parser.add_argument("--docx-mode", choices=("track-changes", "clean-replace"), default="track-changes")
    parser.add_argument("--author", default="Academic Writing Skills", help="Track-changes author attribute")
    parser.add_argument("--allow-flatten", action="store_true", help="Allow flattening inline OOXML structures inside target paragraphs")
    parser.add_argument("--dry-run", action="store_true", help="Verify all gates and print planned block changes without writing")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON report")
    args = parser.parse_args(argv)

    try:
        result = apply_verified_pass(
            manuscript=args.manuscript,
            workdir=args.workdir,
            output=args.output,
            in_place=args.in_place,
            force=args.force,
            docx_mode=args.docx_mode,
            author=args.author,
            allow_flatten=args.allow_flatten,
            dry_run=args.dry_run,
        )
    except ApplyPassError as exc:
        err = {"status": "ERROR", "code": exc.code, "error": str(exc)}
        print(json.dumps(err, ensure_ascii=False, indent=2), file=sys.stderr)
        return exc.exit_code
    except (OSError, ValueError, json.JSONDecodeError, zipfile.BadZipFile, ET.ParseError) as exc:
        err = {"status": "ERROR", "code": "APPLY_FAILED", "error": str(exc)}
        print(json.dumps(err, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['status']}: {result['blocks_updated']} block(s) -> {result['output']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
