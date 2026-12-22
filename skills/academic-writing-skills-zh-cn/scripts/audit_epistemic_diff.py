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
import json
import re
from pathlib import Path
from typing import Any

# Tier 1 = associative / correlational, Tier 2 = predictive, Tier 3 = causal/proof
CAUSAL_PATTERNS: list[tuple[int, str, re.Pattern[str]]] = [
    (1, "associative", re.compile(r"\b(?:associated\s+with|correlated\s+with|correlates?\s+with|linked\s+to|related\s+to)\b|相關|相关", re.IGNORECASE)),
    (2, "predictive", re.compile(r"\b(?:predict(?:s|ed|ing)?|suggest(?:s|ed)?|indicat(?:e|es|ed)|is\s+consistent\s+with)\b|預測|预测|顯示|显示|表明|暗示", re.IGNORECASE)),
    (3, "causal_or_proof", re.compile(r"\b(?:cause[sd]?|dr(?:ove|ive[sn]?)|prov(?:e[sdn]?)|determin(?:e[sd]?)|guarantees?)\b|導致|导致|驅動|驱动|證明|证明|證實|证实|決定|决定|保证|保證", re.IGNORECASE)),
]

# Tier 1 = hedged/tentative, Tier 2 = moderate/likely, Tier 3 = absolute/certain
MODAL_PATTERNS: list[tuple[int, str, re.Pattern[str]]] = [
    (1, "hedged", re.compile(r"\b(?:may|might|could|possible|possibly|tentative|suggest(?:s|ed)?)\b|可能|或許|或许|似乎", re.IGNORECASE)),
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
    r"not|no|never|neither|nor|none|without|fail(?:s|ed)?\s+to|unable\s+to)\b|"
    r"(?:並非|并非|並未|并未|沒有|没有|不曾|不能|不是|不會|不会|不可|未|無|无|不)",
    re.IGNORECASE,
)

# Directional sequence (preserves order so "A rose while B fell" != "A fell while B rose")
DIRECTION_TOKEN_RE = re.compile(
    r"\b(?:increas(?:e[sd]?|ing)|rose|ris(?:e|en|ing)|higher|greater|more|larger|outperform(?:s|ed)?|exceed(?:s|ed)?|improv(?:e[sd]?|ing)|gain(?:s|ed)?|"
    r"decreas(?:e[sd]?|ing)|declin(?:e[sd]?|ing)|drop(?:s|ped)?|lower|less|smaller|reduc(?:e[sd]?|ing)|narrow(?:s|ed)?|fell|fall(?:s|ing)?)\b|"
    r"上升|提高|增加|高於|高于|優於|优于|下降|降低|減少|减少|低於|低于|劣於|劣于",
    re.IGNORECASE,
)
_UP_WORDS = frozenset({
    "increase", "increases", "increased", "increasing", "rose", "rise", "risen", "rising",
    "higher", "greater", "more", "larger", "outperform", "outperforms", "outperformed",
    "exceed", "exceeds", "exceeded", "improve", "improves", "improved", "improving",
    "gain", "gains", "gained", "上升", "提高", "增加", "高於", "高于", "優於", "优于",
})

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

    before_text = args.before_file.read_text(encoding="utf-8") if args.before_file else str(args.before)
    after_text = args.after_file.read_text(encoding="utf-8") if args.after_file else str(args.after)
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
