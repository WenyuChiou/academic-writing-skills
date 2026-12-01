#!/usr/bin/env python3
"""Inspect DOCX OOXML with exact tags; never confuse field instructions with edits."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import posixpath
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
W15 = "http://schemas.microsoft.com/office/word/2012/wordml"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TAGS = {
    "insertions": f"{{{W}}}ins",
    "deletions": f"{{{W}}}del",
    "moves_from": f"{{{W}}}moveFrom",
    "moves_to": f"{{{W}}}moveTo",
    "comment_ranges": f"{{{W}}}commentRangeStart",
    "comment_references": f"{{{W}}}commentReference",
    "field_instructions": f"{{{W}}}instrText",
    "simple_fields": f"{{{W}}}fldSimple",
}
PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME)\b|\[(INSERT|ADD|CHECK|CITATION)[^\]]*\]", re.I)
PAGE_FIELD_RE = re.compile(r"^\s*PAGE\b", re.IGNORECASE)
MODES = ("default", "clean-submission", "clean-labeled", "track-changes")


def local_name(name: str) -> str:
    return name.rsplit("}", 1)[-1]


def _extract_comment_text(comment_node: ET.Element) -> str:
    paras: list[str] = []
    for p in comment_node.findall(f"./{{{W}}}p"):
        parts: list[str] = []

        def walk(node: ET.Element, hidden: bool = False) -> None:
            is_hidden = hidden or node.tag in {f"{{{W}}}del", f"{{{W}}}moveFrom"}
            if not is_hidden and node.tag == f"{{{W}}}t" and node.text:
                parts.append(node.text)
            for child in node:
                walk(child, is_hidden)

        walk(p)
        paras.append("".join(parts))
    return "\n".join(paras).strip()


def _parse_document_rels(
    archive: zipfile.ZipFile, xml_parse_errors: list[dict[str, str]]
) -> dict[str, str]:
    rels_name = "word/_rels/document.xml.rels"
    if rels_name not in archive.namelist():
        return {}
    try:
        rels_root = ET.fromstring(archive.read(rels_name))
    except ET.ParseError as exc:
        xml_parse_errors.append({"part": rels_name, "error": str(exc)})
        return {}
    mapping: dict[str, str] = {}
    for rel in rels_root:
        if local_name(rel.tag) != "Relationship":
            continue
        if rel.attrib.get("TargetMode", "").lower() == "external":
            continue
        rid = rel.attrib.get("Id", "")
        target = rel.attrib.get("Target", "")
        if not rid or not target:
            continue
        if target.startswith("/"):
            resolved = target.lstrip("/")
        else:
            resolved = posixpath.normpath(posixpath.join("word", target))
        mapping[rid] = resolved
    return mapping


def _collect_sections(doc_root: ET.Element) -> list[ET.Element]:
    body = doc_root.find(f"{{{W}}}body")
    if body is None:
        return []
    sections: list[ET.Element] = []
    skip_tags = {f"{{{W}}}del", f"{{{W}}}moveFrom", f"{{{W}}}pPrChange", f"{{{W}}}sectPrChange"}

    def walk(node: ET.Element) -> None:
        if node.tag in skip_tags:
            return
        if node.tag == f"{{{W}}}sectPr":
            sections.append(node)
            return
        for child in node:
            walk(child)

    walk(body)
    return sections


def _detect_page_number_mechanisms(root: ET.Element) -> list[str]:
    mechanisms: set[str] = set()
    field_stack: list[list[Any]] = []
    skip_tags = {f"{{{W}}}del", f"{{{W}}}moveFrom"}

    def walk(node: ET.Element) -> None:
        if node.tag in skip_tags:
            return
        if node.tag == f"{{{W}}}pgNum":
            mechanisms.add("pgNum")
        elif node.tag == f"{{{W}}}fldSimple":
            instr = node.attrib.get(f"{{{W}}}instr", "")
            if PAGE_FIELD_RE.match(instr):
                mechanisms.add("fldSimple")
        elif node.tag == f"{{{W}}}fldChar":
            ftype = node.attrib.get(f"{{{W}}}fldCharType", "")
            if ftype == "begin":
                field_stack.append([True, []])
            elif ftype == "separate" and field_stack:
                field_stack[-1][0] = False
            elif ftype == "end" and field_stack:
                _, chunks = field_stack.pop()
                if PAGE_FIELD_RE.match("".join(chunks)):
                    mechanisms.add("instrText")
        elif node.tag == f"{{{W}}}instrText":
            txt = node.text or ""
            if field_stack and field_stack[-1][0]:
                field_stack[-1][1].append(txt)
            elif PAGE_FIELD_RE.match(txt):
                mechanisms.add("instrText")
        for child in node:
            walk(child)

    walk(root)
    for _, chunks in field_stack:
        if PAGE_FIELD_RE.match("".join(chunks)):
            mechanisms.add("instrText")
    return sorted(mechanisms)


def _analyze_document_comment_anchors(
    doc_root: ET.Element | None, defined_comment_ids: set[str]
) -> dict[str, Any]:
    if doc_root is None:
        return {
            "dangling_comment_ids": [],
            "unmatched_range_start_ids": [],
            "unmatched_range_end_ids": [],
            "reversed_range_ids": [],
            "invalid_anchor_ids": [],
            "point_comment_ids": [],
            "range_comment_ids": [],
            "comment_references_in_ins": [],
            "anchor_errors": [],
        }

    starts: dict[str, list[tuple[int, int, bool, bool]]] = defaultdict(list)
    ends: dict[str, list[tuple[int, int, bool, bool]]] = defaultdict(list)
    refs: dict[str, list[tuple[int, int, bool, bool]]] = defaultdict(list)
    order = 0
    text_offset = 0

    def walk(node: ET.Element, in_ins: bool = False, in_del: bool = False, in_instr: bool = False) -> None:
        nonlocal order, text_offset
        order += 1
        cur_ins = in_ins or node.tag == f"{{{W}}}ins"
        cur_del = in_del or node.tag in {f"{{{W}}}del", f"{{{W}}}moveFrom"}
        cur_instr = in_instr or node.tag == f"{{{W}}}instrText"

        if node.tag == f"{{{W}}}commentRangeStart":
            cid = node.attrib.get(f"{{{W}}}id", "")
            starts[cid].append((order, text_offset, cur_ins, cur_del))
        elif node.tag == f"{{{W}}}commentRangeEnd":
            cid = node.attrib.get(f"{{{W}}}id", "")
            ends[cid].append((order, text_offset, cur_ins, cur_del))
        elif node.tag == f"{{{W}}}commentReference":
            cid = node.attrib.get(f"{{{W}}}id", "")
            refs[cid].append((order, text_offset, cur_ins, cur_del))
        elif node.tag == f"{{{W}}}t" and not cur_del and not cur_instr and node.text:
            text_offset += len(node.text)

        for child in node:
            walk(child, cur_ins, cur_del, cur_instr)

    walk(doc_root)

    all_cids = sorted(set(starts) | set(ends) | set(refs))
    dangling: list[str] = []
    unmatched_starts: list[str] = []
    unmatched_ends: list[str] = []
    reversed_ranges: list[str] = []
    point_ids: list[str] = []
    range_ids: list[str] = []
    refs_in_ins: list[str] = []
    anchor_errors: list[dict[str, str]] = []

    for cid in all_cids:
        s_list = starts.get(cid, [])
        e_list = ends.get(cid, [])
        r_list = refs.get(cid, [])
        if any(item[2] for item in r_list):
            refs_in_ins.append(cid)

        bad = False
        if not cid or cid not in defined_comment_ids:
            dangling.append(cid)
            anchor_errors.append({"comment_id": cid, "reason": "dangling_missing_definition"})
            bad = True
        if len(s_list) > len(e_list):
            unmatched_starts.append(cid)
            anchor_errors.append({"comment_id": cid, "reason": "unmatched_commentRangeStart"})
            bad = True
        elif len(e_list) > len(s_list):
            unmatched_ends.append(cid)
            anchor_errors.append({"comment_id": cid, "reason": "unmatched_commentRangeEnd"})
            bad = True
        if any(e[0] < s[0] for s, e in zip(s_list, e_list)):
            reversed_ranges.append(cid)
            anchor_errors.append({"comment_id": cid, "reason": "reversed_comment_range"})
            bad = True

        if not bad:
            if not s_list and not e_list and r_list:
                point_ids.append(cid)
            elif s_list and e_list and all(s[1] == e[1] for s, e in zip(s_list, e_list)):
                point_ids.append(cid)
            elif s_list and e_list:
                range_ids.append(cid)

    invalid_ids = sorted(set(dangling) | set(unmatched_starts) | set(unmatched_ends) | set(reversed_ranges))
    return {
        "dangling_comment_ids": sorted(set(dangling)),
        "unmatched_range_start_ids": sorted(set(unmatched_starts)),
        "unmatched_range_end_ids": sorted(set(unmatched_ends)),
        "reversed_range_ids": sorted(set(reversed_ranges)),
        "invalid_anchor_ids": invalid_ids,
        "point_comment_ids": sorted(set(point_ids)),
        "range_comment_ids": sorted(set(range_ids)),
        "comment_references_in_ins": sorted(set(refs_in_ins)),
        "anchor_errors": anchor_errors,
    }


def inspect(path: Path) -> dict[str, Any]:
    counts = {key: 0 for key in TAGS}
    counts["comments"] = 0
    placeholders: list[str] = []
    revision_authors: Counter[str] = Counter()
    comment_authors: Counter[str] = Counter()
    comments_by_para: dict[str, dict[str, str]] = {}
    comment_extensions: list[dict[str, str]] = []
    comments_list: list[dict[str, str]] = []
    xml_parse_errors: list[dict[str, str]] = []
    missing_required_parts: list[str] = []
    rpr_change_count = 0
    ppr_change_count = 0
    highlight_count = 0

    parsed_parts: dict[str, ET.Element] = {}
    doc_root: ET.Element | None = None
    rels_map: dict[str, str] = {}

    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if "word/document.xml" not in names:
            missing_required_parts.append("word/document.xml")

        for name in names:
            if not name.startswith("word/") or not name.endswith(".xml"):
                continue
            try:
                root = ET.fromstring(archive.read(name))
            except ET.ParseError as exc:
                xml_parse_errors.append({"part": name, "error": str(exc)})
                continue
            parsed_parts[name] = root
            if name == "word/document.xml":
                doc_root = root

            for key, tag in TAGS.items():
                counts[key] += sum(1 for _ in root.iter(tag))
            rpr_change_count += sum(1 for _ in root.iter(f"{{{W}}}rPrChange"))
            ppr_change_count += sum(1 for _ in root.iter(f"{{{W}}}pPrChange"))
            for hl in root.iter(f"{{{W}}}highlight"):
                val = hl.attrib.get(f"{{{W}}}val", "")
                if val.lower() not in {"none", "nil"}:
                    highlight_count += 1

            for key in ("insertions", "deletions", "moves_from", "moves_to"):
                for node in root.iter(TAGS[key]):
                    author = node.attrib.get(f"{{{W}}}author", "[missing]")
                    revision_authors[author] += 1
            if name == "word/comments.xml":
                comments = list(root.iter(f"{{{W}}}comment"))
                counts["comments"] += len(comments)
                for comment in comments:
                    cid = comment.attrib.get(f"{{{W}}}id", "")
                    author = comment.attrib.get(f"{{{W}}}author", "[missing]")
                    comment_authors[author] += 1
                    comments_list.append({
                        "id": cid,
                        "author": author,
                        "text": _extract_comment_text(comment),
                    })
                    paragraph = next(comment.iter(f"{{{W}}}p"), None)
                    para_id = paragraph.attrib.get(f"{{{W14}}}paraId") if paragraph is not None else None
                    if para_id:
                        comments_by_para[para_id] = {
                            "comment_id": cid,
                            "author": author,
                        }
            if name == "word/commentsExtended.xml":
                for node in root.iter(f"{{{W15}}}commentEx"):
                    comment_extensions.append({local_name(key): value for key, value in node.attrib.items()})
            text = " ".join((node.text or "") for node in root.iter(f"{{{W}}}t"))
            placeholders.extend(match.group(0) for match in PLACEHOLDER.finditer(text))

        rels_map = _parse_document_rels(archive, xml_parse_errors)

    reply_para_ids: set[str] = set()
    reply_authors: Counter[str] = Counter()
    orphan_reply_para_ids: list[str] = []
    orphan_parent_para_ids: list[str] = []
    for extension in comment_extensions:
        parent_id = extension.get("paraIdParent")
        if not parent_id:
            continue
        reply_id = extension.get("paraId", "")
        if reply_id:
            reply_para_ids.add(reply_id)
        reply = comments_by_para.get(reply_id)
        if reply is None:
            orphan_reply_para_ids.append(reply_id)
        else:
            reply_authors[reply["author"]] += 1
        if parent_id not in comments_by_para:
            orphan_parent_para_ids.append(parent_id)

    reply_comment_ids = {
        info["comment_id"]
        for para_id, info in comments_by_para.items()
        if para_id in reply_para_ids and info.get("comment_id")
    }
    for item in comments_list:
        item["is_reply"] = item["id"] in reply_comment_ids

    ln_sections: list[dict[str, Any]] = []
    pn_sections: list[dict[str, Any]] = []
    if doc_root is not None:
        sections = _collect_sections(doc_root)
        for idx, sect_pr in enumerate(sections, start=1):
            ln_el = sect_pr.find(f"./{{{W}}}lnNumType")
            if ln_el is not None:
                restart = ln_el.attrib.get(f"{{{W}}}restart") or "newPage"
                ln_sections.append({"section": idx, "restart": restart})

            for ref_tag, kind in (("headerReference", "header"), ("footerReference", "footer")):
                for ref_el in sect_pr.findall(f"./{{{W}}}{ref_tag}"):
                    rid = ref_el.attrib.get(f"{{{R_NS}}}id") or ref_el.attrib.get("id") or ""
                    ref_type = ref_el.attrib.get(f"{{{W}}}type") or "default"
                    target_part = rels_map.get(rid)
                    if not target_part or target_part not in parsed_parts:
                        continue
                    mechanisms = _detect_page_number_mechanisms(parsed_parts[target_part])
                    if mechanisms:
                        pn_sections.append({
                            "section": idx,
                            "kind": kind,
                            "type": ref_type,
                            "part": target_part,
                            "mechanisms": mechanisms,
                        })

    defined_comment_ids = {item["id"] for item in comments_list if item["id"]}
    comment_anchors = _analyze_document_comment_anchors(doc_root, defined_comment_ids)

    tracked = counts["insertions"] + counts["deletions"] + counts["moves_from"] + counts["moves_to"]
    blocked = bool(xml_parse_errors or missing_required_parts)
    return {
        "path": str(path),
        "status": "BLOCKED" if blocked else "PASS",
        "blocked": blocked,
        "tracked_changes": tracked,
        "counts": counts,
        "rPrChange_count": rpr_change_count,
        "pPrChange_count": ppr_change_count,
        "highlight_count": highlight_count,
        "line_numbering": {
            "enabled": bool(ln_sections),
            "sections": ln_sections,
        },
        "page_numbers": {
            "enabled": bool(pn_sections),
            "sections": pn_sections,
        },
        "revision_authors": dict(sorted(revision_authors.items())),
        "comment_authors": dict(sorted(comment_authors.items())),
        "comments": comments_list,
        "parent_linked_replies": sum(reply_authors.values()) + len(orphan_reply_para_ids),
        "reply_authors": dict(sorted(reply_authors.items())),
        "orphan_reply_para_ids": sorted(set(orphan_reply_para_ids)),
        "orphan_parent_para_ids": sorted(set(orphan_parent_para_ids)),
        "comment_anchors": comment_anchors,
        "placeholders": sorted(set(placeholders)),
        "xml_parse_errors": xml_parse_errors,
        "missing_required_parts": missing_required_parts,
    }


def _evaluate_report_blocked(
    item: dict[str, Any],
    *,
    require_clean: bool,
    require_valid_comments: bool,
    mode: str,
) -> bool:
    invalid_comments = bool(item["orphan_reply_para_ids"] or item["orphan_parent_para_ids"])
    invalid_anchors = bool(item["comment_anchors"]["invalid_anchor_ids"])
    has_tracked_revisions = bool(
        item["tracked_changes"]
        or item.get("rPrChange_count", 0)
        or item.get("pPrChange_count", 0)
    )
    if item["blocked"] or item["xml_parse_errors"] or item["missing_required_parts"]:
        return True
    if require_clean and (has_tracked_revisions or item["counts"]["comments"] or item["placeholders"]):
        return True
    if require_valid_comments and invalid_comments:
        return True
    if mode == "clean-submission":
        return bool(
            has_tracked_revisions
            or item["counts"]["comments"]
            or item["placeholders"]
            or invalid_comments
            or invalid_anchors
        )
    if mode == "clean-labeled":
        return bool(
            has_tracked_revisions
            or item["placeholders"]
            or invalid_comments
            or invalid_anchors
        )
    if mode == "track-changes":
        return bool(
            item["placeholders"]
            or invalid_comments
            or invalid_anchors
        )
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", nargs="+")
    parser.add_argument("--require-clean", action="store_true")
    parser.add_argument("--require-valid-comments", action="store_true")
    parser.add_argument("--mode", choices=MODES, default="default")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    reports = []
    errors = []
    for name in args.docx:
        path = Path(name).expanduser().resolve()
        try:
            reports.append(inspect(path))
        except (OSError, zipfile.BadZipFile) as exc:
            errors.append({"path": str(path), "error": str(exc)})
    blocked = bool(errors) or any(
        _evaluate_report_blocked(
            item,
            require_clean=args.require_clean,
            require_valid_comments=args.require_valid_comments,
            mode=args.mode,
        )
        for item in reports
    )
    result = {
        "status": "BLOCKED" if blocked else "PASS",
        "mode": args.mode,
        "reports": reports,
        "errors": errors,
    }
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        for item in reports:
            print(
                f"{item['path']}: {item['tracked_changes']} tracked change(s), "
                f"{item['counts']['comments']} comment(s), "
                f"{item['parent_linked_replies']} parent-linked reply/replies, "
                f"{len(item['placeholders'])} placeholder(s), "
                f"{item['counts']['field_instructions']} field instruction(s)"
            )
            print(f"  revision authors: {item['revision_authors']}")
            print(f"  comment authors: {item['comment_authors']}")
            print(f"  reply authors: {item['reply_authors']}")
            if item["orphan_reply_para_ids"] or item["orphan_parent_para_ids"]:
                print(f"  orphan reply paraIds: {item['orphan_reply_para_ids']}")
                print(f"  orphan parent paraIds: {item['orphan_parent_para_ids']}")
            if item["xml_parse_errors"]:
                print(f"  xml parse errors: {item['xml_parse_errors']}")
            if item["missing_required_parts"]:
                print(f"  missing required parts: {item['missing_required_parts']}")
            if item["comment_anchors"]["invalid_anchor_ids"]:
                print(f"  invalid comment anchors: {item['comment_anchors']['invalid_anchor_ids']}")
        for item in errors:
            print(f"ERROR {item['path']}: {item['error']}")
    return 2 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
