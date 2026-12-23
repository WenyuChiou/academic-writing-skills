#!/usr/bin/env python3
"""Deterministic checks for submission companion limits, caption sync, LaTeX/Word tables, and BibTeX keys."""

from __future__ import annotations

import argparse
import csv
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from audit_revision_coherence import expand_inputs
from audit_text_consistency import tex_project_files


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W_PREFIX = f"{{{W_NS}}}"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
M_PREFIX = f"{{{M_NS}}}"
HIDDEN_TAGS = {f"{W_PREFIX}del", f"{W_PREFIX}moveFrom", f"{W_PREFIX}instrText"}
SEP_TAGS = {f"{W_PREFIX}br", f"{W_PREFIX}cr", f"{W_PREFIX}tab"}
UNVERIFIED_PART_RE = re.compile(r"^word/(?:footnotes|endnotes|header[^/]*|footer[^/]*)\.xml$")
CAPTION_RE = re.compile(r"((?:Figure|Table)\s+[SR]?\d+)\s*[.:]\s*(.*)", re.IGNORECASE)
CAPTION_PARTS_RE = re.compile(r"^(Figure|Table)\s+([SR]?)(\d+)$", re.IGNORECASE)
BLOCK_BREAK_RE = re.compile(r"^(?:#{1,6}\s|```|---+$|\*\*\*+$)")
MISPLACED_CURRENCY_MINUS_RE = re.compile(r"\$-(?=[0-9])")
TEX_MISPLACED_CURRENCY_MINUS_RE = re.compile(r"\\\$-(?=(?:\\text\{)?[0-9])")
MISSING_BRACKET_SPACE_RE = re.compile(r"\d\[(?:\d|[-+])")
TABLE_NOTE_START_RE = re.compile(r"^(?:[*_]{1,2})?(?:notes?|註|注)(?:[*_]{1,2})?\s*([.:：])\s*(.*)$", re.IGNORECASE)
_NOTE_ABBR_MASK_RE = re.compile(
    r"\b(?:e\.g|i\.e|U\.S|U\.K|vs|No|Fig|Figs|Tab|Eq|Eqs|Ref|Refs|Sec|Ch|Vol|pp|Dr|Prof|St|Inc|Ltd)\."
    r"|\bet\s+al\.(?=\s*(?:[,;(0-9]|(?-i:[a-z])))",
    re.IGNORECASE,
)
LATEX_FLOAT_ENV_RE = re.compile(
    r"\\begin\{(figure\*?|table\*?|longtable)\}(.*?)\\end\{\1\}", re.DOTALL | re.IGNORECASE
)
LATEX_TABULAR_BEGIN_RE = re.compile(r"\\begin\{(tabular\*?|tabularx|longtable)\}")
LATEX_CITE_CMD_RE = re.compile(
    r"\\(?:cite(?:t(?:itle)?|p|alt|alp|author|yearpar|year|num|url|field|list|name|date|s)?|"
    r"(?:paren|text|auto|footfull|foot|full|super|smart|no|multi|vol|fvol|pvol|tvol|ftvol|svol|avol)cites?)\*?(?![A-Za-z])",
    re.IGNORECASE,
)


def _strip_latex_comments(text: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in text.splitlines())


def _unwrap_latex_inline(text: str) -> str:
    cleaned = re.sub(r"\\label\{[^}]*\}", "", text)
    unwrap_re = re.compile(r"\\(?:textbf|textit|emph|textrm|text)\{([^{}]*)\}")
    for _ in range(4):
        updated = unwrap_re.sub(r"\1", cleaned)
        if updated == cleaned:
            break
        cleaned = updated
    cleaned = re.sub(r"(?<!\\)\$((?:\\.|[^$\\])+?)(?<!\\)\$", r"\1", cleaned)
    return re.sub(r"\s+", " ", cleaned.replace(r"\%", "%").replace(r"\$", "$")).strip()


def _extract_balanced_braces(text: str, open_pos: int) -> tuple[str, int] | None:
    if open_pos >= len(text) or text[open_pos] != "{":
        return None
    depth = 0
    idx = open_pos
    while idx < len(text):
        ch = text[idx]
        if ch == "\\":
            idx += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_pos + 1:idx], idx + 1
        idx += 1
    return None


def _iter_latex_tables(text: str) -> list[tuple[str, str]]:
    """Extract (col_spec, body) for LaTeX tabular/tabular*/tabularx/longtable environments with optional [pos]."""
    tables: list[tuple[str, str]] = []
    for match in LATEX_TABULAR_BEGIN_RE.finditer(text):
        env = match.group(1)
        pos = match.end()
        opt = re.match(r"\s*(?:\[[^\]]*\]\s*)?", text[pos:])
        pos += opt.end() if opt else 0
        if env in {"tabular*", "tabularx"}:
            width = _extract_balanced_braces(text, pos)
            if not width:
                continue
            pos = width[1]
            opt2 = re.match(r"\s*(?:\[[^\]]*\]\s*)?", text[pos:])
            pos += opt2.end() if opt2 else 0
        col_extract = _extract_balanced_braces(text, pos)
        if not col_extract:
            continue
        col_spec, body_start = col_extract
        end_match = re.search(rf"\\end\{{{re.escape(env)}\}}", text[body_start:])
        if not end_match:
            continue
        tables.append((col_spec, text[body_start:body_start + end_match.start()]))
    return tables


def _is_skipped_property_tag(tag: str) -> bool:
    if tag in {f"{W_PREFIX}pPr", f"{W_PREFIX}rPr"}:
        return True
    if tag.startswith(M_PREFIX) and (tag == f"{M_PREFIX}ctrlPr" or tag.endswith("Pr")):
        return True
    return False


_OMATH_TRANSPARENT_TAGS = {
    "oMath",
    "oMathPara",
    "r",
    "e",
    "num",
    "den",
    "sub",
    "sup",
    "deg",
    "lim",
    "fName",
    "mr",
}
_OMATH_WRAPPER_TAGS = {"acc", "bar", "groupChr", "box", "borderBox", "phant"}


def _m_child_text(node: ET.Element, local: str, unverified_omml: set[str]) -> str:
    child = node.find(f"./{M_PREFIX}{local}")
    if child is None:
        return ""
    buf: list[str] = []
    _collect_visible_text(child, buf, unverified_omml=unverified_omml, in_omath=True)
    return "".join(buf)


def _m_prop_chr(node: ET.Element, pr_local: str, chr_local: str = "chr") -> str | None:
    pr = node.find(f"./{M_PREFIX}{pr_local}")
    if pr is None:
        return None
    chr_el = pr.find(f"./{M_PREFIX}{chr_local}")
    if chr_el is None:
        return None
    return chr_el.attrib.get(f"{M_PREFIX}val") or chr_el.attrib.get("val")


def _collect_omath_node(node: ET.Element, parts: list[str], unverified_omml: set[str]) -> None:
    local = node.tag[len(M_PREFIX):] if node.tag.startswith(M_PREFIX) else node.tag
    if local == "t":
        if node.text:
            parts.append(node.text)
        return
    if local in _OMATH_TRANSPARENT_TAGS:
        for child in node:
            _collect_visible_text(child, parts, unverified_omml=unverified_omml, in_omath=True)
        return
    if local == "sSup":
        e_txt = _m_child_text(node, "e", unverified_omml)
        sup_txt = _m_child_text(node, "sup", unverified_omml)
        parts.append(f"{e_txt}^{{{sup_txt}}}")
        return
    if local == "sSub":
        e_txt = _m_child_text(node, "e", unverified_omml)
        sub_txt = _m_child_text(node, "sub", unverified_omml)
        parts.append(f"{e_txt}_{{{sub_txt}}}")
        return
    if local == "sSubSup":
        e_txt = _m_child_text(node, "e", unverified_omml)
        sub_txt = _m_child_text(node, "sub", unverified_omml)
        sup_txt = _m_child_text(node, "sup", unverified_omml)
        parts.append(f"{e_txt}_{{{sub_txt}}}^{{{sup_txt}}}")
        return
    if local == "sPre":
        sub_txt = _m_child_text(node, "sub", unverified_omml)
        sup_txt = _m_child_text(node, "sup", unverified_omml)
        e_txt = _m_child_text(node, "e", unverified_omml)
        parts.append(f"_{{{sub_txt}}}^{{{sup_txt}}}{e_txt}")
        return
    if local == "f":
        num_txt = _m_child_text(node, "num", unverified_omml)
        den_txt = _m_child_text(node, "den", unverified_omml)
        parts.append(f"\\frac{{{num_txt}}}{{{den_txt}}}")
        return
    if local == "rad":
        deg_txt = _m_child_text(node, "deg", unverified_omml)
        e_txt = _m_child_text(node, "e", unverified_omml)
        parts.append(f"\\sqrt[{deg_txt}]{{{e_txt}}}" if deg_txt else f"\\sqrt{{{e_txt}}}")
        return
    if local == "func":
        fn_txt = _m_child_text(node, "fName", unverified_omml)
        e_txt = _m_child_text(node, "e", unverified_omml)
        parts.append(f"{fn_txt}({e_txt})")
        return
    if local == "nary":
        op_chr = _m_prop_chr(node, "naryPr", "chr") or "∑"
        sub_txt = _m_child_text(node, "sub", unverified_omml)
        sup_txt = _m_child_text(node, "sup", unverified_omml)
        e_txt = _m_child_text(node, "e", unverified_omml)
        parts.append(f"{op_chr}_{{{sub_txt}}}^{{{sup_txt}}}({e_txt})")
        return
    if local == "d":
        beg = _m_prop_chr(node, "dPr", "begChr") or "("
        end = _m_prop_chr(node, "dPr", "endChr") or ")"
        sep = _m_prop_chr(node, "dPr", "sepChr") or "|"
        elems: list[str] = []
        for ch in node.findall(f"./{M_PREFIX}e"):
            ebuf: list[str] = []
            _collect_visible_text(ch, ebuf, unverified_omml=unverified_omml, in_omath=True)
            elems.append("".join(ebuf))
        parts.append(f"{beg}{sep.join(elems)}{end}")
        return
    if local == "limLow":
        e_txt = _m_child_text(node, "e", unverified_omml)
        lim_txt = _m_child_text(node, "lim", unverified_omml)
        parts.append(f"{e_txt}_{{{lim_txt}}}")
        return
    if local == "limUpp":
        e_txt = _m_child_text(node, "e", unverified_omml)
        lim_txt = _m_child_text(node, "lim", unverified_omml)
        parts.append(f"{e_txt}^{{{lim_txt}}}")
        return
    if local in _OMATH_WRAPPER_TAGS:
        chr_val = _m_prop_chr(node, f"{local}Pr", "chr")
        e_txt = _m_child_text(node, "e", unverified_omml)
        parts.append(f"\\{local}[{chr_val}]{{{e_txt}}}" if chr_val else f"\\{local}{{{e_txt}}}")
        return
    if local == "eqArr":
        rows = []
        for ch in node.findall(f"./{M_PREFIX}e"):
            ebuf = []
            _collect_visible_text(ch, ebuf, unverified_omml=unverified_omml, in_omath=True)
            rows.append("".join(ebuf))
        parts.append(f"\\eqArr({'; '.join(rows)})")
        return
    if local == "m":
        mat_rows = []
        for mr in node.findall(f"./{M_PREFIX}mr"):
            cells = []
            for ch in mr.findall(f"./{M_PREFIX}e"):
                cbuf: list[str] = []
                _collect_visible_text(ch, cbuf, unverified_omml=unverified_omml, in_omath=True)
                cells.append("".join(cbuf))
            mat_rows.append(" & ".join(cells))
        parts.append(f"\\matrix({'; '.join(mat_rows)})")
        return

    unverified_omml.add(local)
    inner: list[str] = []
    for child in node:
        _collect_visible_text(child, inner, unverified_omml=unverified_omml, in_omath=True)
    parts.append(f"\\omml_{local}({''.join(inner)})")


def _collect_visible_text(
    node: ET.Element,
    parts: list[str],
    *,
    unverified_omml: set[str] | None = None,
    in_omath: bool = False,
) -> None:
    if node.tag in HIDDEN_TAGS or _is_skipped_property_tag(node.tag):
        return
    if node.tag in SEP_TAGS:
        parts.append("\t" if node.tag == f"{W_PREFIX}tab" else " ")
        return
    if node.tag.startswith(M_PREFIX):
        tracker = unverified_omml if unverified_omml is not None else set()
        _collect_omath_node(node, parts, tracker)
        return
    if node.tag == f"{W_PREFIX}t" and node.text:
        parts.append(node.text)
    for child in node:
        _collect_visible_text(child, parts, unverified_omml=unverified_omml, in_omath=in_omath)


def _has_deleted_paragraph_mark(p_node: ET.Element) -> bool:
    p_pr = p_node.find(f"./{W_PREFIX}pPr")
    if p_pr is None:
        return False
    r_pr = p_pr.find(f"./{W_PREFIX}rPr")
    if r_pr is None:
        return False
    return (
        r_pr.find(f"./{W_PREFIX}del") is not None
        or r_pr.find(f"./{W_PREFIX}moveFrom") is not None
    )


def _flush_pending_paragraph(pending: list[str], paragraphs: list[str]) -> None:
    if not pending:
        return
    line = re.sub(r"[ \t]+", " ", "".join(pending)).strip()
    pending.clear()
    if line:
        paragraphs.append(line)


def _is_deleted_table_row(node: ET.Element) -> bool:
    if node.tag != f"{W_PREFIX}tr":
        return False
    tr_pr = node.find(f"./{W_PREFIX}trPr")
    if tr_pr is None:
        return False
    return (
        tr_pr.find(f"./{W_PREFIX}del") is not None
        or tr_pr.find(f"./{W_PREFIX}moveFrom") is not None
    )


def _walk_visible_paragraphs(
    node: ET.Element,
    paragraphs: list[str],
    pending: list[str] | None = None,
    *,
    reader_breaks: dict[int, str] | None = None,
    unverified_omml: set[str] | None = None,
) -> None:
    """Traverse Word XML top-down, pruning hidden containers and merging deleted paragraph marks."""
    if node.tag in HIDDEN_TAGS or _is_deleted_table_row(node):
        return
    context = dict(unverified_omml=unverified_omml, reader_breaks=reader_breaks)
    if pending is None:
        root_pending: list[str] = []
        _walk_visible_paragraphs(node, paragraphs, root_pending, **context)
        _flush_pending_paragraph(root_pending, paragraphs)
        return
    if node.tag == f"{W_PREFIX}p":
        parts: list[str] = []
        _collect_visible_text(node, parts, unverified_omml=unverified_omml)
        pending.extend(parts)
        if not _has_deleted_paragraph_mark(node):
            before = len(paragraphs)
            _flush_pending_paragraph(pending, paragraphs)
            if reader_breaks is not None and len(paragraphs) > before:
                props = f"{W_PREFIX}pPr/{W_PREFIX}"
                style = node.find(props + "pStyle")
                level = node.find(props + "outlineLvl")
                attr = W_PREFIX + "val"
                if ((style is not None and re.fullmatch(r"heading\s*[1-9]|title|caption", style.get(attr, ""), re.I))
                        or (level is not None and level.get(attr) in set("012345678"))):
                    is_caption = ((style is not None and style.get(attr, "").lower() == "caption")
                                  or re.match(r"(?:fig(?:ure|\.)|table)\s+S?\d", paragraphs[before], re.I))
                    reader_breaks[before] = "<display>" if is_caption else "#"
        return
    if node.tag in {f"{W_PREFIX}body", f"{W_PREFIX}tc", f"{W_PREFIX}txbxContent"}:
        scope_pending: list[str] = []
        for child in node:
            _walk_visible_paragraphs(child, paragraphs, scope_pending, **context)
        _flush_pending_paragraph(scope_pending, paragraphs)
        return
    before = len(paragraphs)
    for child in node:
        _walk_visible_paragraphs(child, paragraphs, pending, **context)
    if reader_breaks is not None and node.tag == f"{W_PREFIX}tbl":
        reader_breaks.update(dict.fromkeys(range(before, len(paragraphs)), "<display>"))


def extract_docx_accepted_report(path: Path, *, reader_breaks: dict[int, str] | None = None) -> dict[str, Any]:
    """Read accepted visible paragraphs from word/document.xml and report unverified package parts."""
    with zipfile.ZipFile(path, "r") as archive:
        names = archive.namelist()
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs: list[str] = []
    unverified_omml: set[str] = set()
    # Optional zero-based offsets refer to accepted paragraphs, after deletion
    # handling. Never remove table text from the prose or integrity checks.
    _walk_visible_paragraphs(root, paragraphs, unverified_omml=unverified_omml, reader_breaks=reader_breaks)
    unverified_parts = sorted(
        {name for name in names if UNVERIFIED_PART_RE.match(name)}
        | {f"word/document.xml#oMath:{tag}" for tag in unverified_omml}
    )
    return {
        "paragraphs": paragraphs,
        "covered_parts": ["word/document.xml"],
        "unverified_parts": unverified_parts,
    }


def _extract_docx_paragraphs(path: Path) -> list[str]:
    """Read accepted visible paragraphs from a Word .docx package, skipping w:del/w:moveFrom/w:instrText."""
    return extract_docx_accepted_report(path)["paragraphs"]


def read_raw_lines(path: Path) -> list[str]:
    """Load paragraph/file lines while preserving blank separators in text files."""
    if path.suffix.lower() == ".docx":
        out: list[str] = []
        for para in _extract_docx_paragraphs(path):
            out.append(para)
            out.append("")
        return out
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".tex":
        raw = _strip_latex_comments(raw)
    return [line.strip() for line in raw.splitlines()]


def read_lines(path: Path) -> list[str]:
    """Load non-empty lines from .txt, .md, .tex, or .docx."""
    return [line for line in read_raw_lines(path) if line]


def check_highlights(path: Path, max_chars: int = 85) -> list[dict[str, Any]]:
    """Flag highlight bullets exceeding max_chars (including spaces)."""
    findings: list[dict[str, Any]] = []
    for index, raw in enumerate(read_lines(path), start=1):
        cleaned = re.sub(r"^(?:[-*•]|\d+[.)])\s*", "", raw).strip()
        if cleaned.lower() in {"highlights", "highlights:"}:
            continue
        if len(cleaned) > max_chars:
            findings.append({
                "code": "COMP001", "artifact": str(path), "line": index,
                "length": len(cleaned), "limit": max_chars, "match": cleaned,
                "message": f"highlight bullet is {len(cleaned)} chars (limit {max_chars} with spaces)",
            })
    return findings


def check_abstract(path: Path, max_words: int = 250) -> list[dict[str, Any]]:
    """Flag abstract body exceeding max_words (extracting \\begin{abstract}...\\end{abstract} for .tex when present)."""
    text = "\n".join(read_lines(path))
    if path.suffix.lower() == ".tex":
        text = _strip_latex_comments(_expanded_tex(path))
        abs_match = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", text, re.DOTALL)
        text = _unwrap_latex_inline(abs_match.group(1) if abs_match else text)
    words = re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", text)
    if len(words) > max_words:
        return [{
            "code": "COMP002", "artifact": str(path),
            "word_count": len(words), "limit": max_words,
            "message": f"abstract is {len(words)} words (limit {max_words})",
        }]
    characters = len(re.findall(r"[\u3400-\u9fff]", text))
    if characters > 2 * max_words and characters > len(words):
        return [{
            "code": "COMP002", "severity": "diagnostic", "artifact": str(path),
            "character_count": characters, "limit": 2 * max_words,
            "message": f"abstract is {characters} Chinese characters; journals often allow about {2 * max_words}. Check the venue's own limit",
        }]
    return []


def _parse_caption_label(raw_label: str) -> tuple[str, str, str, int]:
    cleaned = re.sub(r"\s+", " ", raw_label).strip()
    match = CAPTION_PARTS_RE.match(cleaned)
    if not match:
        normalized = cleaned.title()
        kind = "table" if normalized.lower().startswith("table") else "figure"
        return normalized, kind, "main", 0
    kind = match.group(1).lower()
    prefix = match.group(2).upper()
    index = int(match.group(3))
    group = prefix if prefix else "main"
    label = f"{kind.title()} {prefix}{index}"
    return label, kind, group, index


def _extract_tex_caption_occurrences(path: Path) -> list[dict[str, Any]]:
    text = _strip_latex_comments(_expanded_tex(path))
    counters = {"figure": 0, "table": 0}
    occurrences: list[dict[str, Any]] = []
    for match in LATEX_FLOAT_ENV_RE.finditer(text):
        env = match.group(1).lower()
        kind = "figure" if env.startswith("figure") else "table"
        body = match.group(2)
        search_area = body.split(r"\endfirsthead", 1)[0] if env == "longtable" and r"\endfirsthead" in body else body
        cap_cmd = re.search(r"\\caption(?!\*)(?:\[[^\]]*\])?\s*\{", search_area)
        if not cap_cmd and search_area is not body:
            cap_cmd = re.search(r"\\caption(?!\*)(?:\[[^\]]*\])?\s*\{", body)
            search_area = body
        if not cap_cmd:
            continue
        extracted = _extract_balanced_braces(search_area, cap_cmd.end() - 1)
        if not extracted:
            continue
        raw_cap = _unwrap_latex_inline(extracted[0])
        counters[kind] += 1
        cap_match = CAPTION_RE.match(raw_cap)
        if cap_match:
            label, parsed_kind, group, index = _parse_caption_label(cap_match.group(1))
            cap_text = re.sub(r"\s+", " ", cap_match.group(2)).strip()
        else:
            label = f"{kind.title()} {counters[kind]}"
            parsed_kind, group, index = kind, "main", counters[kind]
            cap_text = raw_cap
        line_no = text[:match.start()].count("\n") + 1
        occurrences.append({
            "label": label,
            "kind": parsed_kind,
            "group": group,
            "index": index,
            "text": cap_text,
            "line_or_para": line_no,
        })
    return occurrences


def _expanded_tex(path: Path) -> str:
    return expand_inputs(path.read_text(encoding="utf-8-sig"), path.parent, (path.resolve(),))


def _normalize_md_caption_line(line: str) -> str:
    """Strip blockquote '>' prefixes and bold/italic emphasis wrappers around Figure/Table labels."""
    cleaned = re.sub(r"^(?:>\s*)+", "", line).strip()
    # 表1 各組樣本數 -> Table 1. 各組樣本數; a sentence such as 表1列出 or 表1 顯示 is left alone.
    cleaned = re.sub(
        r"^[*_]*(圖|图|表)\s*(\d+)[*_]*(?:\s*[.:：。]\s*|\s+(?!(?:列出|列示|顯示|显示|呈現|呈现|說明|说明|是|為|为|中|與|与|和|及|的|則|则|也|可)))(?=\S)",
        lambda m: f"{'Table' if m[1] == '表' else 'Figure'} {m[2]}. ", cleaned)
    return re.sub(
        r"^(?:\*\*|__|[*_])*\s*((?:Figure|Table)\s+[SR]?\d+)\s*(?:([.:])\s*(?:\*\*|__|[*_])*|(?:\*\*|__|[*_])+\s*([.:])\s*)",
        lambda m: f"{m.group(1)}{m.group(2) or m.group(3)} ",
        cleaned,
        flags=re.IGNORECASE,
    )


def extract_caption_occurrences(path: Path) -> list[dict[str, Any]]:
    """Collect ordered Figure/Table caption occurrences with kind, group, index, text, and line/paragraph locator."""
    if path.suffix.lower() == ".tex":
        return _extract_tex_caption_occurrences(path)
    is_docx = path.suffix.lower() == ".docx"
    occurrences: list[dict[str, Any]] = []
    current_label: str | None = None
    current_pos = 0
    chunks: list[str] = []
    para_counter = 0

    def flush() -> None:
        nonlocal current_label, current_pos, chunks
        if current_label is not None:
            label, kind, group, index = _parse_caption_label(current_label)
            occurrences.append({
                "label": label,
                "kind": kind,
                "group": group,
                "index": index,
                "text": re.sub(r"\s+", " ", " ".join(chunks)).strip(),
                "line_or_para": current_pos,
            })
        current_label = None
        current_pos = 0
        chunks = []

    for line_no, line in enumerate(read_raw_lines(path), start=1):
        if is_docx and line:
            para_counter += 1
        stripped = _normalize_md_caption_line(line)
        if not stripped or BLOCK_BREAK_RE.match(stripped):
            flush()
            continue
        match = CAPTION_RE.match(stripped)
        if match:
            flush()
            current_label = match.group(1)
            current_pos = para_counter if is_docx else line_no
            if match.group(2).strip():
                chunks.append(match.group(2).strip())
        elif current_label is not None:
            chunks.append(stripped)
    flush()
    return occurrences


def _extract_captions(path: Path) -> dict[str, str]:
    """Collect complete multi-line Figure/Table captions until a blank line or block boundary (plus LaTeX \\caption{})."""
    return {occ["label"]: occ["text"] for occ in extract_caption_occurrences(path)}


extract_captions = _extract_captions


def check_caption_duplicates_and_order(occurrences: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag duplicate Figure/Table labels (including S/R prefixes) and out-of-order sequences."""
    findings: list[dict[str, Any]] = []
    seen_keys: dict[tuple[str, str, int], int] = {}
    last_by_seq: dict[tuple[str, str], tuple[int, str, int]] = {}
    for occ in occurrences:
        key = (occ["kind"], occ["group"], occ["index"])
        seq_key = (occ["kind"], occ["group"])
        pos = occ["line_or_para"]
        if key in seen_keys:
            findings.append({
                "code": "COMP003",
                "issue": "duplicate_caption",
                "label": occ["label"],
                "kind": occ["kind"],
                "group": occ["group"],
                "index": occ["index"],
                "line_or_para": pos,
                "first_line_or_para": seen_keys[key],
                "message": f"duplicate caption {occ['label']} at {pos} (first seen at {seen_keys[key]})",
            })
            continue
        seen_keys[key] = pos
        if seq_key in last_by_seq:
            last_idx, last_label, last_pos = last_by_seq[seq_key]
            if occ["index"] < last_idx:
                findings.append({
                    "code": "COMP003",
                    "issue": "out_of_order_caption",
                    "label": occ["label"],
                    "kind": occ["kind"],
                    "group": occ["group"],
                    "index": occ["index"],
                    "previous_label": last_label,
                    "previous_index": last_idx,
                    "line_or_para": pos,
                    "message": (
                        f"out-of-order caption {occ['label']} at {pos} "
                        f"(appears after {last_label} at {last_pos})"
                    ),
                })
                continue
        last_by_seq[seq_key] = (occ["index"], occ["label"], pos)
    return findings


def check_caption_sync(manuscript: Path, captions: Path) -> list[dict[str, Any]]:
    """Compare standalone Figure/Table captions against manuscript captions."""
    ms_caps, stand_caps = _extract_captions(manuscript), _extract_captions(captions)
    findings: list[dict[str, Any]] = []
    for label in sorted(set(ms_caps) | set(stand_caps)):
        if label not in ms_caps:
            findings.append({
                "code": "COMP003", "artifact": str(captions), "label": label,
                "message": f"{label} exists in standalone captions but not in manuscript",
            })
        elif label not in stand_caps:
            findings.append({
                "code": "COMP003", "artifact": str(captions), "label": label,
                "message": f"{label} exists in manuscript but not in standalone captions",
            })
        elif ms_caps[label] != stand_caps[label]:
            findings.append({
                "code": "COMP003", "artifact": str(captions), "label": label,
                "message": f"{label} differs between manuscript and standalone caption file",
            })
    return findings


def check_text_formatting(path: Path) -> list[dict[str, Any]]:
    """Check misplaced negative currency signs (without flagging valid LaTeX $-0.25$ math) and missing space before [CI]."""
    text = "\n".join(read_lines(path))
    findings: list[dict[str, Any]] = []
    cur_pattern = TEX_MISPLACED_CURRENCY_MINUS_RE if path.suffix.lower() == ".tex" else MISPLACED_CURRENCY_MINUS_RE
    closed_math = [] if path.suffix.lower() == ".tex" else [
        m.start() for m in re.finditer(r"(?<![\\$\w])\$-(?:[^$\n]{0,80}[^\s$\\])\$(?![\d$])", text)]
    for match in cur_pattern.finditer(text):
        if match.start() in closed_math:   # Markdown math such as $-0.25$
            continue
        findings.append({
            "code": "COMP004", "artifact": str(path), "match": match.group(0),
            "message": "misplaced minus after dollar sign ($-N); use -$N",
        })
    for match in MISSING_BRACKET_SPACE_RE.finditer(text):
        findings.append({
            "code": "COMP004", "artifact": str(path), "match": match.group(0),
            "message": "missing space between estimate and bracketed interval (e.g., 0.208[...])",
        })
    return findings


def check_csv_table(path: Path) -> list[dict[str, Any]]:
    """Check CSV tables for available-status rows containing NA cells or $-N typos."""
    findings: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row_index, row in enumerate(rows, start=2):
        lowered = {str(k).strip().lower(): ("" if v is None else str(v).strip()) for k, v in row.items()}
        status_val = lowered.get("status", "").lower()
        for col, val in row.items():
            text = "" if val is None else str(val).strip()
            if MISPLACED_CURRENCY_MINUS_RE.search(text) or MISSING_BRACKET_SPACE_RE.search(text):
                findings.append({
                    "code": "COMP004", "artifact": str(path), "row": row_index, "column": col,
                    "match": text, "message": "numeric/currency formatting error in table cell",
                })
            if status_val == "available" and text.upper() in {"NA", "N/A", ""}:
                findings.append({
                    "code": "COMP005", "artifact": str(path), "row": row_index, "column": col,
                    "message": "row marked status=available contains missing/NA cell",
                })
    return findings


def check_discrete_band(scale_items: int, band: float) -> list[dict[str, Any]]:
    """Warn when a stability band is narrower than one discrete step on a mean scale."""
    if scale_items <= 0:
        raise ValueError("scale_items must be positive")
    step = 1.0 / scale_items
    if band < step:
        return [{
            "code": "COMP006", "scale_items": scale_items, "step": round(step, 4), "band": band,
            "message": f"stability band (+-{band}) is smaller than minimum discrete item step (1/{scale_items}={step:.4f})",
        }]
    return []


def check_latex_tables(path: Path) -> list[dict[str, Any]]:
    """Flag LaTeX vertical table rules (| or \\vline) and double horizontal rules instead of booktabs."""
    text = _strip_latex_comments(path.read_text(encoding="utf-8"))
    findings: list[dict[str, Any]] = []
    for index, (col_spec, body) in enumerate(_iter_latex_tables(text), start=1):
        if "|" in col_spec or r"\vline" in body:
            findings.append({
                "code": "COMP007", "artifact": str(path), "table": index,
                "message": f"LaTeX table {index} uses vertical rules ({col_spec!r}); prefer booktabs three-line horizontal rules",
            })
        if re.search(r"\\hline\s*\\hline", body):
            findings.append({
                "code": "COMP007", "artifact": str(path), "table": index,
                "message": f"LaTeX table {index} uses double \\hline; use \\toprule/\\midrule/\\bottomrule from booktabs",
            })
    return findings


def _skip_optional_cite_args(text: str, pos: int) -> int:
    opt = re.match(r"(?:\s*(?:\([^)]*\)|\[[^\]]*\]))*\s*", text[pos:])
    return pos + (opt.end() if opt else 0)


def _extract_cite_keys_from_tex(text: str) -> tuple[set[str], bool]:
    cited: set[str] = set()
    nocite_all = False
    for match in LATEX_CITE_CMD_RE.finditer(text):
        cmd = match.group(0).lstrip("\\").rstrip("*").lower()
        pos = match.end()
        is_multicite = cmd.endswith("s") or "multicite" in cmd
        is_volcite = "volcite" in cmd
        while pos < len(text):
            pos = _skip_optional_cite_args(text, pos)
            if is_volcite:
                if pos >= len(text) or text[pos] != "{":
                    break
                vol_grp = _extract_balanced_braces(text, pos)
                if not vol_grp:
                    break
                _, pos = vol_grp
                pos = _skip_optional_cite_args(text, pos)
            if pos >= len(text) or text[pos] != "{":
                break
            grp = _extract_balanced_braces(text, pos)
            if not grp:
                break
            keys_str, pos = grp
            for part in keys_str.split(","):
                key = part.strip()
                if key == "*":
                    nocite_all = True
                elif key:
                    cited.add(key)
            if not is_multicite:
                break
    return cited, nocite_all


def _extract_bib_keys(bib_text: str) -> set[str]:
    """Extract active BibTeX entry keys while skipping comments and balanced @comment/@preamble/@string blocks."""
    keys: set[str] = set()
    header_re = re.compile(r"@([a-zA-Z]+)\s*([{(])")
    n = len(bib_text)
    pos = 0
    while pos < n:
        at_idx = bib_text.find("@", pos)
        pct_idx = bib_text.find("%", pos)
        if pct_idx != -1 and (at_idx == -1 or pct_idx < at_idx):
            nl_idx = bib_text.find("\n", pct_idx)
            pos = n if nl_idx == -1 else nl_idx + 1
            continue
        if at_idx == -1:
            break
        match = header_re.match(bib_text, at_idx)
        if not match:
            pos = at_idx + 1
            continue
        entry_type = match.group(1).lower()
        open_ch = match.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        ignore_quotes = entry_type == "comment"
        body_start = match.end()
        idx = body_start
        brace_depth = 0
        paren_depth = 0
        in_quotes = False
        end_body = n
        while idx < n:
            ch = bib_text[idx]
            if ch == "\\":
                idx += 2
                continue
            if brace_depth > 0:
                if ch == "{":
                    brace_depth += 1
                elif ch == "}":
                    brace_depth -= 1
                idx += 1
                continue
            if in_quotes:
                if ch == "{":
                    brace_depth = 1
                elif ch == '"':
                    in_quotes = False
                idx += 1
                continue
            if ch == '"' and not ignore_quotes:
                in_quotes = True
            elif ch == "{":
                brace_depth = 1
            elif open_ch == "(" and ch == "(":
                paren_depth += 1
            elif ch == close_ch:
                if open_ch == "(" and paren_depth > 0:
                    paren_depth -= 1
                else:
                    end_body = idx
                    idx += 1
                    break
            idx += 1
        block_body = bib_text[body_start:end_body]
        if entry_type not in {"comment", "preamble", "string"}:
            key_match = re.match(r"\s*([^,\s{}()]+)\s*,", block_body)
            if key_match:
                keys.add(key_match.group(1).strip())
        pos = max(idx, match.end())
    return keys


def check_latex_citations(tex_paths: list[Path], bib_paths: list[Path]) -> list[dict[str, Any]]:
    """Reconcile LaTeX \\cite keys against .bib entries across line breaks and multicite groups in both directions."""
    cited: set[str] = set()
    nocite_all = False
    for tex in dict.fromkeys(part for main in tex_paths for part in tex_project_files(main)[0]):
        text = _strip_latex_comments(tex.read_text(encoding="utf-8"))
        tex_cited, tex_nocite_all = _extract_cite_keys_from_tex(text)
        cited.update(tex_cited)
        nocite_all = nocite_all or tex_nocite_all

    bib_keys: set[str] = set()
    for bib in bib_paths:
        bib_keys.update(_extract_bib_keys(bib.read_text(encoding="utf-8")))

    findings: list[dict[str, Any]] = []
    for key in sorted(cited - bib_keys):
        findings.append({
            "code": "COMP008", "artifact": str(tex_paths[0]), "key": key,
            "message": f"LaTeX citation key '{key}' is missing from supplied .bib file(s)",
        })
    if not nocite_all:
        uncited = sorted(bib_keys - cited)
        if uncited:   # BibTeX does not print these, and shared libraries hold many
            findings.append({
                "code": "COMP008", "severity": "diagnostic", "artifact": str(bib_paths[0]), "key": ", ".join(uncited),
                "match": ", ".join(uncited[:5]),
                "message": f"{len(uncited)} BibTeX entr{'y is' if len(uncited) == 1 else 'ies are'} uncited in supplied .tex file(s)",
            })
    return findings


def _resolve_style_border(
    style_id: str, edge_local: str, styles_by_id: dict[str, ET.Element], seen: set[str]
) -> str | None:
    if not style_id or style_id in seen or style_id not in styles_by_id:
        return None
    seen.add(style_id)
    style = styles_by_id[style_id]
    edge = style.find(f"./{W_PREFIX}tblPr/{W_PREFIX}tblBorders/{W_PREFIX}{edge_local}")
    if edge is not None:
        return edge.get(f"{W_PREFIX}val", "")
    based_on = style.find(f"./{W_PREFIX}basedOn")
    if based_on is not None:
        parent_id = based_on.get(f"{W_PREFIX}val", "")
        if parent_id:
            return _resolve_style_border(parent_id, edge_local, styles_by_id, seen)
    return None


def check_docx_tables(path: Path) -> list[dict[str, Any]]:
    """Flag Word .docx tables with visible or inherited vertical borders or multi-row tables missing w:tblHeader."""
    with zipfile.ZipFile(path, "r") as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        styles_by_id: dict[str, ET.Element] = {}
        if "word/styles.xml" in archive.namelist():
            styles_root = ET.fromstring(archive.read("word/styles.xml"))
            for style in styles_root.findall(f"./{W_PREFIX}style"):
                sid = style.get(f"{W_PREFIX}styleId")
                if sid:
                    styles_by_id[sid] = style

    findings: list[dict[str, Any]] = []
    vert_edges = ("left", "right", "insideV")
    for idx, tbl in enumerate(root.findall(f".//{W_PREFIX}body/{W_PREFIX}tbl"), start=1):
        has_vertical = False
        unverified_style: str | None = None
        tbl_style_el = tbl.find(f"./{W_PREFIX}tblPr/{W_PREFIX}tblStyle")
        style_id = tbl_style_el.get(f"{W_PREFIX}val", "") if tbl_style_el is not None else ""

        for edge_name in vert_edges:
            for cell_edge in tbl.findall(f".//{W_PREFIX}tcPr/{W_PREFIX}tcBorders/{W_PREFIX}{edge_name}"):
                val = cell_edge.get(f"{W_PREFIX}val", "")
                if val and val.lower() not in {"none", "nil"}:
                    has_vertical = True
                    break
            tbl_edge = tbl.find(f"./{W_PREFIX}tblPr/{W_PREFIX}tblBorders/{W_PREFIX}{edge_name}")
            if tbl_edge is not None:
                val = tbl_edge.get(f"{W_PREFIX}val", "")
                if val and val.lower() not in {"none", "nil"}:
                    has_vertical = True
            elif style_id:
                if style_id in styles_by_id:
                    inherited = _resolve_style_border(style_id, edge_name, styles_by_id, set())
                    if inherited and inherited.lower() not in {"none", "nil"}:
                        has_vertical = True
                else:
                    unverified_style = style_id

        if has_vertical:
            findings.append({
                "code": "COMP009", "artifact": str(path), "table": idx,
                "message": f"Word table {idx} uses visible vertical borders; prefer horizontal three-line rules (insideV=none)",
            })
        elif unverified_style:
            findings.append({
                "code": "COMP009", "artifact": str(path), "table": idx,
                "message": f"Word table {idx} references style '{unverified_style}' whose vertical borders could not be checked without word/styles.xml",
            })

        rows = tbl.findall(f"./{W_PREFIX}tr")
        if len(rows) >= 2:
            header_pr = rows[0].find(f"./{W_PREFIX}trPr/{W_PREFIX}tblHeader")
            header_val = header_pr.get(f"{W_PREFIX}val", "1") if header_pr is not None else None
            if header_pr is None or header_val.lower() in {"0", "false", "off"}:
                findings.append({
                    "code": "COMP009", "artifact": str(path), "table": idx,
                    "message": f"Word table {idx} ({len(rows)} rows) is missing w:tblHeader on row 1 for continuation pages",
                })
    return findings


def _count_note_sentences(note_body: str) -> int:
    """Count sentences in a table note body after masking decimals and scholarly abbreviations."""
    masked = re.sub(r"(?:\d+(?:\.\d+)+|(?<![A-Za-z0-9])\.\d+)", "0", note_body)
    masked = _NOTE_ABBR_MASK_RE.sub("ABBR", masked)
    masked = re.sub(r"\b[A-Za-z]\.", "I", masked)
    terminators = re.findall(r"[.!?。！？]+", masked)
    return max(1 if note_body.strip() else 0, len(terminators))


def _evaluate_table_note(
    note_text: str,
    artifact: str,
    *,
    location: str,
    max_sentences: int,
    max_chars: int,
    max_cjk_chars: int,
) -> list[dict[str, Any]]:
    cleaned = re.sub(r"\s+", " ", note_text).strip()
    m = TABLE_NOTE_START_RE.match(cleaned)
    if not m:
        return []
    body = m.group(2).strip()
    if not body:
        return []
    sentences = _count_note_sentences(body)
    cjk_count = len(re.findall(r"[\u3400-\u9fff]", body))
    is_cjk = (cjk_count / max(1, len(body))) >= 0.30
    char_limit = max_cjk_chars if is_cjk else max_chars
    if sentences > max_sentences or len(body) > char_limit:
        return [{
            "code": "COMP010",
            "severity": "diagnostic",
            "artifact": artifact,
            "location": location,
            "sentences": sentences,
            "chars": len(body),
            "message": (
                f"Table note ({location}) is verbose ({sentences} sentence(s), {len(body)} chars; "
                f"default <= {max_sentences} sentences / {char_limit} chars): keep table notes concise and data-metadata-only, "
                "and move interpretive prose to main text"
            ),
        }]
    return []


def check_table_notes(
    path: Path,
    max_sentences: int = 2,
    max_chars: int = 240,
    max_cjk_chars: int = 120,
) -> list[dict[str, Any]]:
    """Flag verbose multi-sentence prose table notes after tables across .md, .tex, and .docx."""
    findings: list[dict[str, Any]] = []
    suffix = path.suffix.lower()

    if suffix == ".docx":
        with zipfile.ZipFile(path, "r") as archive:
            root = ET.fromstring(archive.read("word/document.xml"))
        body = root.find(f"./{W_PREFIX}body")
        if body is None:
            return findings
        children = list(body)
        table_idx = 0
        i = 0
        while i < len(children):
            el = children[i]
            if el.tag == f"{W_PREFIX}tbl":
                table_idx += 1
                j = i + 1
                while j < len(children) and j <= i + 2:
                    nxt = children[j]
                    if nxt.tag != f"{W_PREFIX}p":
                        break
                    if _has_deleted_paragraph_mark(nxt):
                        j += 1
                        continue
                    parts: list[str] = []
                    _collect_visible_text(nxt, parts)
                    txt = re.sub(r"[ \t]+", " ", "".join(parts)).strip()
                    if not txt:
                        j += 1
                        continue
                    if TABLE_NOTE_START_RE.match(txt):
                        findings.extend(_evaluate_table_note(
                            txt,
                            str(path),
                            location=f"Table {table_idx}",
                            max_sentences=max_sentences,
                            max_chars=max_chars,
                            max_cjk_chars=max_cjk_chars,
                        ))
                    break
            i += 1
        return findings

    if suffix == ".tex":
        raw = _strip_latex_comments(path.read_text(encoding="utf-8"))
        for idx, blk in enumerate(re.finditer(r"\\begin\{tablenotes\}(?:\[[^\]]*\])?(.*?)\\end\{tablenotes\}", raw, re.DOTALL), start=1):
            content = blk.group(1)
            items = re.split(r"\\item\b(?:\[[^\]]*\])?", content)
            for item in items:
                unwrapped = re.sub(
                    r"\\(?:tiny|scriptsize|footnotesize|small|normalsize|large|Large|LARGE|huge|Huge)\b",
                    "",
                    _unwrap_latex_inline(item),
                ).strip()
                if TABLE_NOTE_START_RE.match(unwrapped):
                    findings.extend(_evaluate_table_note(
                        unwrapped,
                        str(path),
                        location=f"tablenotes {idx}",
                        max_sentences=max_sentences,
                        max_chars=max_chars,
                        max_cjk_chars=max_cjk_chars,
                    ))
        return findings

    # Markdown / text pipe tables
    lines = path.read_text(encoding="utf-8").splitlines()
    in_table = False
    after_table_blanks = -1
    table_count = 0
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if stripped.startswith("|") and "|" in stripped[1:]:
            if not in_table:
                in_table = True
                table_count += 1
            after_table_blanks = 0
            idx += 1
            continue
        if in_table and not stripped:
            in_table = False
            after_table_blanks = 1
            idx += 1
            continue
        if in_table:
            in_table = False
            after_table_blanks = 0

        if after_table_blanks >= 0:
            if not stripped:
                after_table_blanks += 1
                if after_table_blanks > 2:
                    after_table_blanks = -1
                idx += 1
                continue
            if TABLE_NOTE_START_RE.match(stripped):
                note_lines = [stripped]
                j = idx + 1
                while j < len(lines):
                    nxt = lines[j].strip()
                    if not nxt or BLOCK_BREAK_RE.match(nxt) or nxt.startswith("|"):
                        break
                    note_lines.append(nxt)
                    j += 1
                findings.extend(_evaluate_table_note(
                    " ".join(note_lines),
                    str(path),
                    location=f"Table {table_count} line {idx + 1}",
                    max_sentences=max_sentences,
                    max_chars=max_chars,
                    max_cjk_chars=max_cjk_chars,
                ))
                after_table_blanks = -1
                idx = j
                continue
            after_table_blanks = -1
        idx += 1
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--highlights", type=Path)
    parser.add_argument("--abstract", type=Path)
    parser.add_argument("--manuscript", type=Path)
    parser.add_argument("--captions", type=Path)
    parser.add_argument("--csv", type=Path, action="append", default=[])
    parser.add_argument("--text", type=Path, action="append", default=[])
    parser.add_argument("--tex", type=Path, action="append", default=[])
    parser.add_argument("--bib", type=Path, action="append", default=[])
    parser.add_argument("--docx-tables", type=Path, action="append", default=[])
    parser.add_argument("--table-notes", type=Path, action="append", default=[])
    parser.add_argument("--caption-order", type=Path, action="append", default=[])
    parser.add_argument("--max-highlight-chars", type=int, default=85)
    parser.add_argument("--max-abstract-words", type=int, default=250)
    parser.add_argument("--scale-items", type=int)
    parser.add_argument("--band", type=float)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    findings: list[dict[str, Any]] = []
    if args.highlights:
        findings.extend(check_highlights(args.highlights, args.max_highlight_chars))
    if args.abstract:
        findings.extend(check_abstract(args.abstract, args.max_abstract_words))
    if args.manuscript and args.captions:
        findings.extend(check_caption_sync(args.manuscript, args.captions))
    if args.manuscript:
        findings.extend(check_text_formatting(args.manuscript))
    for text_path in args.text:
        findings.extend(check_text_formatting(text_path))
    for csv_path in args.csv:
        findings.extend(check_csv_table(csv_path))
    for tex_path in dict.fromkeys(part for main in args.tex for part in tex_project_files(main)[0]):
        findings.extend(check_text_formatting(tex_path))
        findings.extend(check_latex_tables(tex_path))
    if args.tex and args.bib:
        findings.extend(check_latex_citations(args.tex, args.bib))
    for docx_path in args.docx_tables:
        findings.extend(check_docx_tables(docx_path))
    for note_path in args.table_notes:
        findings.extend(check_table_notes(note_path))
    for cap_path in args.caption_order:
        findings.extend(check_caption_duplicates_and_order(extract_caption_occurrences(cap_path)))
    if args.scale_items and args.band is not None:
        findings.extend(check_discrete_band(args.scale_items, args.band))

    result = {"status": "FINDINGS" if findings else "PASS", "findings": findings}
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['status']}: {len(findings)} finding(s)")
        for item in findings:
            print(f"{item['code']}: {item['message']}")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
