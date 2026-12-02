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
        planned.append({
            "block_id": rep["block_id"],
            "xml_child_index": child_idx,
            "before_sha256": rep["before_sha256"],
            "after_sha256": compute_block_sha256(rep["new_text"]),
            "unsafe_tags": unsafe,
        })
        if dry_run:
            continue

        p_pr = p_elem.find(f"./{{{W_NS}}}pPr")
        p_pr_copy = copy.deepcopy(p_pr) if p_pr is not None else None
        first_r = p_elem.find(f".//{{{W_NS}}}r")
        r_pr = first_r.find(f"./{{{W_NS}}}rPr") if first_r is not None else None
        r_pr_copy = copy.deepcopy(r_pr) if r_pr is not None else None

        for existing in list(p_elem):
            p_elem.remove(existing)
        if p_pr_copy is not None:
            p_elem.append(p_pr_copy)

        if docx_mode == "clean-replace":
            r_el = ET.SubElement(p_elem, f"{{{W_NS}}}r")
            if r_pr_copy is not None:
                r_el.append(copy.deepcopy(r_pr_copy))
            t_el = ET.SubElement(r_el, f"{{{W_NS}}}t")
            t_el.set(f"{{{XML_NS}}}space", "preserve")
            t_el.text = rep["new_text"]
        else:
            del_el = ET.SubElement(
                p_elem,
                f"{{{W_NS}}}del",
                {
                    f"{{{W_NS}}}id": str(next_rev_id),
                    f"{{{W_NS}}}author": author,
                    f"{{{W_NS}}}date": timestamp,
                },
            )
            next_rev_id += 1
            del_r = ET.SubElement(del_el, f"{{{W_NS}}}r")
            if r_pr_copy is not None:
                del_r.append(copy.deepcopy(r_pr_copy))
            del_t = ET.SubElement(del_r, f"{{{W_NS}}}delText")
            del_t.set(f"{{{XML_NS}}}space", "preserve")
            del_t.text = rep["old_text"]

            ins_el = ET.SubElement(
                p_elem,
                f"{{{W_NS}}}ins",
                {
                    f"{{{W_NS}}}id": str(next_rev_id),
                    f"{{{W_NS}}}author": author,
                    f"{{{W_NS}}}date": timestamp,
                },
            )
            next_rev_id += 1
            ins_r = ET.SubElement(ins_el, f"{{{W_NS}}}r")
            if r_pr_copy is not None:
                ins_r.append(copy.deepcopy(r_pr_copy))
            ins_t = ET.SubElement(ins_r, f"{{{W_NS}}}t")
            ins_t.set(f"{{{XML_NS}}}space", "preserve")
            ins_t.text = rep["new_text"]

    if dry_run:
        return {"applied_blocks": planned, "docx_inspection": None}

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
        matches = updated.count(old_text)
        if matches == 0:
            raise ApplyPassError(
                "SOURCE_SPAN_NOT_FOUND",
                f"Exact block text for {rep['block_id']} was not found verbatim in {ms_path.name}",
                exit_code=1,
            )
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
