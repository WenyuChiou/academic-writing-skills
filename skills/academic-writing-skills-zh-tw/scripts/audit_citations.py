#!/usr/bin/env python3
"""Bidirectional in-text citation and References reconciliation for .docx, .md, and .txt manuscripts."""

from __future__ import annotations

import argparse
import bisect
import html
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from audit_companion_limits import (  # noqa: E402
    HIDDEN_TAGS,
    W_PREFIX,
    _collect_visible_text,
    _flush_pending_paragraph,
    _has_deleted_paragraph_mark,
    _is_deleted_table_row,
    extract_docx_accepted_report,
)
from build_context_envelope import (  # noqa: E402
    _format_docx_num_value,
    _parse_docx_numbering,
    _parse_docx_styles,
)

REF_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+)?(?:\d+(?:\.\d+)*\.?\s+)?"
    r"(?:references|reference\s+list|bibliography|works\s+cited|literature\s+cited|"
    r"參考文獻|参考文献)\s*:?(?:\s+#+)?\s*$",
    re.IGNORECASE,
)
SM_REF_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+)?(?:\d+(?:\.\d+)*\.?\s+)?"
    r"(?:references\s+from\s+(?:the\s+)?supporting\s+information|"
    r"supporting\s+information\s+references|supplementary\s+references)\s*:?(?:\s+#+)?\s*$",
    re.IGNORECASE,
)
_SI_CORE = (
    r"(?:appendix(?:\s+[a-z0-9]+)?|appendices|"
    r"supplementary\s+(?:material|information|data|files?)|"
    r"supporting\s+information(?:\s+for\s+publication)?|附錄|附录)"
)
SUPPLEMENT_HEADING_RE = re.compile(
    rf"^(?:#{{1,6}}\s+(?:\d+(?:\.\d+)*\.?\s+)?{_SI_CORE}\b|"
    rf"(?:\d+(?:\.\d+)*\.?\s+)?{_SI_CORE}(?:\s*:\s*[^.。]+|\s*:?)\s*$)",
    re.IGNORECASE,
)
_POST_CORE = (
    r"(?:tables?(?:\s+(?:captions?|list|s?\d+))?|figures?(?:\s+(?:captions?|list|s?\d+))?|"
    r"figure\s+captions?|table\s+captions?|"
    r"appendix(?:\s+[a-z0-9]+)?|appendices|supplementary\s+(?:material|information|data|files?)|"
    r"supporting\s+information(?:\s+for\s+publication)?|acknowledg(?:e)?ments?|author\s+contributions?|"
    r"open\s+research|data\s+availability(?:\s+statement)?|funding|conflict(?:s)?\s+of\s+interest|"
    r"附錄|附录|圖表|图表|誌謝|致谢)"
)
POST_REF_BODY_HEADING_RE = re.compile(
    rf"^(?:#{{1,6}}\s+(?:\d+(?:\.\d+)*\.?\s+)?{_POST_CORE}\b|"
    rf"(?:\d+(?:\.\d+)*\.?\s+)?{_POST_CORE}(?:\s*:\s*[^.。]+|\s*:?)\s*$)",
    re.IGNORECASE,
)

NUMERIC_REF_PREFIX_RE = re.compile(r"^\s*(?:\[(\d+)\]|(\d+)[.)])\s+\S")
NUMERIC_BRACKET_RE = re.compile(
    r"\[(\s*\d+(?:\s*[-–—]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–—]\s*\d+)?)*\s*)\]"
)

YEAR_DIGITS = r"(?:1[5-9]|20)\d{2}"
ND_YEAR_PAT = r"(?i:n\.d\.(?:[-–—]?[a-z](?![A-Za-z]))?)"
ND_YEAR_RE = re.compile(r"^n\.d\.?(?:[-–—]?([a-z]))?$", re.IGNORECASE)
YEAR_PAREN_RE = re.compile(
    rf"[（(](?:{YEAR_DIGITS}\s*/\s*)?({YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT})"
    r"(?:\s*[,，]\s*(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|"
    r"Spring|Summer|Fall|Autumn|Winter)[^)）]{0,20})?[)）]",
    re.IGNORECASE,
)
YEAR_FALLBACK_RE = re.compile(rf"[.,;\s]\s*({YEAR_DIGITS}[a-z]?)\b")
YEAR_PUB_FALLBACK_RE = re.compile(
    rf"(?:^|[.,;\s])\s*({YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT})(?=\s*(?:[.;:,]|$))",
    re.IGNORECASE,
)
YEAR_TOKEN_RE = re.compile(rf"^({YEAR_DIGITS})([a-z]?)$", re.IGNORECASE)
DOI_OR_URL_RE = re.compile(r"(?:https?://|doi\.org/|doi\s*:)", re.IGNORECASE)


def _split_year_token(token: str) -> tuple[str, str] | None:
    """Split a normalized year or 'n.d.-a' token into (base_year, disambiguation_suffix)."""
    tok = token.strip()
    if not tok:
        return None
    m_nd = ND_YEAR_RE.match(tok)
    if m_nd:
        return "n.d.", (m_nd.group(1) or "").lower()
    m_yr = YEAR_TOKEN_RE.match(tok.strip("."))
    if m_yr:
        return m_yr.group(1), m_yr.group(2).lower()
    return None


def _format_year_token(base_year: str, suffix: str) -> str:
    """Format (base_year, suffix) canonically, preserving 'n.d.-a' hyphenation for undated entries."""
    if base_year == "n.d.":
        return f"n.d.-{suffix}" if suffix else "n.d."
    return f"{base_year}{suffix}"

SURNAME_PARTICLES = frozenset({
    "al", "ap", "ben", "bin", "da", "de", "del", "della", "den", "der", "des",
    "di", "dos", "du", "el", "ibn", "la", "le", "mac", "mc", "st", "ten", "ter",
    "van", "von", "zu", "zum", "zur",
})

NON_AUTHOR_WORDS = frozenset({
    "about", "above", "accessed", "according", "across", "after", "against",
    "all", "along", "also", "although", "among", "an", "and", "another",
    "any", "appendix", "approximately", "around", "as", "at", "available",
    "b", "based", "because", "before", "below", "between", "beyond", "both",
    "by", "c", "ca", "chapter", "circa", "ci", "compared",
    "conversely", "cyclone", "cyclones", "data", "dataset", "disaster",
    "disasters", "during", "each", "earthquake", "earthquakes", "ed",
    "edition", "eg", "either", "eq", "equation", "equivalently", "et", "etc",
    "even", "event", "events", "every", "example", "experiment", "fig",
    "figure", "findings", "flood", "flooding", "floods", "following", "for",
    "from", "furthermore", "hence", "here", "however", "hurricane",
    "hurricanes", "ie", "if", "in", "including", "indeed", "instead", "into",
    "it", "its", "july", "june", "april", "august", "december", "february",
    "january", "march", "may", "november", "october", "september", "later",
    "like", "many", "means", "method", "methods", "model", "models",
    "moreover", "most", "n", "near", "neither", "no", "non", "none",
    "nor", "not", "note", "notes", "now", "number", "observed", "of", "on",
    "one", "only", "or", "other", "our", "ours", "over", "overall", "p",
    "pandemic", "panel", "part", "per", "phase", "pp",
    "prior", "published", "r", "r2", "recent", "report", "reported",
    "respectively", "results", "retrieved", "round", "run", "runs", "same",
    "sample", "samples", "scenario", "scenarios", "sd", "se", "second",
    "section", "sections", "see", "series", "several", "should", "shown",
    "similarly", "since", "so", "some", "specifically", "step", "steps",
    "storm", "storms", "study", "studies", "such", "superstorm", "supplement",
    "survey", "surveys", "tab", "table", "tables", "than", "that", "the",
    "their", "them", "then", "there", "these", "they", "this", "those",
    "though", "three", "through", "thus", "time", "to", "total", "toward",
    "towards", "tropical", "two", "typhoon", "under", "unlike", "until", "up",
    "upon", "using", "version", "versus", "via", "vs", "wave", "waves", "we",
    "were", "what", "when", "where", "whereas", "whether", "which", "while",
    "who", "whose", "wildfire", "with", "within", "without", "work", "year",
    "years", "yet",
})

_SURNAME_HOMONYM_NON_AUTHORS = frozenset({
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
    "flood", "means", "near", "prior", "storm", "work",
})

LEADING_CONNECTOR_WORDS = frozenset({
    "according", "after", "against", "also", "although", "among", "and", "as",
    "at", "based", "because", "before", "between", "both", "but", "by", "cf", "cf.",
    "compare", "compared", "contra", "conversely", "during", "e.g.", "eg", "especially", "for",
    "following", "from", "furthermore", "however", "i.e.", "ie", "if", "in",
    "including", "instead", "like", "moreover", "neither", "nor", "not", "notably", "or",
    "particularly", "per", "see", "similarly", "since", "specifically", "than", "the",
    "though", "through", "to", "under", "unlike", "until", "using", "versus", "via",
    "vs", "when", "whereas", "while", "with", "within", "without", "yet",
    "見", "见", "如", "參見", "参见", "依", "依據", "依据", "參考", "参考",
})


def _fold_latin_accents(text: str) -> str:
    """Fold Latin diacritics to ASCII base letters via NFKD while preserving letter case."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _norm_author(raw: str) -> str:
    """Normalize surname or group author using NFKD accent folding and lowercasing."""
    stripped = _fold_latin_accents(raw)
    cleaned = stripped.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-")
    cleaned = re.sub(r"[^A-Za-z0-9\u3400-\u9fff'&-]+", " ", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.casefold()


def _collect_visible_note_refs(node: ET.Element, fn_ids: set[str], en_ids: set[str]) -> None:
    """Collect active footnote/endnote reference IDs under an XML subtree, skipping deleted content."""
    if node.tag in HIDDEN_TAGS or _is_deleted_table_row(node):
        return
    if node.tag == f"{W_PREFIX}footnoteReference":
        nid = (node.attrib.get(f"{W_PREFIX}id") or "").strip()
        if nid:
            fn_ids.add(nid)
        return
    if node.tag == f"{W_PREFIX}endnoteReference":
        nid = (node.attrib.get(f"{W_PREFIX}id") or "").strip()
        if nid:
            en_ids.add(nid)
        return
    for child in node:
        _collect_visible_note_refs(child, fn_ids, en_ids)


def _extract_docx_note_paragraphs(
    path: Path,
    *,
    allowed_fn_ids: set[str] | None = None,
    allowed_en_ids: set[str] | None = None,
) -> list[str]:
    """Extract accepted-view paragraphs from live word/footnotes.xml and word/endnotes.xml notes."""
    paragraphs: list[str] = []
    with zipfile.ZipFile(path, "r") as archive:
        names = set(archive.namelist())
        note_parts = sorted(
            name for name in names
            if re.fullmatch(r"word/(?:footnotes|endnotes)\.xml", name)
        )
        if not note_parts:
            return paragraphs

        if allowed_fn_ids is not None or allowed_en_ids is not None:
            active_fn_ids = set(allowed_fn_ids or ())
            active_en_ids = set(allowed_en_ids or ())
        else:
            active_fn_ids = set()
            active_en_ids = set()
            if "word/document.xml" in names:
                doc_root = ET.fromstring(archive.read("word/document.xml"))
                _collect_visible_note_refs(doc_root, active_fn_ids, active_en_ids)

        def walk_note_paras(node: ET.Element, pending: list[str], out: list[str]) -> None:
            if node.tag in HIDDEN_TAGS or _is_deleted_table_row(node):
                return
            if node.tag == f"{W_PREFIX}p":
                parts: list[str] = []
                _collect_visible_text(node, parts)
                pending.extend(parts)
                if not _has_deleted_paragraph_mark(node):
                    _flush_pending_paragraph(pending, out)
                return
            if node.tag in {f"{W_PREFIX}tc", f"{W_PREFIX}txbxContent", f"{W_PREFIX}footnote", f"{W_PREFIX}endnote"}:
                scope_pending: list[str] = []
                for child in node:
                    walk_note_paras(child, scope_pending, out)
                _flush_pending_paragraph(scope_pending, out)
                return
            for child in node:
                walk_note_paras(child, pending, out)

        for part_name in note_parts:
            is_fn = part_name.endswith("footnotes.xml")
            note_tag = f"{W_PREFIX}footnote" if is_fn else f"{W_PREFIX}endnote"
            active_ids = active_fn_ids if is_fn else active_en_ids
            if not active_ids:
                continue
            root = ET.fromstring(archive.read(part_name))
            for note_el in root.findall(f"./{note_tag}"):
                note_type = (note_el.attrib.get(f"{W_PREFIX}type") or "").strip().lower()
                if note_type in {"separator", "continuationseparator"}:
                    continue
                nid = (note_el.attrib.get(f"{W_PREFIX}id") or "").strip()
                if nid not in active_ids:
                    continue
                walk_note_paras(note_el, [], paragraphs)
    return paragraphs


def _extract_docx_paragraph_entries_with_notes(
    path: Path,
) -> tuple[list[tuple[str, str | None]], list[tuple[set[str], set[str]]]]:
    """Extract accepted-view .docx (raw_text, generated_num_label) pairs alongside per-paragraph note IDs."""
    with zipfile.ZipFile(path, "r") as archive:
        names = set(archive.namelist())
        if "word/document.xml" not in names:
            entries = [(p, None) for p in extract_docx_accepted_report(path)["paragraphs"]]
            return entries, [(set(), set()) for _ in entries]
        has_numbering = "word/numbering.xml" in names
        styles = _parse_docx_styles(archive) if has_numbering else {}
        numbering = _parse_docx_numbering(archive, styles) if has_numbering else {}
        doc_root = ET.fromstring(archive.read("word/document.xml"))

    body = doc_root.find(f"./{W_PREFIX}body")
    if body is None:
        entries = [(p, None) for p in extract_docx_accepted_report(path)["paragraphs"]]
        return entries, [(set(), set()) for _ in entries]

    abstract_nums = numbering.get("abstract_nums") or {}
    nums = numbering.get("nums") or {}
    style_to_num = numbering.get("style_to_num") or {}
    counters: dict[str, dict[int, int]] = {}
    seen_start: set[tuple[str, int]] = set()

    def resolve_lvl_def(num_id: str, ilvl: int) -> tuple[str | None, dict[str, Any] | None]:
        num_entry = nums.get(num_id)
        if num_entry is None:
            return None, None
        ab_id = str(num_entry["abstract_num_id"])
        ab_levels = (abstract_nums.get(ab_id) or {}).get("levels") or {}
        ov_entry = (num_entry.get("overrides") or {}).get(ilvl) or {}
        base_lvl = dict(ab_levels.get(ilvl) or {})
        if "lvl" in ov_entry:
            base_lvl = dict(ov_entry["lvl"])
        if not base_lvl:
            return ab_id, None
        if "start_override" in ov_entry:
            base_lvl["start_override"] = ov_entry["start_override"]
        return ab_id, base_lvl

    def next_label(para: ET.Element) -> str | None:
        p_pr = para.find(f"./{W_PREFIX}pPr")
        style_id = "Normal"
        p_num_id: str | None = None
        p_ilvl = 0
        if p_pr is not None:
            st_el = p_pr.find(f"./{W_PREFIX}pStyle")
            if st_el is not None:
                style_id = st_el.attrib.get(f"{W_PREFIX}val", "Normal")
            num_pr = p_pr.find(f"./{W_PREFIX}numPr")
            if num_pr is not None:
                nid_el = num_pr.find(f"./{W_PREFIX}numId")
                if nid_el is not None:
                    p_num_id = nid_el.attrib.get(f"{W_PREFIX}val", "").strip() or None
                ilv_el = num_pr.find(f"./{W_PREFIX}ilvl")
                if ilv_el is not None and (ilv_el.attrib.get(f"{W_PREFIX}val", "").strip().isdigit()):
                    p_ilvl = int(ilv_el.attrib[f"{W_PREFIX}val"].strip())

        st_info = styles.get(style_id) or {}
        if p_num_id is None:
            if st_info.get("num_id") is not None:
                p_num_id = str(st_info["num_id"])
                if st_info.get("ilvl") is not None:
                    p_ilvl = int(st_info["ilvl"])
            elif style_id in style_to_num:
                p_num_id, p_ilvl = style_to_num[style_id]
        if not p_num_id or p_num_id == "0":
            return None
        ab_id, lvl_def = resolve_lvl_def(p_num_id, p_ilvl)
        if ab_id is None or lvl_def is None or lvl_def.get("num_fmt") in {"bullet", "none"}:
            return None

        state = counters.setdefault(p_num_id, {})
        if "start_override" in lvl_def and (p_num_id, p_ilvl) not in seen_start:
            state[p_ilvl] = int(lvl_def["start_override"])
            seen_start.add((p_num_id, p_ilvl))
        elif p_ilvl not in state:
            state[p_ilvl] = int(lvl_def.get("start", 1))
        else:
            state[p_ilvl] += 1
        lvl_text = str(lvl_def.get("lvl_text") or f"%{p_ilvl + 1}.")
        rendered = re.sub(
            r"%([1-9])",
            lambda m: _format_docx_num_value(state.get(int(m.group(1)) - 1, 1), str(lvl_def.get("num_fmt", "decimal"))),
            lvl_text,
        ).strip()
        return rendered or None

    entries: list[tuple[str, str | None]] = []
    para_note_refs: list[tuple[set[str], set[str]]] = []

    def walk_numbered(
        node: ET.Element,
        pending: list[str],
        active_label: list[str | None],
        pending_fn: set[str],
        pending_en: set[str],
    ) -> None:
        if node.tag in HIDDEN_TAGS or _is_deleted_table_row(node):
            return
        if node.tag == f"{W_PREFIX}p":
            parts: list[str] = []
            _collect_visible_text(node, parts)
            _collect_visible_note_refs(node, pending_fn, pending_en)
            lbl = next_label(node) if has_numbering else None
            if active_label[0] is None and lbl is not None:
                active_label[0] = lbl
            pending.extend(parts)
            if not _has_deleted_paragraph_mark(node):
                joined = re.sub(r"[ \t]+", " ", "".join(pending)).strip()
                pending.clear()
                lbl_out = active_label[0]
                active_label[0] = None
                fn_out = set(pending_fn)
                en_out = set(pending_en)
                pending_fn.clear()
                pending_en.clear()
                if lbl_out and re.fullmatch(r"\d+\)?", lbl_out):
                    lbl_out = f"{lbl_out.rstrip(')')}."
                if joined or fn_out or en_out:
                    entries.append((joined, lbl_out if joined else None))
                    para_note_refs.append((fn_out, en_out))
            return
        if node.tag in {f"{W_PREFIX}body", f"{W_PREFIX}tc", f"{W_PREFIX}txbxContent"}:
            scope_pending: list[str] = []
            scope_lbl: list[str | None] = [None]
            scope_fn: set[str] = set()
            scope_en: set[str] = set()
            for child in node:
                walk_numbered(child, scope_pending, scope_lbl, scope_fn, scope_en)
            flushed: list[str] = []
            _flush_pending_paragraph(scope_pending, flushed)
            for item in flushed:
                entries.append((item, None))
                para_note_refs.append((set(scope_fn), set(scope_en)))
                scope_fn.clear()
                scope_en.clear()
            if scope_fn or scope_en:
                entries.append(("", None))
                para_note_refs.append((set(scope_fn), set(scope_en)))
                scope_fn.clear()
                scope_en.clear()
            return
        for child in node:
            walk_numbered(child, pending, active_label, pending_fn, pending_en)

    walk_numbered(doc_root, [], [None], set(), set())
    return entries, para_note_refs


def _extract_docx_paragraph_entries(path: Path) -> list[tuple[str, str | None]]:
    """Extract accepted-view .docx (raw_text, generated_num_label) pairs using word/numbering.xml."""
    entries, _ = _extract_docx_paragraph_entries_with_notes(path)
    return [(text, lbl) for text, lbl in entries if text]


def _apply_generated_label(text: str, lbl: str | None) -> str:
    """Attach a generated numbering label only when text has no explicit prefix and is not a References header."""
    if lbl and not re.match(r"^(?:\[\d+\]|\d+[.)])\s", text) and not REF_HEADING_RE.match(text):
        return f"{lbl} {text}"
    return text


def _extract_docx_paragraphs_with_numbering(path: Path) -> list[str]:
    """Extract accepted-view .docx paragraphs while resolving word/numbering.xml list prefixes."""
    return [_apply_generated_label(text, lbl) for text, lbl in _extract_docx_paragraph_entries(path)]


def _strip_markdown_footnotes(raw: str) -> tuple[str, dict[str, str]]:
    """Extract Markdown [^id]: footnote definitions cleanly, excluding nested fenced or indented code blocks."""
    lines = raw.splitlines()
    cleaned: list[str] = []
    footnotes: dict[str, str] = {}
    i = 0
    while i < len(lines):
        m_fn = re.match(r"^[ ]{0,3}\[\^([^\]]+)\]:[ \t]*(.*)$", lines[i])
        if not m_fn:
            cleaned.append(lines[i])
            i += 1
            continue
        fn_id = m_fn.group(1).strip()
        raw_first = m_fn.group(2)
        m_first_li = re.match(r"^(?:[-*•+]\s+|\d+[.)]\s+)", raw_first.lstrip(" "))
        fn_list_cols: list[int] = [len(m_first_li.group(0))] if m_first_li else []
        first_content = raw_first.lstrip(" ")[len(m_first_li.group(0)):] if m_first_li else raw_first.lstrip(" ")
        m_first_fence = re.match(r"^(`{3,}|~{3,})(.*)$", first_content)
        if m_first_fence and not (m_first_fence.group(1)[0] == "`" and "`" in m_first_fence.group(2)):
            parts: list[str] = []
            prev_blank = False
            in_html_comment = False
            in_fence = True
            fence_min_col = fn_list_cols[-1] if fn_list_cols else 0
            fence_ch = m_first_fence.group(1)[0]
            fence_len = len(m_first_fence.group(1))
        else:
            cleaned_first, in_html_comment, _ = _strip_inline_html_comments_on_line(raw_first)
            first_part = cleaned_first.strip()
            parts = [first_part] if first_part else []
            prev_blank = not bool(first_part)
            in_fence = False
            fence_min_col = 0
            fence_ch = ""
            fence_len = 0
        in_indented_code = False
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if not in_fence and not in_html_comment and re.match(r"^[ ]{0,3}\[\^([^\]]+)\]:", nxt):
                break
            if re.match(r"^(?:[ ]{2,}|\t)\S", nxt):
                exp = nxt.expandtabs(4)
                indent = len(exp) - len(exp.lstrip(" "))
                inner_exp = exp[4:] if indent >= 4 else exp.lstrip(" ")
                inner_indent = len(inner_exp) - len(inner_exp.lstrip(" "))
                if in_fence:
                    if fence_min_col > 0 and inner_indent < fence_min_col:
                        in_fence = False
                        fence_min_col = 0
                    else:
                        if inner_indent <= fence_min_col + 3 and re.match(
                            rf"^{re.escape(fence_ch)}{{{fence_len},}}[ \t]*$",
                            inner_exp.lstrip(" "),
                        ):
                            in_fence = False
                            fence_min_col = 0
                            prev_blank = True
                        i += 1
                        continue
                if in_html_comment:
                    end_c = inner_exp.find("-->")
                    if end_c == -1:
                        i += 1
                        continue
                    in_html_comment = False
                    cleaned_after, in_html_comment, _ = _strip_inline_html_comments_on_line(inner_exp[end_c + 3:])
                    if cleaned_after.strip():
                        parts.append(cleaned_after.strip())
                        prev_blank = False
                    i += 1
                    continue
                m_li_peek = re.match(r"^([ ]*)(?:[-*•+]\s+|\d+[.)]\s+)", inner_exp)
                if m_li_peek or prev_blank or inner_exp.strip().startswith(("|", ">")):
                    while fn_list_cols and inner_indent < fn_list_cols[-1]:
                        fn_list_cols.pop()
                base_col = fn_list_cols[-1] if fn_list_cols else 0
                code_indent = base_col + 4
                if in_indented_code:
                    if inner_indent >= code_indent:
                        i += 1
                        continue
                    in_indented_code = False
                if prev_blank and inner_indent >= code_indent:
                    in_indented_code = True
                    i += 1
                    continue
                content_base_col = base_col
                content_indent = inner_indent
                content_stripped = inner_exp.lstrip(" ")
                if m_li_peek and inner_indent <= base_col + 3:
                    c_col = len(m_li_peek.group(0))
                    if not fn_list_cols or c_col > fn_list_cols[-1]:
                        fn_list_cols.append(c_col)
                    else:
                        fn_list_cols[-1] = c_col
                    content_base_col = c_col
                    after_li = inner_exp[c_col:]
                    content_indent = c_col + (len(after_li) - len(after_li.lstrip(" ")))
                    content_stripped = after_li.lstrip(" ")
                if content_indent <= content_base_col + 3:
                    m_f = re.match(r"^(`{3,}|~{3,})(.*)$", content_stripped)
                    if m_f and not (m_f.group(1)[0] == "`" and "`" in m_f.group(2)):
                        in_fence = True
                        fence_min_col = content_base_col
                        fence_ch = m_f.group(1)[0]
                        fence_len = len(m_f.group(1))
                        prev_blank = False
                        i += 1
                        continue
                cleaned_inner, in_html_comment, _ = _strip_inline_html_comments_on_line(inner_exp)
                stripped_inner = cleaned_inner.strip()
                if stripped_inner:
                    parts.append(stripped_inner)
                    prev_blank = False
                i += 1
                continue
            if not nxt.strip():
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if (
                    j < len(lines)
                    and not re.match(r"^[ ]{0,3}\[\^([^\]]+)\]:", lines[j])
                    and re.match(r"^(?:[ ]{4,}|\t)\S", lines[j])
                ):
                    prev_blank = True
                    i = j
                    continue
            break
        footnotes[fn_id] = " ".join(parts).strip()
    return "\n".join(cleaned), footnotes


_HTML_ATTRS_PAT = r"""(?:[ \t\r\n]+[A-Za-z_:][A-Za-z0-9_.:-]*(?:[ \t\r\n]*=[ \t\r\n]*(?:"[^"]*"|'[^']*'|[^\s"'=<>`]+))?)*[ \t\r\n]*"""
_HTML_CODE_TAG_RE = re.compile(
    rf"(?<!\\)<(pre|code|script|style)\b{_HTML_ATTRS_PAT}/?>.*?</\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_HTML_INLINE_TAG_RE = re.compile(
    rf"(?<!\\)<(em|i|strong|b|u|span|cite|small|mark|ins|sub|sup|abbr|q)\b{_HTML_ATTRS_PAT}/?>"
    r"((?:(?!</?\1\b).)*?)</\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_HTML_GENERIC_TAG_RE = re.compile(
    rf"(?<!\\)(?:<[A-Za-z][A-Za-z0-9-]*{_HTML_ATTRS_PAT}/?>|</[A-Za-z][A-Za-z0-9-]*[ \t\r\n]*>)"
)


def _strip_markdown_inline_formatting(text: str, *, strip_html_tags: bool = False) -> str:
    """Unwrap Markdown emphasis (**x**, *x*, __x__, _x_) and inline HTML formatting while dropping <code>/<pre>."""
    out = _HTML_CODE_TAG_RE.sub(lambda m: "\n" * m.group(0).count("\n") or " ", text)
    out = re.sub(r"(?<!\\)<br\s*/?>", " ", out, flags=re.IGNORECASE)
    for _ in range(3):
        out = _HTML_INLINE_TAG_RE.sub(r"\2", out)
    if strip_html_tags:
        out = _HTML_GENERIC_TAG_RE.sub(" ", out)
    for _ in range(3):
        out = re.sub(r"(?<!\\)\*\*(\S(?:[^*\n]*?\S)?)(?<!\\)\*\*", r"\1", out)
        out = re.sub(r"(?<!\\)(?<!\w)__(\S(?:[^_\n]*?\S)?)(?<!\\)__(?!\w)", r"\1", out)
        out = re.sub(r"(?<!\\)(?<!\*)\*(\S(?:[^*\n]*?\S)?)(?<!\\)\*(?!\*)", r"\1", out)
        out = re.sub(r"(?<!\\)(?<!\w)_(\S(?:[^_\n]*?\S)?)(?<!\\)_(?!\w)", r"\1", out)
    return out


def _norm_md_link_key(key: str) -> str:
    """Normalize a Markdown link reference label per CommonMark (trim, collapse spaces/tabs, casefold)."""
    return re.sub(r"\s+", " ", key.strip()).casefold()


_MD_LINK_TITLE_PAT = r"""(?:"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\((?:\\.|[^()\\\n])*\))"""


def _scan_md_inline_dest_and_title(text: str, open_paren_pos: int) -> tuple[str, int] | None:
    """Scan CommonMark inline `(dest "title")` with arbitrary balanced parens in bare destinations."""
    n = len(text)
    if open_paren_pos >= n or text[open_paren_pos] != "(":
        return None
    pos = open_paren_pos + 1
    while pos < n and text[pos] in " \t":
        pos += 1
    if pos >= n:
        return None
    if text[pos] == "<":
        pos += 1
        dest_start = pos
        while pos < n and text[pos] != ">":
            if text[pos] == "\\" and pos + 1 < n:
                pos += 2
                continue
            if text[pos] in "<\n":
                return None
            pos += 1
        if pos >= n or text[pos] != ">":
            return None
        dest = text[dest_start:pos]
        pos += 1
    else:
        dest_start = pos
        paren_depth = 0
        while pos < n:
            ch = text[pos]
            if ch == "\\" and pos + 1 < n:
                pos += 2
                continue
            if ch in " \t\r\n":
                break
            if ch == "(":
                paren_depth += 1
            elif ch == ")":
                if paren_depth == 0:
                    break
                paren_depth -= 1
            pos += 1
        if paren_depth != 0 or pos == dest_start:
            return None
        dest = text[dest_start:pos]
    ws_start = pos
    while pos < n and text[pos] in " \t":
        pos += 1
    had_ws = pos > ws_start
    if pos < n and text[pos] == ")":
        return dest, pos + 1
    if not had_ws or pos >= n:
        return None
    q = text[pos]
    if q in {'"', "'"}:
        pos += 1
        while pos < n and text[pos] != q:
            if text[pos] == "\\" and pos + 1 < n:
                pos += 2
                continue
            if text[pos] == "\n":
                return None
            pos += 1
        if pos >= n or text[pos] != q:
            return None
        pos += 1
    elif q == "(":
        pos += 1
        while pos < n and text[pos] != ")":
            if text[pos] == "\\" and pos + 1 < n:
                pos += 2
                continue
            if text[pos] in "(\n":
                return None
            pos += 1
        if pos >= n or text[pos] != ")":
            return None
        pos += 1
    else:
        return None
    while pos < n and text[pos] in " \t":
        pos += 1
    if pos < n and text[pos] == ")":
        return dest, pos + 1
    return None


def _strip_markdown_link_defs(raw: str) -> tuple[str, dict[str, str]]:
    """Extract Markdown [id]: url link definitions separately while preserving paragraph breaks."""
    cleaned: list[str] = []
    link_defs: dict[str, str] = {}
    link_def_re = re.compile(
        rf"^[ ]{{0,3}}\[(?!\^)([^\]\n]+)\]:[ \t]*(?:<([^>\n]+)>|([^\s<>]*(?:[./:#@?]|mailto:)[^\s<>]*))"
        rf"(?:[ \t]+{_MD_LINK_TITLE_PAT})?[ \t]*$",
        re.IGNORECASE,
    )
    for line in raw.splitlines():
        m_def = link_def_re.match(line)
        if m_def:
            dest = (m_def.group(2) or m_def.group(3) or "").strip()
            link_defs.setdefault(_norm_md_link_key(m_def.group(1)), dest)
            cleaned.append("")
        else:
            cleaned.append(line)
    return "\n".join(cleaned), link_defs


def _unwrap_markdown_links(
    line: str,
    *,
    link_defs: dict[str, str] | None = None,
    preserve_urls_at_end: bool = False,
) -> str:
    """Convert Markdown links/images to visible text while optionally keeping DOI/URL destinations in References."""
    img_parts: list[str] = []
    cur = 0
    for m in re.finditer(r"!\[((?:\[[^\]\n]+\]|[^\]\n])*)\]\(", line):
        if m.start() < cur:
            continue
        parsed = _scan_md_inline_dest_and_title(line, m.end() - 1)
        if parsed is None:
            continue
        img_parts.append(line[cur:m.start()])
        cur = parsed[1]
    img_parts.append(line[cur:])
    out = "".join(img_parts)
    preserved: list[str] = []

    lnk_parts: list[str] = []
    cur = 0
    for m in re.finditer(r"(?<!\!)\[(?!\^)((?:\[[^\]\n]+\]|[^\]\n])+)\]\(", out):
        if m.start() < cur:
            continue
        parsed = _scan_md_inline_dest_and_title(out, m.end() - 1)
        if parsed is None:
            continue
        label = m.group(1)
        dest = parsed[0]
        if preserve_urls_at_end and DOI_OR_URL_RE.search(dest) and not DOI_OR_URL_RE.search(label):
            if dest not in preserved:
                preserved.append(dest)
        lnk_parts.append(out[cur:m.start()])
        lnk_parts.append(label)
        cur = parsed[1]
    lnk_parts.append(out[cur:])
    out = "".join(lnk_parts)
    if link_defs:
        def _repl_ref_img(match: re.Match[str]) -> str:
            ref_key = _norm_md_link_key(match.group(2) or match.group(1))
            return "" if ref_key in link_defs else match.group(0)

        out = re.sub(r"!\[([^\]\n]*)\]\[([^\]\n]*)\]", _repl_ref_img, out)

        def _repl_ref_link(match: re.Match[str]) -> str:
            label = match.group(1)
            ref_key = _norm_md_link_key(match.group(2) or label)
            dest = link_defs.get(ref_key)
            if dest is None:
                return match.group(0)
            if preserve_urls_at_end and DOI_OR_URL_RE.search(dest) and not DOI_OR_URL_RE.search(label):
                if dest not in preserved:
                    preserved.append(dest)
            return label

        out = re.sub(
            r"(?<!\!)\[(?!\^)((?:\[[^\]\n]+\]|[^\]\n])+)\]\[([^\]\n]*)\]",
            _repl_ref_link,
            out,
        )

        def _repl_shortcut_img(match: re.Match[str]) -> str:
            ref_key = _norm_md_link_key(match.group(1))
            return "" if ref_key in link_defs else match.group(0)

        out = re.sub(r"!\[([^\]\n]+)\](?!\[|\()", _repl_shortcut_img, out)

        def _repl_shortcut_link(match: re.Match[str]) -> str:
            label = match.group(1)
            ref_key = _norm_md_link_key(label)
            dest = link_defs.get(ref_key)
            if dest is None:
                return match.group(0)
            if preserve_urls_at_end and DOI_OR_URL_RE.search(dest) and not DOI_OR_URL_RE.search(label):
                if dest not in preserved:
                    preserved.append(dest)
            if NUMERIC_BRACKET_RE.fullmatch(match.group(0)):
                return match.group(0)
            before = out[:match.start()]
            after = out[match.end():]
            prev_word_m = re.search(r"([A-Z\u00C0-\u024F][A-Za-z\u00C0-\u024F'’.-]*)\s+$", before)
            if (
                prev_word_m
                and prev_word_m.group(1).lower() not in (NON_AUTHOR_WORDS | LEADING_CONNECTOR_WORDS)
                and re.fullmatch(r"[A-Za-z0-9&.-]{2,20}", label)
                and sum(ch.isupper() for ch in label) >= 2
                and re.match(
                    rf"^(?:\.?\s*[（(]?\s*(?:{YEAR_DIGITS}|{ND_YEAR_PAT})|\s*[,，]\s*(?:{YEAR_DIGITS}|{ND_YEAR_PAT}))",
                    after,
                    re.IGNORECASE,
                )
            ):
                return match.group(0)
            return label

        out = re.sub(
            r"(?<![!\]])\[(?!\^)([^\]\n]+)\](?!\[|\()",
            _repl_shortcut_link,
            out,
        )

    def _repl_html_link(match: re.Match[str]) -> str:
        attrs = match.group(1)
        inner = match.group(2)
        m_href = re.search(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", attrs, re.IGNORECASE)
        href = html.unescape((m_href.group(1) or m_href.group(2) or m_href.group(3) or "") if m_href else "").strip()
        if preserve_urls_at_end and href and DOI_OR_URL_RE.search(href) and not DOI_OR_URL_RE.search(inner):
            if href not in preserved:
                preserved.append(href)
        return inner

    out = re.sub(rf"(?<!\\)<a\b({_HTML_ATTRS_PAT})/?>(.*?)</a>", _repl_html_link, out, flags=re.IGNORECASE | re.DOTALL)
    if preserved:
        out = f"{out.rstrip()} {' '.join(preserved)}".strip()
    return out


def _starts_markdown_ref_entry(
    line: str,
    prev_text: str = "",
    *,
    require_entry_cue: bool = False,
) -> bool:
    """Return True only when a line within References begins a new entry rather than wrapping a title/venue."""
    _particle_pfx = (
        r"(?:(?:al|ap|ben|bin|da|de|del|della|den|der|des|di|dos|du|el|ibn|la|le|ten|ter|van|von|zu|zum|zur)\s+){0,2}"
    )
    if re.match(
        rf"^(?:{_particle_pfx}[A-Z\u00C0-\u024F\u4e00-\u9fff][^,()]{{0,48}},\s*(?:[A-Z]\.|&|and\b)|[\u4e00-\u9fff]{{2,5}}(?:\s*[,，、等]|\s*[（(]))",
        line,
    ):
        return True
    if re.match(
        rf"^{_particle_pfx}[A-Z\u00C0-\u024F][A-Za-z\u00C0-\u024F0-9.&'’ -]{{1,70}}\.\s+{YEAR_DIGITS}[a-z]?\.\s+\S",
        line,
    ):
        return True
    if re.match(
        rf"^{_particle_pfx}[A-Z\u00C0-\u024F][A-Za-z\u00C0-\u024F'’.-]{{1,35}}\s+(?:[A-Z]\.?|[A-Z]{{2}}\.?)\b.*?\(\s*(?:{YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT})\s*\)",
        line,
    ):
        return True
    m_yr = YEAR_PAREN_RE.search(line)
    if not m_yr:
        return False
    prefix = line[:m_yr.start()].strip()
    if not prefix or ":" in prefix:
        return False
    prefix_clean = re.sub(r"\s*\[[^\]]+\]", "", prefix).rstrip(". ").strip()
    if not prefix_clean:
        return False
    if re.match(r"^\s*[:;]\s*\d+", line[m_yr.end():]):
        return False
    if not prefix.endswith(".") and re.search(r"\b\d{1,3}\s*$", prefix_clean):
        return False
    if re.match(r"^(?:A|An|On|In|Toward|Towards)\s+", prefix_clean) and not ORG_NOUN_RE.search(prefix_clean):
        return False
    has_entry_cue = (
        prefix.endswith(".")
        or bool(re.search(r"\[[A-Za-z0-9&.-]{2,20}\]", prefix))
        or bool(ORG_NOUN_RE.search(prefix_clean))
        or (prefix_clean.isupper() and len(prefix_clean) >= 2)
    )
    prev_is_year_stub = bool(
        prev_text
        and re.search(
            rf"(?:[（(]\s*(?:{YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT})\s*[)）]|[.,]\s*{YEAR_DIGITS}[a-z]?)\.?\s*$",
            prev_text,
        )
    )
    prev_incomplete = prev_is_year_stub or bool(prev_text and not re.search(r"[.!?。！？\])”\"']$", prev_text))
    if (require_entry_cue or prev_incomplete) and not has_entry_cue:
        return False
    allowed_conn = {"of", "for", "the", "and", "in", "on", "to", "et"} | SURNAME_PARTICLES
    for tok in prefix_clean.split():
        core = tok.strip(".,&'’()-")
        if not core or core.isdigit() or re.fullmatch(rf"{YEAR_DIGITS}", core):
            continue
        if core[0].isupper() or re.search(r"[\u4e00-\u9fff]", core) or core.lower() in allowed_conn:
            continue
        return False
    return True


_BLANK_LINE_RE = re.compile(r"\n[ \t]*\n")
_MD_ESCAPE_OR_ENTITY_RE = re.compile(
    r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])"
    r"|(&(?:#\d+|#x[0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]+);)"
)


def _unescape_markdown_text(text: str) -> str:
    """Decode Markdown ASCII-punctuation escapes and HTML character references without double-unescaping."""
    def _repl(match: re.Match[str]) -> str:
        if match.group(1) is not None:
            return match.group(1)
        return html.unescape(match.group(2))

    return _MD_ESCAPE_OR_ENTITY_RE.sub(_repl, text).replace("\u00a0", " ").strip()


def _strip_bq_markers(exp: str, max_depth: int | None = None) -> tuple[int, str]:
    """Strip leading CommonMark '>' blockquote prefixes (optionally capped) and return (depth, rest)."""
    depth = 0
    rest = exp
    while max_depth is None or depth < max_depth:
        m = re.match(r"^[ ]{0,3}>[ ]?", rest)
        if not m:
            break
        depth += 1
        rest = rest[m.end():]
    return depth, rest


def _is_md_block_boundary_line(rest: str, *, in_list: bool = False) -> bool:
    """Return True when rest (after '>' blockquote prefixes) is blank or begins a block per CommonMark."""
    if not rest.strip():
        return True
    ol_pat = r"[ ]*\d{1,9}[.)]\s+\S" if in_list else r"[ ]{0,3}1[.)]\s+\S"
    ul_pat = r"[ ]*[-*•+]\s+\S" if in_list else r"[ ]{0,3}[-*•+]\s+\S"
    return bool(
        re.match(
            rf"^(?:"
            rf"[ ]{{0,3}}#{{1,6}}(?:\s|$)"
            rf"|[ ]{{0,3}}(?:={{2,}}|-{{2,}}|(?:[-*_][ \t]*){{3,}})[ \t]*$"
            rf"|[ ]{{0,3}}(?:`{{3,}}|~{{3,}})"
            rf"|{ol_pat}"
            rf"|{ul_pat}"
            rf"|[ ]{{0,3}}\[\^[^\]]+\]:"
            rf"|[ ]*\|.*\|"
            rf")",
            rest,
        )
    )


def _md_lines_in_list_context(text: str) -> tuple[list[int], list[bool]]:
    """Return per-line start offsets and whether each line resides inside an active Markdown list."""
    starts: list[int] = []
    in_list_flags: list[bool] = []
    list_cols: list[tuple[int, int]] = []
    prev_blank = True
    offset = 0
    for raw_ln in text.splitlines(keepends=True):
        starts.append(offset)
        offset += len(raw_ln)
        ln = raw_ln.rstrip("\r\n")
        exp = ln.expandtabs(4)
        bq_depth, rest = _strip_bq_markers(exp)
        if not rest.strip():
            in_list_flags.append(bool(list_cols and list_cols[-1][0] == bq_depth))
            prev_blank = True
            continue
        indent = len(rest) - len(rest.lstrip(" "))
        stripped = rest.lstrip(" ")
        m_li_peek = re.match(r"^([ ]*)(?:[-*•+]\s+|\d{1,9}[.)]\s+)", rest)
        if (
            m_li_peek
            or prev_blank
            or stripped.startswith(("|", ">"))
            or re.match(r"^#{1,6}(?:\s|$)", stripped)
            or bq_depth < (list_cols[-1][0] if list_cols else 0)
        ):
            while list_cols and (
                bq_depth < list_cols[-1][0] or (bq_depth == list_cols[-1][0] and indent < list_cols[-1][1])
            ):
                list_cols.pop()
        cur_in_list = bool(list_cols and list_cols[-1][0] == bq_depth)
        base_col = list_cols[-1][1] if cur_in_list else 0
        if indent <= base_col + 3 and re.match(r"^#{1,6}(?:\s|$)", stripped):
            in_list_flags.append(cur_in_list)
            prev_blank = True
            continue
        m_li: re.Match[str] | None = None
        if indent <= base_col + 3:
            li_pat = r"^([ ]*)(?:[-*•+]\s+|\d{1,9}[.)]\s+)" if (prev_blank or cur_in_list) else r"^([ ]*)(?:[-*•+]\s+\S|1[.)]\s+\S)"
            m_li = re.match(li_pat, rest)
        if m_li:
            c_col = len(m_li.group(0)) if m_li.group(0)[-1].isspace() else len(re.match(r"^([ ]*)(?:[-*•+]\s+|\d{1,9}[.)]\s+)", rest).group(0))  # type: ignore[union-attr]
            if not list_cols or bq_depth > list_cols[-1][0] or c_col > list_cols[-1][1]:
                list_cols.append((bq_depth, c_col))
            else:
                list_cols[-1] = (bq_depth, c_col)
        in_list_flags.append(bool(list_cols and list_cols[-1][0] == bq_depth))
        prev_blank = False
    return starts, in_list_flags


def _strip_markdown_code_spans(text: str, *, strip_html_comments: bool = False, is_md: bool = True) -> str:
    """Strip CommonMark inline code spans (and optionally HTML comments) without crossing block boundaries."""
    out: list[str] = []
    n_len = len(text)
    line_starts: list[int] | None = None
    in_list_flags: list[bool] | None = None
    if is_md and "`" in text:
        line_starts, in_list_flags = _md_lines_in_list_context(text)
    i = 0
    while i < n_len:
        tick = text.find("`", i)
        comm = text.find("<!--", i) if strip_html_comments else -1
        if tick == -1 and comm == -1:
            out.append(text[i:])
            break
        if comm != -1 and (tick == -1 or comm < tick):
            bs = 0
            k = comm - 1
            while k >= 0 and text[k] == "\\":
                bs += 1
                k -= 1
            if bs % 2 == 1:
                out.append(text[i:comm + 4])
                i = comm + 4
                continue
            end_comm = text.find("-->", comm + 4)
            if end_comm == -1:
                out.append(text[i:comm])
                break
            out.append(text[i:comm])
            nl_count = text.count("\n", comm + 4, end_comm)
            if nl_count:
                out.append("\n" * nl_count)
            i = end_comm + 3
            continue
        bs = 0
        k = tick - 1
        while k >= 0 and text[k] == "\\":
            bs += 1
            k -= 1
        if bs % 2 == 1:
            out.append(text[i:tick + 1])
            i = tick + 1
            continue
        run_end = tick + 1
        while run_end < n_len and text[run_end] == "`":
            run_end += 1
        tick_len = run_end - tick
        nl = text.find("\n", run_end)
        if nl == -1:
            para_end = n_len
        else:
            line_start = text.rfind("\n", 0, tick) + 1
            if is_md:
                start_bq, start_rest = _strip_bq_markers(text[line_start:nl].expandtabs(4))
                ctx_in_list = False
                if line_starts and in_list_flags:
                    li_idx = max(0, bisect.bisect_right(line_starts, line_start) - 1)
                    ctx_in_list = in_list_flags[li_idx]
                open_in_list = ctx_in_list or bool(re.match(r"^[ ]*(?:[-*•+]\s+|\d{1,9}[.)]\s+)", start_rest))
            else:
                start_bq, open_in_list = 0, False
            para_end = n_len
            pos = nl + 1
            while pos < n_len:
                nxt_nl = text.find("\n", pos)
                line_end = n_len if nxt_nl == -1 else nxt_nl
                cur_line = text[pos:line_end]
                if is_md:
                    bq_k, rest_k = _strip_bq_markers(cur_line.expandtabs(4))
                    if (
                        bq_k > start_bq
                        or (bq_k < start_bq and not rest_k.strip())
                        or _is_md_block_boundary_line(rest_k, in_list=open_in_list)
                    ):
                        para_end = pos - 1
                        break
                elif not cur_line.strip():
                    para_end = pos - 1
                    break
                if nxt_nl == -1:
                    break
                pos = nxt_nl + 1
        j = run_end
        close_end = -1
        while j < para_end:
            nxt = text.find("`", j, para_end)
            if nxt == -1:
                break
            c_end = nxt + 1
            while c_end < para_end and text[c_end] == "`":
                c_end += 1
            if (c_end - nxt) == tick_len:
                close_end = c_end
                break
            j = c_end
        if close_end == -1:
            out.append(text[i:run_end])
            i = run_end
            continue
        out.append(text[i:tick])
        nl_count = text.count("\n", run_end, close_end - tick_len)
        out.append((" " + ("\n" * nl_count) + " ") if nl_count else " ")
        i = close_end
    return "".join(out)


def _find_matching_tick_in_paragraph(
    lines: list[str],
    start_idx: int,
    tick_len: int,
    *,
    is_md: bool = True,
    in_list: bool = False,
) -> tuple[int, int] | None:
    """Find closing backtick run of exact tick_len on a later line before a CommonMark block boundary."""
    if is_md:
        start_bq, start_rest = _strip_bq_markers(lines[start_idx].expandtabs(4))
        effective_in_list = in_list or bool(re.match(r"^[ ]*(?:[-*•+]\s+|\d{1,9}[.)]\s+)", start_rest))
    else:
        start_bq, effective_in_list = 0, False
    for k in range(start_idx + 1, len(lines)):
        raw_k = lines[k]
        if is_md:
            bq_k, rest_k = _strip_bq_markers(raw_k.expandtabs(4))
            if (
                bq_k > start_bq
                or (bq_k < start_bq and not rest_k.strip())
                or _is_md_block_boundary_line(rest_k, in_list=effective_in_list)
            ):
                return None
        elif not raw_k.strip():
            return None
        j = 0
        n_k = len(raw_k)
        while j < n_k:
            nxt = raw_k.find("`", j)
            if nxt == -1:
                break
            c_end = nxt + 1
            while c_end < n_k and raw_k[c_end] == "`":
                c_end += 1
            if (c_end - nxt) == tick_len:
                return k, c_end
            j = c_end
    return None


def _strip_inline_html_comments_on_line(
    line: str,
    *,
    lines: list[str] | None = None,
    line_idx: int = -1,
    start_pos: int = 0,
    is_md: bool = True,
    in_list: bool = False,
) -> tuple[str, bool, tuple[int, int] | None]:
    """Strip HTML comments outside single- or multi-line code spans; return (cleaned, unclosed_comment, span_end)."""
    out: list[str] = [line[:start_pos]] if start_pos > 0 else []
    n_len = len(line)
    i = start_pos
    while i < n_len:
        tick = line.find("`", i)
        comm = line.find("<!--", i)
        if tick == -1 and comm == -1:
            out.append(line[i:])
            break
        first_special = comm if (comm != -1 and (tick == -1 or comm < tick)) else tick
        lt = line.find("<", i, first_special)
        if lt != -1:
            skipped_tag = False
            scan = lt
            while scan < first_special:
                m_tag = _HTML_GENERIC_TAG_RE.search(line, scan)
                if not m_tag or m_tag.start() >= first_special:
                    break
                if m_tag.end() > first_special:
                    out.append(line[i:m_tag.end()])
                    i = m_tag.end()
                    skipped_tag = True
                    break
                scan = m_tag.end()
            if skipped_tag:
                continue
        if comm != -1 and (tick == -1 or comm < tick):
            bs = 0
            k = comm - 1
            while k >= 0 and line[k] == "\\":
                bs += 1
                k -= 1
            if bs % 2 == 1:
                out.append(line[i:comm + 4])
                i = comm + 4
                continue
            end_c = line.find("-->", comm + 4)
            if end_c == -1:
                out.append(line[i:comm])
                return "".join(out), True, None
            out.append(line[i:comm])
            i = end_c + 3
            continue
        bs = 0
        k = tick - 1
        while k >= 0 and line[k] == "\\":
            bs += 1
            k -= 1
        if bs % 2 == 1:
            out.append(line[i:tick + 1])
            i = tick + 1
            continue
        run_end = tick + 1
        while run_end < n_len and line[run_end] == "`":
            run_end += 1
        tick_len = run_end - tick
        j = run_end
        close_end = -1
        while j < n_len:
            nxt = line.find("`", j)
            if nxt == -1:
                break
            c_end = nxt + 1
            while c_end < n_len and line[c_end] == "`":
                c_end += 1
            if (c_end - nxt) == tick_len:
                close_end = c_end
                break
            j = c_end
        if close_end == -1:
            if lines is not None and line_idx >= 0:
                span_end = _find_matching_tick_in_paragraph(
                    lines, line_idx, tick_len, is_md=is_md, in_list=in_list
                )
                if span_end is not None:
                    out.append(line[i:])
                    return "".join(out), False, span_end
            out.append(line[i:run_end])
            i = run_end
            continue
        out.append(line[i:close_end])
        i = close_end
    return "".join(out), False, None


def _strip_markdown_blocks(raw: str, *, is_md: bool) -> str:
    """Strip HTML comments, script/style blocks, indented code, and container/top-level fences cleanly."""
    lines = raw.splitlines()
    out: list[str] = []
    in_html_comment = False
    comment_bq = 0
    comment_min_col = 0
    comment_is_block = False
    in_raw_html_tag = ""
    html_bq = 0
    html_min_col = 0
    code_span_end: tuple[int, int] | None = None
    in_fence = False
    fence_bq = 0
    fence_min_col = 0
    fence_ch = ""
    fence_len = 0
    in_indented_code = False
    in_footnote = False
    in_refs = False
    prev_blank = True
    setext_underline_idx = -1
    list_cols: list[tuple[int, int]] = []

    for idx, line in enumerate(lines):
        if is_md:
            if in_footnote:
                if re.match(r"^[ ]{0,3}\[\^([^\]]+)\]:", line) or re.match(r"^(?:[ ]{2,}|\t)\S", line):
                    out.append(line)
                    continue
                if not line.strip():
                    j = idx + 1
                    while j < len(lines) and not lines[j].strip():
                        j += 1
                    if (
                        j < len(lines)
                        and not re.match(r"^[ ]{0,3}\[\^([^\]]+)\]:", lines[j])
                        and re.match(r"^(?:[ ]{4,}|\t)\S", lines[j])
                    ):
                        out.append(line)
                        continue
                in_footnote = False
            if (
                not in_html_comment
                and not in_raw_html_tag
                and code_span_end is None
                and not in_fence
                and not in_indented_code
                and re.match(r"^[ ]{0,3}\[\^([^\]]+)\]:", line)
            ):
                in_footnote = True
                list_cols.clear()
                prev_blank = False
                out.append(line)
                continue

        if code_span_end is not None:
            if idx < code_span_end[0]:
                out.append(line)
                prev_blank = False
                continue
            scan_start = code_span_end[1]
            code_span_end = None
            cleaned_line, opened, code_span_end = _strip_inline_html_comments_on_line(
                line,
                lines=lines,
                line_idx=idx,
                start_pos=scan_start,
                is_md=is_md,
                in_list=bool(list_cols),
            )
            in_html_comment = opened
            if opened:
                bq_tmp, _ = _strip_bq_markers(line.expandtabs(4)) if is_md else (0, line)
                comment_bq = bq_tmp
                comment_min_col = 0
                comment_is_block = False
            out.append(cleaned_line)
            prev_blank = not bool(cleaned_line.strip())
            continue

        exp = line.expandtabs(4)
        bq_depth, rest = _strip_bq_markers(exp) if is_md else (0, exp)
        rest_indent = len(rest) - len(rest.lstrip(" "))

        if in_html_comment:
            is_boundary = _is_md_block_boundary_line(rest, in_list=bool(list_cols))
            bq_exited = comment_bq > 0 and bq_depth < comment_bq and (comment_is_block or is_boundary)
            list_exited = (
                comment_min_col > 0
                and bool(rest.strip())
                and rest_indent < comment_min_col
                and (comment_is_block or is_boundary)
            )
            if bq_exited or list_exited:
                in_html_comment = False
                comment_bq = 0
                comment_min_col = 0
                comment_is_block = False
            else:
                end_c = rest.find("-->")
                if end_c == -1:
                    out.append("")
                    continue
                in_html_comment = False
                comment_bq = 0
                comment_min_col = 0
                comment_is_block = False
                after = rest[end_c + 3:]
                if not after.strip():
                    out.append("")
                    prev_blank = True
                    continue
                cleaned_after, opened, code_span_end = _strip_inline_html_comments_on_line(
                    after, lines=lines, line_idx=idx, is_md=is_md, in_list=bool(list_cols)
                )
                in_html_comment = opened
                if opened:
                    comment_bq = bq_depth
                    comment_min_col = 0
                    comment_is_block = False
                out.append(cleaned_after)
                prev_blank = not bool(cleaned_after.strip())
                continue

        if in_raw_html_tag:
            if (html_bq > 0 and bq_depth < html_bq) or (
                rest.strip() and html_min_col > 0 and rest_indent < html_min_col
            ):
                in_raw_html_tag = ""
                html_bq = 0
                html_min_col = 0
            else:
                m_end = re.search(rf"</{in_raw_html_tag}\s*>", rest, re.IGNORECASE)
                if not m_end:
                    out.append("")
                    continue
                in_raw_html_tag = ""
                html_bq = 0
                html_min_col = 0
                after = rest[m_end.end():]
                if not after.strip():
                    out.append("")
                    prev_blank = True
                    continue
                cleaned_after, opened, code_span_end = _strip_inline_html_comments_on_line(
                    after, lines=lines, line_idx=idx, is_md=is_md, in_list=bool(list_cols)
                )
                in_html_comment = opened
                if opened:
                    comment_bq = bq_depth
                    comment_min_col = 0
                    comment_is_block = False
                out.append(cleaned_after)
                prev_blank = not bool(cleaned_after.strip())
                continue

        if not rest.strip():
            if in_fence and fence_bq > 0 and bq_depth < fence_bq:
                in_fence = False
                prev_blank = True
            elif not in_fence:
                prev_blank = True
            out.append("")
            continue

        indent = len(rest) - len(rest.lstrip(" "))
        stripped = rest.lstrip(" ")

        if in_fence:
            if (fence_bq > 0 and bq_depth < fence_bq) or (fence_min_col > 0 and indent < fence_min_col):
                in_fence = False
            else:
                inner_exp = _strip_bq_markers(exp, max_depth=fence_bq)[1] if fence_bq > 0 else exp
                inner_ind = len(inner_exp) - len(inner_exp.lstrip(" "))
                if inner_ind <= fence_min_col + 3 and re.match(
                    rf"^{re.escape(fence_ch)}{{{fence_len},}}[ \t]*$",
                    inner_exp.lstrip(" "),
                ):
                    in_fence = False
                    prev_blank = True
                out.append("")
                continue

        if is_md:
            _is_tb_peek = bool(
                re.fullmatch(r"(?:-(?:[ \t]*-){2,}|\*(?:[ \t]*\*){2,}|_(?:[ \t]*_){2,})", stripped.rstrip())
            )
            m_li_peek = re.match(r"^([ ]*)(?:[-*•+]\s+|\d+[.)]\s+)", rest)
            if (
                m_li_peek
                or prev_blank
                or stripped.startswith(("|", ">"))
                or re.match(r"^#{1,6}(?:\s|$)", stripped)
                or _is_tb_peek
                or bq_depth < (list_cols[-1][0] if list_cols else 0)
            ):
                while list_cols and (
                    bq_depth < list_cols[-1][0] or (bq_depth == list_cols[-1][0] and indent < list_cols[-1][1])
                ):
                    list_cols.pop()
            base_col = list_cols[-1][1] if (list_cols and list_cols[-1][0] == bq_depth) else 0
            is_thematic_break = indent <= base_col + 3 and _is_tb_peek
        else:
            base_col = 0
            is_thematic_break = False

        if is_md and not in_refs:
            code_indent = base_col + 4
            if in_indented_code:
                if indent >= code_indent:
                    out.append("")
                    continue
                in_indented_code = False
            if prev_blank and indent >= code_indent:
                in_indented_code = True
                out.append("")
                continue

        cur_in_list = is_md and bool(list_cols and list_cols[-1][0] == bq_depth)
        m_li: re.Match[str] | None = None
        content_base_col = base_col
        content_indent = indent
        content_stripped = stripped
        if is_md and not in_refs and not is_thematic_break and indent <= base_col + 3 and (prev_blank or cur_in_list or re.match(r"^[ ]*(?:[-*•+]\s+\S|1[.)]\s+\S)", rest)):
            m_li = re.match(r"^([ ]*)(?:[-*•+]\s+|\d{1,9}[.)]\s+)", rest)
            if m_li:
                c_col = len(m_li.group(0))
                if not list_cols or bq_depth > list_cols[-1][0] or c_col > list_cols[-1][1]:
                    list_cols.append((bq_depth, c_col))
                else:
                    list_cols[-1] = (bq_depth, c_col)
                content_base_col = c_col
                after_li = rest[c_col:]
                content_indent = c_col + (len(after_li) - len(after_li.lstrip(" ")))
                content_stripped = after_li.lstrip(" ")

        if content_indent <= content_base_col + 3:
            m_open = re.match(r"^(`{3,}|~{3,})(.*)$", content_stripped)
            if m_open and not (m_open.group(1)[0] == "`" and "`" in m_open.group(2)):
                in_fence = True
                fence_bq = bq_depth
                fence_min_col = content_base_col
                fence_ch = m_open.group(1)[0]
                fence_len = len(m_open.group(1))
                out.append("")
                continue

        if is_md and content_indent <= content_base_col + 3 and re.match(
            r"^<(script|style|pre)(?=[\s>/]|$)", content_stripped, re.IGNORECASE
        ):
            line = _HTML_CODE_TAG_RE.sub(" ", line)
            m_rem = re.search(r"<(script|style|pre)(?=[\s>/]|$)", line, re.IGNORECASE)
            if m_rem:
                in_raw_html_tag = m_rem.group(1).lower()
                html_bq = bq_depth
                html_min_col = content_base_col
                before_raw = line[:m_rem.start()]
                if not before_raw.strip():
                    out.append("")
                    continue
                line = before_raw
            elif not line.strip():
                out.append("")
                prev_blank = True
                continue

        if is_md:
            cleaned_line, opened, code_span_end = _strip_inline_html_comments_on_line(
                line, lines=lines, line_idx=idx, is_md=is_md, in_list=bool(list_cols)
            )
            if opened:
                in_html_comment = True
                comment_bq = bq_depth
                comment_min_col = content_base_col
                comment_is_block = content_stripped.startswith("<!--")
        else:
            cleaned_line = line

        c_strip = cleaned_line.strip()
        c_after_container = (
            (_strip_bq_markers(cleaned_line.expandtabs(4))[1] if is_md else cleaned_line)[content_base_col:].strip()
        )
        is_setext_underline = is_md and idx == setext_underline_idx
        is_atx_here = (
            is_md
            and content_indent <= content_base_col + 3
            and bool(re.match(r"^#{1,6}(?:\s|$)", content_stripped))
            and not content_stripped.startswith("\\#")
        )
        if not is_thematic_break and is_md and content_indent <= content_base_col + 3:
            is_thematic_break = bool(
                re.fullmatch(r"(?:-(?:[ \t]*-){2,}|\*(?:[ \t]*\*){2,}|_(?:[ \t]*_){2,})", content_stripped.rstrip())
            )
        next_is_setext_ul = False
        if is_md and idx + 1 < len(lines):
            next_exp = lines[idx + 1].expandtabs(4)
            next_bq, next_rest = _strip_bq_markers(next_exp)
            next_indent = len(next_rest) - len(next_rest.lstrip(" "))
            if (
                next_bq == bq_depth
                and content_base_col <= next_indent <= content_base_col + 3
                and bool(re.fullmatch(r"(?:={2,}|-{2,})", next_rest.strip()))
            ):
                next_is_setext_ul = True
        is_setext_here = (
            is_md
            and bool(c_after_container)
            and not is_setext_underline
            and not is_atx_here
            and not is_thematic_break
            and next_is_setext_ul
            and not re.match(r"^(?:[-*•+]\s+|\[\d+\]\s+|\||#{1,6}(?:\s|$))", content_stripped)
        )
        if is_setext_here:
            setext_underline_idx = idx + 1
        if bq_depth == 0 and not list_cols and c_strip:
            h_cand = (
                _unescape_markdown_text(_strip_markdown_inline_formatting(c_strip, strip_html_tags=True).strip())
                if is_md
                else c_strip
            )
            if is_md and re.match(r"^#{1,6}\s+\S", h_cand):
                h_cand = re.sub(r"\s+#+$", "", h_cand).strip()
            escaped_md_h = is_md and c_strip.startswith("\\#")
            if REF_HEADING_RE.match(h_cand):
                in_refs = True
                list_cols.clear()
            elif (
                is_setext_here
                or (bool(re.match(r"^#{1,6}\s+\S", h_cand)) and not escaped_md_h)
                or SM_REF_HEADING_RE.match(h_cand)
                or (len(h_cand) <= 90 and POST_REF_BODY_HEADING_RE.match(h_cand))
            ):
                in_refs = False
                list_cols.clear()

        out.append(cleaned_line)
        prev_blank = (not bool(c_strip)) or is_setext_here or is_setext_underline or is_atx_here or is_thematic_break

    return "\n".join(out)


def _extract_text_paragraph_entries_and_footnotes(
    path: Path,
) -> tuple[list[tuple[str, str | None]], dict[str, str]]:
    """Extract logical paragraphs and optional Markdown footnotes from .md/.markdown/.txt."""
    suffix = path.suffix.lower()
    is_md = suffix in {".md", ".markdown"}
    raw = path.read_text(encoding="utf-8-sig")
    raw = re.sub(r"\A---\s*\n.*?\n---\s*(?:\n|$)", "", raw, flags=re.DOTALL)
    raw = _strip_markdown_blocks(raw, is_md=is_md)
    raw = _strip_markdown_code_spans(raw, strip_html_comments=False, is_md=is_md)
    md_footnotes: dict[str, str] = {}
    md_link_defs: dict[str, str] = {}
    if is_md:
        raw = _strip_markdown_inline_formatting(raw)
        raw, md_footnotes = _strip_markdown_footnotes(raw)
        raw, md_link_defs = _strip_markdown_link_defs(raw)
        if md_footnotes:
            md_footnotes = {
                k: _unescape_markdown_text(
                    _strip_markdown_inline_formatting(
                        _unwrap_markdown_links(
                            _strip_markdown_code_spans(v, strip_html_comments=True),
                            link_defs=md_link_defs,
                            preserve_urls_at_end=False,
                        ),
                        strip_html_tags=True,
                    ).strip()
                )
                for k, v in md_footnotes.items()
            }

    is_md = suffix in {".md", ".markdown"}
    blocks: list[str] = []
    current: list[str] = []
    in_refs = False
    prev_ended_block = True
    ref_ol_next: int | None = None
    ref_ol_delim: str | None = None

    def flush() -> None:
        if current:
            text = " ".join(current).strip()
            current.clear()
            if is_md and text:
                text = _unwrap_markdown_links(text, link_defs=md_link_defs, preserve_urls_at_end=in_refs)
                text = _strip_markdown_inline_formatting(text, strip_html_tags=True).strip()
                text = _unescape_markdown_text(text)
            if text:
                blocks.append(text)

    raw_lines = raw.splitlines()
    idx = 0
    while idx < len(raw_lines):
        raw_cur = raw_lines[idx]
        expanded = raw_cur.expandtabs(4)
        indent = len(expanded) - len(expanded.lstrip(" "))
        line = raw_cur.strip()
        if is_md and re.match(r"^#{1,6}\s+\S", line):
            line = re.sub(r"\s+#+$", "", line).strip()
        idx += 1
        if not line:
            flush()
            prev_ended_block = True
            continue
        line_view = (
            _unescape_markdown_text(
                _strip_markdown_inline_formatting(
                    _unwrap_markdown_links(line, link_defs=md_link_defs, preserve_urls_at_end=in_refs),
                    strip_html_tags=True,
                ).strip()
            )
            if is_md
            else line
        )
        if (
            not current
            and idx < len(raw_lines)
            and re.fullmatch(r"(?:={2,}|-{2,})", raw_lines[idx].strip())
            and not re.match(r"^(?:[-*•+]\s+|\[\d+\]\s+|\||#{1,6}\s)", line_view)
        ):
            idx += 1
            is_ref_head = bool(REF_HEADING_RE.match(line_view))
            flush()
            blocks.append(line_view)
            in_refs = is_ref_head
            prev_ended_block = True
            ref_ol_next = None
            ref_ol_delim = None
            continue
        if is_md and re.fullmatch(r"(?:={3,}|(?:[-*_]\s*){3,})", line):
            flush()
            prev_ended_block = True
            ref_ol_next = None
            ref_ol_delim = None
            continue
        if is_md and not line_view and not re.search(r"[\[\]()]", line):
            continue
        raw_stripped = raw_cur.strip()
        is_ref_head = bool(REF_HEADING_RE.match(line_view))
        escaped_md_heading = is_md and raw_stripped.startswith("\\#")
        is_heading = (
            (bool(re.match(r"^#{1,6}\s+\S", line_view)) and not escaped_md_heading)
            or is_ref_head
            or bool(SM_REF_HEADING_RE.match(line_view))
            or (len(line_view) <= 90 and bool(POST_REF_BODY_HEADING_RE.match(line_view)))
        )
        if is_md and in_refs and not is_heading and indent < 4 and not re.match(r"^\d+\\[.)]", raw_stripped):
            m_ol = re.match(r"^(\d{1,9})([.)])(\s+\S.*)$", line_view)
            if m_ol and (prev_ended_block or ref_ol_next is not None or int(m_ol.group(1)) == 1):
                num_val = int(m_ol.group(1))
                delim = m_ol.group(2)
                if ref_ol_next is None or ref_ol_delim != delim:
                    ref_ol_delim = delim
                    rendered_num = num_val
                    ref_ol_next = num_val + 1
                else:
                    rendered_num = ref_ol_next
                    ref_ol_next += 1
                line_view = f"{rendered_num}{delim}{m_ol.group(3)}"
                line = re.sub(r"^\d{1,9}[.)]", f"{rendered_num}{delim}", line, count=1)
            elif re.match(r"^[-*•+]\s+", line_view) or prev_ended_block:
                ref_ol_next = None
                ref_ol_delim = None
        escaped_md_list = is_md and bool(re.match(r"^(?:\\[-*+\[]|\d+\\[.)])", raw_stripped))
        is_new_list_item = (not escaped_md_list) and bool(re.match(r"^(?:[-*•+]\s+|\[\d+\]\s+|\d+[.)]\s+\S)", line_view))
        is_table_row = line_view.startswith("|")
        if is_heading:
            flush()
            blocks.append(line_view)
            in_refs = is_ref_head
            prev_ended_block = True
            ref_ol_next = None
            ref_ol_delim = None
        elif is_new_list_item or is_table_row:
            flush()
            current.append(line)
            prev_ended_block = False
        elif in_refs and current:
            prev_joined = (
                _unescape_markdown_text(
                    _unwrap_markdown_links(" ".join(current).strip(), link_defs=md_link_defs, preserve_urls_at_end=True)
                )
                if is_md
                else " ".join(current).strip()
            )
            if _starts_markdown_ref_entry(line_view, prev_text=prev_joined) and (
                YEAR_PAREN_RE.search(prev_joined) or YEAR_FALLBACK_RE.search(prev_joined)
            ):
                flush()
            current.append(line)
            prev_ended_block = False
        else:
            current.append(line)
            prev_ended_block = False
    flush()
    return [(blk, None) for blk in blocks], md_footnotes


def extract_document_paragraph_entries(path: Path) -> list[tuple[str, str | None]]:
    """Extract (raw_text, generated_num_label) pairs for citation auditing from .docx, .md, or .txt."""
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return _extract_docx_paragraph_entries(path)

    if suffix in {".md", ".markdown", ".txt"}:
        entries, _ = _extract_text_paragraph_entries_and_footnotes(path)
        return entries

    raise ValueError(f"Unsupported file format for audit_citations.py: {path.suffix}")


def extract_document_paragraphs(path: Path) -> list[str]:
    """Extract logical paragraphs for citation auditing from .docx, .md, or .txt."""
    return [_apply_generated_label(text, lbl) for text, lbl in extract_document_paragraph_entries(path)]


def _split_inline_references_if_needed(lines: list[str]) -> list[str]:
    """Split single-paragraph Markdown reference blocks containing multiple newline-free list entries."""
    out: list[str] = []
    for item in lines:
        cleaned = re.sub(r"^\s*[-*•+]\s+", "", item).strip()
        if cleaned:
            out.append(cleaned)
    return out


def partition_body_and_references(
    paragraphs: list[str],
    *,
    generated_labels: list[str | None] | None = None,
) -> tuple[list[str], list[str], dict[str, Any]]:
    """Split extracted paragraphs into main body text and the active main References list."""
    def _ref_view(p_idx: int, text: str) -> str:
        lbl = generated_labels[p_idx] if generated_labels and p_idx < len(generated_labels) else None
        return _apply_generated_label(text, lbl)

    ref_indices = [idx for idx, p in enumerate(paragraphs) if REF_HEADING_RE.match(p.strip())]
    if not ref_indices:
        return [p for p in paragraphs if p.strip()], [], {
            "found_references": False,
            "body_indices": list(range(len(paragraphs))),
        }

    def _is_under_supplement(idx: int) -> bool:
        for j in range(idx - 1, -1, -1):
            prev = paragraphs[j].strip()
            if not prev:
                continue
            if REF_HEADING_RE.match(prev):
                return False
            if len(prev) <= 90 and SUPPLEMENT_HEADING_RE.match(prev):
                return True
        return False

    def _has_ref_entries(idx: int) -> bool:
        for j, p in enumerate(paragraphs[idx + 1:], start=idx + 1):
            st = p.strip()
            if not st:
                continue
            if (
                REF_HEADING_RE.match(st)
                or SM_REF_HEADING_RE.match(st)
                or (len(st) <= 90 and POST_REF_BODY_HEADING_RE.match(st))
                or re.match(r"^#{1,2}\s+\S", st)
            ):
                break
            st_ref = _ref_view(j, st)
            if NUMERIC_REF_PREFIX_RE.match(st_ref) or YEAR_PAREN_RE.search(st) or YEAR_FALLBACK_RE.search(st):
                return True
        return False

    ranked = sorted(
        ref_indices,
        key=lambda i: (_is_under_supplement(i), not _has_ref_entries(i), i),
    )
    ref_start = ranked[0]
    body_paragraphs = [p for p in paragraphs[:ref_start] if p.strip()]
    body_indices = list(range(ref_start))
    ref_paragraphs: list[str] = []
    pending_si_body: list[str] = []
    pending_si_indices: list[int] = []
    si_level = 0
    mode = "refs"

    for p_idx, p in enumerate(paragraphs[ref_start + 1:], start=ref_start + 1):
        stripped = p.strip()
        if not stripped:
            if mode == "si_body":
                pending_si_indices.append(p_idx)
            elif mode == "post_body":
                body_indices.append(p_idx)
            continue
        is_short = len(stripped) <= 90
        hdr_match = re.match(r"^(#{1,6})\s+\S", stripped)
        hdr_level = len(hdr_match.group(1)) if hdr_match else 0
        is_si_head = is_short and bool(SUPPLEMENT_HEADING_RE.match(stripped))
        is_post_head = (is_short and bool(POST_REF_BODY_HEADING_RE.match(stripped))) or bool(hdr_match and hdr_level <= 2)
        is_plain_non_si_exit = (
            not hdr_match
            and is_short
            and not is_si_head
            and bool(
                re.match(
                    r"^(?:\d+(?:\.\d+)*\.?\s+)?"
                    r"(?:tables?(?:\s+(?:captions?|list|s?\d+))?|figures?(?:\s+(?:captions?|list|s?\d+))?|"
                    r"figure\s+captions?|table\s+captions?|"
                    r"acknowledg(?:e)?ments?|author\s+contributions?|"
                    r"open\s+research|data\s+availability(?:\s+statement)?|funding|conflict(?:s)?\s+of\s+interest|"
                    r"圖表|图表|誌謝|致谢)(?:\s*:\s*[^.。]+|\s*:?)\s*$",
                    stripped,
                    re.IGNORECASE,
                )
            )
        )
        is_sm_or_ref = bool(SM_REF_HEADING_RE.match(stripped) or REF_HEADING_RE.match(stripped))
        if mode == "refs":
            if SM_REF_HEADING_RE.match(stripped):
                mode = "sm_refs"
                continue
            if is_si_head:
                mode = "si_body"
                si_level = hdr_level
                pending_si_body.append(stripped)
                pending_si_indices.append(p_idx)
                continue
            if is_post_head:
                mode = "post_body"
                body_paragraphs.append(stripped)
                body_indices.append(p_idx)
                continue
            ref_paragraphs.append(_ref_view(p_idx, stripped))
        elif mode == "si_body":
            if is_sm_or_ref:
                pending_si_body.clear()
                pending_si_indices.clear()
                si_level = 0
                mode = "sm_refs"
            elif (
                (hdr_match and si_level > 0 and hdr_level <= si_level and not is_si_head)
                or is_plain_non_si_exit
            ):
                body_paragraphs.extend(pending_si_body)
                body_indices.extend(pending_si_indices)
                pending_si_body.clear()
                pending_si_indices.clear()
                si_level = 0
                mode = "post_body"
                body_paragraphs.append(stripped)
                body_indices.append(p_idx)
            else:
                if is_si_head and hdr_level > 0 and (si_level == 0 or hdr_level < si_level):
                    si_level = hdr_level
                pending_si_body.append(stripped)
                pending_si_indices.append(p_idx)
        elif mode == "sm_refs":
            if is_si_head:
                mode = "si_body"
                si_level = hdr_level
                pending_si_body.append(stripped)
                pending_si_indices.append(p_idx)
            elif is_post_head and not is_sm_or_ref:
                mode = "post_body"
                body_paragraphs.append(stripped)
                body_indices.append(p_idx)
        else:
            if is_sm_or_ref:
                mode = "sm_refs"
            elif is_si_head:
                mode = "si_body"
                si_level = hdr_level
                pending_si_body.append(stripped)
                pending_si_indices.append(p_idx)
            else:
                body_paragraphs.append(stripped)
                body_indices.append(p_idx)

    if pending_si_body:
        body_paragraphs.extend(pending_si_body)
        body_indices.extend(pending_si_indices)

    ref_paragraphs = _split_inline_references_if_needed(ref_paragraphs)
    return body_paragraphs, ref_paragraphs, {
        "found_references": True,
        "references_heading": paragraphs[ref_start].strip(),
        "body_paragraphs": len(body_paragraphs),
        "body_indices": body_indices,
        "reference_entries": len(ref_paragraphs),
    }


def detect_citation_style(ref_lines: list[str], style: str = "auto") -> str:
    """Detect whether the References list uses numeric ([1] / 1.) or author-year entries."""
    if style in {"author-year", "numeric"}:
        return style
    non_empty = [line for line in ref_lines if line.strip()]
    if not non_empty:
        return "author-year"
    num_hits = sum(1 for line in non_empty if NUMERIC_REF_PREFIX_RE.match(line))
    return "numeric" if (num_hits / len(non_empty)) >= 0.6 else "author-year"


def _expand_numeric_spec(
    spec: str,
    *,
    allow_years: bool,
    max_ref: int = 0,
    ref_nums: set[int] | frozenset[int] | None = None,
    sorted_refs: list[int] | None = None,
) -> list[int]:
    """Expand a validated bracket expression like '1, 3-5' into bounded integer keys."""
    nums: list[int] = []
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        rng = re.fullmatch(r"(\d+)\s*[-–—]\s*(\d+)", token)
        if rng:
            lo, hi = int(rng.group(1)), int(rng.group(2))
            if not allow_years and lo >= 1900 and hi >= 1900:
                continue
            if hi < lo or lo <= 0:
                continue
            if (hi - lo) <= 50:
                nums.extend(range(lo, hi + 1))
                continue
            if ref_nums is not None:
                if sorted_refs is not None:
                    present = [r for r in sorted_refs if lo <= r <= hi]
                else:
                    present = sorted(r for r in ref_nums if lo <= r <= hi)
                nums.extend(present)
                probe = lo
                while probe <= hi and probe in ref_nums:
                    probe += 1
                samples: list[int] = []
                if probe <= hi:
                    samples.append(probe)
                if lo not in ref_nums and lo not in samples:
                    samples.append(lo)
                if max_ref > 0 and lo <= max_ref < hi and (max_ref + 1) not in ref_nums and (max_ref + 1) not in samples:
                    samples.append(max_ref + 1)
                if hi not in ref_nums and hi not in samples:
                    samples.append(hi)
                nums.extend(samples)
                continue
            if max_ref > 0 and lo <= max_ref and (min(hi, max_ref) - lo) <= 50:
                bound_hi = min(hi, max_ref)
                nums.extend(range(lo, bound_hi + 1))
                if hi > max_ref:
                    nums.append(max_ref + 1)
                    if hi != max_ref + 1:
                        nums.append(hi)
            else:
                nums.append(lo)
                if max_ref > 0 and lo <= max_ref < hi and (max_ref + 1) != lo:
                    nums.append(max_ref + 1)
                if hi != lo and hi != (max_ref + 1):
                    nums.append(hi)
        elif token.isdigit():
            val = int(token)
            if not allow_years and 1900 <= val <= 2100:
                continue
            if val <= 0:
                continue
            nums.append(val)
    return nums


def _merge_split_reference_continuations(ref_lines: list[str], *, numeric: bool) -> list[str]:
    """Merge split DOI/URL or wrapped bibliographic continuation paragraphs onto their preceding reference entry."""
    merged: list[str] = []
    for raw in ref_lines:
        st = raw.strip()
        if not st:
            continue
        is_cont_cue = bool(
            re.match(
                r"^(?:https?://|www\.|doi\s*:|urn:|isbn\b|issn\b|arxiv\s*:|pmid\b|pmcid\b|"
                r"available\s+(?:at|from)\b|retrieved\s+(?:from|on)\b|accessed\b)",
                st,
                re.IGNORECASE,
            )
            or re.match(r"^(?:[a-z]|pp?\.\s*\d|vol\.\s*\d|no\.\s*\d|\d+\s*(?:\(\d+\))?\s*[,:]\s*\d|in:\s)", st)
            or (
                len(st) <= 180
                and bool(re.search(r"(?:doi\.org/|10\.\d{4,9}/|\bpp?\.\s*\d+|\b\d+\s*\(\d+\)\s*[,:]\s*\d+)", st, re.IGNORECASE))
            )
        )
        starts_new_entry = bool(
            NUMERIC_REF_PREFIX_RE.match(st)
            or re.search(
                rf"\((?:in\s+press|forthcoming|submitted|under\s+review|to\s+appear|{ND_YEAR_PAT})\)",
                st,
                re.IGNORECASE,
            )
            or re.match(
                r"^(?:(?:al|ap|ben|bin|da|de|del|della|den|der|des|di|dos|du|el|ibn|la|le|ten|ter|van|von|zu|zum|zur)\s+){0,2}"
                r"[A-Z\u00C0-\u024F][^,()]{0,40},\s*[A-Z](?:\.|\b)",
                st,
            )
            or re.match(
                r"^(?:(?:al|ap|ben|bin|da|de|del|della|den|der|des|di|dos|du|el|ibn|la|le|ten|ter|van|von|zu|zum|zur)\s+){0,2}"
                r"[A-Z\u00C0-\u024F][A-Za-z\u00C0-\u024F'’.-]{1,35}\s+(?:[A-Z]\.|[A-Z]{1,2}\.(?:\s|$))",
                st,
            )
            or re.match(r"^[\u4e00-\u9fff]{2,5}(?:\s*[,，、等.．]|\s*[（(])", st)
            or (not numeric and _starts_markdown_ref_entry(st, require_entry_cue=True))
        )
        if merged and is_cont_cue and not starts_new_entry:
            merged[-1] = f"{merged[-1]} {st}"
        else:
            merged.append(st)
    return merged


def audit_numeric_citations(
    body_paragraphs: list[str],
    ref_lines: list[str],
    artifact: str,
    *,
    check_doi: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Reconcile bracketed numeric citations ([1], [2-4]) against numbered References entries."""
    ref_lines = _merge_split_reference_continuations(ref_lines, numeric=True)
    findings: list[dict[str, Any]] = []
    refs_by_num: dict[int, str] = {}
    duplicate_nums: list[int] = []
    unparsed = 0

    for line in ref_lines:
        match = NUMERIC_REF_PREFIX_RE.match(line)
        if not match:
            if line.strip():
                unparsed += 1
            continue
        num = int(match.group(1) or match.group(2))
        if num in refs_by_num:
            duplicate_nums.append(num)
        else:
            refs_by_num[num] = line
        if check_doi and not DOI_OR_URL_RE.search(line):
            findings.append({
                "code": "CIT004",
                "severity": "diagnostic",
                "artifact": artifact,
                "key": f"[{num}]",
                "message": f"Reference [{num}] lacks a DOI or URL identifier",
            })

    for num in sorted(set(duplicate_nums)):
        findings.append({
            "code": "CIT003",
            "severity": "error",
            "artifact": artifact,
            "key": f"[{num}]",
            "message": f"Duplicate numeric reference index [{num}] in References list",
        })

    positive_nums = sorted(n for n in refs_by_num if n >= 1)
    max_ref = positive_nums[-1] if positive_nums else 0
    if positive_nums:
        gap_report_cap = 25
        total_missing = max_ref - len(positive_nums)
        missing_sample: list[int] = []
        prev_num = 0
        for num in positive_nums:
            if num > prev_num + 1:
                for gap in range(prev_num + 1, num):
                    missing_sample.append(gap)
                    if len(missing_sample) >= gap_report_cap:
                        break
            if len(missing_sample) >= gap_report_cap:
                break
            prev_num = num
        for gap in missing_sample:
            findings.append({
                "code": "CIT003",
                "severity": "error",
                "artifact": artifact,
                "key": f"[{gap}]",
                "message": f"Numbering gap in References list: missing entry [{gap}] between 1 and {max_ref}",
            })
        remaining_missing = total_missing - len(missing_sample)
        if remaining_missing > 0:
            findings.append({
                "code": "CIT003",
                "severity": "error",
                "artifact": artifact,
                "key": f"[1-{max_ref}]",
                "message": (
                    f"Numbering gap in References list: {remaining_missing} additional missing "
                    f"entry/entries omitted ({total_missing} total missing between 1 and {max_ref})"
                ),
            })

    allow_years = max_ref >= 1900
    ref_num_set = set(refs_by_num)
    cited_nums: set[int] = set()
    citations_extracted = 0
    for para in body_paragraphs:
        for match in NUMERIC_BRACKET_RE.finditer(para):
            expanded = _expand_numeric_spec(
                match.group(1),
                allow_years=allow_years,
                max_ref=max_ref,
                ref_nums=ref_num_set,
                sorted_refs=positive_nums,
            )
            if expanded:
                citations_extracted += len(expanded)
                cited_nums.update(expanded)

    for num in sorted(cited_nums - set(refs_by_num)):
        findings.append({
            "code": "CIT001",
            "severity": "error",
            "artifact": artifact,
            "key": f"[{num}]",
            "message": f"In-text citation [{num}] has no matching entry in References list",
        })

    for num in sorted(set(refs_by_num) - cited_nums):
        findings.append({
            "code": "CIT002",
            "severity": "diagnostic",
            "artifact": artifact,
            "key": f"[{num}]",
            "message": f"Reference [{num}] appears in References list but is never cited in the manuscript text",
        })

    if unparsed > 0:
        msg = (
            f"Found {unparsed} References entry line(s) under the heading, but none matched a supported numeric citation format"
            if not refs_by_num
            else f"{unparsed} References entry line(s) could not be parsed as numeric entries; citation audit is incomplete"
        )
        findings.append({
            "code": "CIT003",
            "severity": "error",
            "artifact": artifact,
            "key": "references",
            "message": msg,
        })

    return findings, {
        "references_count": len(refs_by_num),
        "unparsed_reference_lines": unparsed,
        "citations_extracted": citations_extracted,
    }


def _extract_second_author(author_block: str) -> str:
    """Extract second author surname in APA/Harvard two-author strings like 'Lin, Y., & Mitchell, K. E.'."""
    sep = re.search(r"(?:,\s*&|\s+&\s+|\s+and\s+|、)", author_block, re.IGNORECASE)
    if not sep:
        return ""
    rest = author_block[sep.end():].strip()
    if "," in rest:
        cand = rest.split(",", 1)[0].strip()
    else:
        cand, _ = _split_trailing_initial(rest)
    if "et al" in rest.lower():
        return ""
    return _norm_author(cand)


_COUNTRY_ABBR_RE = re.compile(r"^(?:U\.S\.|U\.K\.|U\.N\.|U\.A\.E\.)$", re.IGNORECASE)
_INITIAL_TOKEN_UPPER_RE = re.compile(r"^(?:[A-Z]\.(?:[-–]?[A-Z]\.?)*|[A-Z](?:[-–][A-Z])+\.?|[A-Z]\.?|[A-Z]{2}\.?)$")
_INITIAL_SEG_UPPER_RE = re.compile(
    r"^(?:(?:[A-Z]\.(?:[-–]?[A-Z]\.?)*|[A-Z](?:[-–][A-Z])+\.?)"
    r"(?:\s+(?:[A-Z]\.(?:[-–]?[A-Z]\.?)*|[A-Z](?:[-–][A-Z])+\.?|[A-Z]))*"
    r"|[A-Z](?:\s+[A-Z]\.?)*)$"
)
_INITIAL_TOKEN_CITE_RE = re.compile(r"^(?:[A-Za-z]\.(?:[-–]?[A-Za-z]\.?)*|[A-Z](?:[-–][A-Z])+\.?|[A-Za-z])$")
_INITIAL_SEG_CITE_RE = re.compile(
    r"^(?:(?:[A-Za-z]\.(?:[-–]?[A-Za-z]\.?)*|[A-Z](?:[-–][A-Z])+\.?)"
    r"(?:\s+(?:[A-Za-z]\.(?:[-–]?[A-Za-z]\.?)*|[A-Z](?:[-–][A-Z])+\.?|[A-Za-z]))*"
    r"|[A-Za-z](?:\s+[A-Za-z]\.?)*)$"
)


def _split_trailing_initial(chunk: str) -> tuple[str, str]:
    """Split comma-less surname + initials (e.g. 'Smith A.', 'Smith A.B.', 'Smith A. B C', 'Jones J.-P.') into (surname, first_initial)."""
    tokens = chunk.strip().split()
    popped: list[str] = []
    while (
        len(tokens) >= 2
        and not _COUNTRY_ABBR_RE.fullmatch(tokens[-1])
        and _INITIAL_TOKEN_UPPER_RE.fullmatch(_fold_latin_accents(tokens[-1]))
    ):
        if re.fullmatch(r"[A-Z]{2}\.?", _fold_latin_accents(tokens[-1])) and popped:
            break
        popped.insert(0, _fold_latin_accents(tokens.pop()))
    if popped:
        return " ".join(tokens), "".join(re.findall(r"[A-Za-z]", "".join(popped))).lower()
    return chunk.strip(), ""


ORG_NOUN_RE = re.compile(
    r"\b(?:academ(?:y|ies)|agency|administration|association|authority|board|bureau|center|centers|"
    r"centre|centres|commission|committee|consortium|council|department|federation|foundation|"
    r"institute|ministry|office|organization|organisation|panel|program|programme|service|services|"
    r"society|survey|union|university)\b",
    re.IGNORECASE,
)

_NON_INITIAL_ABBRS = frozenset({"US", "UK", "EU", "UN", "CA", "AU", "NZ", "JP", "CN", "TW", "DE", "FR", "NY", "NJ", "DC"})


def _has_personal_initials(text: str) -> bool:
    """Return True when any author-list segment contains personal author initials (e.g. 'Smith A.', ', A.', 'A. Smith')."""
    for raw_seg in re.split(r"(?:,|&|\band\b)", text, flags=re.IGNORECASE):
        seg = raw_seg.strip()
        if not seg:
            continue
        # Bare initial segment after a comma: 'A.', 'A. B.', 'A.B.', 'K. E.', 'J.-P.', 'A'
        if not _COUNTRY_ABBR_RE.fullmatch(seg) and _INITIAL_SEG_UPPER_RE.fullmatch(seg):
            return True
        # Leading personal initial(s) before a surname: 'A. Smith', 'J. R. Smith', 'J.-P. Jones' (excluding country abbreviations)
        if not re.match(r"^(?:U\.S\.|U\.K\.|U\.N\.|U\.A\.E\.)(?=\s|$)", seg) and re.match(
            r"^(?:[A-Z]\.(?:[-–\s]*[A-Z]\.?)*|[A-Z](?:[-–][A-Z])+\.?|[A-Z])\s+[A-Za-z\u00C0-\u024F]", seg
        ):
            return True
        # Trailing comma-less initials: 'Smith A.', 'Service B.', 'Compact A.B.', 'Jones J.-P.', 'Jones A B'
        _, init = _split_trailing_initial(seg)
        if init:
            last_tok = seg.split()[-1]
            if last_tok not in _NON_INITIAL_ABBRS and not _COUNTRY_ABBR_RE.fullmatch(last_tok):
                return True
    return False


def _looks_like_org_phrase(text: str) -> bool:
    """Return True when a multi-word phrase looks like a single institutional/group author (never a personal-initial list)."""
    if _has_personal_initials(text):
        return False
    tokens = text.strip().split()
    if len(tokens) < 3:
        return False
    if re.search(r"\b(?:of|for)\b", text):
        return True
    if "," in text:
        first_seg = text.split(",", 1)[0].strip()
        return len(first_seg.split()) >= 2 and bool(ORG_NOUN_RE.search(first_seg))
    if len(tokens) >= 4 and ORG_NOUN_RE.search(text):
        return True
    return False


def _extract_given_initials(text: str) -> str:
    """Extract lowercase initial sequence from given names/initials after a comma (stopping at suffixes)."""
    first_after = re.split(r"\s*(?:,|&|\band\b)\s*", _fold_latin_accents(text), maxsplit=1, flags=re.IGNORECASE)[0]
    stop_suffixes = {"and", "et", "al", "jr", "sr", "ii", "iii", "iv", "inc", "ltd", "llc", "corp", "ed", "eds"}
    inits: list[str] = []
    for tok in re.split(r"[\s.\-–]+", first_after):
        clean_tok = re.sub(r"[^A-Za-z]", "", tok)
        if not clean_tok:
            continue
        if clean_tok.lower() in stop_suffixes:
            break
        if clean_tok.isupper() and clean_tok.isalpha() and len(clean_tok) <= 3:
            inits.append(clean_tok.lower())
        else:
            inits.append(clean_tok[0].lower())
    return "".join(inits)


def _parse_ref_author_list(author_clean: str, lead_norm: str, lead_initial: str) -> list[tuple[str, str]]:
    """Parse reference author block into ordered (surname, initials) pairs without confusing given names for coauthors."""
    _ref_suffixes = {
        "jr", "jr.", "sr", "sr.", "ii", "iii", "iv",
        "inc", "inc.", "ltd", "ltd.", "llc", "corp", "co",
        "phd", "md", "ed", "eds", "et al", "et al.",
    }

    def _is_valid_person_surname(tok: str) -> bool:
        return bool(tok and len(tok) >= 2 and not re.fullmatch(r"[a-z](?:\s+[a-z])*", tok))

    def _parse_single_person(chunk: str) -> tuple[str, str] | None:
        raw_c = chunk.strip()
        if not raw_c or raw_c.lower() in _ref_suffixes:
            return None
        if "," in raw_c:
            segs = [s.strip() for s in raw_c.split(",") if s.strip() and s.strip().lower() not in _ref_suffixes]
            if not segs:
                return None
            sur_base, sur_init = _split_trailing_initial(segs[0])
            if not sur_init and len(segs) >= 2:
                sur_init = _extract_given_initials(segs[1])
            tok = _norm_author(sur_base)
            return (tok, sur_init) if _is_valid_person_surname(tok) else None
        toks = raw_c.split()
        lead_inits: list[str] = []
        while (
            len(toks) >= 2
            and not _COUNTRY_ABBR_RE.fullmatch(toks[0])
            and _INITIAL_TOKEN_UPPER_RE.fullmatch(_fold_latin_accents(toks[0]))
        ):
            lead_inits.extend(re.findall(r"[A-Za-z]", _fold_latin_accents(toks.pop(0))))
        if lead_inits:
            tok = _norm_author(" ".join(toks))
            return (tok, "".join(lead_inits).lower()) if _is_valid_person_surname(tok) else None
        sur_base, sur_init = _split_trailing_initial(raw_c)
        tok = _norm_author(sur_base)
        return (tok, sur_init) if _is_valid_person_surname(tok) else None

    parsed_people: list[tuple[str, str]] = []
    if "、" in author_clean:
        for seg in author_clean.split("、"):
            person = _parse_single_person(seg)
            if person:
                parsed_people.append(person)
        return parsed_people

    if ";" in author_clean:
        parts_semi = [s.strip() for s in author_clean.split(";") if s.strip()]
        if parts_semi:
            parts_semi[-1] = re.sub(r"^(?:&|and)\s+", "", parts_semi[-1], flags=re.IGNORECASE).strip()
        for seg in parts_semi:
            person = _parse_single_person(seg)
            if person:
                parsed_people.append(person)
        return parsed_people

    and_matches = list(re.finditer(r",?\s*(?:&|\band\b)\s*", author_clean, flags=re.IGNORECASE))
    if and_matches:
        m_last = and_matches[-1]
        before_and = author_clean[:m_last.start()].strip().rstrip(",")
        after_and = author_clean[m_last.end():].strip()
        before_segs = [s.strip() for s in before_and.split(",") if s.strip() and s.strip().lower() not in _ref_suffixes]
        after_has_comma = "," in after_and
        after_toks = after_and.split()
        before_has_full_given = (
            len(before_segs) >= 2
            and len(before_segs) % 2 == 0
            and not _split_trailing_initial(before_segs[0])[1]
            and not any(
                not _COUNTRY_ABBR_RE.fullmatch(s) and _INITIAL_SEG_UPPER_RE.fullmatch(s)
                for s in before_segs[1::2]
            )
        )
        after_is_first_last = (
            before_has_full_given
            and (not after_has_comma)
            and len(after_toks) >= 2
            and not _split_trailing_initial(after_and)[1]
            and after_toks[0].lower() not in SURNAME_PARTICLES
            and not _COUNTRY_ABBR_RE.fullmatch(after_toks[0])
            and not _INITIAL_TOKEN_UPPER_RE.fullmatch(after_toks[0])
            and not re.match(r"^(?:et\s+al\.?|and\b)", after_and, re.IGNORECASE)
        )
        if before_segs and bool(_split_trailing_initial(before_segs[0])[1]):
            for seg in before_segs:
                person = _parse_single_person(seg)
                if person:
                    parsed_people.append(person)
        elif (
            len(before_segs) >= 2
            and len(before_segs) % 2 == 0
            and (
                all(not _COUNTRY_ABBR_RE.fullmatch(s) and _INITIAL_SEG_UPPER_RE.fullmatch(s) for s in before_segs[1::2])
                or (
                    (after_has_comma or after_is_first_last)
                    and not any(
                        bool(s.split())
                        and not _COUNTRY_ABBR_RE.fullmatch(s.split()[0])
                        and _INITIAL_TOKEN_UPPER_RE.fullmatch(s.split()[0])
                        and len(s.split()) >= 2
                        for s in before_segs[1::2]
                    )
                )
            )
        ):
            for k in range(0, len(before_segs), 2):
                tok = _norm_author(before_segs[k])
                init = _extract_given_initials(before_segs[k + 1])
                if _is_valid_person_surname(tok):
                    parsed_people.append((tok, init))
        else:
            for seg in before_segs:
                if not _COUNTRY_ABBR_RE.fullmatch(seg) and _INITIAL_SEG_UPPER_RE.fullmatch(seg):
                    if parsed_people and not parsed_people[-1][1]:
                        parsed_people[-1] = (parsed_people[-1][0], "".join(re.findall(r"[A-Za-z]", seg)).lower())
                    continue
                person = _parse_single_person(seg)
                if person:
                    parsed_people.append(person)

        if after_and:
            if after_is_first_last:
                sur_tok = _norm_author(after_toks[-1])
                init = _extract_given_initials(" ".join(after_toks[:-1]))
                if _is_valid_person_surname(sur_tok):
                    parsed_people.append((sur_tok, init))
            else:
                person = _parse_single_person(after_and)
                if person:
                    parsed_people.append(person)
        return parsed_people

    segs = [s.strip() for s in author_clean.split(",") if s.strip() and s.strip().lower() not in _ref_suffixes]
    if len(segs) >= 2 and _split_trailing_initial(segs[0])[1]:
        for seg in segs:
            person = _parse_single_person(seg)
            if person:
                parsed_people.append(person)
    elif len(segs) >= 4 and len(segs) % 2 == 0:
        for k in range(0, len(segs), 2):
            tok = _norm_author(segs[k])
            init = _extract_given_initials(segs[k + 1])
            if _is_valid_person_surname(tok):
                parsed_people.append((tok, init))
    elif len(segs) == 2:
        init = lead_initial or _extract_given_initials(segs[1])
        if _is_valid_person_surname(lead_norm):
            parsed_people.append((lead_norm, init))
    elif segs:
        person = _parse_single_person(segs[0])
        if person:
            parsed_people.append(person)
    return parsed_people


_GIVEN_FIRST_YEAR_RE = re.compile(r"(?<![\d.:/-])((?:19|20)\d{2}[a-z]?)(?![\d-])")


def _given_first_to_surname_first(text: str) -> tuple[str, str]:
    """Rewrite 'Andrew M. Dai and Quoc V. Le. 2015. Title' as 'Dai, A. M., & Le, Q. V. (2015). Title'.

    ACL and natbib styles common in computer science put given names first, with the year after the
    authors or at the end. Returns (text, "") unchanged unless every author reads as a personal name.
    A single author stays unchanged, with the surname as an alias, because 'Jane Doe' and
    'Hugging Face' have the same shape.
    """
    head = re.match(r"^(.+?(?:[^\W\d_]{2}|\bal))\.\s+(?=\S)", text)
    if not head or "(" in head[1] or re.search(r"\d", head[1]) or _looks_like_org_phrase(head[1]):
        return text, ""
    rest = text[head.end():]
    after_authors = re.match(r"^((?:19|20)\d{2}[a-z]?)\.?\s*", rest)
    years = _GIVEN_FIRST_YEAR_RE.findall(rest)
    if not years:
        return text, ""
    year = after_authors[1] if after_authors else years[-1]
    names = re.sub(r",?\s+(?:et\s+al|and\s+others)$", "", head[1], flags=re.IGNORECASE)
    et_al = names != head[1]
    people, compound = [], ""
    for segment in re.split(r",\s*(?:and|&)\s+|\s+(?:and|&)\s+|,\s*", names):
        tokens = segment.split()
        if tokens and re.fullmatch(r"(?:Jr|Sr|II|III|IV)\.?", tokens[-1]):
            tokens = tokens[:-1]
        if not tokens and segment.strip():
            continue
        cut = next((i for i, tok in enumerate(tokens) if i and tok.lower() in SURNAME_PARTICLES), len(tokens) - 1)
        given, surname = tokens[:cut], tokens[cut:]
        # 'Smith J' and 'Smith, J.' end in initials; those layouts are already handled.
        if (not given or len(tokens) > 6 or not re.fullmatch(r"[^\W\d_]{2,}(?:['’-][^\W\d_]+)*", surname[-1])
                or surname[-1].isupper() and len(surname[-1]) <= 3
                or not all(re.match(r"[^\W\d_a-z]", tok) for tok in (*given, surname[-1]))):
            return text, ""
        initials = " ".join(tok[0] + "." for tok in given)
        people.append((" ".join(surname), initials))
        # 'Erik F Tjong Kim Sang': everything after the middle initial is the surname.
        last_initial = max((i for i, tok in enumerate(given) if len(tok.rstrip(".")) == 1), default=-1)
        if len(people) == 1 and 0 <= last_initial < cut - 1:
            compound = " ".join(tokens[last_initial + 1:])
    if not people:
        return text, ""
    if len(people) == 1 and not et_al:
        full_given = not re.fullmatch(r"[^\W\d_](?:\.-?[^\W\d_])*\.?", names.split()[0])
        if full_given:
            return (text if after_authors else f"{names}. {year}. {rest}"), people[0][0]
    listed = [f"{surname}, {initials}" for surname, initials in people]
    joined = listed[0] if len(listed) == 1 else ", ".join(listed[:-1]) + ", & " + listed[-1]
    return f"{joined}{', et al.' if et_al else ''} ({year}). {rest}", compound


_GBT_REF_RE = re.compile(
    r"^(?P<names>[\u4e00-\u9fff·]{2,16}(?:\s*[,，、]\s*[\u4e00-\u9fff·]{2,16})*?)(?P<more>\s*[,，]?\s*等)?\s*[.．]\s*"
    r"(?P<title>.+?\[[A-Z]{1,2}(?:/[A-Z]{2})?\].*?[,，]\s*)(?P<year>(?:19|20)\d{2}[a-z]?)(?P<rest>.*)$"
)


def _gbt_to_author_year(text: str) -> str:
    """Rewrite a GB/T 7714 entry ('王大明, 周大同. 题名[J]. 刊名, 2019, 12(3): 1-10.') with the year after the authors."""
    match = _GBT_REF_RE.match(text)
    if not match:
        return text
    names = "、".join(name.strip() for name in re.split(r"[,，、]", match["names"]))
    return f"{names}{'等' if match['more'] else ''}（{match['year']}）。{match['title']}{match['rest']}"


_COLON_TITLE_REF_RE = re.compile(
    r"^(?P<authors>[^:()]*?\b[^\W\d_a-z]\.(?:,?\s*et\s+al\.)?):\s+(?P<rest>.+[,.]\s*)(?P<year>(?:19|20)\d{2}[a-z]?)\.?\s*$")


def _colon_title_to_author_year(text: str) -> str:
    """Rewrite Copernicus entries ('Beven, K. and Freer, J.: Title, Journal, 249, 11-29, 2001.')."""
    match = _COLON_TITLE_REF_RE.match(text)
    return f"{match['authors']} ({match['year']}). {match['rest'].rstrip(' ,')}." if match else text


def _parse_author_year_ref(line: str) -> dict[str, Any] | None:
    """Parse an author-year reference entry into normalized lead surname(s), aliases, year, and suffix."""
    text = line.strip()
    if not text:
        return None
    text = re.sub(r"^(?:[-*•+]|\d+[.)])\s+", "", text).strip()
    raw_text = text
    text = _colon_title_to_author_year(_gbt_to_author_year(text))
    text, surname_alias = _given_first_to_surname_first(text)

    m_paren = YEAR_PAREN_RE.search(text)
    m_pub_fall = YEAR_PUB_FALLBACK_RE.search(text)
    year_cands = [m for m in (m_paren, m_pub_fall) if m is not None]
    if year_cands:
        year_match = min(year_cands, key=lambda m: m.start(1))
    else:
        year_match = YEAR_FALLBACK_RE.search(text)
    if not year_match:
        return None

    parsed_year = _split_year_token(year_match.group(1))
    if not parsed_year:
        return None
    base_year, suffix = parsed_year

    author_block = text[:year_match.start()].strip().rstrip(".,;:")
    if not author_block:
        return None

    aliases: set[str] = {_norm_author(surname_alias)} if surname_alias else set()
    for br in re.finditer(r"\[([A-Za-z0-9&.-]{2,20})\]", author_block):
        aliases.add(_norm_author(br.group(1)))
    author_clean = re.sub(r"\s*\[[^\]]+\]", "", author_block).strip()

    is_org_ref = "、" not in author_clean and _looks_like_org_phrase(author_clean)
    lead_initial = ""
    if is_org_ref:
        lead_raw, lead_initial = author_clean, ""
    elif "," in author_clean:
        first_seg, after_comma = (s.strip() for s in author_clean.split(",", 1))
        lead_raw, lead_initial = _split_trailing_initial(first_seg)
        if not lead_initial:
            lead_initial = _extract_given_initials(after_comma)
    elif "、" in author_clean:
        lead_raw = author_clean.split("、", 1)[0].strip()
    else:
        and_m = re.search(r"\s+(?:&|and)\s+", author_clean, re.IGNORECASE)
        raw_first = (author_clean[:and_m.start()] if and_m else author_clean).strip()
        lead_raw, lead_initial = _split_trailing_initial(raw_first)

    lead_norm = _norm_author(lead_raw)
    if not lead_norm:
        return None
    aliases.add(lead_norm)

    if is_org_ref:
        second_norm = ""
        all_authors = {lead_norm}
        non_lead_authors: list[str] = []
        non_lead_details: list[tuple[str, str]] = []
        has_et_al = bool(re.search(r"\bet\s+al\.?\b|\b等\b", author_clean, re.IGNORECASE))
        multi_author = False
    else:
        parsed_people = _parse_ref_author_list(author_clean, lead_norm, lead_initial)
        non_lead_details = []
        skipped_lead = False
        for tok, tok_init in parsed_people:
            if not skipped_lead and tok == lead_norm:
                skipped_lead = True
            else:
                non_lead_details.append((tok, tok_init))
        if (
            not non_lead_details
            and not "," in author_clean
            and re.search(r"\s+(?:&|and)\s+|、", author_clean, re.IGNORECASE)
        ):
            fallback_second = _extract_second_author(author_clean)
            if fallback_second and fallback_second != lead_norm:
                non_lead_details.append((fallback_second, ""))
        non_lead_authors = [s for s, _ in non_lead_details]
        all_authors = {lead_norm} | set(non_lead_authors)
        second_norm = non_lead_authors[0] if non_lead_authors else ""

        has_et_al = bool(re.search(r"\bet\s+al\.?\b|\b等\b", author_clean, re.IGNORECASE))
        multi_author = (
            has_et_al
            or len(all_authors) >= 3
            or len(non_lead_authors) >= 2
            or len(re.findall(r",\s*[A-Z](?:\.|\b)", author_clean)) >= 3
            or len(re.findall(r"\s+(?:&|and)\s+|、", author_clean, re.IGNORECASE)) >= 2
        )

    is_org = is_org_ref or (
        not lead_initial
        and not non_lead_details
        and not second_norm
        and not has_et_al
        and "," not in author_clean
        and "、" not in author_clean
        and not _has_personal_initials(author_clean)
        and not re.search(r"\s+(?:&|and)\s+", author_clean, re.IGNORECASE)
        and len(lead_norm.split()) >= 2
        and lead_norm.split()[0] not in SURNAME_PARTICLES
    )

    return {
        "raw": raw_text,
        "lead": lead_norm,
        "lead_initial": lead_initial,
        "aliases": aliases,
        "all_authors": all_authors,
        "non_lead_authors": non_lead_authors,
        "non_lead_details": non_lead_details,
        "coauthor": second_norm if not multi_author else "",
        "multi_author": multi_author,
        "has_et_al": has_et_al,
        "is_org": is_org,
        "year": _format_year_token(base_year, suffix),
        "base_year": base_year,
        "suffix": suffix,
        "has_doi_or_url": bool(DOI_OR_URL_RE.search(text)),
    }


def _expand_year_list(raw_years: str) -> list[str]:
    """Parse '2020, 2021a, b', 'n.d.-a, -b', or '1900/2020' (original/republication) into year tokens."""
    years: list[str] = []
    last_base = ""

    def _consume_token(tok: str) -> None:
        nonlocal last_base
        parsed = _split_year_token(tok)
        if parsed:
            last_base, suf = parsed
            years.append(_format_year_token(last_base, suf))
        else:
            shorthand = re.fullmatch(r"[-–—]?([a-z])", tok.strip("."))
            if last_base and shorthand:
                years.append(_format_year_token(last_base, shorthand.group(1)))

    for item in re.split(r"[,，、;；&]+|\band\b", raw_years):
        tok = item.strip().lower()
        if not tok:
            continue
        if "/" in tok:
            m_repub = re.fullmatch(rf"({YEAR_DIGITS})\s*/\s*({YEAR_DIGITS}[a-z]?)", tok)
            if m_repub and int(m_repub.group(1)) <= int(m_repub.group(2)[:4]):
                _consume_token(m_repub.group(2))
            else:
                for sub in tok.split("/"):
                    sub = sub.strip()
                    if sub:
                        _consume_token(sub)
        else:
            _consume_token(tok)
    return years


def _strip_leading_connectors(
    phrase: str,
    known_ref_authors: frozenset[str] = frozenset(),
) -> str:
    """Remove leading discourse words ('although', 'in', 'see', 'according to') unless matching a known reference author."""
    tokens = phrase.strip().split()
    while tokens:
        if known_ref_authors:
            cand_raw = " ".join(tokens)
            cand_clean = re.sub(r"\s*\[[^\]]+\]", "", cand_raw).strip()
            cand_clean = re.sub(r"\s*,?\s*(?:et\s+al\.?(?:['’]s)?|等)\s*$", "", cand_clean, flags=re.IGNORECASE).strip()
            sep_m = re.search(r"(?:\s+&\s+|\s+and\s+|,|、|與|和|与)", cand_clean, re.IGNORECASE)
            cand_head = cand_clean[:sep_m.start()].strip() if sep_m else cand_clean
            if (
                _norm_author(cand_clean) in known_ref_authors
                or _norm_author(_strip_possessive(cand_clean)) in known_ref_authors
                or _norm_author(cand_head) in known_ref_authors
                or _norm_author(_strip_possessive(cand_head)) in known_ref_authors
            ):
                break
        head_clean = tokens[0].strip(",;:\"“”'’()[]{}").lower()
        if head_clean in LEADING_CONNECTOR_WORDS:
            tokens.pop(0)
            continue
        # Handle multi-word 'according to'
        if len(tokens) >= 2 and head_clean in {"according", "based"} and tokens[1].lower() in {"to", "on"}:
            tokens = tokens[2:]
            continue
        break
    return " ".join(tokens)


def _strip_possessive(text: str) -> str:
    """Strip trailing English possessive markers ('s, ’s, or s') while keeping O'Connor intact."""
    return re.sub(r"(?:['’]s|(?<=[sSzZxX])['’])$", "", text.strip())


def _parse_cite_coauthor_chunk(chunk: str, known_ref_authors: frozenset[str]) -> tuple[str, str]:
    """Extract normalized (surname, initials) for an in-text coauthor phrase such as 'J. R. Jones' or 'Jones, J. R.'."""
    raw = chunk.strip()
    co_init = ""
    if "," in raw:
        sur_part, after_part = raw.split(",", 1)
        sur_text = sur_part.strip()
        co_init = _extract_given_initials(after_part)
    else:
        parts_s = raw.split()
        init_toks: list[str] = []
        while (
            len(parts_s) >= 2
            and not _COUNTRY_ABBR_RE.fullmatch(parts_s[0])
            and _INITIAL_TOKEN_CITE_RE.fullmatch(_fold_latin_accents(parts_s[0]))
        ):
            init_toks.extend(re.findall(r"[A-Za-z]", _fold_latin_accents(parts_s.pop(0))))
        if init_toks:
            co_init = "".join(init_toks).lower()
            sur_text = " ".join(parts_s)
        else:
            sur_text, co_init = _split_trailing_initial(raw)
    raw_co = _norm_author(sur_text)
    stripped_co = _norm_author(_strip_possessive(sur_text))
    sur_norm = raw_co if raw_co in known_ref_authors or not stripped_co else stripped_co
    return sur_norm, co_init


def _extract_cite_lead_and_coauthor(
    raw_author: str,
    known_ref_authors: frozenset[str] = frozenset(),
    *,
    explicit_parenthetical: bool = False,
) -> tuple[str, tuple[tuple[str, str], ...], list[str], bool, str]:
    """Normalize an in-text author phrase into (lead, explicit_coauthor_details, aliases, has_et_al, lead_initial)."""
    phrase = _strip_leading_connectors(raw_author, known_ref_authors=known_ref_authors)
    if not phrase:
        return "", (), [], False, ""

    # Reject text spanning multiple sentences (ignore abbreviation periods like 'U.S.' or initials 'J.')
    if re.search(r"[!?;。！？]|(?<=[a-z]{2})\.\s+[A-Z]", phrase):
        return "", (), [], False, ""

    aliases: list[str] = []
    bracket_match = re.search(r"\[([A-Za-z0-9&.-]{2,24})\]", phrase)
    if bracket_match:
        acronym_norm = _norm_author(bracket_match.group(1))
        if acronym_norm:
            aliases.append(acronym_norm)
    phrase_no_bracket = re.sub(r"\s*\[[^\]]+\]", "", phrase).strip()

    has_et_al = bool(re.search(r"(?:\bet\s+al\.?(?:['’]s)?(?=$|\W)|等)", phrase_no_bracket, re.IGNORECASE))
    cleaned = re.sub(r"\s*,?\s*(?:et\s+al\.?(?:['’]s)?|等)\s*$", "", phrase_no_bracket, flags=re.IGNORECASE).strip()

    coauthors_list: list[tuple[str, str]] = []
    lead_initial = ""
    is_known_or_org = (
        bool(bracket_match)
        or _norm_author(cleaned) in known_ref_authors
        or any(al in known_ref_authors for al in aliases)
        or _looks_like_org_phrase(cleaned)
    )
    if not has_et_al and not is_known_or_org:
        seps = list(re.finditer(r"(?:\s+&\s+|\s+and\s+|、|與|和|与)", cleaned, re.IGNORECASE))
        if seps:
            sep = seps[-1]
            second = cleaned[sep.end():].strip()
            cleaned = cleaned[:sep.start()].rstrip(" ,、")
            second_norm, second_init = _parse_cite_coauthor_chunk(second, known_ref_authors)
            if second_norm:
                coauthors_list.append((second_norm, second_init))

    if not is_known_or_org and "," in cleaned:
        comma_segs = [s.strip() for s in cleaned.split(",") if s.strip()]
        _ignore_comma_tail = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "inc", "inc.", "ltd", "ltd.", "llc", "corp", "co", "phd", "md"}
        if len(comma_segs) >= 2 and comma_segs[1].lower() not in _ignore_comma_tail:
            cleaned = comma_segs[0]
            folded_c1 = _fold_latin_accents(comma_segs[1])
            if not lead_initial and not _COUNTRY_ABBR_RE.fullmatch(comma_segs[1]) and _INITIAL_SEG_CITE_RE.fullmatch(folded_c1):
                lead_initial = "".join(re.findall(r"[A-Za-z]", folded_c1)).lower()
            mid_coauthors: list[tuple[str, str]] = []
            for seg_item in comma_segs[1:]:
                if seg_item.lower() in _ignore_comma_tail:
                    continue
                folded_seg = _fold_latin_accents(seg_item)
                if not _COUNTRY_ABBR_RE.fullmatch(seg_item) and _INITIAL_SEG_CITE_RE.fullmatch(folded_seg):
                    if mid_coauthors and not mid_coauthors[-1][1]:
                        mid_coauthors[-1] = (mid_coauthors[-1][0], "".join(re.findall(r"[A-Za-z]", folded_seg)).lower())
                    continue
                norm_seg, init_seg = _parse_cite_coauthor_chunk(seg_item, known_ref_authors)
                if norm_seg:
                    mid_coauthors.append((norm_seg, init_seg))
            if mid_coauthors:
                coauthors_list = mid_coauthors + coauthors_list
    elif not is_known_or_org and "、" in cleaned:
        cjk_segs = [s.strip() for s in cleaned.split("、") if s.strip()]
        if len(cjk_segs) >= 2:
            cleaned = cjk_segs[0]
            mid_cjk: list[tuple[str, str]] = []
            for seg_item in cjk_segs[1:]:
                raw_seg = _norm_author(seg_item)
                stripped_seg = _norm_author(_strip_possessive(seg_item))
                norm_seg = raw_seg if raw_seg in known_ref_authors or not stripped_seg else stripped_seg
                if norm_seg:
                    mid_cjk.append((norm_seg, ""))
            if mid_cjk:
                coauthors_list = mid_cjk + coauthors_list

    parts = cleaned.split()
    lead_inits: list[str] = []
    if not is_known_or_org:
        while (
            len(parts) >= 2
            and not _COUNTRY_ABBR_RE.fullmatch(parts[0])
            and _INITIAL_TOKEN_CITE_RE.fullmatch(_fold_latin_accents(parts[0]))
        ):
            lead_inits.extend(re.findall(r"[A-Za-z]", _fold_latin_accents(parts.pop(0))))
    if not lead_initial and lead_inits:
        lead_initial = "".join(lead_inits).lower()
    raw_lead = _norm_author(" ".join(parts))
    stripped_parts = list(parts[:-1]) + [_strip_possessive(parts[-1])] if parts else []
    stripped_lead = _norm_author(" ".join(stripped_parts)) if stripped_parts else ""
    if raw_lead in known_ref_authors or not stripped_lead:
        lead_norm = raw_lead
    else:
        lead_norm = stripped_lead
        if raw_lead and raw_lead != lead_norm and raw_lead not in aliases:
            aliases.append(raw_lead)

    if aliases and not lead_norm:
        lead_norm = aliases[0]
    if not lead_norm or len(lead_norm) > 80:
        return "", (), [], False, ""
    first_tok = lead_norm.split()[0]
    in_refs = lead_norm in known_ref_authors or any(al in known_ref_authors for al in aliases)
    if not bracket_match and not in_refs:
        raw_head_tok = parts[0] if parts else ""
        is_explicit_surname_homonym = (
            (
                raw_head_tok == "WHO"
                and len(parts) == 1
            )
            or (
                lead_norm in _SURNAME_HOMONYM_NON_AUTHORS
                and bool(raw_head_tok)
                and raw_head_tok[0].isupper()
                and not raw_head_tok.isupper()
                and (
                    has_et_al
                    or bool(coauthors_list)
                    or bool(lead_initial)
                    or (explicit_parenthetical and len(parts) == 1)
                )
            )
        )
        if first_tok.isdigit() or ((lead_norm in NON_AUTHOR_WORDS or first_tok in NON_AUTHOR_WORDS) and not is_explicit_surname_homonym):
            return "", (), [], False, ""
        if lead_norm in SURNAME_PARTICLES and len(lead_norm.split()) == 1:
            return "", (), [], False, ""
        if raw_head_tok and raw_head_tok[0].islower() and raw_head_tok.lower() not in SURNAME_PARTICLES:
            return "", (), [], False, ""
    if lead_norm not in aliases:
        aliases.append(lead_norm)
    return (aliases[0] if bracket_match else lead_norm), tuple(coauthors_list), aliases, has_et_al, lead_initial


_CITE_LOCATOR_PAT = (
    r"(?:"
    r"(?!n\.d\.)(?:pp?|ch|pts?|ll?|nn?|ex|app)\."
    r"|(?:chaps?|secs?|sects?|paras?|figs?|tabs?|eqs?|vols?)\b\.?"
    r"|(?:pages?|chapters?|sections?|paragraphs?|appendi(?:x|ces)|figures?|tables?|equations?"
    r"|parts?|volumes?|lines?|notes?|boxes?|plates?|slides?|panels?|supplements?"
    r"|theorems?|lemmas?|propositions?|corollaries|corollary|definitions?|remarks?|examples?)\b"
    r"|[§¶]+"
    r"|第\s*[0-9一二三四五六七八九十百]+\s*[頁页章節节條条段表圖图]"
    r"|附[錄录]"
    r")"
)
_PERSONAL_COMM_RE = re.compile(
    r"(?:\bpersonal\s+(?:communications?|interviews?|correspondence|emails?|e-mails?|conversations?|letters?)\b"
    r"|\bpers\.?\s+comm\.?(?=\s*[,;.)）\d]|$)"
    r"|\bemail\s+communications?\b"
    r"|私人通[訊讯]|個人通[訊讯]|个人通[讯信]|私人通信|個人訪談|个人访谈|面談紀錄|面谈记录)",
    re.IGNORECASE,
)


def _parse_parenthetical_segment(
    seg: str,
    known_ref_authors: frozenset[str] = frozenset(),
) -> list[tuple[str, tuple[str, ...], list[str], str, bool, str]]:
    """Parse one ';' segment inside parentheses such as 'e.g., Mondino et al., 2020, 2021a'."""
    segment = seg.strip()
    if not segment:
        return []
    m_sec = re.search(
        r"(?:[,，]\s*|\s+)(?:as\s+cited\s+in|cited\s+in|quoted\s+in|reviewed\s+in|轉引自|引自)\s+(.+)$",
        segment,
        re.IGNORECASE,
    )
    if m_sec:
        segment = m_sec.group(1).strip()
    year_seq = (
        rf"(?:{YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT})"
        rf"(?:\s*(?:,|，|、|/|&|\band\b)\s*(?:{YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT}|[-–—]?[a-z](?![A-Za-z.]|\s+\d)))*"
    )
    segment = re.sub(
        rf"(\b{year_seq})\s*[,，]\s*{_CITE_LOCATOR_PAT}.*$",
        r"\1",
        segment,
        flags=re.IGNORECASE,
    ).strip()
    segment = re.sub(
        rf"(\b{year_seq})\s*[:：]\s*(?:pp?\.?\s*)?\d+(?:\s*[-–—]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–—]\s*\d+)?)*\s*$",
        r"\1",
        segment,
        flags=re.IGNORECASE,
    ).strip()
    segment = re.sub(
        rf"(\b{year_seq})\s*[,，]\s*(?!{YEAR_DIGITS}[a-z]?\b)\d+(?:\s*[-–—]\s*\d+)?\s*$",
        r"\1",
        segment,
        flags=re.IGNORECASE,
    ).strip()
    if _PERSONAL_COMM_RE.search(segment):
        return []

    m = re.search(rf"^(?P<author>.+?)(?P<sep>,\s*|，\s*|\s+)(?P<years>{year_seq})\s*$", segment, re.IGNORECASE)
    if not m:
        return []
    author_raw = m.group("author").strip()
    years = _expand_year_list(m.group("years"))
    if not years:
        return []
    explicit_parenthetical = "," in m.group("sep") or "，" in m.group("sep")
    lead, coauthors, aliases, has_et_al, lead_initial = _extract_cite_lead_and_coauthor(
        author_raw,
        known_ref_authors=known_ref_authors,
        explicit_parenthetical=explicit_parenthetical,
    )
    if not lead:
        return []
    return [(lead, coauthors, aliases, y, has_et_al, lead_initial) for y in years]


def _resolve_narrative_author(
    raw_author: str,
    known_ref_authors: frozenset[str] = frozenset(),
) -> tuple[str, tuple[str, ...], list[str], bool, str]:
    """Trim leading prose/comparison clauses from greedy narrative matches without dropping unknown coauthors."""
    raw_clean = raw_author.strip()
    m_clause = re.match(
        r"^(?:unlike|like|after|before|following|compared(?:\s+(?:with|to))?|versus|vs\.?|despite|given|besides|beyond|without|except)\s+[^,]+,\s*(.+)$",
        raw_clean,
        re.IGNORECASE,
    )
    if m_clause:
        raw_clean = m_clause.group(1).strip()
    elif "," in raw_clean:
        head_seg, rest_seg = raw_clean.split(",", 1)
        head_tokens = [t.strip(",;:\"“”'’()[]{}").lower() for t in head_seg.split() if t.strip()]
        if (
            head_tokens
            and _norm_author(head_seg) not in known_ref_authors
            and all(t in (NON_AUTHOR_WORDS | LEADING_CONNECTOR_WORDS) for t in head_tokens)
        ):
            raw_clean = rest_seg.strip()

    first_res = _extract_cite_lead_and_coauthor(raw_clean, known_ref_authors=known_ref_authors)
    if first_res[0] and (
        not known_ref_authors
        or first_res[0] in known_ref_authors
        or any(al in known_ref_authors for al in first_res[2])
    ):
        return first_res

    if re.search(r"[\u4e00-\u9fff]", raw_clean):
        stripped_cjk_res: tuple[str, tuple[str, ...], list[str], bool, str] = ("", (), [], False, "")
        trimmed = re.sub(
            r"^(?:以及|與|和|及|与|根據|根据|依據|依据|依|如|見|參見|參考|参见|参考|由|從|从|據|据|按|而|但|且|若|對|对|為|为|以|關於|关于)+",
            "",
            raw_clean,
        )
        if trimmed and trimmed != raw_clean:
            stripped_cjk_res = _extract_cite_lead_and_coauthor(trimmed, known_ref_authors=known_ref_authors)
            if stripped_cjk_res[0] and (
                not known_ref_authors
                or stripped_cjk_res[0] in known_ref_authors
                or any(al in known_ref_authors for al in stripped_cjk_res[2])
            ):
                return stripped_cjk_res
        if known_ref_authors:
            for i in range(1, max(1, len(raw_clean) - 1)):
                if raw_clean[i - 1] in {"與", "和", "与", "、"}:
                    break
                cand = _extract_cite_lead_and_coauthor(raw_clean[i:], known_ref_authors=known_ref_authors)
                if cand[0] and (cand[0] in known_ref_authors or any(al in known_ref_authors for al in cand[2])):
                    return cand
        if stripped_cjk_res[0]:
            return stripped_cjk_res
        return first_res

    tokens = raw_clean.split()
    if len(tokens) >= 2:
        prose_prefix_words = (NON_AUTHOR_WORDS | LEADING_CONNECTOR_WORDS | {"of", "by", "from", "in", "per"}) - SURNAME_PARTICLES - {"and", "&"}
        prep_fallback: tuple[str, tuple[str, ...], list[str], bool, str] | None = None
        for i in range(len(tokens) - 1):
            tok_clean = tokens[i].strip(",;:\"“”'’()[]{}").lower()
            if tok_clean not in prose_prefix_words and not (i > 0 and tok_clean.isdigit()):
                break
            tail = " ".join(tokens[i + 1:])
            cand = _extract_cite_lead_and_coauthor(tail, known_ref_authors=known_ref_authors)
            if cand[0]:
                if known_ref_authors and (cand[0] in known_ref_authors or any(al in known_ref_authors for al in cand[2])):
                    return cand
                if tok_clean in {"of", "by", "from", "in", "per"} and prep_fallback is None:
                    prep_fallback = cand
        if not first_res[0] and prep_fallback is not None:
            return prep_fallback
    return first_res


def _iter_balanced_parens(text: str) -> list[tuple[int, int, str]]:
    """Yield outer balanced (...) or （...） groups as (start, end, inner_text)."""
    results: list[tuple[int, int, str]] = []
    depth = 0
    start = -1
    for idx, ch in enumerate(text):
        if ch in {"(", "（"}:
            if depth == 0:
                start = idx
            depth += 1
        elif ch in {")", "）"} and depth > 0:
            depth -= 1
            if depth == 0 and start >= 0:
                results.append((start, idx + 1, text[start + 1:idx]))
                start = -1
    return results


def _split_top_level_semicolons_with_spans(text: str) -> list[tuple[int, str]]:
    """Split on ';' or '；' only at parenthesis depth 0, preserving relative start offsets."""
    parts: list[tuple[int, str]] = []
    depth = 0
    seg_start = 0
    for idx, ch in enumerate(text):
        if ch in {"(", "（"}:
            depth += 1
        elif ch in {")", "）"} and depth > 0:
            depth -= 1
        if ch in {";", "；"} and depth == 0:
            parts.append((seg_start, text[seg_start:idx]))
            seg_start = idx + 1
    parts.append((seg_start, text[seg_start:]))
    return parts


def _extract_in_text_author_year(
    body_paragraphs: list[str],
    known_ref_authors: frozenset[str] = frozenset(),
) -> list[tuple[str, tuple[str, ...], list[str], str, bool, str]]:
    """Extract all (lead_norm, coauthors, aliases, year_with_suffix, has_et_al, lead_initial) tuples from body text."""
    extracted: list[tuple[str, tuple[str, ...], list[str], str, bool, str]] = []
    seen_spans_per_para: list[tuple[int, int]] = []
    year_list_pat = (
        rf"(?:{YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT})"
        rf"(?:\s*(?:,|，|、|/|&|\band\b)\s*(?:{YEAR_DIGITS}[a-z]?|{ND_YEAR_PAT}|[-–—]?[a-z](?![A-Za-z.]|\s+\d)))*"
    )

    _lat_u = r"A-Z\u00C0-\u00D6\u00D8-\u00DE\u0100-\u024E\u1E00-\u1EFE"
    _lat_c = r"A-Za-z\u00C0-\u024F\u1E00-\u1EFF'’.-"
    _particle = r"(?:al|ap|ben|bin|da|de|del|della|den|der|des|di|dos|du|el|ibn|la|le|ten|ter|van|von|zu|zum|zur)"
    known_org_variants = frozenset(_norm_org_variant(a) for a in known_ref_authors if len(a.split()) >= 2)
    narrative_org_alias_re = re.compile(
        rf"(?<![A-Za-z0-9_])"
        rf"(?P<org>[{_lat_u}][{_lat_c}]+(?:\s+(?:and|of|the|for|in|on|to|[{_lat_u}0-9][0-9{_lat_c}]*)){{1,11}})"
        rf"\s*(?P<paren>[（(]\s*(?P<acr>[A-Z0-9&.-]{{2,20}})\s*[,，]\s*(?P<years>{year_list_pat})"
        rf"(?:[,，]\s*(?i:{_CITE_LOCATOR_PAT})(?:[^()（）]|\([^()]*\)|（[^（）]*）)*"
        rf"|[:：]\s*(?:pp?\.?\s*)?\d+(?:\s*[-–—]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–—]\s*\d+)?)*"
        rf"|[,，]\s*(?!{YEAR_DIGITS}[a-z]?\b)\d+(?:\s*[-–—]\s*\d+)?)?[)）])"
    )
    narrative_re = re.compile(
        rf"(?<![A-Za-z0-9_])"
        rf"(?P<author>(?:(?:{_particle}\s+){{0,2}}[{_lat_u}][{_lat_c}]+(?:\s+(?:{_particle}|and|of|the|for|[{_lat_u}0-9][0-9{_lat_c}]*)){{0,7}}(?:\s*\[[A-Za-z0-9&.-]{{2,24}}\])?|"
        rf"[\u4e00-\u9fff]{{2,16}})"
        rf"(?:(?:,\s*(?:{_particle}\s+){{0,2}}[{_lat_u}][{_lat_c}]+(?:\s+[{_lat_u}][{_lat_c}]+){{0,3}}|、\s*[\u4e00-\u9fff]{{2,5}}){{0,4}}\s*,?\s*(?:&|and|、|與|和|与)\s*(?:(?:{_particle}\s+){{0,2}}[{_lat_u}][{_lat_c}]+(?:\s+[{_lat_u}][{_lat_c}]+){{0,3}}|[\u4e00-\u9fff]{{2,5}})|(?:,\s*(?:{_particle}\s+){{0,2}}[{_lat_u}][{_lat_c}]+(?:\s+[{_lat_u}][{_lat_c}]+){{0,3}}|、\s*[\u4e00-\u9fff]{{2,5}}){{0,4}}\s*,?\s*(?:et\s+al\.?(?:['’]s)?|等))?)"
        rf"\s*[（(](?P<years>{year_list_pat})(?:[,，]\s*(?i:{_CITE_LOCATOR_PAT})(?:[^()（）]|\([^()]*\)|（[^（）]*）)*|[:：]\s*(?:pp?\.?\s*)?\d+(?:\s*[-–—]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–—]\s*\d+)?)*|[,，]\s*(?!{YEAR_DIGITS}[a-z]?\b)\d+(?:\s*[-–—]\s*\d+)?)?[)）]"
    )

    def _collect_paren_spans(sub: str, base_offset: int) -> None:
        for start_i, end_i, inner in _iter_balanced_parens(sub):
            abs_start = base_offset + start_i
            abs_end = base_offset + end_i
            if any(s <= abs_start and abs_end <= e for s, e in seen_spans_per_para):
                continue
            if len(inner) < 4 or not re.search(rf"{YEAR_DIGITS}|{ND_YEAR_PAT}", inner, re.IGNORECASE):
                if "(" in inner or "（" in inner:
                    _collect_paren_spans(inner, abs_start + 1)
                continue
            for seg_rel_start, seg_text in _split_top_level_semicolons_with_spans(inner):
                seg_cites = _parse_parenthetical_segment(seg_text, known_ref_authors=known_ref_authors)
                if seg_cites:
                    extracted.extend(seg_cites)
                elif "(" in seg_text or "（" in seg_text:
                    _collect_paren_spans(seg_text, abs_start + 1 + seg_rel_start)

    for para in body_paragraphs:
        para = re.sub(r"(?<=[\u4e00-\u9fff])等人(?=\s*[（(,，]\s*(?:1[5-9]|20)\d{2})", "等", para)
        seen_spans_per_para.clear()
        for om in narrative_org_alias_re.finditer(para):
            raw_acr = om.group("acr").strip()
            if sum(ch.isupper() for ch in raw_acr) < 2:
                continue
            acr_norm = _norm_author(raw_acr)
            if not acr_norm:
                continue
            org_lead, org_co, _, org_etal, _ = _resolve_narrative_author(
                om.group("org"),
                known_ref_authors=known_ref_authors,
            )
            if not org_lead or org_co or org_etal or len(org_lead.split()) < 2:
                continue
            org_is_known = org_lead in known_ref_authors or _norm_org_variant(org_lead) in known_org_variants
            acr_matches_org = _is_acronym_subsequence(acr_norm, org_lead)
            if org_is_known:
                if acr_norm in known_ref_authors and not acr_matches_org:
                    continue
            else:
                if not ((_looks_like_org_phrase(org_lead) or bool(ORG_NOUN_RE.search(org_lead))) and acr_matches_org):
                    continue
            years = _expand_year_list(om.group("years"))
            if years:
                seen_spans_per_para.append((om.start("paren"), om.end("paren")))
                for y in years:
                    extracted.append((acr_norm, (), [acr_norm, org_lead], y, False, ""))

        for nm in narrative_re.finditer(para):
            lead, coauthor, aliases, has_et_al, lead_initial = _resolve_narrative_author(
                nm.group("author"),
                known_ref_authors=known_ref_authors,
            )
            if lead not in known_ref_authors and re.match(r"[\u4e00-\u9fff]{6}", nm.group("author")):
                # The long window exists for organizations in the reference list. Otherwise keep the name-sized tail.
                run = re.match(r"[\u4e00-\u9fff]+", nm.group("author"))[0]
                named = re.split(r"[與和及与]", run)[-1]
                lead, coauthor, aliases, has_et_al, lead_initial = _resolve_narrative_author(
                    (named if len(named) >= 2 else run)[-5:] + nm.group("author")[len(run):],
                    known_ref_authors=known_ref_authors,
                )
            if not lead:
                continue
            years = _expand_year_list(nm.group("years"))
            if years:
                seen_spans_per_para.append((nm.start("years") - 1, nm.end()))
                for y in years:
                    extracted.append((lead, coauthor, aliases, y, has_et_al, lead_initial))

        _collect_paren_spans(para, 0)

    return extracted


def _initials_compatible(cite_init: str, ref_init: str) -> bool:
    """Compare full author-initial sequences while letting single-letter cites match multi-initial refs unless distinct."""
    return (
        not cite_init
        or not ref_init
        or cite_init == ref_init
        or (len(cite_init) == 1 and ref_init.startswith(cite_init))
        or (len(ref_init) == 1 and cite_init.startswith(ref_init))
    )


def _ref_non_lead_list(ref: dict[str, Any]) -> list[tuple[str, str]]:
    """Return ordered non-lead (surname, initials) entries for a parsed author-year reference."""
    entries = list(ref.get("non_lead_details") or [])
    if not entries and ref.get("non_lead_authors"):
        entries = [(str(name), "") for name in ref["non_lead_authors"]]
    elif not entries and ref.get("coauthor"):
        entries = [(str(ref["coauthor"]), "")]
    return entries


def _coauthors_match_ref(coauthors: tuple[tuple[str, str], ...], ref: dict[str, Any]) -> bool:
    """Require every explicitly named coauthor (and any initials) to match a distinct non-lead author in ref."""
    remaining = _ref_non_lead_list(ref)
    for ca_name, ca_init in coauthors:
        matched_idx = -1
        for r_idx, (ref_name, ref_init) in enumerate(remaining):
            if ref_name == ca_name and _initials_compatible(ca_init, ref_init):
                matched_idx = r_idx
                break
        if matched_idx >= 0:
            remaining.pop(matched_idx)
        else:
            return False
    return True


def _coauthors_match_ref_ordered(coauthors: tuple[tuple[str, str], ...], ref: dict[str, Any]) -> bool:
    """Return True when cited coauthors match the reference's non-lead author sequence in order."""
    ref_list = _ref_non_lead_list(ref)
    if len(coauthors) > len(ref_list):
        return False
    return all(
        ref_name == ca_name and _initials_compatible(ca_init, ref_init)
        for (ca_name, ca_init), (ref_name, ref_init) in zip(coauthors, ref_list)
    )


def _norm_org_variant(name: str) -> str:
    """Normalize common geographic/abbreviation/spelling variants in organization names."""
    out = re.sub(r"^the\s+", "", name.strip().lower())
    out = re.sub(r"\s*&\s*", " and ", out)
    out = re.sub(r"\bu\s+s\s+a\b|\bu\s+s\b", "united states", out)
    out = re.sub(r"\bu\s+k\b", "united kingdom", out)
    out = re.sub(r"\bu\s+n\b", "united nations", out)
    out = re.sub(r"\bu\s+a\s+e\b", "united arab emirates", out)
    out = re.sub(r"\bdept\b", "department", out)
    out = re.sub(r"\bassoc\b", "association", out)
    out = re.sub(r"\binst\b", "institute", out)
    out = re.sub(r"\borg\b", "organization", out)
    out = re.sub(r"\buniv\b", "university", out)
    out = re.sub(r"\bnatl\b", "national", out)
    out = re.sub(r"\bintl\b", "international", out)
    out = re.sub(r"\bcentre\b", "center", out)
    out = re.sub(r"\bcentres\b", "centers", out)
    out = re.sub(r"\borganisation\b", "organization", out)
    out = re.sub(r"\bprogramme\b", "program", out)
    out = re.sub(r"\bdefence\b", "defense", out)
    return re.sub(r"\s+", " ", out).strip()


def _is_acronym_subsequence(acr: str, org_norm: str) -> bool:
    """Return True when single-token acronym letters form an ordered subsequence of word initials in org_norm."""
    letters = [ch for ch in acr.lower() if ch.isalpha()]
    if len(letters) < 2:
        return False
    words = [w for w in re.split(r"[\s-]+", org_norm.lower()) if w and w[0].isalpha()]
    if len(words) < 2:
        return False
    it = iter(w[0] for w in words)
    return all(ch in it for ch in letters)


def _match_reference_indices(
    aliases: list[str],
    coauthors: tuple[tuple[str, str], ...],
    year: str,
    refs: list[dict[str, Any]],
    *,
    is_et_al: bool = False,
    lead_initial: str = "",
) -> tuple[list[int], str | None]:
    """Match an extracted in-text citation against References using primary lead or [ACRONYM] alias."""
    parsed_year = _split_year_token(year)
    base_year = parsed_year[0] if parsed_year else year
    has_suffix = bool(parsed_year and parsed_year[1])

    lead_matches: list[int] = []
    exact_matches: list[int] = []
    bare_ambig_matches: list[int] = []
    full_aliases = [al for al in aliases if len(al.split()) >= 2]

    for idx, ref in enumerate(refs):
        if full_aliases and len(ref["lead"].split()) >= 2:
            ref_lead_var = _norm_org_variant(ref["lead"])
            matches_author = any(
                al in ref["aliases"] or _norm_org_variant(al) == ref_lead_var
                for al in full_aliases
            )
        else:
            matches_author = any(al in ref["aliases"] for al in aliases)
            if not matches_author and ref.get("is_org"):
                for al in aliases:
                    if len(al.split()) == 1:
                        org_tokens = [tok for tok in ref["lead"].split() if tok not in {"of", "the", "and", "for"}]
                        if len(org_tokens) >= 2 and "".join(t[0] for t in org_tokens) == al:
                            matches_author = True
                            break
        if not matches_author:
            continue

        lead_matches.append(idx)
        if ref["year"] == year:
            exact_matches.append(idx)
        elif not has_suffix and ref["base_year"] == base_year and ref["suffix"]:
            bare_ambig_matches.append(idx)

    if exact_matches:
        if lead_initial:
            exact_matches = [
                i for i in exact_matches
                if _initials_compatible(lead_initial, refs[i].get("lead_initial", ""))
            ]
            if not exact_matches:
                return [], "INITIAL_MISMATCH"
        if coauthors:
            if is_et_al:
                filtered = [
                    i for i in exact_matches
                    if refs[i]["multi_author"] and _coauthors_match_ref_ordered(coauthors, refs[i])
                ]
            else:
                filtered = [
                    i for i in exact_matches
                    if not refs[i].get("has_et_al", False)
                    and len(coauthors) == len(_ref_non_lead_list(refs[i]))
                    and (len(coauthors) >= 2 or not refs[i]["multi_author"])
                    and _coauthors_match_ref_ordered(coauthors, refs[i])
                ]
            if filtered:
                filtered_sigs = {(refs[i]["lead"], _ref_team_sig(refs[i]), refs[i]["year"]) for i in filtered}
                if len(filtered_sigs) > 1:
                    return [], "AMBIGUOUS_AUTHOR_YEAR"
                return filtered, None
            if not is_et_al:
                prefix_matches = [
                    i for i in exact_matches
                    if _coauthors_match_ref_ordered(coauthors, refs[i])
                ]
                prefix_sigs = {(refs[i]["lead"], _ref_team_sig(refs[i]), refs[i]["year"]) for i in prefix_matches}
                if len(prefix_sigs) > 1:
                    return [], "AMBIGUOUS_AUTHOR_YEAR"
            return [], "COAUTHOR_MISMATCH"
        if is_et_al:
            multi = [i for i in exact_matches if refs[i]["multi_author"]]
            if not multi:
                return [], "ET_AL_MISMATCH"
            multi_sigs = {(refs[i]["lead"], _ref_team_sig(refs[i]), refs[i]["year"]) for i in multi}
            if len(multi_sigs) > 1:
                return [], "AMBIGUOUS_AUTHOR_YEAR"
            return multi, None
        solo = [
            i for i in exact_matches
            if not refs[i]["coauthor"] and not refs[i]["multi_author"] and not refs[i].get("has_et_al", False)
        ]
        if solo:
            solo_sigs = {(refs[i]["lead"], _ref_team_sig(refs[i]), refs[i]["year"]) for i in solo}
            if len(solo_sigs) > 1:
                return [], "AMBIGUOUS_AUTHOR_YEAR"
            return solo, None
        sigs = {(refs[i]["lead"], _ref_team_sig(refs[i]), refs[i]["year"]) for i in exact_matches}
        if len(sigs) > 1:
            return [], "AMBIGUOUS_AUTHOR_YEAR"
        return [], "COAUTHOR_MISMATCH"

    if bare_ambig_matches:
        return [], "BARE_YEAR_SUFFIX_OMITTED"

    if lead_matches:
        return [], "YEAR_MISMATCH"
    return [], "MISSING_AUTHOR"


def _ref_team_sig(ref: dict[str, Any]) -> tuple[str, ...]:
    """Return canonical ordered author-team signature including initials so distinct teams/orders stay distinct."""
    init = str(ref.get("lead_initial", ""))
    details = [f"{name}:{ci}" for name, ci in (ref.get("non_lead_details") or [])]
    if details:
        return (init, *details)
    if ref.get("non_lead_authors"):
        return (init, *[str(a) for a in ref["non_lead_authors"]])
    if ref["multi_author"]:
        return (init, *sorted(ref["all_authors"]))
    return (init, str(ref["coauthor"]))


def audit_author_year_citations(
    body_paragraphs: list[str],
    ref_lines: list[str],
    artifact: str,
    *,
    check_doi: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Reconcile APA/Harvard/CJK author-year citations against References entries."""
    ref_lines = _merge_split_reference_continuations(ref_lines, numeric=False)
    findings: list[dict[str, Any]] = []
    refs: list[dict[str, Any]] = []
    unparsed = 0

    for line in ref_lines:
        parsed = _parse_author_year_ref(line)
        if parsed is None:
            unparsed += 1
            continue
        refs.append(parsed)
        if check_doi and not parsed["has_doi_or_url"]:
            findings.append({
                "code": "CIT004",
                "severity": "diagnostic",
                "artifact": artifact,
                "key": f"{parsed['lead']} ({parsed['year']})",
                "message": f"Reference '{parsed['lead']} ({parsed['year']})' lacks a DOI or URL identifier",
            })

    # Detect duplicate (lead, year) or ambiguous same-author/team bare year entries
    by_exact: dict[tuple[str, tuple[str, ...], str], int] = {}
    by_bare_sig: dict[tuple[str, tuple[str, ...], str], list[dict[str, Any]]] = {}
    for ref in refs:
        co_sig = _ref_team_sig(ref)
        exact_key = (ref["lead"], co_sig, ref["year"])
        by_exact[exact_key] = by_exact.get(exact_key, 0) + 1
        bare_key = (ref["lead"], co_sig, ref["base_year"])
        by_bare_sig.setdefault(bare_key, []).append(ref)

    for (lead, _co, year), count in sorted(by_exact.items()):
        if count > 1:
            findings.append({
                "code": "CIT003",
                "severity": "error",
                "artifact": artifact,
                "key": f"{lead} ({year})",
                "message": f"Duplicate or un-disambiguated References entries for '{lead} ({year})'",
            })

    for (lead, _co, base_year), group in sorted(by_bare_sig.items()):
        if len(group) > 1 and any(not r["suffix"] for r in group):
            ex_a = _format_year_token(base_year, "a")
            ex_b = _format_year_token(base_year, "b")
            findings.append({
                "code": "CIT003",
                "severity": "error",
                "artifact": artifact,
                "key": f"{lead} ({base_year})",
                "message": f"Multiple References for '{lead} ({base_year})' lack distinguishing letter suffixes ({ex_a}/{ex_b})",
            })

    known_ref_authors = frozenset(al for r in refs for al in r["aliases"])
    extracted = _extract_in_text_author_year(body_paragraphs, known_ref_authors=known_ref_authors)
    for _lead, _coauthors, _aliases, _year, _is_et_al, _lead_initial in extracted:
        _full = [al for al in _aliases if len(al.split()) >= 2]
        _short = [al for al in _aliases if len(al.split()) == 1]
        if not (_full and _short):
            continue
        _matched, _ = _match_reference_indices(
            _aliases, _coauthors, _year, refs, is_et_al=_is_et_al, lead_initial=_lead_initial
        )
        for _idx in _matched:
            _target_lead = refs[_idx]["lead"]
            for _r in refs:
                if _r["lead"] == _target_lead:
                    _r["aliases"].update(_short)
    cited_ref_indices: set[int] = set()
    reported_missing: set[tuple[str, str, str]] = set()
    reported_bare_ambig: set[tuple[str, str, str]] = set()

    for lead, coauthors, aliases, year, is_et_al, lead_initial in extracted:
        matched_indices, reason = _match_reference_indices(
            aliases, coauthors, year, refs, is_et_al=is_et_al, lead_initial=lead_initial
        )
        if matched_indices:
            cited_ref_indices.update(matched_indices)
            continue
        disp_author = f"{lead_initial}. {lead}" if lead_initial else lead
        if reason == "AMBIGUOUS_AUTHOR_YEAR":
            key_pair = (lead, lead_initial, year)
            if key_pair not in reported_bare_ambig:
                reported_bare_ambig.add(key_pair)
                findings.append({
                    "code": "CIT003",
                    "severity": "error",
                    "artifact": artifact,
                    "key": f"{disp_author} ({year})",
                    "message": (
                        f"In-text citation '{disp_author} ({year})' is ambiguous across multiple distinct References "
                        "entries sharing the same lead author and year (specify initials, coauthor, or letter suffix)"
                    ),
                })
        elif reason == "BARE_YEAR_SUFFIX_OMITTED":
            key_pair = (lead, lead_initial, year)
            if key_pair not in reported_bare_ambig:
                reported_bare_ambig.add(key_pair)
                suffixed = sorted({
                    refs[i]["year"]
                    for i, r in enumerate(refs)
                    if any(al in r["aliases"] for al in aliases) and r["base_year"] == year
                })
                findings.append({
                    "code": "CIT003",
                    "severity": "error",
                    "artifact": artifact,
                    "key": f"{disp_author} ({year})",
                    "message": (
                        f"In-text citation '{disp_author} ({year})' omits year-disambiguation suffix; "
                        f"References define {', '.join(suffixed)}"
                    ),
                })
        else:
            key_pair = (lead, lead_initial, year)
            if key_pair not in reported_missing:
                reported_missing.add(key_pair)
                near_years = sorted({
                    r["year"] for r in refs if any(al in r["aliases"] for al in aliases)
                })
                hint = f" (closest author match in References: {', '.join(near_years)})" if near_years else ""
                findings.append({
                    "code": "CIT001",
                    "severity": "error",
                    "artifact": artifact,
                    "key": f"{disp_author} ({year})",
                    "message": f"In-text citation '{disp_author} ({year})' has no matching entry in References list{hint}",
                })

    for idx, ref in enumerate(refs):
        if idx not in cited_ref_indices:
            findings.append({
                "code": "CIT002",
                "severity": "diagnostic",
                "artifact": artifact,
                "key": f"{ref['lead']} ({ref['year']})",
                "message": f"Reference '{ref['lead']} ({ref['year']})' appears in References list but is never cited in the manuscript text",
            })

    if unparsed > 0:
        msg = (
            f"Found {unparsed} References entry line(s) under the heading, but none matched a supported author-year format"
            if not refs
            else f"{unparsed} References entry line(s) could not be parsed as author-year entries; citation audit is incomplete"
        )
        findings.append({
            "code": "CIT003",
            "severity": "error",
            "artifact": artifact,
            "key": "references",
            "message": msg,
        })

    return findings, {
        "references_count": len(refs),
        "unparsed_reference_lines": unparsed,
        "citations_extracted": len(extracted),
    }


def audit_citations(
    path: Path,
    *,
    style: str = "auto",
    check_doi: bool = False,
) -> dict[str, Any]:
    """Run bidirectional in-text citation <-> References list audit on .docx, .md, or .txt manuscripts."""
    ms_path = path.expanduser().resolve()
    if not ms_path.is_file():
        return {
            "status": "ERROR",
            "artifact": str(ms_path),
            "error": f"Manuscript file not found: {ms_path}",
            "findings": [],
        }

    md_footnotes: dict[str, str] = {}
    para_note_refs: list[tuple[set[str], set[str]]] = []
    try:
        if ms_path.suffix.lower() in {".md", ".markdown", ".txt"}:
            entries, md_footnotes = _extract_text_paragraph_entries_and_footnotes(ms_path)
        else:
            entries, para_note_refs = _extract_docx_paragraph_entries_with_notes(ms_path)
    except (OSError, ValueError, zipfile.BadZipFile, ET.ParseError, UnicodeDecodeError) as exc:
        return {
            "status": "ERROR",
            "artifact": str(ms_path),
            "error": f"Unable to extract text from {ms_path.name}: {exc}",
            "findings": [],
        }

    paragraphs = [text for text, _ in entries]
    generated_labels = [lbl for _, lbl in entries]
    body_paragraphs, ref_lines, part_info = partition_body_and_references(
        paragraphs,
        generated_labels=generated_labels,
    )
    if ms_path.suffix.lower() == ".docx":
        allowed_fn_ids: set[str] = set()
        allowed_en_ids: set[str] = set()
        for bp_idx in part_info.get("body_indices", []):
            if 0 <= bp_idx < len(para_note_refs):
                fn_set, en_set = para_note_refs[bp_idx]
                allowed_fn_ids.update(fn_set)
                allowed_en_ids.update(en_set)
        note_paras = _extract_docx_note_paragraphs(
            ms_path,
            allowed_fn_ids=allowed_fn_ids,
            allowed_en_ids=allowed_en_ids,
        )
        if note_paras:
            body_paragraphs.extend(note_paras)
            part_info["body_paragraphs"] = len(body_paragraphs)
    elif md_footnotes:
        live_fn_ids: set[str] = set()
        queue: list[str] = []
        fn_ref_re = re.compile(r"\[\^([^\]]+)\](?!:)")
        for bp in body_paragraphs:
            for fn_m in fn_ref_re.finditer(bp):
                fid = fn_m.group(1).strip()
                if fid in md_footnotes and fid not in live_fn_ids:
                    live_fn_ids.add(fid)
                    queue.append(fid)
        while queue:
            cur_id = queue.pop(0)
            for fn_m in fn_ref_re.finditer(md_footnotes[cur_id]):
                fid = fn_m.group(1).strip()
                if fid in md_footnotes and fid not in live_fn_ids:
                    live_fn_ids.add(fid)
                    queue.append(fid)
        live_fn_texts = [text for fid, text in md_footnotes.items() if fid in live_fn_ids and text]
        if live_fn_texts:
            body_paragraphs.extend(live_fn_texts)
            part_info["body_paragraphs"] = len(body_paragraphs)
    if not part_info["found_references"]:
        return {
            "status": "SKIPPED_NO_REFERENCES",
            "artifact": str(ms_path),
            "style": style,
            "references_count": 0,
            "citations_extracted": 0,
            "blocking_count": 0,
            "diagnostic_count": 0,
            "findings": [],
            "verification_scope": "No standalone References/Bibliography heading found; bidirectional citation check skipped.",
        }

    style_ref_lines = _merge_split_reference_continuations(
        ref_lines,
        numeric=any(NUMERIC_REF_PREFIX_RE.match(ln) for ln in ref_lines),
    )
    resolved_style = detect_citation_style(style_ref_lines, style=style)
    if resolved_style == "numeric":
        findings, counts = audit_numeric_citations(
            body_paragraphs, ref_lines, str(ms_path), check_doi=check_doi
        )
    else:
        findings, counts = audit_author_year_citations(
            body_paragraphs, ref_lines, str(ms_path), check_doi=check_doi
        )

    blocking = [f for f in findings if f.get("severity") != "diagnostic"]
    diagnostics = [f for f in findings if f.get("severity") == "diagnostic"]
    if blocking:
        status = "FINDINGS"
    elif diagnostics:
        status = "PASS_WITH_DIAGNOSTICS"
    else:
        status = "PASS"

    return {
        "status": status,
        "artifact": str(ms_path),
        "style": resolved_style,
        "references_count": counts["references_count"],
        "unparsed_references_count": counts.get("unparsed_reference_lines", 0),
        "citations_extracted": counts["citations_extracted"],
        "blocking_count": len(blocking),
        "diagnostic_count": len(diagnostics),
        "findings": findings,
        "verification_scope": (
            "Bidirectional deterministic string reconciliation between accepted-view body text "
            "(skipping tracked deletions and instrText) and main References list; does not verify "
            "whether cited claims are substantively supported by source papers."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path, help="Path to .docx, .md, or .txt manuscript")
    parser.add_argument(
        "--style",
        choices=("auto", "author-year", "numeric"),
        default="auto",
        help="Citation style (default: auto)",
    )
    parser.add_argument(
        "--check-doi",
        action="store_true",
        help="Emit diagnostic CIT004 for References entries missing a DOI or URL",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON report")
    args = parser.parse_args(argv)

    report = audit_citations(args.manuscript, style=args.style, check_doi=args.check_doi)
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        if report["status"] == "ERROR":
            print(f"ERROR: {report.get('error', 'Unknown error')}")
        elif report["status"] == "SKIPPED_NO_REFERENCES":
            print(f"SKIPPED: no References heading in {report['artifact']}")
        else:
            print(
                f"{report['status']} ({report['style']}): "
                f"{report['citations_extracted']} citation(s), {report['references_count']} ref(s), "
                f"{report['blocking_count']} blocking, {report['diagnostic_count']} diagnostic"
            )
            for item in report["findings"]:
                print(f"  [{item['code']}] ({item['severity']}) {item['message']}")

    if report["status"] == "ERROR":
        return 2
    if report["status"] == "FINDINGS":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
