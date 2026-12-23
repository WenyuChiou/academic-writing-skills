#!/usr/bin/env python3
"""Pure-stdlib epistemic stance, negation, citation, numeric & direction diff guardrail.

Flags unauthorized drift introduced during de-AI or clarity rewrites:
  EPIST001: Per-sentence causal verb strength escalation/de-escalation (EN / zh-TW / zh-CN)
  EPIST002: Per-sentence modal certainty escalation/de-escalation (EN / zh-TW / zh-CN)
  EPIST003: Negation / null-finding / scope-fence drop or polarity flip
  EPIST004: Ordered numeric (with sign/operator/leading-dot), citation key, or directional drift
"""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import json
import re
from pathlib import Path
from typing import Any
import zipfile

# Tier 1 = associative / correlational, Tier 2 = predictive, Tier 3 = causal/proof
CAUSAL_PATTERNS: list[tuple[int, str, re.Pattern[str]]] = [
    (1, "associative", re.compile(r"\b(?:associated\s+with|coincid(?:e[sd]?|ing)\s+with|correlated\s+with|correlates?\s+with|linked\s+to|related\s+to)\b|相關|相关", re.IGNORECASE)),
    (2, "predictive", re.compile(r"\b(?:predict(?:s|ed|ing)?|suggest(?:s|ed)?|indicat(?:e|es|ed)|is\s+consistent\s+with)\b|預測|预测|顯示|显示|表明|暗示", re.IGNORECASE)),
    (3, "causal_or_proof", re.compile(r"\b(?:cause[sd]?|dr(?:ove|ive[sn]?)|prov(?:e[sdn]?)|determin(?:e[sd]?)|guarantees?|(?:leads?|led|leading)\s+to|result(?:s|ed|ing)?\s+in)\b|導致|导致|造成|促使|引發|引发|驅動|驱动|證明|证明|證實|证实|決定|决定|保证|保證", re.IGNORECASE)),
]

# Tier 1 = hedged/tentative, Tier 2 = moderate/likely, Tier 3 = absolute/certain
MODAL_PATTERNS: list[tuple[int, str, re.Pattern[str]]] = [
    (1, "hedged", re.compile(r"\b(?:may(?!\s+\d)|might|could|possible|possibly|tentative|suggest(?:s|ed)?)\b|可能|或許|或许|似乎", re.IGNORECASE)),
    (2, "moderate", re.compile(r"\b(?:likely|tends?\s+to|often|typically|generally)\b|傾向|倾向|通常|往往", re.IGNORECASE)),
    (3, "certain", re.compile(r"\b(?:will|must|definitely|certainly|always|invariably|universally|unquestionably)\b|必定|必然|一定|總是|总是|绝对|絕對", re.IGNORECASE)),
]

# Strip rhetorical negative parallelism ("not only/merely/just X but also Y") before counting real negations
RHETORICAL_NOT_ONLY_RE = re.compile(
    r"\bnot\s+(?:only|merely|just)\b([^.!?;,]{1,100})\bbut\s+(?:also|rather)\b",
    re.IGNORECASE,
)

NEGATION_RE = re.compile(
    r"\b(?:did\s+not|does\s+not|do\s+not|cannot|can['’]t|won['’]t|didn['’]t|doesn['’]t|don['’]t|isn['’]t|aren['’]t|wasn['’]t|weren['’]t|"
    r"not|no|never|neither|nor|none|without|non-?significant(?:ly)?|insignificant(?:ly)?|fail(?:s|ed)?\s+to|unable\s+to)\b|"
    r"(?:並非|并非|並未|并未|沒有|没有|不曾|不能|不是|不會|不会|不可|未(?![來来])|無(?!論)|无(?!论)|不(?![僅仅只過过斷断少]))",
    re.IGNORECASE,
)

# Directional sequence (preserves order so "A rose while B fell" != "A fell while B rose")
DIRECTION_TOKEN_RE = re.compile(
    r"\b(?:increas(?:e[sd]?|ing)|rose|ris(?:e|en|ing)|higher|greater|more|larger|outperform(?:s|ed)?|exceed(?:s|ed)?|improv(?:e[sd]?|ing)|gain(?:s|ed)?|gr(?:ew|ows?|own|owing)|"
    r"decreas(?:e[sd]?|ing)|declin(?:e[sd]?|ing)|drop(?:s|ped)?|lower|less|smaller|reduc(?:e[sd]?|ing)|narrow(?:s|ed)?|fell|fall(?:s|ing)?|cuts?|shr(?:ank|inks?|unk|inking)|"
    r"faster|slower|longer|shorter|stronger|weaker|better|worse|warmer|cooler|wetter|drier)\b|"
    r"[較较更][大小高低多少快慢長长短強强弱早晚好差深淺浅]|"
    r"上升|提高|增加|高於|高于|優於|优于|升至|增至|上漲|上涨|增長|增长|成長|成长|下降|降低|減少|减少|低於|低于|劣於|劣于|降至|減至|减至|下跌|衰退|縮小|缩小",
    re.IGNORECASE,
)
_UP_WORDS = frozenset({
    "faster", "longer", "stronger", "better", "warmer", "wetter",
    *(degree + way for degree in "較较更" for way in "大高多快長长強强晚好深"),
    "increase", "increases", "increased", "increasing", "rose", "rise", "risen", "rising",
    "higher", "greater", "more", "larger", "outperform", "outperforms", "outperformed",
    "exceed", "exceeds", "exceeded", "improve", "improves", "improved", "improving",
    "gain", "gains", "gained", "上升", "提高", "增加", "高於", "高于", "優於", "优于",
    "grew", "grow", "grows", "grown", "growing", "升至", "增至", "上漲", "上涨", "增長", "增长", "成長", "成长",
})

# Limits on where a claim holds. "Not only ... but" is rhetorical and is removed first.
SCOPE_RE = re.compile(r"\b(?:only|solely|exclusively)\b|(?<!不)(?:僅|仅)|只(?=[在有限見见於于對对適适])", re.IGNORECASE)
# Common surnames, without characters that also end an ordinary word before a two-character name (于, 和, 由, 高, 方, 同).
_ZH_SURNAME = ("[王李張张劉刘陳陈楊杨黃黄趙赵吳吴周徐孫孙馬马朱胡郭林何羅罗鄭郑梁謝谢宋唐許许韓韩馮冯鄧邓曹彭曾蕭萧肖蔡潘田董袁余葉叶蔣蒋"
               "杜蘇苏魏程呂吕沈盧卢姚鍾钟譚谭范汪廖賴赖邱洪江顏颜柯莊庄詹簡简]")
CJK_CITE_RE = re.compile(r"[\u4e00-\u9fff]*?(" + _ZH_SURNAME + r"?[\u4e00-\u9fff]{2})(?:等人?)?\s*(?:[（(]|[,，]\s*)((?:19|20)\d{2}[a-z]?)(?=[)）;；,，])")

# Preserves optional comparison operator, optional sign/minus, commas normalized, and leading dot (.05)
NUMBER_TOKEN_RE = re.compile(
    r"(?:(<=|>=|!=|[<>≤≥=])\s*)?([+\-−]?)(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?"
    r"|(?:(<=|>=|!=|[<>≤≥=])\s*)?([+\-−]?)\.\d+%?"
)

# Citation extractors: parenthetical, narrative "Smith (2020)", numeric "[1]", LaTeX "\cite{...}", Pandoc "[@key]"
PAREN_CITE_RE = re.compile(
    r"\(([A-Z][A-Za-z'-]+(?:\s+et\s+al\.)?(?:\s*(?:&|and)\s*[A-Z][A-Za-z'-]+)?,\s*\d{4}[a-z]?(?:;\s*[A-Z][A-Za-z'-]+(?:\s+et\s+al\.)?(?:\s*(?:&|and)\s*[A-Z][A-Za-z'-]+)?,\s*\d{4}[a-z]?)*)\)"
)
NARRATIVE_CITE_RE = re.compile(r"\b([A-Z][A-Za-z'-]+)(?:\s+et\s+al\.)?\s*\((\d{4}[a-z]?)\)")
SINGLE_CITE_KEY_RE = re.compile(r"([A-Z][A-Za-z'-]+)(?:\s+et\s+al\.)?.*?(\d{4}[a-z]?)")
PANDOC_CITE_RE = re.compile(r"\[([^\[\]]*@[A-Za-z0-9_.:-]+[^\[\]]*)\]")
PANDOC_KEY_RE = re.compile(r"@([A-Za-z0-9_.:-]+)")
BRACKET_CITE_RE = re.compile(r"\[\s*(\d+(?:\s*,\s*\d+)*)\s*\]")
LATEX_CITE_RE = re.compile(r"\\cite[a-zA-Z*]*\{([^}]+)\}")
COMP_PAIR_RE = re.compile(
    r"\b(Group\s+[A-Z0-9]+|Model\s+[A-Z0-9]+|[A-Z][A-Za-z0-9_-]*)\s+(?:outperformed|beat|exceeded)\s+(Group\s+[A-Z0-9]+|Model\s+[A-Z0-9]+|[A-Z][A-Za-z0-9_-]*)\b",
    re.IGNORECASE,
)

SENT_SPLIT_RE = re.compile(r"(?<=[.!?])(?<!\bal\.)\s+|(?<=[。！？][\"'”’」』）\])])\s*|(?<=[。！？])\s*")


def _split_sents(text: str) -> list[str]:
    return [s.strip() for s in SENT_SPLIT_RE.split(text.strip()) if s.strip()]


def _tier_counts(text: str, table: list[tuple[int, str, re.Pattern[str]]]) -> dict[int, int]:
    counts = {1: 0, 2: 0, 3: 0}
    for tier, _label, pat in table:
        counts[tier] += len(pat.findall(text))
    return counts


def _tier_label(tier: int, table: list[tuple[int, str, re.Pattern[str]]]) -> str:
    for t, label, _ in table:
        if t == tier:
            return label
    return "none"


def _extract_citations(text: str) -> list[str]:
    keys: list[str] = []
    for m in PAREN_CITE_RE.finditer(text):
        for part in m.group(1).split(";"):
            sm = SINGLE_CITE_KEY_RE.search(part)
            if sm:
                keys.append(f"{sm.group(1).lower()}:{sm.group(2).lower()}")
    for m in NARRATIVE_CITE_RE.finditer(text):
        keys.append(f"{m.group(1).lower()}:{m.group(2).lower()}")
    for m in PANDOC_CITE_RE.finditer(text):
        for km in PANDOC_KEY_RE.finditer(m.group(1)):
            keys.append(f"pandoc:{km.group(1).lower()}")
    for m in BRACKET_CITE_RE.finditer(text):
        for tok in m.group(1).split(","):
            keys.append(f"num:{tok.strip()}")
    for m in LATEX_CITE_RE.finditer(text):
        for tok in m.group(1).split(","):
            keys.append(f"tex:{tok.strip()}")
    for m in CJK_CITE_RE.finditer(text):   # last two characters, and a surname before them: Chinese does not mark where a name starts
        keys.append(f"zh:{m.group(1)}:{m.group(2)}")
    return sorted(keys)


def _extract_number_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for m in NUMBER_TOKEN_RE.finditer(text):
        raw = m.group(0).replace(" ", "").replace(",", "").replace("−", "-")
        # Normalize unicode operators
        raw = raw.replace("≤", "<=").replace("≥", ">=")
        # Normalize leading-dot decimals after optional op/sign? Keep exact canonical decimal form
        op_m = re.match(r"^(<=|>=|!=|[<>=])?([+\-]?)(.*)$", raw)
        if op_m:
            op, sign, num = op_m.group(1) or "", op_m.group(2) or "", op_m.group(3)
            if num.startswith("."):
                num = "0" + num
            # Strip unary '+' only when no comparison operator
            if sign == "+":
                sign = ""
            tokens.append(f"{op}{sign}{num}")
        else:
            tokens.append(raw)
    return tokens


def _negation_hits(text: str) -> list[str]:
    cleaned = RHETORICAL_NOT_ONLY_RE.sub(r"\1", text)
    return [m.group(0).lower() for m in NEGATION_RE.finditer(cleaned)]


def _direction_sequence(text: str) -> list[str]:
    seq: list[str] = []
    for m in DIRECTION_TOKEN_RE.finditer(text):
        tok = m.group(0).lower()
        seq.append("UP" if tok in _UP_WORDS else "DOWN")
    return seq


def _compare_pair(b_text: str, a_text: str, *, loc: str, allow_semantic_change: bool) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []

    if not allow_semantic_change:
        # EPIST001: Causal verb tier count vector (catches upgrades even when another tier-3 verb exists)
        bc, ac = _tier_counts(b_text, CAUSAL_PATTERNS), _tier_counts(a_text, CAUSAL_PATTERNS)
        if bc != ac:
            b_max = max((t for t, n in bc.items() if n > 0), default=0)
            a_max = max((t for t, n in ac.items() if n > 0), default=0)
            direction = "escalated" if (a_max > b_max or ac[3] > bc[3]) else "shifted"
            findings.append({
                "code": "EPIST001",
                "severity": "warning",
                "location": loc,
                "message": f"Causal stance {direction} ({loc}): before={bc} ({_tier_label(b_max, CAUSAL_PATTERNS)}) -> after={ac} ({_tier_label(a_max, CAUSAL_PATTERNS)})",
                "before": bc,
                "after": ac,
            })

        # EPIST002: Modal certainty tier count vector
        bm, am = _tier_counts(b_text, MODAL_PATTERNS), _tier_counts(a_text, MODAL_PATTERNS)
        if bm != am:
            b_max = max((t for t, n in bm.items() if n > 0), default=0)
            a_max = max((t for t, n in am.items() if n > 0), default=0)
            direction = "escalated" if (a_max > b_max or am[3] > bm[3]) else "shifted"
            findings.append({
                "code": "EPIST002",
                "severity": "warning",
                "location": loc,
                "message": f"Modal certainty {direction} ({loc}): {_tier_label(b_max, MODAL_PATTERNS)} (tier {b_max}) -> {_tier_label(a_max, MODAL_PATTERNS)} (tier {a_max})",
                "before": bm,
                "after": am,
            })

    # EPIST003: Negation / polarity flip (always active even when --allow-semantic-change is set)
    b_neg = _negation_hits(b_text)
    a_neg = _negation_hits(a_text)
    if len(b_neg) != len(a_neg):
        findings.append({
            "code": "EPIST003",
            "severity": "error",
            "location": loc,
            "message": f"Negation polarity changed ({loc}): before={b_neg} -> after={a_neg}",
            "before": b_neg,
            "after": a_neg,
        })

    b_scope, a_scope = (len(SCOPE_RE.findall(RHETORICAL_NOT_ONLY_RE.sub(r"\1", t))) for t in (b_text, a_text))
    if a_scope < b_scope:
        findings.append({
            "code": "EPIST003",
            "severity": "error",
            "location": loc,
            "message": f"Scope limit dropped ({loc}): 'only'-type words before={b_scope} -> after={a_scope}",
            "before": b_scope,
            "after": a_scope,
        })

    # EPIST004: Ordered numeric tokens (preserving sign, operator, leading-dot), citations, direction sequence, winner pairs
    b_nums, a_nums = _extract_number_tokens(b_text), _extract_number_tokens(a_text)
    if b_nums != a_nums:
        findings.append({
            "code": "EPIST004",
            "severity": "error",
            "location": loc,
            "message": f"Numeric tokens drifted or reordered ({loc}): before={b_nums} -> after={a_nums}",
            "before": b_nums,
            "after": a_nums,
        })

    b_cites, a_cites = _extract_citations(b_text), _extract_citations(a_text)
    if b_cites != a_cites:
        findings.append({
            "code": "EPIST004",
            "severity": "error",
            "location": loc,
            "message": f"Citation keys drifted ({loc}): before={b_cites} -> after={a_cites}",
            "before": b_cites,
            "after": a_cites,
        })

    b_dir, a_dir = _direction_sequence(b_text), _direction_sequence(a_text)
    if b_dir != a_dir:
        findings.append({
            "code": "EPIST004",
            "severity": "error",
            "location": loc,
            "message": f"Directional trend sequence changed ({loc}): before={b_dir} -> after={a_dir}",
            "before": b_dir,
            "after": a_dir,
        })

    b_pairs = sorted((m.group(1).lower(), m.group(2).lower()) for m in COMP_PAIR_RE.finditer(b_text))
    a_pairs = sorted((m.group(1).lower(), m.group(2).lower()) for m in COMP_PAIR_RE.finditer(a_text))
    if b_pairs != a_pairs:
        findings.append({
            "code": "EPIST004",
            "severity": "error",
            "location": loc,
            "message": f"Comparative winner pair changed ({loc}): before={b_pairs} -> after={a_pairs}",
            "before": b_pairs,
            "after": a_pairs,
        })

    return findings


_NAME = r"[A-Z\u00C0-\u00DE][\w'’-]+"
_YEARS = (r"((?:19|20)\d{2}[a-z]?\b(?:\s*(?:[,，、&]|and\b|和|與|与)\s*(?:and\s+)?"
          r"(?:(?:19|20)\d{2}[a-z]?\b|[a-z](?=\s*[,，、;；)）&])))*)")
_LAST_NAME_YEAR_RE = re.compile(
    rf"((?:{_NAME},\s+)*{_NAME},?\s+(?:and|&)\s+)?((?:{_NAME}\s+(?:of\s+|for\s+|the\s+)*)*{_NAME})(?:\s+et\s+al\.?|\s+and\s+others)?(?:,\s*|\s*[（(]\s*){_YEARS}")
_OPENERS = frozenset("in as the following recently see while both and but although however similarly by from since when "
                     "unlike like with for to also here earlier later after before consult read compare contrast using "
                     "adapting adapted extending following per only even if whereas because thus then".split())
_ZH_NOT_NAMES = frozenset("我們 我们 研究 本文 作者 結果 结果 資料 数据 模型 方法 他們 他们 兩者 两者 前者 後者 后者 發現 发现 理論 理论".split())
_ZH_COAUTHORS_RE = re.compile(  # two characters before the conjunction: the start of a name is unmarked
    r"(" + _ZH_SURNAME + r"?[\u4e00-\u9fff]{2})[與与和及、]([\u4e00-\u9fff]{2,4})\s*[（(,，]\s*" + _YEARS)
_ZH_AUTHOR_YEARS_RE = re.compile(r"(" + _ZH_SURNAME + r"?[\u4e00-\u9fff]{2})(?:等人?)?\s*[（(,，]\s*" + _YEARS)


def _works(years: str) -> list[str]:
    """'2020a, b, 2021' -> ['2020a', '2020b', '2021']."""
    works: list[str] = []
    for token in re.findall(r"(?:19|20)\d{2}[a-z]?|\b[a-z]\b", years):
        works.append(token if token[0].isdigit() else works[-1][:4] + token)
    return works


def _citation_set(text: str) -> set[str]:
    """Citations as a set, equal for 'World Bank (2022)' and '(Smith, 2020; World Bank, 2022)' forms."""
    named = {"+".join(n for n in re.findall(_NAME, (m[1] or "") + m[2]) if n.lower() not in _OPENERS).lower() + f":{work}"
             for m in _LAST_NAME_YEAR_RE.finditer(text) for work in _works(m[3])}
    named |= {f"zh:{m[1]}+{m[2]}:{work}" for m in _ZH_COAUTHORS_RE.finditer(text)
              if m[1] not in _ZH_NOT_NAMES for work in _works(m[3])}
    # '我們在田間，2020、2021 年' is a calendar statement: outside brackets, 年 marks one
    # unless the words around it cite somebody ('根據張三，2020、2021 年的研究').
    named |= {f"zh-also:{m[1] if re.match(_ZH_SURNAME, m[1]) else ''}:{work}"
              for m in _ZH_AUTHOR_YEARS_RE.finditer(text) if re.search(r"[（(\[［][^）)\]］]*$", text[:m.end()]) or not re.match(r"\s*年", text[m.end():])
              or re.match(r"\s*年\s*(?:的?(?:研究|分析|結果|结果|報告|报告|論文|论文|文獻|文献)|指出|發現|发现|提出|認為|认为)", text[m.end():])
              or re.search(r"(?:根據|根据|依據|依据|參見|参见|引自)$", text[:m.start()])
              for work in _works(m[2])[1:]}
    return named | {key for key in _extract_citations(text) if key.startswith(("zh:", "num:", "tex:", "pandoc:"))}


_MOVED = 3   # words (or Chinese characters) that a marker may pass without being called moved
_CLAUSE_BREAK = r"[;；]|,\s*(?:and|while|whereas|but)\b|[，,]\s*(?:而|但)"
_AUXILIARIES = frozenset("do does did".split())
_FUNCTION_WORDS = frozenset("the a an is are was were be been remain remained this that these those it".split())
_PREPOSITIONS = frozenset("in at on for to among during with within under after before when where from by between".split())


def _claims(text: str, splitter: str = r"[;；]") -> list[str]:
    return [c for c in re.split(splitter, ";".join(_split_sents(text))) if c.strip(" .。;；")]


_BASE_FORMS = {form: base for base, forms in {
    "rise": "rose risen", "fall": "fell fallen", "grow": "grew grown", "shrink": "shrank shrunk", "find": "found",
    "show": "shown", "hold": "held", "lead": "led", "become": "became", "begin": "began begun", "keep": "kept",
    "lose": "lost", "make": "made", "give": "gave given", "take": "took taken", "see": "saw seen"}.items()
    for form in forms.split()}


def _stem(word: str) -> str:
    """'did not reduce' and 'reduced' must line up, so endings are cut."""
    word = _BASE_FORMS.get(word, word)
    return re.sub(r"(?:ing|ed|es|s|e)$", "", word) if len(word) > 4 else word


def _pair_claims(before: list[list[str]], after: list[list[str]]) -> list[int | None]:
    """For each claim, the revised claim that shares most of its content words, or None when two fit equally."""
    pairs: list[int | None] = []
    for claim in before:
        likeness = [SequenceMatcher(None, *([w for w in c if w not in _FUNCTION_WORDS] for c in (claim, other)),
                                    autojunk=False).ratio() for other in after]
        best = max(likeness, default=0)
        pairs.append(likeness.index(best) if len(after) == 1 or (best and likeness.count(best) == 1) else None)
    return pairs


def _marker_moved(before_text: str, after_text: str, marker: re.Pattern[str]) -> bool:
    """Whether 'not' or 'only' now belongs to another claim, although it occurs equally often.

    Claims with the same words are compared directly, in any order. Otherwise the marker's position is followed
    through the shared words, so a moved full stop is harmless. Heavy rewording falls back to counts per claim.
    """
    def split(text: str) -> tuple[list[str], list[int], list[int], list[int], list[tuple[Any, int]]]:
        words: list[str] = []
        word_claims: list[int] = []
        places: list[int] = []
        place_claims: list[int] = []
        contents = []
        for claim, sentence in enumerate(_claims(text)):
            start, marks = len(words), len(places)
            marked = marker.sub(" \0 ", RHETORICAL_NOT_ONLY_RE.sub(r"\1", sentence).lower())
            for token in re.findall(r"\0|[\u3400-\u9fff]|[^\W_]+", marked):
                if token == "\0":
                    places.append(len(words))
                    place_claims.append(claim)
                elif token not in _AUXILIARIES:
                    words.append(_stem(token))
                    word_claims.append(claim)
            contents.append((tuple(sorted(words[start:])), len(places) - marks))
        return words, word_claims, places, place_claims, contents

    b_words, b_word_claims, b_places, b_claims, b_contents = split(before_text)
    a_words, a_word_claims, a_places, a_claims, a_contents = split(after_text)
    if not b_places or len(b_places) != len(a_places):
        return False
    if sorted(c for c, _ in b_contents) == sorted(c for c, _ in a_contents):
        if sorted(b_contents) != sorted(a_contents):
            return True
        if [c for c, _ in b_contents] != [c for c, _ in a_contents]:
            return False   # whole claims were reordered and each kept its marker
    if len(b_contents) == len(a_contents):
        by_claim = [[[w for w, c in zip(words, claims) if c == k] for k in range(len(b_contents))]
                    for words, claims in ((b_words, b_word_claims), (a_words, a_word_claims))]
        pairs = _pair_claims(*by_claim)
        if sorted(pairs, key=str) == sorted(range(len(pairs)), key=str) and pairs != sorted(pairs):
            return any(n != a_contents[k][1] for (_, n), k in zip(b_contents, pairs))   # sentences were reordered
        same_order = pairs == list(range(len(pairs)))
        if [n for _, n in b_contents] != [n for _, n in a_contents]:
            # A marker changed sentence. Only a moved full stop, which leaves the words in place, excuses that.
            marked = []
            for text in (before_text, after_text):
                clauses = []
                for c in _claims(text, _CLAUSE_BREAK):
                    tokens = [_stem(w) for w in re.findall(r"\0|[\u3400-\u9fff]|[^\W_]+", marker.sub(" \0 ", RHETORICAL_NOT_ONLY_RE.sub(r"\1", c).lower()))
                              if w not in _FUNCTION_WORDS and w not in _AUXILIARIES]
                    # Where the marker stands decides what it limits: "only the treatment" is not "only in dry years".
                    clauses.append((tuple(w for w in tokens if w != "\0"),
                                    [k - n for n, k in enumerate(k for k, w in enumerate(tokens) if w == "\0")]))
                every = [words for words, _ in clauses]
                marked.append(sorted((words, at) for words, at in clauses if at and every.count(words) == 1))
            steady = len(marked[0]) == len(marked[1]) and all(
                len(x) == len(y) and all(abs(m - n) <= 1 for m, n in zip(x, y)) for (_, x), (_, y) in zip(*marked))
            marked = [[words for words, _ in side] for side in marked]
            if steady and marked[0] and marked[0] == marked[1] and len(marked[0]) == len(b_places):
                return False   # every marked clause is still there, in another sentence
            b_plain, a_plain = ([w for w in words if w not in ("and", "but")] for words in (b_words, a_words))
            if SequenceMatcher(None, b_plain, a_plain, autojunk=False).ratio() < 0.9:
                return True
        elif same_order and len(pairs) > 1:
            return any(_marker_moved(b, a, marker) for b, a in zip(_claims(before_text), _claims(after_text)))
    matcher = SequenceMatcher(None, b_words, a_words, autojunk=False)
    if matcher.ratio() < 0.8 and sorted(b_words) != sorted(a_words):
        b_clauses, a_clauses = ([RHETORICAL_NOT_ONLY_RE.sub(r"\1", c).lower() for c in _claims(t, _CLAUSE_BREAK)]
                                for t in (before_text, after_text))
        if len(b_clauses) != len(a_clauses):
            return False
        clause_words = [[[_stem(w) for w in re.findall(r"[\u3400-\u9fff]|[^\W_]+", marker.sub(" ", c)) if w not in _AUXILIARIES]
                         for c in clauses] for clauses in (b_clauses, a_clauses)]
        pairs = _pair_claims(*clause_words)
        if None in pairs or len(set(pairs)) < len(pairs):
            pairs = list(range(len(pairs)))   # no clear match: compare in order
        return any(len(marker.findall(b)) != len(marker.findall(a_clauses[k])) for b, k in zip(b_clauses, pairs))
    spots = {b + k: a + k for b, a, size in matcher.get_matching_blocks() for k in range(size)}
    for b_at, a_at, b_claim, a_claim in zip(b_places, a_places, b_claims, a_claims):
        after_word = next((spots[k] for k in range(b_at, len(b_words)) if k in spots), len(a_words))
        before_word = next((spots[k] + 1 for k in range(b_at - 1, -1, -1) if k in spots), 0)
        same_claim = {a_word_claims[a] for b, a in spots.items() if b_word_claims[b] == b_claim}
        if not same_claim or a_claim in same_claim:
            if min(abs(a_at - after_word), abs(a_at - before_word)) < _MOVED:
                continue
            # "only in the rural counties" and "in the rural counties only" say the same
            b_next = b_words[b_at] if b_word_claims[b_at:b_at + 1] == [b_claim] else None
            a_next = a_words[a_at] if a_word_claims[a_at:a_at + 1] == [a_claim] else None
            phrase_ends = (None, "and", "but", "or", "which", "while")
            if (b_next in phrase_ends and a_next in _PREPOSITIONS) or (a_next in phrase_ends and b_next in _PREPOSITIONS):
                continue
        reordered = sorted(b_words) == sorted(a_words) and b_words != a_words
        if reordered and b_words[max(0, b_at - 2):b_at + 1] == a_words[max(0, a_at - 2):a_at + 1]:
            continue
        same_word = b_words[b_at:b_at + 1] == a_words[a_at:a_at + 1]   # still 'not significant', elsewhere in the sentence
        if reordered and same_word and b_words[b_at:b_at + 1] and b_words.count(b_words[b_at]) == 1:
            continue
        return True
    return False


# Verbs of change with common synonyms, and wording that says nothing changed.
_TREND_RE = re.compile(
    r"\b(?:increas(?:e[sd]?|ing)|rose|ris(?:e|en|es|ing)|gr(?:ew|ows?|own|owing)|decreas(?:e[sd]?|ing)|declin(?:e[sd]?|ing)|"
    r"drop(?:s|ped|ping)?|fell|fall(?:s|en|ing)?|shr(?:ank|inks?|unk|inking)|climb(?:s|ed|ing)?|surg(?:e[sd]?|ing)|"
    r"(?:went|go(?:es)?|gone|going)\s+(?:up|down)|improv(?:e[sd]?|ing)|worsen(?:s|ed|ing)?|narrow(?:s|ed|ing)|widen(?:s|ed|ing)?|"
    r"plung(?:e[sd]?|ing)|doubl(?:e[sd]|ing)|halv(?:e[sd]|ing))\b|"
    r"上升|上漲|上涨|升高|攀升|提高|提升|增加|增長|增长|增多|下降|下跌|下滑|降低|減少|减少|成長|成长|衰退|惡化|恶化|改善", re.IGNORECASE)
_NO_CHANGE_RE = re.compile(
    r"\b(?:stable|unchanged|constant|steady|flat|no\s+(?:\w+\s+)?change|(?:not|n[’']t)\s+change)\b|"
    r"穩定|稳定|不變|不变|持平|沒有變化|没有变化|無變化|无变化|未改變|未改变", re.IGNORECASE)


def _trend_added_or_lost(before_text: str, after_text: str) -> bool:
    """A claim of no change now states a change, or the reverse.

    Only this explicit exchange is reported. Comparatives ('more than half') and verbs alone ('cut into
    sections') are too often harmless to block a proofread.
    """
    for splitter in (r"[;；]|,\s*(?:while|whereas|but)\b|[，,]\s*(?:而|但)", r"(?!)"):
        before, after = (_claims(t, splitter) for t in (before_text, after_text))
        if len(before) == len(after):
            break
    else:
        before, after = [before_text], [after_text]

    def words(claim: str) -> list[str]:
        rest = _NO_CHANGE_RE.sub(" ", _TREND_RE.sub(" ", claim))
        return [_stem(w) for w in re.findall(r"[\u3400-\u9fff]|[^\W_]+", rest.lower())]

    def state(claim: str) -> str:
        still, moved = _NO_CHANGE_RE.search(claim), _TREND_RE.search(claim)
        return "" if bool(still) == bool(moved) else "still" if still else "moved"

    pairs = _pair_claims([words(b) for b in before], [words(a) for a in after])
    return any(k is not None and {state(claim), state(after[k])} == {"still", "moved"} for claim, k in zip(before, pairs))


def meaning_drift(before_text: str, after_text: str) -> list[dict[str, Any]]:
    """Changes that a proofread must not contain, using whole-passage counts so harmless rewording passes.

    Only unambiguous shifts are listed: negation or scope lost or gained, hedges dropped, causal or
    certain wording added, a direction reversed, or a citation changed.
    """
    drift: list[dict[str, Any]] = []

    def add(kind: str, before: Any, after: Any) -> None:
        drift.append({"kind": kind, "before": before, "after": after})

    b_neg, a_neg = _negation_hits(before_text), _negation_hits(after_text)
    if len(b_neg) != len(a_neg):
        add("negation", b_neg, a_neg)
    elif _marker_moved(before_text, after_text, NEGATION_RE):
        add("negation moved to another claim", b_neg, a_neg)
    b_scope, a_scope = (len(SCOPE_RE.findall(RHETORICAL_NOT_ONLY_RE.sub(r"\1", t))) for t in (before_text, after_text))
    if b_scope != a_scope:
        add("scope limit", b_scope, a_scope)
    elif _marker_moved(before_text, after_text, SCOPE_RE):
        add("scope limit moved to another claim", b_scope, a_scope)
    b_causal, a_causal = _tier_counts(before_text, CAUSAL_PATTERNS), _tier_counts(after_text, CAUSAL_PATTERNS)
    if a_causal[3] > b_causal[3]:
        add("causal strength", b_causal, a_causal)
    b_modal, a_modal = _tier_counts(before_text, MODAL_PATTERNS), _tier_counts(after_text, MODAL_PATTERNS)
    if a_modal[1] < b_modal[1] or a_modal[3] > b_modal[3]:
        add("certainty", b_modal, a_modal)
    b_dir, a_dir = _direction_sequence(before_text), _direction_sequence(after_text)
    shift = {word: a_dir.count(word) - b_dir.count(word) for word in ("UP", "DOWN")}
    if shift["UP"] * shift["DOWN"] < 0 or (sorted(b_dir) == sorted(a_dir) and b_dir != a_dir):
        add("direction", b_dir, a_dir)
    elif _trend_added_or_lost(before_text, after_text):
        add("trend added or removed", b_dir, a_dir)
    b_cites, a_cites = _citation_set(before_text), _citation_set(after_text)
    if b_cites != a_cites:
        add("citation", sorted(b_cites - a_cites), sorted(a_cites - b_cites))
    return drift


def compare_epistemic_stance(
    before_text: str,
    after_text: str,
    *,
    allow_semantic_change: bool = False,
) -> dict[str, Any]:
    """Compare before/after text sentence-by-sentence (when aligned) and globally."""
    b_sents = _split_sents(before_text)
    a_sents = _split_sents(after_text)
    findings: list[dict[str, Any]] = []

    if b_sents and a_sents and len(b_sents) == len(a_sents):
        for idx, (bs, as_) in enumerate(zip(b_sents, a_sents), start=1):
            findings.extend(_compare_pair(bs, as_, loc=f"s{idx}", allow_semantic_change=allow_semantic_change))
    else:
        findings.extend(_compare_pair(before_text, after_text, loc="doc", allow_semantic_change=allow_semantic_change))

    return {
        "status": "FINDINGS" if findings else "PASS",
        "finding_count": len(findings),
        "allow_semantic_change": allow_semantic_change,
        "findings": findings,
    }


def _file_text(path: Path) -> str:
    if path.suffix.lower() != ".docx":
        return path.read_text(encoding="utf-8-sig")
    from audit_text_consistency import docx_text
    return docx_text(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", default=None)
    parser.add_argument("--after", default=None)
    parser.add_argument("--before-file", type=Path, default=None)
    parser.add_argument("--after-file", type=Path, default=None)
    parser.add_argument("--allow-semantic-change", action="store_true", help="Relax EPIST001/002 only; numbers, citations, polarity, and direction stay checked.")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    has_before = args.before_file is not None or args.before is not None
    has_after = args.after_file is not None or args.after is not None
    if not has_before or not has_after:
        err = {"status": "ERROR", "error": "Both before (--before/--before-file) and after (--after/--after-file) inputs are required.", "findings": []}
        if args.as_json:
            print(json.dumps(err, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {err['error']}")
        return 2

    try:
        before_text, after_text = (
            (_file_text(path) if path else str(text))
            for path, text in ((args.before_file, args.before), (args.after_file, args.after)))
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc), "findings": []}, ensure_ascii=False) if args.as_json else f"ERROR: {exc}")
        return 2
    result = compare_epistemic_stance(before_text, after_text, allow_semantic_change=args.allow_semantic_change)
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['status']}: {len(result['findings'])} finding(s)")
        for item in result["findings"]:
            print(f"  {item['code']} [{item['severity']}]: {item['message']}")
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
