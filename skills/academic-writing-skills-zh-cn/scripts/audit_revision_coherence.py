#!/usr/bin/env python3
"""Locate places where an edit may have broken the argument, and outline a manuscript.

compare BEFORE AFTER   places to reread after an edit: a ranked list of unchanged
                       sentences that share the edited content, plus pattern cues
outline FILE           section and paragraph skeleton plus in-document cues

Every result is a place to reread, never a verdict. The pattern cues recognize only a
few kinds of break and miss most changes of meaning, so an empty cue list says nothing
about whether the argument holds; the reread list is what the reviewer must work through. Connective, counting and back-reference cues exist for
English, Traditional Chinese and Simplified Chinese. Other languages receive only
the language-neutral checks, and the report says so.

  COHER001  retained opener points back to text that the edit removed or replaced
  COHER002  logical relation between two retained sentences changed
  COHER003  a value or count was changed here but the old one survives elsewhere
  COHER004  an abbreviation lost its definition, or is now used before it
  COHER005  announced number of items differs from the items delivered
  COHER006  pointer to a numbered section that does not exist
  COHER007  retained text changed order
  COHER008  added sentence nearly repeats another sentence
  COHER009  numbered research question is never taken up again (outline only)
  COHER011  headings or paragraph breaks changed around text that was kept
  COHER010  a name was replaced in the edited text but the old one survives elsewhere (English)
"""

from __future__ import annotations

import argparse
from collections import Counter
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_prose_patterns import clean_latex_prose, split_sentences_unified  # noqa: E402
from audit_text_consistency import expand_text_macros  # noqa: E402
from build_context_envelope import _serialize_omml  # noqa: E402

SAME = 0.62       # below this a sentence no longer counts as the same sentence
REREAD_LIMIT = 8  # dependents listed per edited paragraph
MANY_EDITS = 6    # above this, list each dependent once and
MANY_LIMIT = 4    # keep fewer per edited paragraph
REPEAT = 0.86     # near-duplicate threshold for an added sentence

_CJK = re.compile(r"[\u3400-\u9fff]")
_OTHER_CJK = re.compile(r"[\u3040-\u30ff\uac00-\ud7af]")
_EN_COMMON = frozenset("the of and to in is are was were that this for with we by as from on it".split())

# Relation classes. A change of class between two retained sentences is a cue.
_CONNECTIVES: dict[str, tuple[str, ...]] = {
    "contrast": ("however", "nevertheless", "nonetheless", "in contrast", "by contrast", "conversely",
                 "yet", "but", "on the other hand", "然而", "但是", "但", "不過", "不过", "相較之下", "相较之下",
                 "相反", "反之"),
    "result": ("therefore", "thus", "hence", "consequently", "as a result", "accordingly", "for this reason",
               "因此", "所以", "故", "由此", "於是", "于是", "因而", "據此", "据此"),
    "addition": ("moreover", "furthermore", "in addition", "additionally", "similarly", "likewise",
                 "此外", "另外", "同時", "同时", "同樣", "同样", "再者"),
    "example": ("for example", "for instance", "specifically", "in particular",
                "例如", "舉例", "举例", "具體而言", "具体而言", "尤其"),
    "sequence": ("then", "next", "finally", "subsequently", "接著", "接着", "隨後", "随后", "最後", "最后"),
}
_CONNECTIVE_LIST = sorted(((w, kind) for kind, words in _CONNECTIVES.items() for w in words),
                          key=lambda pair: -len(pair[0]))
_BACK_EN = re.compile(
    r"^(?:(?:to|for|in|by|under|given|despite|because of|based on|beyond|with)\s+)?"
    r"(?:these|those|this|that|such|both|the (?:former|latter|same|resulting|above)|they|it)\b", re.I)
_BACK_ZH = re.compile(
    r"^(?:為了|为了|基於|基于|針對|针对|根據|根据|有鑑於|有鉴于|為|为|對於|对于|在)?"
    r"(?:這|这|此|該|该|上述|前述|前者|後者|后者|兩者|两者|其(?!他|它|餘|余|中))")
# "It is well known" and "該國" style openings carry no reference.
_BACK_FALSE = re.compile(r"^(?:it (?:is|was|has been|remains|follows) |that is\b|(?:in|for|throughout|within) this (?:paper|study|work|article|section|chapter|thesis)\b|這裡|这里|此外|這個研究|this (?:paper|study|work|article|section)\b|"
                         r"these (?:authors)\b|此處|此处)", re.I)

_NUM_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "兩": 2, "两": 2, "二": 2, "三": 3,
              "四": 4, "五": 5, "六": 6}
_ANNOUNCE_EN = re.compile(
    r"\b(two|three|four|five|six|[2-6])\s+(?:[a-z-]+\s+){0,2}"
    r"(contributions|reasons|steps|stages|questions|limitations|components|parts|challenges|hypotheses|"
    r"objectives|findings|modules|phases|aims|goals|constraints)\b", re.I)
_ANNOUNCE_ZH = re.compile(
    r"([兩两二三四五六2-6])\s*(?:個|个|項|项|點|点|大|種|种)?\s*(?:主要|核心|關鍵|关键)?\s*"
    r"(貢獻|贡献|原因|步驟|步骤|階段|阶段|問題|问题|限制|組成|组成|挑戰|挑战|假設|假设|目標|目标|發現|发现|模組|模块)")
_ORDINAL_EN = ("first", "second", "third", "fourth", "fifth", "sixth")
_ORDINAL_ZH = ("一", "二", "三", "四", "五", "六")

_NUMBER = re.compile(r"(?<![\w.])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\s?%?(?![\w])", re.ASCII)
_YEAR = re.compile(r"^(?:18|19|20)\d\d$")
_CITATION = re.compile(r"\([^()]*\b(?:19|20)\d\d[a-z]?[^()]*\)|\[[\d,\s–-]+\]|\[@[^\]]+\]|"
                       r"(?:Figs?\.|Figures?|Tables?|Sections?|Eqs?\.|Equations?|圖|图|表|第)\s*S?\d+(?:\.\d+)*", re.I)
_DEFINE = re.compile(r"[(（]\s*(?:([A-Za-z][^()（）,，;；]*)[,，;；]\s*)?([A-Z][A-Za-z]*[A-Z][A-Za-z0-9]*?)s?\s*(?:[,;，；][^()（）]*)?[)）]")
_SECTION_REF = re.compile(r"\b(?:Sections?|Sec\.|§)\s*(\d+(?:\.\d+)*)|第\s*(\d+(?:\.\d+)*)\s*[節节章]", re.I)
_RQ = re.compile(r"\b((?:RQ|SQ))\s?(\d)\b")
_REFERENCES = re.compile(r"^(?:\d+\.?\s*)?(?:references|bibliography|works cited|參考文獻|参考文献|引用文獻|引用文献)\s*$", re.I)


def language_of(text: str) -> str:
    """Return en, zh, or other. Deliberately coarse; it only selects cue lists."""
    if len(_OTHER_CJK.findall(text)) >= 5:
        return "other"
    words = re.findall(r"[A-Za-zÀ-ɏͰ-ӿ]+", text)
    if len(_CJK.findall(text)) > len(words):
        return "zh"
    if not words:
        return "other"
    share = sum(w.lower() in _EN_COMMON for w in words) / len(words)
    return "en" if share >= 0.10 or len(words) < 25 and not re.search(r"[À-ɏͰ-ӿ]", text) else "other"


def read_manuscript(path: Path) -> str:
    """Return prose with Markdown-style headings from .md, .txt, .tex or .docx."""
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return _read_docx(path)
    text = path.read_text(encoding="utf-8-sig")
    if suffix == ".tex":
        text = expand_inputs(text, path.parent, (path.resolve(),))
        text = re.sub(r"\\(sub)?(sub)?section\*?(?:\[[^\]]*\])?\{([^{}]*)\}",
                      lambda m: "\n\n" + "#" * (1 + bool(m[1]) + bool(m[2])) + f" {m[3]}\n\n", text)
        # Displays would otherwise leak caption and cell text into neighbouring prose.
        text = _SYMBOL_RE.sub(lambda m: _SYMBOLS[m[1]] + " ", expand_text_macros(text))
        text = re.sub(r"\\begin\{thebibliography\}(?:\{[^{}]*\})?(.*?)\\end\{thebibliography\}", lambda m: "\n\n\\section{References}\n\n" + "\n\n".join(
            f"{' '.join(entry.split())} [key: {key}]" for key, entry in   # a renamed key breaks its citations
            re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^{}]*)\}(.*?)(?=\\bibitem|\Z)", m[1], re.S)) + "\n\n", text, flags=re.S)
        count, figures = iter(range(1, 1000)), iter(range(1, 1000))
        grids: list[str] = []

        def keep_table(match: re.Match[str]) -> str:
            if match[1].startswith("figure"):
                caption = re.search(r"\\caption(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}", match[0])
                grids.append(f"Figure {next(figures)}. " + " ".join(re.sub(r"[{}]", "", clean_latex_prose(caption[1])).split()) if caption else "")
                return f"\n\nTABLEGRID{len(grids) - 1}X\n\n"
            grids.append(_latex_grid(match[0], next(count)))
            return f"\n\nTABLEGRID{len(grids) - 1}X\n\n"

        def keep_equation(match: re.Match[str]) -> str:
            grids.append("$$" + match[2].strip() + "$$")
            return f"\n\nTABLEGRID{len(grids) - 1}X\n\n"

        text = re.sub(r"\\begin\{((?:equation|align|gather|multline|algorithm|algorithmic)\*?)\}(.*?)\\end\{\1\}", keep_equation, text, flags=re.S)
        text = re.sub(r"(\\)\[(.*?)\\\]", keep_equation, text, flags=re.S)
        text = re.sub(r"\\begin\{((?:table|figure|sidewaystable|wraptable|longtable)\*?)\}.*?\\end\{\1\}", keep_table, text, flags=re.S)
        text = clean_latex_prose(text)
        text = re.sub(r"TABLEGRID(\d+)X", lambda m: grids[int(m[1])], text)
    return text


# Symbols whose loss would hide a reversed comparison.
_SYMBOLS = {"leq": "≤", "le": "≤", "leqslant": "≤", "geq": "≥", "ge": "≥", "geqslant": "≥", "neq": "≠", "ne": "≠", "pm": "±", "mp": "∓",
            "lt": "<", "gt": ">", "ll": "≪", "gg": "≫", "approx": "≈", "sim": "∼", "equiv": "≡", "times": "×", "div": "÷", "cdot": "·",
            "uparrow": "↑", "downarrow": "↓", "rightarrow": "→", "to": "→", "leftarrow": "←", "in": "∈", "notin": "∉", "propto": "∝",
            "infty": "∞", "checkmark": "✓"}
_SYMBOL_RE = re.compile(r"\\(" + "|".join(sorted(_SYMBOLS, key=len, reverse=True)) + r")(?![A-Za-z])\s?")
_LAYOUT = (r"textbf|textit|emph|textrm|textsc|texttt|textsf|text|mathbf|mathrm|mathit|bm|underline|small|footnotesize|scriptsize|tiny|"
           r"normalsize|large|bfseries|itshape|centering|raggedright|raggedleft|arraybackslash|quad|qquad|hfill|hspace|vspace|addlinespace|"
           r"rowcolor|cellcolor|label|protect|makecell|shortstack|endhead|endfirsthead|endfoot|endlastfoot|newline|left|right|mathsf|displaystyle")


def _under_unit(table: dict[str, Any], value: str, unit: str) -> bool:
    """Whether a cell holds the value with its unit, or under a header or beside a row label that names it, such as 72 under "Days"."""
    word = rf"{re.escape(unit.rstrip('s'))}s?(?![A-Za-z])"
    named = re.compile(rf"(?<![A-Za-z]){word}", re.I)
    inside = re.compile(rf"(?<![\d.,])(?<!(?<!\d)[-−]){re.escape(value)}[\s-]*{word}", re.I)
    first = re.compile(rf"[^\d\-−]*{re.escape(value)}(?!\d|[.,]\d)")   # also "72 (5)" and "72 ± 5"
    grid = table["grid"]
    header = grid[0] if grid else []
    labelled = any(named.search(c) for c in header) or any(row and named.search(row[0]) for row in grid[1:])
    for row in grid[1:]:
        for k, cell in enumerate(row):
            if inside.search(cell) or first.match(cell) and (
                    k < len(header) and named.search(header[k]) or k and named.search(row[0]) or not labelled and named.search(table["caption"])):
                return True
    return False


def _latex_grid(table: str, number: int) -> str:
    """A LaTeX table as a caption line and pipe rows, so that its cells can be compared."""
    def plain(value: str) -> str:
        value = re.sub(r"\\(?:multicolumn|multirow)\s*\{[^{}]*\}\s*\{[^{}]*\}", "", value)
        value = re.sub(r"\\(?:top|mid|bottom|c?mid)rule(?:\([^)]*\))?(?:\{[^{}]*\})?|\\hline|\\cline\{[^{}]*\}|\\centering", " ", value)
        value = re.sub(r"\\(?:label|hspace|vspace|rowcolor|cellcolor)\*?(?:\[[^\]]*\])?\{[^{}]*\}", " ", value)
        value = re.sub(rf"\\(?:{_LAYOUT})(?![A-Za-z])\*?\s*", "", value)
        value = re.sub(r"\\([A-Za-z]+)\*?\s*", r"\1 ", value)   # keep the name of anything else, such as \\alpha
        return " ".join(re.sub(r"[{}$]|\\(?=[%&_#$])", "", value).split())

    caption = re.search(r"\\caption(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}", table)
    label = re.search(r"\\label\{([^}]+)\}", table)
    if caption:
        table = table[:caption.start()] + table[caption.end():]
    body = re.search(r"\\begin\{(tabular[x*]?|array|longtable\*?)\}(?:(?<=tabular[x*]\})\{[^{}]*\})?(?:\[[^\]]*\])?\{(?:[^{}]|\{[^{}]*\})*\}(.*?)\\end\{\1\}", table, re.S)
    rows = [[plain(c) for c in re.split(r"(?<!\\)&", row)] for row in re.split(r"\\\\(?:\[[^\]]*\])?", body[2])] if body else []
    lines = [f"Table {number}. {plain(caption[1]) if caption else label[1] if label else ''}", ""]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in rows if any(row)])


def expand_inputs(text: str, root: Path, open_files: tuple[Path, ...]) -> str:
    """Drop comments and put readable \\input and \\include files in place, in document order."""
    def load(match: re.Match[str]) -> str:
        name = match[1].strip()
        for target in (root / name, root / f"{name}.tex"):
            if target.is_file() and target.resolve() not in open_files:
                inner = target.read_text(encoding="utf-8-sig")
                body = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", inner, re.S)
                inner = body[1] if body else inner   # a subfile is a complete document of its own
                return "\n" + expand_inputs(inner, root, (*open_files, target.resolve())) + "\n"
        return match[0]

    return re.sub(r"\\(?:input|include|subfile)\s*\{([^{}]+)\}", load, re.sub(r"(?<!\\)%.*", "", text))


def _read_docx(path: Path) -> str:
    """Effective revised text (tracked insertions kept, deletions dropped)."""
    from xml.etree import ElementTree as ET
    import zipfile

    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    math = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
    skipped = {f"{w}del", f"{w}moveFrom", f"{w}txbxContent"}

    def text_of(node: ET.Element) -> str:
        if node.tag in skipped:
            return ""
        if node.tag == f"{w}t":
            return node.text or ""
        if node.tag == f"{math}oMath":
            return f" {_serialize_omml(node)} "
        if node.tag in (f"{w}tab", f"{w}br"):
            return " "
        return "".join(text_of(child) for child in node)

    def paragraphs(node: ET.Element):
        for child in node:
            if child.tag in skipped:
                continue
            if child.tag in (f"{w}p", f"{w}tbl"):
                yield child
            else:
                yield from paragraphs(child)

    blocks = []
    for para in paragraphs(root):
        if para.tag == f"{w}tbl":
            grid = [[" ".join(text_of(cell).replace("|", "/").split()) for cell in row.iter(f"{w}tc")] for row in para.iter(f"{w}tr")]
            blocks.append("\n".join("| " + " | ".join(row) + " |" for row in grid if any(row)))
            continue
        value = " ".join(text_of(para).split())
        if value and not any(t.text and t.text.strip() for t in para.iter(f"{w}t")):   # a displayed equation
            blocks.append(f"$${value}$$")
            continue
        style = para.find(f"{w}pPr/{w}pStyle")
        level = re.search(r"heading\s*([1-6])", style.get(f"{w}val", ""), re.I) if style is not None else None
        if value:
            blocks.append("#" * int(level[1]) + " " + value if level else value)
    return "\n\n".join(blocks)


def paragraphs_of(text: str) -> list[dict[str, Any]]:
    """Prose paragraphs with their heading. Tables, code, captions and references are left out."""
    text = text.replace("\r\n", "\n")
    text = re.sub(r"^\s{0,3}(```|~~~).*?^\s{0,3}\1[^\n]*$", "", text, flags=re.M | re.S)
    text = re.sub(r"\$\$.*?\$\$", " ", text, flags=re.S)
    text = re.sub(r"^(#{1,6}\s.*)$", r"\n\1\n", text, flags=re.M)
    rows: list[dict[str, Any]] = []
    heading, level, skipping = "", 0, 0   # skipping: level of an open reference list, 0 when none
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block:
            continue
        mark = re.match(r"^(#{1,6})\s+(.+)$", block)
        if mark:
            heading, level = mark[2].strip(), len(mark[1])
            if _REFERENCES.match(heading):
                skipping = level
            if skipping and (skipping == level and _REFERENCES.match(heading) or level > skipping):
                continue
            skipping = 0
            rows.append({"heading": heading, "level": level, "text": "", "sentences": []})
            continue
        if skipping:
            continue
        if _REFERENCES.match(block):   # a plain heading line; any marked heading ends the list
            skipping = 6
            continue
        lines = block.splitlines()
        if sum(line.strip().startswith("|") for line in lines) >= 2:
            continue
        if re.match(r"^\**(?:Figure|Fig\.|Table|圖|图|表)\s*S?\d+(?:[.-]\d+)?[a-z]?\**\s*(?:[.:：|。]|$)", block):
            continue
        # List items are separate statements; wrapped lines are one paragraph.
        items = re.split(r"\n(?=\s*(?:[-*+]|\d+[.)])\s)", block)
        for item in items:
            value = " ".join(item.split())
            value = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", value)
            value = re.sub(r"(?<=[\u3400-\u9fff，。；：！？]) (?=[\u3400-\u9fff])", "", value)
            rows.append({"heading": heading, "level": level, "text": value,
                         "sentences": split_sentences_unified(value)})
    number = 0
    for row in rows:
        if row["text"]:
            number += 1
        row["paragraph"] = number if row["text"] else None
    return rows


_CAPTION = re.compile(r"^[*_]*((?:Table|表)\s*[SA]?\d+(?:[.-]\d+)?)[*_]*\s*[.:：。|]?\s*(.*)$", re.I | re.S)


def tables_of(text: str) -> list[dict[str, Any]]:
    """Pipe tables with the caption next to them. LaTeX and Word tables arrive here as pipe tables too."""
    text = re.sub(r"^\s{0,3}(```|~~~).*?^\s{0,3}\1[^\n]*$", "", text.replace("\r\n", "\n"), flags=re.M | re.S)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    found = []
    for i, block in enumerate(blocks):
        lines = [line.strip() for line in block.splitlines()]
        grid = [[re.sub(r"[*_`]+", "", c).strip() for c in line.strip("|").split("|")] for line in lines
                if line.startswith("|") and not re.fullmatch(r"[|:\s-]+", line)]
        if not grid or sum(line.startswith("|") for line in lines) < 2 and len(grid[0]) < 2:
            continue
        near = [line for line in lines if not line.startswith("|")]
        near += [blocks[k] for k in (i - 1, i + 1) if 0 <= k < len(blocks)]
        caption = next((m for m in map(_CAPTION.match, near) if m), None)
        found.append({"name": caption[1] if caption else f"Table (no caption, number {len(found) + 1})",
                      "caption": " ".join(caption[2].split()) if caption else "", "grid": grid})
    return found


def _outside_prose(text: str) -> dict[str, list[str]]:
    """Text the sentence comparison leaves out: figure captions, displayed equations, and references."""
    text = text.replace("\r\n", "\n")
    found: dict[str, list[str]] = {"figure captions": [], "displayed equations": [], "references": []}
    found["displayed equations"] = [" ".join(m.split()) for m in re.findall(r"\$\$(.*?)\$\$", text, re.S)]
    listing = 0
    for block in re.split(r"\n\s*\n", re.sub(r"^(#{1,6}\s.*)$", r"\n\1\n", re.sub(r"\$\$.*?\$\$", " ", text, flags=re.S), flags=re.M)):
        block = " ".join(block.split())
        mark = re.match(r"^(#{1,6})\s+(.+)$", block)
        if mark and (not listing or len(mark[1]) <= listing):
            listing = len(mark[1]) if _REFERENCES.match(mark[2]) else 0
        elif listing and block:
            found["references"].append(block)
        elif _REFERENCES.match(block):
            listing = 6
        elif re.match(r"^[*_]*(?:Figure|Fig\.|圖|图)\s*S?\d+(?:[.-]\d+)?[a-z]?[*_]*\s*(?:[.:：|。]|$|\s)", block, re.I):
            found["figure captions"].append(block)
    return found


def _outside_cues(before_text: str, after_text: str) -> list[dict[str, Any]]:
    cues = []
    old, new = _outside_prose(before_text), _outside_prose(after_text)
    asks = {"figure captions": "Do the figure and the sentences about it still agree with the caption?",
            "displayed equations": "Do the definitions, symbols, and results that depend on it still agree?",
            "references": "Is each one cited where it is needed, and does every remaining citation have an entry?"}
    for kind in old:
        gone, came = ([x for x in (Counter(a) - Counter(b)).elements()] for a, b in ((old[kind], new[kind]), (new[kind], old[kind])))
        if len(gone) == len(came) == 1 and len(gone[0]) > 110:   # show the place that differs
            start = max(0, next((k for k, (x, y) in enumerate(zip(gone[0], came[0])) if x != y), 0) - 40)
            gone, came = ([("..." if start else "") + x[start:]] for x in (gone[0], came[0]))
        if gone or came:
            show = lambda items: "; ".join(x[:110] for x in items[:4]) + (f" (+{len(items) - 4} more)" if len(items) > 4 else "") or "none"
            cues.append({"code": "COHER013", "at": {"paragraph": None, "sentence": None, "section": kind.capitalize(),
                                                    "search": (came or gone)[0][:90]},
                         "message": f"Changed {kind}. Before: {show(gone)}. Now: {show(came)}. {asks[kind]}"})
    return cues


def _table_cues(before_text: str, after_text: str, after: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Changed cells, and old values or labels that the text still uses."""
    old_tables, new_tables = tables_of(before_text), tables_of(after_text)
    cues, free = [], list(range(len(old_tables)))

    def cells(table: dict[str, Any]) -> list[str]:
        return [c for row in table["grid"] for c in row if c]

    def cue(table: dict[str, Any], message: str) -> None:
        cues.append({"code": "COHER012", "at": {"paragraph": None, "sentence": None, "section": table["name"],
                                                "search": f"{table['name']} {table['caption']}".strip()[:90]}, "message": message})

    now = Counter(c for table in new_tables for c in cells(table))
    kept_numbers = {n for c in now for n in re.findall(r"\d+(?:[.,]\d+)*", c)}
    matches = {}
    for j, table in enumerate(new_tables):   # identical first, so that a new table does not take a kept one's place
        same = next((i for i in free if old_tables[i]["grid"] == table["grid"]), None)
        if same is not None:
            matches[j] = same
            free.remove(same)
    for j, table in enumerate(new_tables):
        if j in matches:
            continue
        rated = [(SequenceMatcher(None, cells(old_tables[i]), cells(table), autojunk=False).ratio()
                  + 0.3 * (old_tables[i]["name"] == table["name"]), -i) for i in free]
        if rated and max(rated)[0] >= 0.4:
            matches[j] = -max(rated)[1]
            free.remove(matches[j])
        else:
            cue(table, "This table is new. Does the text introduce it and report what it shows?")
    for j, i in sorted(matches.items()):
        old, new = old_tables[i], new_tables[j]
        if old["caption"] != new["caption"]:
            cue(new, f"Caption changed. Before: {old['caption'][:160] or 'none'}. Do the cells, units, and sentences about this table still fit?")
        if old["grid"] == new["grid"]:
            continue
        gone = list((Counter(cells(old)) - Counter(cells(new))).elements())
        came = list((Counter(cells(new)) - Counter(cells(old))).elements())
        numbers = {n for c in gone for n in re.findall(r"\d+(?:[.,]\d+)*", c)} - kept_numbers
        numbers = {n for n in numbers if len(re.sub(r"\D", "", n)) >= 2 and not _YEAR.match(n)}
        labels = {c for c in gone if c not in now and re.search(r"[^\W\d_]{2,}", c) and len(c) <= 40}
        spots = []
        for item in after:
            clean = _CITATION.sub(" ", item["text"])
            held = sorted(n for n in numbers if re.search(rf"(?<![\d.,]){re.escape(n)}(?![\d]|[.,]\d)", clean))
            held += sorted(c for c in labels if (c in item["text"] if _CJK.search(c)
                                                 else re.search(rf"(?<!\w){re.escape(c)}(?!\w)", item["text"])))
            if held:
                spots.append(f"P{item['p']} s{item['s']} ({', '.join(held[:3])})")
        text = f"Cells changed (removed: {', '.join(gone[:6]) or 'none'}; added: {', '.join(came[:6]) or 'none'}). "
        text += (f"The text still uses the old: {'; '.join(spots[:8])}{' ...' if len(spots) > 8 else ''}." if spots
                 else "Do the caption, notes, and the sentences about this table still fit?")
        cue(new, text)
    for i in free:
        cue(old_tables[i], "This table was removed. Does the text still point to it or use its values?")
    return cues


def _flat(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for row in rows:
        for n, sentence in enumerate(row["sentences"], 1):
            result.append({"p": row["paragraph"], "s": n, "heading": row["heading"], "text": sentence})
    return result


def _tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_\u3400-\u9fff\u3040-\u30ff]+(?:[.,]\d+)*|[\u3400-\u9fff\u3040-\u30ff]", text.lower())


def _similar(left: str, right: str) -> float:
    a, b = _tokens(left), _tokens(right)
    if not a or not b or 2 * min(len(a), len(b)) / (len(a) + len(b)) < SAME:
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def _align(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[int, int]:
    """Map after-index to before-index: exact matches first, then the closest edit."""
    pairs: dict[int, int] = {}
    where: dict[str, list[int]] = {}
    for i, item in enumerate(before):
        where.setdefault(" ".join(_tokens(item["text"])), []).append(i)
    for j, item in enumerate(after):
        found = where.get(" ".join(_tokens(item["text"])))
        if found:
            pairs[j] = found.pop(0)
    free_b = sorted(set(range(len(before))) - set(pairs.values()))
    free_a = [j for j in range(len(after)) if j not in pairs]
    scored = sorted(((_similar(before[i]["text"], after[j]["text"]), -abs(i - j), j, i)
                     for j in free_a for i in free_b), reverse=True)
    used: set[int] = set()
    for score, _near, j, i in scored:
        if score >= SAME and j not in pairs and i not in used:
            pairs[j] = i
            used.add(i)
    return pairs


def _connective(sentence: str) -> tuple[str, str] | None:
    value = sentence.lstrip("*_“\"「 ").lower()
    for word, kind in _CONNECTIVE_LIST:
        if value.startswith(word) and (_CJK.match(word) or not value[len(word):len(word) + 1].isalnum()):
            if word == "故" and not value.startswith(("故本", "故此", "故，", "故以")):
                continue
            return word, kind
    return None


def _points_back(sentence: str) -> str | None:
    value = sentence.lstrip("*_“\"「 ")
    if _BACK_FALSE.match(value):
        return None
    match = _BACK_EN.match(value) or _BACK_ZH.match(value)
    if match:
        return match[0]
    link = _connective(value)
    return link[0] if link and link[1] in ("contrast", "result") else None


def _spot(item: dict[str, Any]) -> str:
    return item["heading"] if item["p"] is None else f"P{item['p']} s{item['s']}"


def _place(item: dict[str, Any]) -> dict[str, Any]:
    text = item["text"]
    return {"paragraph": item["p"], "sentence": item["s"], "section": item["heading"],
            "search": text if len(text) <= 90 else text[:87] + "..."}


def _numbers(sentence: str) -> set[str]:
    clean = _CITATION.sub(" ", sentence)
    found = set()
    for value in _NUMBER.findall(clean):
        value = value.replace(" ", "").replace("−", "-").lstrip("+")
        digits = re.sub(r"\D", "", value)
        # Bare small integers and years recur for unrelated reasons.
        if not _YEAR.match(value) and (len(digits) >= 3 or "%" in value or "." in value):
            found.add(value)
    # Two digits count only with the unit that follows them: '72 days' and '72 wells' are different things.
    found |= {f"{n} {unit}" for n, unit in re.findall(r"(?<![\w.,-])(\d{2})\s?([\u4e00-\u9fff]|[a-z]{3,})", clean)}
    return found


def _periods(sentence: str) -> set[tuple[int, int]]:
    return {(int(a), int(b)) for a, b in re.findall(
        r"(?<!\d)((?:19|20)\d{2})\s*年?\s*(?:[-–—~～至到]|to|and|through)\s*((?:19|20)\d{2})(?!\d)", _CITATION.sub(" ", sentence))
        if int(a) < int(b)}


_COUNTED_EN = re.compile(
    r"\b(two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\s+((?:[A-Za-z-]+\s+){0,2}?[a-z]+s)\b", re.I)
_COUNTED_ZH = re.compile(r"([兩两二三四五六七八九十]|(?<!\d)\d{1,2})\s*(?:個|个|種|种|項|项|組|组|類|类|群|座|口|條|条|處|处)(?:主要|不同)?([\u4e00-\u9fff]{2})")


def _counted(sentence: str) -> dict[str, set[str]]:
    """Counted things in a sentence: 'three UMAP clusters' gives {'clusters': {'three'}}."""
    found: dict[str, set[str]] = {}
    for match in _COUNTED_EN.finditer(sentence):
        found.setdefault(match[2].split()[-1].lower(), set()).add(match[1].lower())
    for match in _COUNTED_ZH.finditer(sentence):
        found.setdefault(match[2], set()).add(match[1])
    return found


_SPELLED = {2: ("two", "兩", "两", "二"), 3: ("three", "三"), 4: ("four", "四"), 5: ("five", "五"), 6: ("six", "六")}


def _years(sentence: str) -> set[str]:
    """Years named one by one. A range such as 2013-2020 is a period, not a list."""
    text = re.sub(r"\b(?:19|20)\d{2}\s*(?:[-–—~至到]|to)\s*(?:19|20)\d{2}", " ", _CITATION.sub(" ", sentence))
    return set(re.findall(r"(?<![\d.])(?:19|20)\d{2}(?![\d.]*\d)", text))


# A capitalized word inside a sentence that is not part of a longer proper name or a citation.
_LABEL = re.compile(r"(?<=[a-z,;:] )[*_]{0,2}([A-Z][a-z]{2,})\b(?!['’]s?|-|\s+(?:[A-Z&(]|et al|and [A-Z])|\s*\(\d)")


def _phrases(text: str) -> Counter[str]:
    """Two- and three-word English names, singular, and one-word labels such as the 'History' condition."""
    found: Counter[str] = Counter(m[1] for m in _LABEL.finditer(_CITATION.sub(" ", text)) if m[1].lower() not in _EN_COMMON)
    # Coined one-word names: Self-Guided, HaltRank, WLD.
    found.update(re.findall(r"\b(?:[A-Z][a-z]+-[A-Z][a-z]+|[A-Z][a-z]+[A-Z]\w*|[A-Z]{3,})\b", _CITATION.sub(" ", text)))
    for part in re.split(r"[^\w\s-]+", text.lower()):
        words = [w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w for w in part.split()]
        for size in (2, 3):
            for k in range(len(words) - size + 1):
                name = words[k:k + size]
                if all(re.fullmatch(r"[a-z][a-z-]{2,}", w) and w not in _EN_COMMON for w in name):
                    found[" ".join(name)] += 1
    return found


_ZH_ORDINARY = frozenset(
    "因此 所以 但是 然而 不過 不过 而且 並且 并且 以及 可以 能夠 能够 顯示 显示 表示 指出 發現 发现 認為 认为 使用 採用 采用 利用 進行 进行 "
    "增加 減少 减少 上升 下降 提高 降低 提升 本文 我們 我们 他們 他们 這些 这些 這個 这个 此外 另外 其中 由於 由于 因為 因为 如果 雖然 虽然 "
    "主要 重要 明顯 明显 顯著 显著 可能 需要 目前 過去 过去 首先 其次 最後 最后 結果 结果 說明 说明 探討 探讨 分析 比較 比较 較高 较高 較低 较低".split())


def _zh_rename_cues(before: list[dict[str, Any]], after: list[dict[str, Any]], pairs: dict[int, int], shown: list[dict[str, Any]] = ()) -> list[dict[str, Any]]:
    """The same Chinese word replaced by the same new word in two or more sentences, while the old one survives."""
    swaps: Counter[tuple[str, str, tuple[str, str]]] = Counter()
    for j, i in pairs.items():
        old, new = before[i]["text"], after[j]["text"]
        if old == new or not re.search(r"[\u3400-\u9fff]", old):
            continue
        seen = set()
        for op, a1, a2, b1, b2 in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if op != "replace":
                continue
            core = (old[a1:a2], new[b1:b2])
            spans = [(a1, a2, b1, b2)]
            if a2 - a1 == 1 or b2 - b1 == 1:   # 淹水 -> 淹沒, 河道 -> 水道: the shared character is before or after
                spans = [(a1 - 1, a2, b1 - 1, b2)] * bool(a1 and b1) + [(a1, a2 + 1, b1, b2 + 1)]
            for i1, i2, j1, j2 in spans:
                was, now = old[i1:i2], new[j1:j2]
                if all(re.fullmatch(r"[\u3400-\u9fff]{2,8}", w) and w not in _ZH_ORDINARY for w in (was, now)):
                    seen.add((was, now, core))
        swaps.update(seen)
    all_before = " ".join(item["text"] for item in before)
    cues = []
    everything = " ".join(item["text"] for item in [*after, *shown])
    done: set[tuple[str, str]] = set()
    for (was, now, core), n in sorted(swaps.items(), key=lambda kv: (-kv[1], -everything.count(kv[0][0]))):
        if core in done:
            continue
        left = [item for item in [*after, *shown] if was in item["text"]]
        if n >= 2 and left and now not in all_before:
            done.add(core)
            spots = "、".join(map(_spot, left[:8])) + (" ..." if len(left) > 8 else "")
            cues.append({"code": "COHER010", "at": _place(left[0]), "message":
                         f"「{was}」 became 「{now}」 in {n} edited sentences, but it remains in "
                         f"{len(left)} other sentence(s) or displays: {spots}. If this is one concept, use one name throughout."})
    return cues[:3]


def _rename_cues(before: list[dict[str, Any]], after: list[dict[str, Any]], pairs: dict[int, int], shown: list[dict[str, Any]] = ()) -> list[dict[str, Any]]:
    """A repeated name that left the edited sentences, where a similar new name appeared, but survives elsewhere."""
    same = {pairs[j]: j for j in pairs if _wording(before[pairs[j]]["text"]) == _wording(after[j]["text"])}
    touched = set(range(len(after))) - set(same.values())
    old = sum((_phrases(before[i]["text"]) for i in range(len(before)) if i not in same), Counter())
    new = sum((_phrases(after[j]["text"]) for j in touched), Counter())
    all_before = _phrases(". ".join(item["text"] for item in before))
    fresh = [name for name, n in new.items() if n >= 2 and name not in all_before]
    gone = [before[i]["text"] for i in range(len(before)) if i not in same]
    came = [after[j]["text"] for j in sorted(touched)]

    def replacement(name: str) -> str | None:
        """New name that stands in at least two sentences otherwise close to ones that held the old name."""
        seen: Counter[str] = Counter()
        for old_text in (t for t in gone if name in _phrases(t)):
            close = max(came, key=lambda t: _similar(old_text, t), default="")
            if close and _similar(old_text, close) >= 0.45:
                seen.update({f for f in fresh if f in _phrases(close)})
        best = max(seen, key=lambda f: (seen[f], len(f)), default=None)
        return best if best and seen[best] >= 2 else None

    cues, named = [], []
    for name in sorted((n for n, c in old.items() if c >= 2 and n not in new), key=lambda n: (-old[n], -len(n))):
        left = [item for j, item in enumerate(after) if j not in touched and name in _phrases(item["text"])]
        left += [item for item in shown if name in _phrases(item["text"])]
        new_name = replacement(name) if left and fresh else None
        if not new_name or any(set(name.split()) & set(seen.split()) for seen in named):
            continue
        named.append(name)
        spots = ", ".join(map(_spot, left[:8])) + (" ..." if len(left) > 8 else "")
        cues.append({"code": "COHER010", "at": _place(left[0]), "message":
                     f"'{name}' left the edited sentences, where '{new_name}' is new, but it "
                     f"remains in {len(left)} other sentence(s): {spots}. If this is one concept, use one name throughout."})
    return cues[:3]


def _layout_cues(rows_b: list[dict[str, Any]], rows_a: list[dict[str, Any]], before: list[dict[str, Any]],
                 after: list[dict[str, Any]], pairs: dict[int, int]) -> list[dict[str, Any]]:
    """Changed headings, and paragraphs that were merged or split without other edits."""
    if not after:
        return []
    cues = []
    old, new = ([(r["heading"], r["level"]) for r in rows if not r["text"]] for rows in (rows_b, rows_a))
    rest = iter(new)
    if all(name in rest for name in old) and all(before[i]["heading"] == after[j]["heading"] for j, i in pairs.items()):
        old = new   # sections were only added, as when drafting one after another
    if old != new:
        lost, gained = ([name for name, _ in (Counter(x) - Counter(y)).elements()] for x, y in ((old, new), (new, old)))
        at = next((item for item in after if item["heading"] in gained), after[0])
        cues.append({"code": "COHER011", "at": _place(at), "message":
                     f"Headings changed (removed: {', '.join(lost[:4]) or 'none'}; added: {', '.join(gained[:4]) or 'none'}; "
                     "or reordered). Does the text under each heading still do that section's job?"})
    regrouped = [j for j in range(1, len(after)) if j in pairs and pairs.get(j - 1) == pairs[j] - 1
                 and (after[j]["p"] == after[j - 1]["p"]) != (before[pairs[j]]["p"] == before[pairs[j] - 1]["p"])]
    if regrouped:
        places = ", ".join(dict.fromkeys(f"P{after[j]['p']}" for j in regrouped[:8]))
        cues.append({"code": "COHER011", "at": _place(after[regrouped[0]]), "message":
                     f"Paragraphs were merged or split at {places}. Does each paragraph still have one main point?"})
    return cues


def _content(sentence: str) -> set[str]:
    words = {w for w in re.findall(r"[^\W\d_\u3400-\u9fff]{4,}", sentence.lower())
             if w not in _EN_COMMON}
    chars = re.findall(r"[\u3400-\u9fff]+", sentence)
    return words | {run[k:k + 2] for run in chars for k in range(len(run) - 1)}


def _count_cues(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compare an announced count with ordinals that follow in the same passage."""
    cues = []
    prose = [r for r in rows if r["text"]]
    for i, row in enumerate(prose):
        for pattern, ordinals, zh in ((_ANNOUNCE_EN, _ORDINAL_EN, False), (_ANNOUNCE_ZH, _ORDINAL_ZH, True)):
            for n, sentence in enumerate(row["sentences"]):
                match = pattern.search(sentence)
                if not match:
                    continue
                raw = match[1].lower()
                count = _NUM_WORDS.get(raw) or int(raw)
                same_section = [r for r in prose[i + 1:i + 1 + count] if r["heading"] == row["heading"]]
                following = [sentence[match.end():]] + row["sentences"][n + 1:] + [
                    s for r in same_section for s in r["sentences"]]
                seen = 0
                for position, word in enumerate(ordinals, 1):
                    form = rf"第{word}(?![節节章次])|其{word}" if zh else rf"^(?:the\s+)?{word}(?:ly)?\b|[:;,]\s+(?:and\s+)?(?:the\s+)?{word}(?:ly)?\b"
                    if any(re.search(form, s, re.I) for s in following):
                        seen = position
                    elif not zh and position == count and seen == count - 1 and any(
                            re.search(r"^(?:finally|lastly)\b|[;,]\s+(?:and\s+)?(?:finally|lastly)\b", s, re.I) for s in following):
                        seen = position
                    elif zh and position == count and seen == count - 1 and any(re.search(r"最後|最后", s) for s in following):
                        seen = position
                    else:
                        break
                # Fewer than two ordinals means that the list is not enumerated this way.
                if seen >= 2 and seen != count or seen == 1 and count == 2:
                    item = {"p": row["paragraph"], "s": n + 1, "heading": row["heading"], "text": sentence}
                    cues.append({"code": "COHER005", "at": _place(item), "message":
                                 f"The text announces {count} {match[2]} but {seen} can be counted. Which is right?"})
    return cues


def _definitions(sentence: str) -> list[str]:
    """Abbreviations expanded in this sentence. A list in brackets, '(MSA, large-kernel conv)', is not one."""
    found = []
    for match in _DEFINE.finditer(sentence):
        letters = [c.lower() for c in match[2] if c.isalpha()]
        if match[1]:   # 水位降幅（drawdown, DD）: the words inside the brackets spell it out
            if _in_order(letters, match[1].lower()):
                found.append(match[2])
            continue
        before = sentence[max(0, match.start() - 14 * len(letters) - 20):match.start()].lower()
        if not _CJK.search(before):
            starts = [m.start() for m in re.finditer(rf"\b{re.escape(letters[0])}", before)]
            if not any(_in_order(letters, before[at:]) for at in starts):
                continue
        found.append(match[2])
    return found


def _in_order(letters: list[str], text: str) -> bool:
    rest = iter(text)
    return all(letter in rest for letter in letters)


def _abbreviation_cues(flat: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cues = []
    defined: dict[str, int] = {}
    for i, item in enumerate(flat):
        for name in _definitions(item["text"]):
            if not re.search(r"\d{4}", name):
                defined.setdefault(name, i)
    for name, at in defined.items():
        use = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(name)}s?(?![A-Za-z0-9])")
        in_body = [i for i, item in enumerate(flat[:at])
                   if use.search(item["text"]) and item["p"] != flat[at]["p"] and not re.match(r"abstract|摘要", item["heading"], re.I)]
        if in_body:
            cues.append({"code": "COHER004", "name": name, "at": _place(flat[in_body[0]]),
                         "related": _place(flat[at]),
                         "message": f"{name} is used here but expanded only later. Move the expansion to first use."})
    return cues


def _section_cues(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    numbered = set()
    for row in rows:
        if not row["text"]:
            match = re.match(r"^(?:第\s*)?(\d+(?:\.\d+)*)\.?(?:\s|[節节章]|$)", row["heading"])
            if match:
                numbered.add(match[1])
    if len(numbered) < 2:
        return []
    cues = []
    for item in _flat(rows):
        # A pointer into another work ("Section 3 of Smith") is not checked.
        for match in _SECTION_REF.finditer(item["text"]):
            target = match[1] or match[2]
            if target not in numbered and not re.match(r"\s+(?:of|in)\s+[A-Z]", item["text"][match.end():]):
                cues.append({"code": "COHER006", "target": target, "at": _place(item),
                             "message": f"No numbered heading {target} exists. Update or remove this pointer."})
    last = max(int(n.split(".")[0]) for n in numbered)
    ahead = [cue for cue in cues if int(cue["target"].split(".")[0]) > last]
    if len(ahead) > 1:   # typical while drafting: say it once
        names = ", ".join(dict.fromkeys(cue["target"] for cue in ahead))
        cues = [cue for cue in cues if cue not in ahead] + [{**ahead[0], "target": names, "message":
                f"Sections {names} are named but not written yet. Ignore this while drafting; fix it before submission."}]
    return cues


def _question_cues(flat: list[dict[str, Any]], headings: list[str] = ()) -> list[dict[str, Any]]:
    seen: dict[str, list[int]] = {}
    for i, item in enumerate(flat):
        for kind, n in _RQ.findall(item["text"]):
            seen.setdefault(kind + n, []).append(i)
    if len(seen) < 2:
        return []
    answered = {name for name, at in seen.items() if len({flat[i]["heading"] for i in at}) > 1}
    answered |= {kind + n for heading in headings for kind, n in _RQ.findall(heading)}
    if not answered:   # The paper may answer without repeating labels.
        return []
    return [{"code": "COHER009", "at": _place(flat[at[0]]), "message":
             f"{name} is posed here and not named in any other section, unlike the other questions. Where is it answered?"}
            for name, at in seen.items() if name not in answered]


def _labelled_question_cues(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """'We ask two questions' followed by paragraphs that open with SQ1, SQ2 and SQ3."""
    cues = []
    for i, row in enumerate(rows):
        for n, sentence in enumerate(row["sentences"]):
            match = re.search(r"\b(two|three|four|five|six|[2-9])\s+(?:[a-z]+\s+){0,2}(?:questions|hypotheses|objectives|aims)\b"
                              r"|([兩两二三四五六2-6])\s*(?:個|个|項|项)(?:研究|科學|科学)?(?:問題|问题|假設|假设|目標|目标)", sentence, re.I)
            if not match:
                continue
            labels: dict[str, set[int]] = {}
            for later in rows[i + 1:i + 8]:
                label = re.match(r"[\s*_(]*(SQ|RQ|Q|H|O)\s?(\d)\b", later["sentences"][0]) if later["sentences"] else None
                if label:
                    labels.setdefault(label[1], set()).add(int(label[2]))
                elif labels:
                    break
            raw = (match[1] or match[2]).lower()
            count = int(raw) if raw.isdigit() else next(k for k, forms in _SPELLED.items() if raw in forms)
            for name, found in labels.items():
                if len(found) >= 2 and len(found) != count:
                    item = {"p": row["paragraph"], "s": n + 1, "heading": row["heading"], "text": sentence}
                    cues.append({"code": "COHER005", "at": _place(item), "message":
                                 f"{count} announced, but {len(found)} labelled items follow ({name}{min(found)}-{name}{max(found)})."})
    return cues


_QUESTION_LABEL = re.compile(r"(?<![A-Za-z])(?:RQ|SQ)\s?(\d)(?!\d)|研究(?:問題|问题)\s*([一二三四五六1-6])(?![個个項项年月0-9])")
_QUESTION_COUNT = re.compile(r"\b(two|three|four|five|six|[2-6])\s+(?:[a-z]+\s+)?(?:research|scientific)\s+questions\b"
                             r"|([兩两二三四五六2-6])\s*(?:個|个|項|项)(?:研究|科學|科学)(?:問題|问题)", re.I)


def _as_number(word: str) -> int:
    return int(word) if word.isdigit() else next(k for k, forms in {1: ("一",), **_SPELLED}.items() if word.lower() in forms)


def _posed_question_cues(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Counts and labels anywhere in the text that do not fit the list in which the questions are posed."""
    best: list[int] = []
    run: list[int] = []
    for row in rows:
        label = _QUESTION_LABEL.match(row["sentences"][0].lstrip("*_( （")) if row["sentences"] else None
        number = _as_number(label[1] or label[2]) if label else None
        if number is not None and number == (run[-1] + 1 if run else 1):
            run.append(number)
        else:
            run = [1] if number == 1 else []
        best = max(best, run[:], key=len)
    if len(best) < 2:
        return []
    cues = []
    for item in _flat(rows):
        for match in _QUESTION_COUNT.finditer(item["text"]):
            if _as_number(match[1] or match[2]) != len(best):
                cues.append({"code": "COHER005", "at": _place(item), "message":
                             f"{_as_number(match[1] or match[2])} announced, but {len(best)} research questions are posed."})
        extra = sorted({n for n in (_as_number(m[1] or m[2]) for m in _QUESTION_LABEL.finditer(item["text"])) if n > len(best)})
        if extra:
            cues.append({"code": "COHER009", "at": _place(item), "message":
                         f"Question {', '.join(map(str, extra))} is named here, but only {len(best)} are posed."})
    return cues


def structure_cues(text: str) -> list[dict[str, Any]]:
    """Cues that need only one version of the manuscript."""
    rows = paragraphs_of(text)
    flat = _flat(rows)
    counted = _count_cues(rows) + _labelled_question_cues(rows)
    known = {cue["at"]["search"] for cue in counted}
    return counted + [c for c in _posed_question_cues(rows) if c["at"]["search"] not in known or c["code"] == "COHER009"] + _abbreviation_cues(flat) + _section_cues(rows) + _question_cues(
        flat, [r["heading"] for r in rows if not r["text"]])


def _moved(pairs: dict[int, int]) -> set[int]:
    """After-indexes outside the longest run that keeps the original order."""
    order = sorted(pairs)
    best: list[int] = []
    tails: list[int] = []
    back: dict[int, int | None] = {}
    from bisect import bisect_left
    values: list[int] = []
    for j in order:
        k = bisect_left(values, pairs[j])
        back[j] = tails[k - 1] if k else None
        if k == len(values):
            values.append(pairs[j])
            tails.append(j)
        else:
            values[k] = pairs[j]
            tails[k] = j
    node = tails[-1] if tails else None
    while node is not None:
        best.append(node)
        node = back[node]
    return set(order) - set(best)


_STOP = _EN_COMMON | frozenset(
    "our its their they them these those which when where while than then also has have had been can may not but "
    "all any each both more most such into only other between using used use show shows does did will would".split())
_COUNT_WORDS = {**{w: w for w in ("one", "two", "three", "four", "five", "six")},
                "first": "one", "second": "two", "third": "three", "fourth": "four", "fifth": "five", "sixth": "six"}


def _terms(sentence: str) -> set[str]:
    """Content terms for finding dependents, with counts, ordinals and plain numbers kept."""
    found = set()
    for word in re.findall(r"[^\W\d_\u3400-\u9fff]{3,}", sentence.lower()):
        if word in _COUNT_WORDS:
            found.add("#" + _COUNT_WORDS[word])
        elif word not in _STOP:
            if len(word) > 4:
                word = re.sub(r"(?:ies|ing|ed|es|s|e|y)$", "", word)
            found.add(word)
    for run in re.findall(r"[\u3400-\u9fff]+", sentence):
        found |= {run[k:k + 2] for k in range(len(run) - 1)}
        found |= {"#" + n for n in re.findall(r"[兩两二三四五六](?=[個个項项點点種种步])", run.replace("两", "兩").replace("二", "兩"))}
    return found | {n.rstrip(".,") for n in re.findall(r"\d+(?:[.,]\d+)*", sentence)}


def _wording(sentence: str) -> str:
    """Sentence without numeric citations or spacing, so renumbered references are not edits."""
    return re.sub(r"\[\d[\d,;\s–-]*\]|\s+", "", sentence)


def _reread(before, after, pairs, moved, limit: int = REREAD_LIMIT) -> list[dict[str, Any]]:
    """Unchanged sentences most likely to depend on each edited paragraph, best first."""
    from math import log

    terms_a = [_terms(item["text"]) for item in after]
    total = len(after)
    df: dict[str, int] = {}
    for terms in terms_a:
        for term in terms:
            df[term] = df.get(term, 0) + 1
    back = {i: j for j, i in pairs.items()}
    altered: dict[int, set[str]] = {}   # after paragraph -> terms the edit added or removed
    context: dict[int, set[str]] = {}   # after paragraph -> terms merely present in edited sentences
    edited: set[int] = set()

    def note(paragraph: int, old: set[str], new: set[str]) -> None:
        altered.setdefault(paragraph, set()).update(old ^ new)
        context.setdefault(paragraph, set()).update(old & new)

    for j, item in enumerate(after):
        old = before[pairs[j]]["text"] if j in pairs else None
        if old is None or _wording(old) != _wording(item["text"]):
            edited.add(j)
            note(item["p"], _terms(old) if old else set(), terms_a[j])
        elif j in moved:
            edited.add(j)
            note(item["p"], set(), terms_a[j])
    for i, item in enumerate(before):
        if i not in back and after:   # removed: attach to the nearest surviving neighbour
            near = min(back, key=lambda k: (before[k]["p"] != item["p"], abs(k - i)), default=None)
            note(after[back[near]]["p"] if near is not None else after[0]["p"], _terms(item["text"]), set())
    result, scores = [], {}
    for paragraph in sorted(altered):
        ranked = []
        for j, item in enumerate(after):
            if j in edited:
                continue
            # A term changed by the edit is stronger evidence than one it kept.
            weight = {t: (2 if t in altered[paragraph] else 1) * log(1 + total / df[t])
                      for t in terms_a[j] & (altered[paragraph] | context[paragraph])}
            if weight:
                ranked.append((sum(weight.values()), -j, weight))
        ranked.sort(key=lambda row: row[:2], reverse=True)
        for score, neg, _w in ranked[:limit]:
            if score > scores.get(-neg, (0.0, 0))[0]:
                scores[-neg] = (score, paragraph)
        places = [{**_place(after[-neg]), "shares": [t.lstrip("#") for t in sorted(w, key=w.get, reverse=True)[:5]]}
                  for _score, neg, w in ranked[:limit]]
        # What follows may point back without repeating a word ("the above exceptions").
        listed = {-neg for _score, neg, _w in ranked[:limit]}
        here = [j for j in edited if after[j]["p"] == paragraph]
        follows = {max(here) + 1} if here else set()
        follows.add(next((j for j, item in enumerate(after) if item["p"] > paragraph), -1))
        places = [{**_place(after[j]), "shares": ["(follows the edit)"]} for j in sorted(follows)
                  if 0 <= j < total and j not in edited and j not in listed] + places
        result.append({"edited_paragraph": paragraph, "reread": places,
                       "not_listed": max(0, len(ranked) - limit)})
    if len(result) > MANY_EDITS:
        # A whole-manuscript revision would repeat the same sentences; keep each under its strongest edit.
        owner = {(_place(after[j])["paragraph"], _place(after[j])["sentence"]): p for j, (_s, p) in scores.items()}
        for group in result:
            kept = [at for at in group["reread"] if at["shares"] == ["(follows the edit)"]
                    or owner[at["paragraph"], at["sentence"]] == group["edited_paragraph"]]
            group["listed_elsewhere"] = len(group["reread"]) - len(kept)
            group["reread"] = kept[:MANY_LIMIT]
            group["not_listed"] += max(0, len(kept) - MANY_LIMIT)
    return result


def compare(before_text: str, after_text: str) -> dict[str, Any]:
    rows_b, rows_a = paragraphs_of(before_text), paragraphs_of(after_text)
    before, after = _flat(rows_b), _flat(rows_a)
    pairs = _align(before, after)
    back = {i: j for j, i in pairs.items()}
    cues: list[dict[str, Any]] = []
    tables = tables_of(after_text)

    for j, item in enumerate(after):
        i = pairs.get(j)
        if i is None:
            continue
        old_prev = before[i - 1] if i and before[i - 1]["heading"] == before[i]["heading"] else None
        new_prev = after[j - 1] if j and after[j - 1]["heading"] == item["heading"] else None
        same_link = (old_prev is None and new_prev is None) or (
            old_prev is not None and new_prev is not None and pairs.get(j - 1) == i - 1)
        old_link, new_link = _connective(before[i]["text"]), _connective(item["text"])
        opener = _points_back(item["text"])
        if opener and not same_link and _points_back(before[i]["text"]):
            cues.append({"code": "COHER001", "at": _place(item),
                         "was_after": _place(old_prev) if old_prev else None,
                         "now_after": _place(new_prev) if new_prev else None,
                         "message": f"'{opener}' relied on the sentence that used to come before it. "
                                    "Does the new predecessor still supply what it refers to?"})
        old_kind, new_kind = old_link and old_link[1], new_link and new_link[1]
        if same_link and old_prev is not None and old_kind != new_kind and (
                old_kind in ("contrast", "result") or new_kind in ("contrast", "result")):
            cues.append({"code": "COHER002", "at": _place(item), "message":
                         f"The stated relation to the previous sentence changed from {old_kind or 'none'} to "
                         f"{new_kind or 'none'}. Do the two sentences support the new relation?"})
        lost = _numbers(before[i]["text"]) - _numbers(item["text"])
        gained = _numbers(item["text"]) - _numbers(before[i]["text"])
        if lost and gained:
            topic = _content(before[i]["text"])
            for k, other in enumerate(after):
                shared = _numbers(other["text"]) & lost
                if k != j and shared and (len(shared) >= 2 or len(topic & _content(other["text"])) >= 2):
                    cues.append({"code": "COHER003", "at": _place(other), "related": _place(item), "message":
                                 f"{', '.join(sorted(shared))} was replaced in paragraph {item['p']} "
                                 "but remains here. Is this the same quantity?"})
            for table in tables:
                held = sorted(n for n in lost if " " in n and _under_unit(table, *n.split()[:2]))
                held += sorted(n for n in lost if " " not in n and any(
                    re.search(rf"(?<![\d.,]){re.escape(n.strip('-%'))}(?![\d]|[.,]\d)", c) for row in table["grid"] for c in row))
                if held:
                    cues.append({"code": "COHER003", "at": {"paragraph": None, "sentence": None, "section": table["name"],
                                                            "search": f"{table['name']} {table['caption']}".strip()[:90]},
                                 "related": _place(item), "message":
                                 f"{', '.join(held)} was replaced in paragraph {item['p']} but remains in this table. Which one is right?"})
        for start, end in _periods(before[i]["text"]) - _periods(item["text"]) if _periods(item["text"]) else ():
            length = end - start + 1
            span = {str(length), *_SPELLED.get(length, ()), *({"ten", "十", "decade"} if length == 10 else ())}
            for k, other in enumerate(after):
                if k == j:
                    continue
                spelled = re.search(rf"(?<![\d.])(?:{'|'.join(span)})[\s-]*(?:years?\b|年(?!代))|\b(?:the|a|this)\s+decade\b" if length == 10
                                    else rf"(?<![\d.])(?:{'|'.join(span)})[\s-]*(?:years?\b|年(?!代))", _CITATION.sub(" ", other["text"]), re.I)
                if (start, end) in _periods(other["text"]) or spelled:
                    cues.append({"code": "COHER003", "at": _place(other), "related": _place(item), "message":
                                 f"The period {start}-{end} changed in paragraph {item['p']}. Does the old period or its length still belong here?"})
        years_b, years_a = _years(before[i]["text"]), _years(item["text"])
        if len(years_b) >= 2 and years_a and years_a != years_b:
            size = {str(len(years_b)), *_SPELLED.get(len(years_b), ())}
            for k, other in enumerate(after):
                if k == j:
                    continue
                held = _counted(other["text"])
                old_count = [n for noun in ("years", "年份", "年度") for n in held.get(noun, set()) & size]
                waves = re.search(rf"\b(?:{'|'.join(size)})[\s-](?:survey[\s-])?(?:waves?|rounds?|time[\s-]points?)\b"
                                  rf"|(?:{'|'.join(size)})(?:波|輪|轮)", _CITATION.sub(" ", other["text"]), re.I)
                cited = _CITATION.search(other["text"])   # another study's waves
                if _years(other["text"]) == years_b or old_count or waves and not cited:
                    cues.append({"code": "COHER003", "at": _place(other), "related": _place(item), "message":
                                 f"The years listed in paragraph {item['p']} changed from {', '.join(sorted(years_b))} to "
                                 f"{', '.join(sorted(years_a))}. Does the old set or its count still belong here?"})
        counted_b, counted_a = _counted(before[i]["text"]), _counted(item["text"])
        for noun in counted_b.keys() & counted_a.keys():
            old_counts = counted_b[noun] - counted_a[noun]
            if not old_counts or not counted_a[noun] - counted_b[noun]:
                continue
            for k, other in enumerate(after):
                stale = _counted(other["text"]).get(noun, set()) & old_counts
                if k != j and stale:
                    cues.append({"code": "COHER003", "at": _place(other), "related": _place(item), "message":
                                 f"The count of '{noun}' changed in paragraph {item['p']}, but "
                                 f"'{', '.join(sorted(stale))}' remains here. Is this the same set?"})

    abbreviations_b = {name for item in before for name in _definitions(item["text"])}
    abbreviations_a = {name for item in after for name in _definitions(item["text"])}
    for name in sorted(abbreviations_b - abbreviations_a):
        use = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(name)}s?(?![A-Za-z0-9])")
        first = next((item for item in after if use.search(item["text"])), None)
        if first:
            cues.append({"code": "COHER004", "at": _place(first), "message":
                         f"The edit removed the expansion of {name}, which is still used."})

    def fresh(found: list[dict[str, Any]], old: list[dict[str, Any]], key) -> list[dict[str, Any]]:
        known = {key(cue) for cue in old}
        return [cue for cue in found if key(cue) not in known]

    cues += fresh(_abbreviation_cues(after), _abbreviation_cues(before), lambda c: c["name"])
    cues += fresh(_count_cues(rows_a) + _labelled_question_cues(rows_a), _count_cues(rows_b) + _labelled_question_cues(rows_b),
                  lambda c: (c["at"]["search"], c["message"]))
    known = {cue["at"]["search"] for cue in cues if cue["code"] == "COHER005"}
    cues += fresh([c for c in _posed_question_cues(rows_a) if c["at"]["search"] not in known or c["code"] == "COHER009"],
                  _posed_question_cues(rows_b), lambda c: (c["at"]["search"], c["message"]))
    cues += fresh(_section_cues(rows_a), _section_cues(rows_b), lambda c: c["target"])

    # Table cells and figure captions can keep a name that the text gave up.
    shown = [{"p": None, "s": None, "heading": t["name"], "text": ". ".join([t["caption"], *(c for row in t["grid"] for c in row)])}
             for t in tables]
    shown += [{"p": None, "s": None, "heading": c.split(".")[0][:12], "text": c} for c in _outside_prose(after_text)["figure captions"]]
    headed = [{"p": None, "s": None, "heading": "Heading", "text": r["heading"]} for r in rows_a if not r["text"]]
    cues += _rename_cues(before, after, pairs, shown + headed) + _zh_rename_cues(before, after, pairs, shown + headed)
    cues += _layout_cues(rows_b, rows_a, before, after, pairs)
    cues += _table_cues(before_text, after_text, after)
    cues += _outside_cues(before_text, after_text)

    moved = _moved(pairs)
    reported: set[int | None] = set()
    for j in sorted(moved):
        if after[j]["p"] in reported:
            continue
        reported.add(after[j]["p"])
        cues.append({"code": "COHER007", "at": _place(after[j]), "message":
                     "This retained text changed position. Is everything it depends on still introduced before it, "
                     "and does the text that followed it still follow?"})

    for j, item in enumerate(after):
        if j in pairs or len(_tokens(item["text"])) < 8:
            continue
        for k, other in enumerate(after):
            if k != j and (k in pairs or k < j) and _similar(item["text"], other["text"]) >= REPEAT:
                cues.append({"code": "COHER008", "at": _place(item), "related": _place(other), "message":
                             "The added sentence nearly repeats another one. Is the repetition needed?"})
                break

    order = {cue_id: n for n, cue_id in enumerate(("COHER001", "COHER002", "COHER003", "COHER004",
                                                   "COHER012", "COHER013", "COHER005", "COHER009", "COHER006", "COHER007", "COHER008", "COHER010", "COHER011"))}
    cues.sort(key=lambda cue: (order[cue["code"]], cue["at"]["paragraph"] or 0))
    language = language_of(after_text)
    changed = len(pairs) < max(len(before), len(after)) or bool(moved) or any(c["code"] == "COHER011" for c in cues) or any(
        _wording(before[i]["text"]) != _wording(after[j]["text"]) for j, i in pairs.items())
    outside = not changed and _wording(before_text) != _wording(after_text)
    return {
        "status": "CHECK_LOCATIONS" if cues else "REREAD_REQUIRED" if changed else
                  "CHANGED_OUTSIDE_PROSE" if outside else "NO_CHANGE",
        **({"note": "No sentence changed, but other text did, such as a table, caption, equation, reference, or code. "
                    "See the cues, if any, and compare that part by hand."} if outside else {}),
        "removed_near": sorted({after[back[min(back, key=lambda k: (before[k]["p"] != before[i]["p"], abs(k - i)))]]["p"]
                                for i in range(len(before)) if i not in back and back}),
        "language": language, "language_support": "full" if language != "other" else "language-neutral checks only",
        "sentences": {"before": len(before), "after": len(after), "retained": len(pairs),
                      "removed": len(before) - len(back), "added": len(after) - len(pairs)},
        "changed_paragraphs": sorted({after[j]["p"] for j in range(len(after)) if j not in pairs
                                      or _wording(before[pairs[j]]["text"]) != _wording(after[j]["text"])}),
        "cues": cues,
        "reread": _reread(before, after, pairs, moved),
        "scope": "Places to read, not verdicts. Images are not compared: open each figure and check its labels. Pattern cues miss most changes of meaning. Read every sentence in "
                 "the reread list against the edit, and the changed paragraphs with their neighbors.",
    }


def outline(text: str) -> dict[str, Any]:
    rows = paragraphs_of(text)
    skeleton: list[dict[str, Any]] = []
    for row in rows:
        if not row["text"]:
            skeleton.append({"heading": row["heading"], "level": row["level"], "paragraphs": []})
            continue
        if not skeleton:
            skeleton.append({"heading": "", "level": 0, "paragraphs": []})
        first, last = row["sentences"][0], row["sentences"][-1]
        skeleton[-1]["paragraphs"].append({
            "paragraph": row["paragraph"], "sentences": len(row["sentences"]),
            "size": len(_tokens(row["text"])), "opens": first,
            "closes": last if len(row["sentences"]) > 1 else None})
    total = sum(p["size"] for s in skeleton for p in s["paragraphs"]) or 1
    for section in skeleton:
        section["share"] = round(sum(p["size"] for p in section["paragraphs"]) / total, 3)
    cues = structure_cues(text)
    language = language_of(text)
    return {
        "status": "CHECK_LOCATIONS" if cues else "NO_SIGNALS",
        "language": language, "language_support": "full" if language != "other" else "language-neutral checks only",
        "sections": skeleton, "cues": cues,
        "scope": "A skeleton for the structure review. It extracts text and does not judge the argument.",
    }


def _print_cues(cues: list[dict[str, Any]]) -> None:
    for cue in cues:
        at = cue["at"]
        spot = at["section"] if at["paragraph"] is None else f"P{at['paragraph']} s{at['sentence']}"
        print(f"  [{cue['code']}] {spot}: \"{at['search']}\"")
        print(f"      {cue['message']}")
        if cue.get("was_after"):
            print(f"      used to follow: \"{cue['was_after']['search']}\"")
        if cue.get("now_after"):
            print(f"      now follows:    \"{cue['now_after']['search']}\"")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("compare", help="cues created by a revision")
    one.add_argument("before", type=Path)
    one.add_argument("after", type=Path)
    two = commands.add_parser("outline", help="skeleton and in-document cues")
    two.add_argument("file", type=Path)
    for command in (one, two):
        command.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            result = compare(read_manuscript(args.before), read_manuscript(args.after))
        else:
            result = outline(read_manuscript(args.file))
    except Exception as exc:  # unreadable, missing or corrupt input
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False))
        return 2
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f"{result['status']} (language: {result['language']}, {result['language_support']})")
    if args.command == "outline":
        for section in result["sections"]:
            print(f"\n{'#' * max(section['level'], 1)} {section['heading'] or '(no heading)'} [{section['share']:.0%}]")
            for row in section["paragraphs"]:
                print(f"  P{row['paragraph']} ({row['sentences']} sentences) {row['opens']}")
        print()
    else:
        print(f"Changed paragraphs: {result['changed_paragraphs']}")
        if result["removed_near"]:
            print(f"Text removed near paragraphs: {result['removed_near']}")
        if result.get("note"):
            print(result["note"])
    _print_cues(result["cues"])
    for group in result.get("reread", []):
        print(f"\nReread against the edit in P{group['edited_paragraph']} ({group['not_listed']} weaker matches not listed):")
        for at in group["reread"]:
            print(f"  P{at['paragraph']} s{at['sentence']} [{at['section']}] \"{at['search']}\"")
            print(f"      shares: {', '.join(at['shares'])}")
    print(result["scope"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
