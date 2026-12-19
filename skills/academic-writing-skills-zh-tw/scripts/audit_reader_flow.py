"""Locate reader checks in English prose without certifying semantic quality."""
from __future__ import annotations

import re
from typing import Any

from audit_prose_patterns import split_sentences_unified


# Positions refer to nonempty blank-line blocks in the supplied/extracted prose.
# Preserve original numbering even across material excluded from inspection.
_BOUNDARY = re.compile(
    r"^(?:#|>|[-*+]\s|\d+[.)]\s|"
    r"references$|bibliography$|\\(?:section|begin|end)\b)", re.I
)
_CAPTION = re.compile(r"^(?:note\s*[.:]|(?:figure|fig\.|table)\s*S?\d+[a-z]?\s*(?:[.:]|$))", re.I)
_QUESTION = re.compile(r"^(?:\*{0,2})(?:[SR]Q|Question)\s*\d+\b", re.I)
_ANNOUNCE = re.compile(
    r"\b(?:we\s+(?:therefore\s+)?(?:ask(?:ed)?|pose[ds]?|address(?:ed)?)|"
    r"(?:study|paper)\s+(?:asks|poses|addresses))\s+"
    r"(?:the\s+following|(?:these\s+)?(?:two|three|four|five|\d+))\s+"
    r"(?:(?:scientific|research|study)\s+)?questions?\s*[:.]?\s*$", re.I
)
_STEP = re.compile(r"^(?:(?:in|at|during)\s+)?step\s+(\d{1,3})\b(?!\.\d)", re.I)
_PAIR = re.compile(r"\b(?:two|a pair of)\s+(messages|conditions|groups|stages|questions|tasks)\b", re.I)
_OBJECT = r"\s+the\s+([a-z-]+(?:\s+[a-z-]+){1,4})[.!?]$"
_USE = re.compile(r"\b(?:uses?|used|requires?|required|relies on)" + _OBJECT, re.I)
_MAKE = re.compile(r"\b(?:produc|generat|creat|deriv)e[ds]?" + _OBJECT, re.I)
_BOTH = re.compile(r"\b(?:both|the|two) ([a-zA-Z]+s)\b", re.I)
_NAMED_PAIR = re.compile(
    r"\b[Bb]oth ([a-zA-Z]+s),\s+([A-Z]\w*)\b[^,;]{0,48}?\s+and\s+([A-Z]\w*)\b"
)
_REPEATED_DESIGN = re.compile(
    r"\b(?:both|two) (?:conditions|arms|groups) (?:across|over|at) "
    r"(?:\d+|two|three|four|five|six) (?:waves|visits|sessions|assessments)\b", re.I
)
_SHARED_OBSERVATION = re.compile(
    r"\b(?:used|reused|included)\b[^.!?]{0,80}\b(?:initial|first|baseline|(?:19|20)\d\d)\b"
    r"[^.!?]{0,40}\b(?:assessment|answers?|ratings?|records?|responses?|observations?|scores?) "
    r"(?:in|for) both (?:conditions|arms|groups)\b", re.I
)
_KINDS = ("self", "scientific", "independent")


_FENCE = re.compile(r"^[ \t]{0,3}(\x60{3,}|~{3,})(.*)$")
_TABLE_RULE = re.compile(r"\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?")


def _blocks(text: str):
    """Preserve source block numbers, even if a boundary shares one with prose."""
    fence = None
    loose_table = False
    for i, block in enumerate(re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", text.strip().replace("\r\n", "\n")), 1):
        lines = block.splitlines()
        prose = []
        table = False
        for idx, line in enumerate(lines):
            row = line.strip()
            marker = _FENCE.match(line)
            if fence:
                if marker and marker[1].startswith(fence) and not marker[2].strip():
                    fence = None
                continue
            if marker:
                fence = marker[1]
            # Accept unframed Markdown tables only when a delimiter row
            # follows their header. A pipe in ordinary notation is prose.
            if len(lines) == 1 and _TABLE_RULE.fullmatch(row):
                loose_table = True
            elif not re.fullmatch(r"[^|]+\s\|\s[^|]+(?:\s\|\s[^|]+)*", row) or row.endswith((".", "!", "?")):
                loose_table = False
            if "|" not in row:
                table = False
            elif idx + 1 < len(lines) and _TABLE_RULE.fullmatch(lines[idx + 1].strip()):
                table = True
            framed = row.startswith("|") and row.endswith("|") and row.count("|") >= 3
            display = table or loose_table or framed or row == "<display>" or bool(_CAPTION.match(row))
            if marker or display or row.startswith("#"):
                if prose:
                    yield i, "" if _BOUNDARY.match(prose[0]) else " ".join(prose)
                    prose.clear()
                yield i, None if display else ""
            else:
                prose.append(" ".join(row.split()))
        if prose:
            yield i, "" if _BOUNDARY.match(prose[0]) else " ".join(prose)


def _locations(text: str) -> list[dict[str, Any]]:
    signals: list[dict[str, Any]] = []

    def flag(code: str, start: int, end: int, message: str) -> None:
        signals.append({"code": code, "paragraphs": [start, end], "message": message})

    singles = questions = 0
    question_start = 0
    first_use: dict[str, tuple[int, int]] = {}
    names: set[str] = set()
    total_at = None
    shared = False
    step = None
    fragment = None
    uses: dict[str, int] = {}
    seen: set[str] = set()
    for i, p in _blocks(text):
        # A display interrupts prose, but the same study design can
        # continue on the other side. A new section resets both.
        display = p is None
        p = p or ""
        question = bool(_QUESTION.match(p))
        parts = split_sentences_unified(p) if p and not question else []
        if len(parts) == 1 and p.endswith((".", "?", "!")):
            singles += 1
            # A run invites inspection. An isolated short paragraph is legitimate.
            if singles == 4:
                flag("FLOW001", i - 3, i, "Read these one-sentence paragraphs together. "
                     "Which breaks separate a claim from its evidence or interpretation?")
                fragment = signals[-1]
            elif singles > 4:
                fragment["paragraphs"][1] = i
        else:
            singles = 0
        if question:
            if not questions:
                question_start = i
            questions += len(re.findall(r"\b(?:[SR]Q|Question)\s*\d+\b", p, re.I))
        else:
            if questions >= 2 and _ANNOUNCE.search(p):
                flag("FLOW003", question_start, i, "The lead-in follows the numbered questions. "
                     "Does the preceding text establish why each question is needed?")
            questions = 0
        if not parts:
            step = None
            if not display:
                shared = False
                total_at = None
            uses.clear()
            names.clear()
            first_use.clear()
            seen.clear()
            continue
        for n, sentence in enumerate(parts):
            # Prompt a denominator check only when later prose identifies a
            # common observation. Neither a missing case nor an error is inferred.
            if _SHARED_OBSERVATION.search(sentence):
                if total_at is not None:
                    flag("FLOW007", total_at, i, "A total precedes the shared observation. "
                         "Can readers reconstruct the count when they first encounter it?")
                shared = True
                total_at = None
            if not shared and total_at is None:
                design = _REPEATED_DESIGN.search(sentence)
                if design and re.search(r"\b\d[\d,]*\b", sentence[design.end():]):
                    total_at = i
            label = _STEP.match(sentence)
            if label:
                num = int(label.group(1))
                if step and num < step[0]:
                    flag("FLOW002", step[1], i, f"Step {step[0]} precedes Step {num}. "
                         "Check whether the earlier passage needs an input introduced later.")
                step = num, i
            if step:
                for match in _BOTH.finditer(sentence):
                    first_use.setdefault(match.group(1).casefold(), step)
                for pair in _NAMED_PAIR.finditer(sentence):
                    noun, first_name, second_name = pair.groups()
                    earlier = first_use.get(noun.casefold())
                    if earlier and earlier[0] < step[0] and not {first_name, second_name} <= names:
                        flag("FLOW006", earlier[1], i, f"The {noun} appear in Step {earlier[0]} "
                             f"and are named in Step {step[0]}. Would an overview help before the procedure?")
            names.update(re.findall(r"\b[A-Z]\w*", sentence))
            # Conservative cue: a definite, repeated object in a use clause and
            # a later production clause. Only look within the current section.
            for pattern in (_USE, _MAKE):
                match = pattern.search(sentence)
                if not match:
                    continue
                obj = match.group(1).casefold()
                if pattern is _USE and obj not in seen:
                    uses.setdefault(obj, i)
                if pattern is _MAKE:
                    if obj in uses:
                        flag("FLOW004", uses.pop(obj), i, f"Check when the reader learns how "
                             f"the {obj} becomes available before its use.")
                    seen.add(obj)
            pair = _PAIR.search(sentence)
            if pair and n + 2 < len(parts):
                noun = pair.group(1).lower()[:-1]
                first = re.compile(rf"\bthe first {noun}\b", re.I)
                intervening = parts[n + 1]
                if (first.search(parts[n + 2]) and
                        not re.search(rf"\b(?:{noun}s?|both|they|these)\b", intervening, re.I)):
                    flag("FLOW005", i, i, f"Sentence {n + 2} intervenes between the pair and "
                         f"the first {noun}. Does it help explain the pair or interrupt the account?")
    return signals


def reader_review(text: str, *, unit: str = "candidate", digest: str = "",
                  records: Any = ()) -> dict[str, Any]:
    """Report declared review coverage separately from automatic observations.

    A record is an assertion by the caller, never proof of reviewer identity,
    scientific validity, or successful review. Do not carry it across versions.
    """
    if not isinstance(records, (list, tuple)):
        raise ValueError("Expected a JSON array of review records")
    rows = []
    coverage = dict.fromkeys(_KINDS, "not_recorded")
    for row in records:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(field), str) and row[field].strip()
            for field in ("kind", "unit", "status", "sha256", "evidence")
        ):
            raise ValueError("Each review requires kind, unit, status, sha256 and located evidence")
        kind = row["kind"]
        if (kind not in _KINDS or row["status"] not in ("completed", "partial", "timed_out", "unavailable")
                or not re.fullmatch("[a-f0-9]{64}", row["sha256"])):
            raise ValueError("Invalid review kind, status or SHA-256")
        if row["unit"] != unit:
            match = "other_unit"
        elif row["sha256"] != digest:
            match = "stale"
            if coverage[kind] == "not_recorded":
                coverage[kind] = match
        else:
            match = "current"
            if coverage[kind] in ("not_recorded", "stale", row["status"]):
                coverage[kind] = row["status"]
            else:
                coverage[kind] = "partial"
        rows.append({**row, "match": match})
    signals = _locations(text)
    return {
        "unit": unit, "status": "CHECK_LOCATIONS" if signals else "NO_SIGNALS",
        "signals": signals, "coverage": coverage, "records": rows,
        "scope": "Heuristic cues in extracted English prose. Review coverage is caller-reported only.",
    }


def reader_lines(review: dict[str, Any]) -> list[str]:
    lines = [f"Reader cues: {review['status']} (manual judgment required)",
             "Reported review: " + ", ".join(f"{k}={v}" for k, v in review["coverage"].items())]
    for signal in review["signals"]:
        first, last = signal["paragraphs"]
        location = f"P{first}" if first == last else f"P{first}–P{last}"
        lines.append(f"  [{signal['code']}] {location} {signal['message']}")
    return lines
