#!/usr/bin/env python3
"""Report observable repetition and stock-prose patterns in manuscript artifacts."""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from audit_text_consistency import active_scan_inputs


TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "for", "from", "had", "has", "have", "in", "into", "is", "it", "its", "of",
    "on", "or", "our", "that", "the", "their", "these", "this", "those", "to",
    "was", "were", "which", "while", "with", "within", "we",
}
DEFAULT_STOCK_PHRASES = {
    "it is important to note that",
    "it is worth noting that",
    "it should be noted that",
    "in today's rapidly evolving",
    "plays a crucial role",
    "this underscores the importance of",
    "in the realm of",
    "a myriad of",
    "delve into",
    "obvious",
    "obviously",
}
DEICTIC_OPENINGS = {"this", "these", "those", "such"}
SHORT_TRANSITION_OPENINGS = {
    "additionally", "furthermore", "however", "moreover", "overall", "therefore",
}
TRANSITION_CRUTCH_OPENINGS = SHORT_TRANSITION_OPENINGS | {
    "thus", "hence", "meanwhile", "conversely", "similarly",
    "alternatively", "specifically", "notably", "importantly",
}
MULTIWORD_TRANSITION_RE = re.compile(
    r"^\s*(?:taken\s+together|in\s+addition|by\s+contrast|in\s+contrast|building\s+on|beyond\s+[^,]{1,80},)\b",
    re.IGNORECASE,
)
BY_VING_WE_RE = re.compile(
    r"^\s*by\s+[a-z]+ing\b[^.!?]{0,80},\s*we\b",
    re.IGNORECASE,
)
BLOCK_PREFIX_RE = re.compile(r"^\s*\[([A-Za-z]+\d+)\]\s*")
NUMERIC_BRACKET_CITE_RE = re.compile(r"\[\s*\d+(?:\s*[,–—-]\s*\d+)*\s*\]")
PAREN_STAT_RE = re.compile(
    r"\(\s*(?:p\s*[<>=]\s*0?\.\d+|95%\s*CI\b[^)]*|n\s*=\s*[\d,]+[^)]*)\s*\)",
    re.IGNORECASE,
)
CJK_CHAR_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
ASCII_WORD_RE = re.compile(r"[A-Za-z]+")
PROSE_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")
_SENTENCE_STARTER_WORDS = {
    "a", "across", "additionally", "after", "all", "alternatively", "although",
    "among", "an", "another", "appendix", "as", "based", "because", "before",
    "between", "beyond", "both", "building", "by", "chapter", "conclusion",
    "consequently", "conversely", "discussion", "during", "each", "either",
    "equation", "equations", "even", "every", "few", "figure", "figures",
    "finally", "first", "for", "from", "furthermore", "given", "he", "hence",
    "here", "however", "if", "importantly", "in", "into", "it", "its", "many",
    "meanwhile", "methods", "moreover", "most", "neither", "next", "no", "none",
    "notably", "now", "of", "on", "one", "only", "or", "other", "our", "overall",
    "results", "second", "section", "sections", "several", "she", "similarly",
    "since", "some", "specifically", "subsequently", "such", "table", "tables",
    "taken", "that", "the", "their", "then", "there", "therefore", "these",
    "they", "third", "this", "those", "though", "three", "through", "thus", "to",
    "two", "under", "unless", "unlike", "until", "we", "when", "where",
    "whereas", "while", "with", "within", "without", "yet",
}
CJK_STOCK_PHRASES = (
    "在當今", "在当今", "值得注意的是", "綜上所述", "综上所述",
    "總而言之", "总而言之", "由此可見", "由此可见", "賦能", "赋能",
    "抓手", "閉環", "闭环", "提供了新的思路", "提供了新的視角", "提供了新的视角",
)
INDIRECT_ACADEMIC_VERB_RE = re.compile(r"\b(?:draw|draws|drawing|drew|drawn)\s+on\b", re.IGNORECASE)
CONNECTIVE_FRAME_RE = re.compile(
    r"^\s*(?:Beyond\s+[^,]{1,80},|Taken\s+together\b\s*,?)", re.IGNORECASE,
)
PROCEDURAL_FRAME_RE = re.compile(
    r"^\s*We\s+(?:first|second|third|then|next|finally|subsequently)\b", re.IGNORECASE,
)
NEGATIVE_PARALLELISM_RE = re.compile(
    r"\bnot\s+(?:merely|just|only)\b[^.!?;]{1,100}\bbut\s+(?:also|rather)\b"
    r"|\bit\s+is\s+not\s+(?:merely|just)\b[^.!?]{1,80};\s*it\s+is\b"
    r"|不僅是[^。！？\n]{1,30}更是|不仅是[^。！？\n]{1,30}更是",
    re.IGNORECASE,
)
DANGLING_ING_TRAILER_RE = re.compile(
    r",\s*(?:thereby\s+)?(?:highlighting|underscoring|emphasizing|fostering|"
    r"cultivating|showcasing|paving\s+the\s+way\s+for)\b[^.!?]{0,120}[.!?]\s*$",
    re.IGNORECASE,
)
PLURAL_SINGLE_NUMBER_RE = re.compile(
    r"\b(?:two|three|four|both)\s+(?:models|methods|approaches|conditions|groups|architectures)\b"
    r"[^.!?]*?\b(?:reached|achieved|yielded|had|produced|recorded)\b[^.!?]*?\b\d+\.\d+\b",
    re.IGNORECASE,
)
PLURAL_QUALIFIER_RE = re.compile(
    r"\b(?:each|respectively|average|averaging|mean\s+across|pooled|combined)\b"
    r"|\bbetween\s+\d[^.!?]*\band\s+\d|\bfrom\s+\d[^.!?]*\bto\s+\d",
    re.IGNORECASE,
)
DISPLAY_CALLOUT_RE = re.compile(
    r"\b(?:Figures?|Figs?\.|Tables?)\s+S?\d+|(?:圖|图|表)\s*S?\d+", re.IGNORECASE,
)
INTERVAL_BRACKET_RE = re.compile(
    r"\[\s*([+−\u2013-]?\$?(?:\d+(?:\.\d+)?|\.\d+)[KMBkmb%]?)\s*(?:,|;|\bto\b|[–—]|\s-\s)\s*([+−\u2013-]?\$?(?:\d+(?:\.\d+)?|\.\d+)[KMBkmb%]?)\s*\]",
    re.IGNORECASE,
)
LOCATOR_DECIMAL_RE = re.compile(
    r"\b(?:Section|Sec\.|Subsection|Chapter|Fig\.|Figs\.|Figure|Figures|Table|Tables|Eq\.|Eqs\.|Equation)\s+S?\d+(?:\.\d+)+",
    re.IGNORECASE,
)
DECIMAL_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9.])(?:\d+\.\d+|\.\d+)(?!\.\d)")
NAKED_STAT_END_RE = re.compile(
    r"(?:\((?:p\s*[<>=]\s*0?\.\d+|95%\s*CI[^)]*)\)"
    r"|(?:RMSE|MAE|R2|R\^2|CFI|RMSEA|p)\s*=\s*0?\.\d+)\.\s*$",
    re.IGNORECASE,
)


def tokens(text: str) -> list[str]:
    return [match.group(0).casefold().replace("’", "'") for match in TOKEN_RE.finditer(text)]


def normalized(text: str) -> str:
    return " ".join(tokens(text))


def split_sentences_unified(text: str) -> list[str]:
    """Split academic prose into sentences while handling scholarly and sentence-final abbreviations."""
    flattened = re.sub(r"\s+", " ", text).strip()
    if not flattened:
        return []
    protected = flattened

    # Always non-final Latin / relational abbreviations.
    for pattern in (r"\be\.g\.", r"\bi\.e\.", r"\bvs\.", r"\bcf\."):
        protected = re.sub(
            pattern,
            lambda match: match.group(0).replace(".", "<DOT>"),
            protected,
            flags=re.IGNORECASE,
        )

    # Personal titles always precede a name.
    protected = re.sub(
        r"\b(?:Dr|Mr|Ms)\.",
        lambda match: match.group(0).replace(".", "<DOT>"),
        protected,
    )

    # St. (Saint vs. sentence-final Street.)
    def _protect_st(match: re.Match[str]) -> str:
        nxt = match.group(1)
        if nxt and nxt.casefold() in _SENTENCE_STARTER_WORDS:
            return match.group(0)
        return "St<DOT>" + match.group(0)[3:]

    protected = re.sub(r"\bSt\.(?=\s+([A-Za-z]+))", _protect_st, protected)
    protected = re.sub(r"\bSt\.(?!\s+[A-Z])", "St<DOT>", protected)

    # Designator abbreviations followed by identifiers/numbers/lowercase continuations.
    protected = re.sub(
        r"\b(?:Secs?|Tabs?|Figs?|Eqs?|Ch|Refs?|Vol)\.(?=\s*(?:S?\d|\(|\[|[IVXLCDM]+\b|[A-Z](?![a-z])|[a-z]))",
        lambda match: match.group(0).replace(".", "<DOT>"),
        protected,
    )
    protected = re.sub(
        r"\bvol\.(?=\s*\d)",
        lambda match: match.group(0).replace(".", "<DOT>"),
        protected,
    )
    # No./Nos. and p./pp. only protect when followed by a number, roman numeral, bracket, or identifier
    # so sentences like "No. We disagree." still split cleanly.
    protected = re.sub(
        r"\bNos?\.(?=\s*(?:\d|\(|\[|S\d|[A-Z]\d|[ivxlcdm]+\b))",
        lambda match: match.group(0).replace(".", "<DOT>"),
        protected,
    )
    protected = re.sub(
        r"\b[Pp]p?\.(?=\s*(?:\d|\(|\[|S\d|[A-Z]\d|[ivxlcdm]+\b))",
        lambda match: match.group(0).replace(".", "<DOT>"),
        protected,
    )

    # et al.: protect unless followed by a capitalized sentence-starter / new sentence token.
    def _protect_et_al(match: re.Match[str]) -> str:
        after = match.group(1)
        if after and after[0].isupper():
            return match.group(0)
        return match.group(0).replace(".", "<DOT>")

    protected = re.sub(
        r"\bet\s+al\.(?:\s+([A-Za-z]+))?",
        _protect_et_al,
        protected,
        flags=re.IGNORECASE,
    )

    # U.S., U.K., U.S.A.: keep final period unprotected when followed by a capitalized sentence starter.
    def _protect_country_abbr(match: re.Match[str]) -> str:
        abbr = match.group(1)
        nxt = match.group(2)
        if nxt and nxt[0].isupper() and nxt.casefold() in _SENTENCE_STARTER_WORDS:
            inner = abbr[:-1].replace(".", "<DOT>") + "."
            return inner + match.group(0)[len(abbr):]
        return abbr.replace(".", "<DOT>") + match.group(0)[len(abbr):]

    protected = re.sub(
        r"\b(U\.(?:S\.(?:A\.)?|K\.))(?:\s+([A-Za-z]+))?",
        _protect_country_abbr,
        protected,
    )

    items = [item.strip() for item in re.split(r"(?<=[.!?])\s+", protected) if item.strip()]
    return [item.replace("<DOT>", ".") for item in items]


def sentences(text: str) -> list[str]:
    return split_sentences_unified(text)


def preferred_open_compounds(state: dict[str, Any]) -> list[str]:
    values = state.get("style_profile", {}).get("preferred_open_compounds", [])
    compounds: list[str] = []
    for value in values:
        phrase = re.sub(r"\s+", " ", str(value).strip())
        if len(re.findall(r"[A-Za-z]+", phrase)) >= 2 and "-" not in phrase:
            compounds.append(phrase)
    return compounds


def protected_phrases(state: dict[str, Any]) -> set[str]:
    profile = state.get("style_profile", {})
    values = list(profile.get("protected_terms", [])) + list(profile.get("allowed_repetitions", []))
    values.extend(item.get("preferred", "") for item in state.get("terminology", []))
    return {normalized(str(value)) for value in values if normalized(str(value))}


def phrase_is_protected(phrase: str, protected: set[str]) -> bool:
    return any(item == phrase or item in phrase for item in protected)


def _token_contained(container_phrase: str, inner_phrase: str) -> bool:
    """Return True when inner_phrase appears at token boundaries inside container_phrase."""
    if not container_phrase or not inner_phrase:
        return False
    return re.search(rf"(?<!\w){re.escape(inner_phrase)}(?!\w)", container_phrase) is not None


_CJK_HALF_PUNCT_MIX_RE = re.compile(r"[\u3400-\u9fff][,;:?!]|[,;:?!][\u3400-\u9fff]")
_CJK_URL_RE = re.compile(r"https?://\S+")
_CJK_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_CJK_MD_LINK_RE = re.compile(r"\[([^\]\n]+)\]\([^)\n]+\)")
_CJK_PAREN_CITE_RE = re.compile(r"\([^()\n]*(?:[12]\d{3}|et\s+al\.)[^()\n]*\)")
_CJK_NUM_RATIO_RE = re.compile(r"\d+(?:\.\d+)?[,:]\d+(?:\.\d+)?")


def _check_cjk_paragraph_diagnostics(
    paragraph: str,
    artifact: str,
    paragraph_index: int,
) -> list[dict[str, Any]]:
    """Flag CJK half-width punctuation mixing (PROSE021) and readability risks (PROSE022)."""
    if len(CJK_CHAR_RE.findall(paragraph)) < 15:
        return []

    findings: list[dict[str, Any]] = []
    cleaned = _CJK_INLINE_CODE_RE.sub(" ", paragraph)
    cleaned = _CJK_MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = _CJK_URL_RE.sub(" ", cleaned)
    cleaned = _CJK_PAREN_CITE_RE.sub(" ", cleaned)
    cleaned = _CJK_NUM_RATIO_RE.sub(" ", cleaned)

    punct_hits = _CJK_HALF_PUNCT_MIX_RE.findall(cleaned)
    if punct_hits:
        findings.append({
            "code": "PROSE021",
            "severity": "diagnostic",
            "artifact": artifact,
            "paragraph": paragraph_index,
            "match": f"p{paragraph_index}: {', '.join(punct_hits[:3])}",
            "count": len(punct_hits),
            "message": (
                f"cjk-punctuation-mix: {len(punct_hits)} half-width ASCII punctuation mark(s) "
                "adjacent to CJK characters; use full-width Chinese punctuation (，；：？！)"
            ),
            "metrics": {"paragraph": paragraph_index, "hits": punct_hits[:5]},
        })

    long_sent_hits: list[int] = []
    for sent in re.split(r"[。！？\n]+", paragraph):
        cjk_len = len(CJK_CHAR_RE.findall(sent))
        if cjk_len >= 85:
            long_sent_hits.append(cjk_len)
    if long_sent_hits:
        max_len = max(long_sent_hits)
        findings.append({
            "code": "PROSE022",
            "severity": "diagnostic",
            "artifact": artifact,
            "paragraph": paragraph_index,
            "match": f"p{paragraph_index}: {max_len}-char unbroken CJK sentence",
            "count": len(long_sent_hits),
            "message": (
                f"cjk-academic-readability: unbroken CJK sentence of {max_len} chars (>= 85); "
                "split long clauses into clear logical steps"
            ),
            "metrics": {"paragraph": paragraph_index, "max_cjk_sentence_chars": max_len},
        })

    dense_de_hits: list[tuple[int, int]] = []
    for clause in re.split(r"[，；。！？\n]+", paragraph):
        cjk_len = len(CJK_CHAR_RE.findall(clause))
        de_cnt = clause.count("的")
        if 0 < cjk_len <= 35 and de_cnt >= 4:
            dense_de_hits.append((de_cnt, cjk_len))
    if dense_de_hits:
        top_de, top_len = max(dense_de_hits)
        findings.append({
            "code": "PROSE022",
            "severity": "diagnostic",
            "artifact": artifact,
            "paragraph": paragraph_index,
            "match": f"p{paragraph_index}: {top_de}x '的' in {top_len} CJK chars",
            "count": len(dense_de_hits),
            "message": (
                f"cjk-academic-readability: Europeanized nominal stack ({top_de} '的' in "
                f"{top_len} CJK chars <= 35); recast stacked modifiers into active clauses"
            ),
            "metrics": {"paragraph": paragraph_index, "de_count": top_de, "clause_cjk_chars": top_len},
        })

    return findings


def _is_cjk_dominant(text: str) -> bool:
    cjk_count = len(CJK_CHAR_RE.findall(text))
    ascii_count = len(ASCII_WORD_RE.findall(text))
    return cjk_count > ascii_count


def _extract_sentence_opener(sentence: str) -> tuple[str, str, str, str | None]:
    """Return (literal_first, opener_class, syntactic_bucket, the_head) for an English sentence."""
    cleaned = BLOCK_PREFIX_RE.sub("", sentence).strip()
    raw_words = TOKEN_RE.findall(cleaned)
    if not raw_words:
        return "", "other", "other", None
    first = raw_words[0].casefold().replace("’", "'")
    if MULTIWORD_TRANSITION_RE.match(cleaned):
        return first, "transition", "transition", None
    if BY_VING_WE_RE.match(cleaned):
        return first, "by_ving_we", "by_ving_we", None
    if first == "we":
        return "we", "we", "we", None
    if first == "our":
        return "our", "our", "our", None
    if first == "the":
        head = raw_words[1].casefold().replace("’", "'") if len(raw_words) >= 2 else ""
        opener_class = f"the:{head}" if head else "the"
        return "the", opener_class, "the", opener_class if head else None
    if first in DEICTIC_OPENINGS:
        return first, "deictic", "deictic", None
    if first in TRANSITION_CRUTCH_OPENINGS:
        return first, "transition", "transition", None
    return first, first, first, None


def _max_run(items: list[str], target: str | None = None) -> int:
    best = 0
    current = 0
    prev: str | None = None
    for item in items:
        if not item:
            current = 0
            prev = None
            continue
        if target is not None:
            if item == target:
                current += 1
                best = max(best, current)
            else:
                current = 0
        else:
            if item == prev:
                current += 1
            else:
                prev = item
                current = 1
            best = max(best, current)
    return best


def _max_window_count(items: list[str], window: int = 4) -> tuple[int, str]:
    if len(items) < window:
        return 0, ""
    best_count = 0
    best_label = ""
    for start in range(0, len(items) - window + 1):
        counts = Counter(item for item in items[start:start + window] if item)
        if not counts:
            continue
        label, count = counts.most_common(1)[0]
        if count > best_count:
            best_count = count
            best_label = label
    return best_count, best_label


def _prose_word_count(sentence: str) -> int:
    cleaned = BLOCK_PREFIX_RE.sub("", sentence)
    cleaned = NUMERIC_BRACKET_CITE_RE.sub(" ", cleaned)
    cleaned = PAREN_STAT_RE.sub(" ", cleaned)
    return len(PROSE_WORD_RE.findall(cleaned))


def _normalized_entropy(counts: Counter[str], total: int) -> float | None:
    if total < 5:
        return None
    denom = math.log2(total)
    if denom <= 0:
        return None
    entropy = 0.0
    for count in counts.values():
        if count > 0:
            prob = count / total
            entropy -= prob * math.log2(prob)
    return entropy / denom


def _masked_token_segments(text: str, protected: set[str]) -> list[list[str]]:
    norm = normalized(text)
    if not norm:
        return []
    masked = norm
    for prot in sorted(protected, key=len, reverse=True):
        masked = re.sub(rf"(?<!\w){re.escape(prot)}(?!\w)", " <PROT_SPLIT> ", masked)
    segments: list[list[str]] = []
    for part in masked.split("<PROT_SPLIT>"):
        part_tokens = part.strip().split()
        if part_tokens:
            segments.append(part_tokens)
    return segments


def _longest_shared_content_span(
    segs_a: list[list[str]],
    segs_b: list[list[str]],
    protected_words: set[str],
) -> tuple[int, str]:
    best_content = 0
    best_phrase = ""
    for seq_a in segs_a:
        for seq_b in segs_b:
            la, lb = len(seq_a), len(seq_b)
            dp = [0] * (lb + 1)
            for i in range(1, la + 1):
                new_dp = [0] * (lb + 1)
                for j in range(1, lb + 1):
                    if seq_a[i - 1] == seq_b[j - 1]:
                        length = dp[j - 1] + 1
                        new_dp[j] = length
                        sub = seq_a[i - length:i]
                        content_cnt = sum(
                            1 for word in sub if word not in STOPWORDS and word not in protected_words
                        )
                        if content_cnt > best_content or (
                            content_cnt == best_content and len(sub) > len(best_phrase.split())
                        ):
                            best_content = content_cnt
                            best_phrase = " ".join(sub)
                dp = new_dp
    return best_content, best_phrase


def _analyze_paragraph_metrics(paragraph: str) -> dict[str, Any]:
    para_sents = split_sentences_unified(paragraph)
    literals: list[str] = []
    opener_classes: list[str] = []
    buckets: list[str] = []
    the_heads: list[str] = []
    word_counts: list[int] = []
    for sent in para_sents:
        lit, o_cls, bucket, the_head = _extract_sentence_opener(sent)
        literals.append(lit)
        opener_classes.append(o_cls)
        buckets.append(bucket)
        if the_head:
            the_heads.append(the_head)
        word_counts.append(_prose_word_count(sent))

    n_sents = len(para_sents)
    opener_counts = Counter(opener_classes)
    bucket_counts = Counter(buckets)
    the_head_counts = Counter(the_heads)
    max_we_run = _max_run(literals, "we")
    max_the_run = _max_run(literals, "the")
    max_same_run = max(_max_run(buckets), max_we_run, max_the_run)
    h_norm = _normalized_entropy(bucket_counts, n_sents)
    win4_count, win4_label = _max_window_count(buckets, 4)
    max_class_share = (max(bucket_counts.values()) / n_sents) if n_sents and bucket_counts else 0.0
    mean_w = statistics.mean(word_counts) if word_counts else 0.0
    stdev_w = statistics.stdev(word_counts) if len(word_counts) >= 2 else None
    min_w = min(word_counts) if word_counts else 0
    max_w = max(word_counts) if word_counts else 0
    return {
        "sentences": para_sents,
        "sentence_count": n_sents,
        "opener_counts": dict(sorted(opener_counts.items())),
        "bucket_counts": dict(sorted(bucket_counts.items())),
        "the_head_counts": dict(sorted(the_head_counts.items())),
        "max_we_run": max_we_run,
        "max_the_run": max_the_run,
        "max_same_run": max_same_run,
        "opener_entropy_norm": round(h_norm, 4) if h_norm is not None else None,
        "win4_count": win4_count,
        "win4_label": win4_label,
        "max_class_share": round(max_class_share, 4),
        "word_counts": word_counts,
        "mean_words": round(mean_w, 2),
        "sample_stdev": round(stdev_w, 2) if stdev_w is not None else None,
        "min_words": min_w,
        "max_words": max_w,
    }


def compute_prose_metrics(text: str, state: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute unified sentence-length and opener diversity metrics across non-CJK paragraphs."""
    del state  # Reserved for future profile-parameterized metrics.
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    all_word_counts: list[int] = []
    agg_opener_counts: Counter[str] = Counter()
    agg_bucket_counts: Counter[str] = Counter()
    agg_the_head_counts: Counter[str] = Counter()
    max_we_run = 0
    max_the_run = 0
    max_same_run = 0
    cjk_skipped = 0
    para_summaries: list[dict[str, Any]] = []

    for idx, paragraph in enumerate(paragraphs, start=1):
        if _is_cjk_dominant(paragraph):
            cjk_skipped += 1
            continue
        pm = _analyze_paragraph_metrics(paragraph)
        all_word_counts.extend(pm["word_counts"])
        agg_opener_counts.update(pm["opener_counts"])
        agg_bucket_counts.update(pm["bucket_counts"])
        agg_the_head_counts.update(pm["the_head_counts"])
        max_we_run = max(max_we_run, pm["max_we_run"])
        max_the_run = max(max_the_run, pm["max_the_run"])
        max_same_run = max(max_same_run, pm["max_same_run"])
        para_summaries.append({
            "paragraph": idx,
            "sentence_count": pm["sentence_count"],
            "word_counts": pm["word_counts"],
            "mean_words": pm["mean_words"],
            "sample_stdev": pm["sample_stdev"],
            "max_we_run": pm["max_we_run"],
            "max_the_run": pm["max_the_run"],
            "max_same_run": pm["max_same_run"],
            "opener_entropy_norm": pm["opener_entropy_norm"],
        })

    n_total = len(all_word_counts)
    overall_entropy = _normalized_entropy(agg_bucket_counts, n_total)
    overall_stdev = statistics.stdev(all_word_counts) if n_total >= 2 else None
    return {
        "sentence_count": n_total,
        "word_counts": all_word_counts,
        "mean_words": round(statistics.mean(all_word_counts), 2) if all_word_counts else 0.0,
        "sample_stdev": round(overall_stdev, 2) if overall_stdev is not None else None,
        "min_words": min(all_word_counts) if all_word_counts else 0,
        "max_words": max(all_word_counts) if all_word_counts else 0,
        "max_we_run": max_we_run,
        "max_the_run": max_the_run,
        "max_same_run": max_same_run,
        "opener_entropy_norm": round(overall_entropy, 4) if overall_entropy is not None else None,
        "opener_counts": dict(sorted(agg_opener_counts.items())),
        "bucket_counts": dict(sorted(agg_bucket_counts.items())),
        "the_head_counts": dict(sorted(agg_the_head_counts.items())),
        "cjk_skipped_paragraphs": cjk_skipped,
        "paragraphs": para_summaries,
    }


def procedural_frame_findings(text: str, artifact: str) -> list[dict[str, Any]]:
    """Flag one bounded frame family, not general syntactic sameness or bad order."""
    findings: list[dict[str, Any]] = []
    for paragraph_index, paragraph in enumerate(re.split(r"\n\s*\n", text), start=1):
        sentence_list = sentences(paragraph)
        run: list[str] = []
        for index, sentence in enumerate(sentence_list + [""]):
            if PROCEDURAL_FRAME_RE.match(sentence):
                run.append(sentence)
                continue
            if len(run) >= 3:
                findings.append({
                    "code": "PROSE013", "artifact": artifact,
                    "match": " | ".join(run), "count": len(run),
                    "paragraph": paragraph_index,
                    "sentence_start": index - len(run) + 1, "sentence_end": index,
                    "message": "repeated procedural sentence-frame family; inspect local cadence and preserve necessary procedural order, not automatic deletion",
                })
            run = []
    return findings


def audit_text(text: str, artifact: str, state: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    profile = state.get("style_profile", {})
    protected = protected_phrases(state)
    protected_words = {word for phrase in protected for word in phrase.split()}
    sentence_list = sentences(text)
    sentence_tokens = [tokens(item) for item in sentence_list]
    findings.extend(procedural_frame_findings(text, artifact))

    for start in range(len(sentence_tokens) - 1):
        run = []
        for index in range(start, len(sentence_tokens)):
            if sentence_tokens[index] and sentence_tokens[index][0] in DEICTIC_OPENINGS:
                run.append(index)
            else:
                break
        if len(run) >= 2 and (start == 0 or not sentence_tokens[start - 1] or sentence_tokens[start - 1][0] not in DEICTIC_OPENINGS):
            findings.append({
                "code": "PROSE006", "artifact": artifact,
                "match": " | ".join(sentence_list[index] for index in run),
                "count": len(run),
                "message": "consecutive demonstrative sentence openings; inspect referents and cadence",
            })

    syntactic_dashes = re.findall(r"\s[—–]\s|—", text)
    if syntactic_dashes:
        findings.append({
            "code": "PROSE007", "artifact": artifact,
            "match": "syntactic dash punctuation", "count": len(syntactic_dashes),
            "message": "review em/en dash punctuation in context; retain when functional, not by default",
        })

    suspended = re.findall(
        r"\b[A-Za-z]+-\s+(?:and|or)\s+[A-Za-z]+(?:-[A-Za-z]+)+",
        text,
    )
    for match in suspended:
        findings.append({
            "code": "PROSE008", "artifact": artifact, "match": match,
            "count": 1, "message": "suspended compound; consider a clearer open phrase",
        })

    for sentence, item in zip(sentence_list, sentence_tokens):
        if item and len(item) <= 7 and item[0] in SHORT_TRANSITION_OPENINGS:
            findings.append({
                "code": "PROSE009", "artifact": artifact, "match": sentence,
                "count": len(item),
                "message": "short transition-led sentence; verify that it carries substantive content",
            })

    for sentence in sentence_list:
        matches: list[str] = []
        connective = CONNECTIVE_FRAME_RE.match(sentence)
        if connective:
            matches.append(connective.group(0).strip())
        matches.extend(match.group(0) for match in INDIRECT_ACADEMIC_VERB_RE.finditer(sentence))
        if matches:
            findings.append({
                "code": "PROSE012", "artifact": artifact,
                "match": " | ".join(matches), "count": len(matches),
                "message": "formulaic connective or indirect academic verb; retain only when it clarifies the relation better than direct wording",
            })

    for match in NEGATIVE_PARALLELISM_RE.finditer(text):
        findings.append({
            "code": "PROSE014", "artifact": artifact, "match": match.group(0).strip(), "count": 1,
            "message": "negative-parallelism rhetorical frame; state the supported proposition directly unless refuting a documented claim",
        })

    for sentence in sentence_list:
        trailer = DANGLING_ING_TRAILER_RE.search(sentence)
        if trailer:
            findings.append({
                "code": "PROSE015", "artifact": artifact, "match": trailer.group(0).strip(), "count": 1,
                "message": "dangling participial significance trailer; replace with a specific grounded finding, trade-off, or boundary",
            })
        if PLURAL_SINGLE_NUMBER_RE.search(sentence) and not PLURAL_QUALIFIER_RE.search(sentence):
            findings.append({
                "code": "PROSE016", "artifact": artifact, "match": sentence, "count": 1,
                "message": "plural subject paired with single metric value; specify 'each', 'respectively', or 'averaging'",
            })

    max_interval_brackets = max(2, int(profile.get("max_inline_interval_brackets", 4)))
    max_para_decimals = max(6, int(profile.get("max_paragraph_decimals", 18)))
    max_decimal_density = float(profile.get("max_decimals_per_100_words", 9.0))
    for paragraph in re.split(r"\n\s*\n", text):
        para_sentences = sentences(paragraph)
        has_display = bool(DISPLAY_CALLOUT_RE.search(paragraph))
        if len(para_sentences) >= 2 and has_display and NAKED_STAT_END_RE.search(para_sentences[-1]):
            findings.append({
                "code": "PROSE017", "artifact": artifact, "match": para_sentences[-1], "count": 1,
                "message": "multi-sentence display unit ends on a bare statistic; close with an explicit 'so what' meaning and hypothesis/goal link",
            })
        if has_display:
            cleaned_para = LOCATOR_DECIMAL_RE.sub(" ", paragraph)
            interval_brackets = [
                m.group(0)
                for m in INTERVAL_BRACKET_RE.finditer(cleaned_para)
                if "." in m.group(1)
                or "." in m.group(2)
                or m.group(1)[:1] in "+−\u2013-$"
                or m.group(2)[:1] in "+−\u2013-$"
            ]
            decimals = DECIMAL_NUMBER_RE.findall(cleaned_para)
            word_units = len(re.findall(r"[A-Za-z0-9]+", paragraph)) + len(re.findall(r"[\u3400-\u9fff]", paragraph))
            dec_density = (len(decimals) * 100.0 / word_units) if word_units else 0.0
            if len(interval_brackets) >= max_interval_brackets or (
                len(decimals) >= max_para_decimals and dec_density >= max_decimal_density
            ):
                findings.append({
                    "code": "PROSE018",
                    "artifact": artifact,
                    "match": f"{len(decimals)} decimals ({dec_density:.1f}/100w), {len(interval_brackets)} interval brackets",
                    "count": max(len(interval_brackets), len(decimals)),
                    "message": "inline-numeric-overload-candidate: display-linked paragraph dumps high-density decimals or interval brackets; keep full matrices in displays and report numbers selectively for magnitude calibration, verdict-shifting intervals, or subgroup exceptions",
                })

    hyphen_threshold = max(3, int(profile.get("hyphenated_token_threshold", 4)))
    for sentence in sentence_list:
        compounds = re.findall(r"\b[A-Za-z]+(?:-[A-Za-z]+)+\b", sentence)
        if len(compounds) >= hyphen_threshold:
            findings.append({
                "code": "PROSE010", "artifact": artifact,
                "match": ", ".join(compounds), "count": len(compounds),
                "message": "dense lexical hyphenation in one sentence; inspect clarity and field convention",
            })

    for compound in preferred_open_compounds(state):
        hyphenated = re.sub(r"\s+", "-", compound)
        matches = re.findall(
            rf"(?<![A-Za-z]){re.escape(hyphenated)}(?![A-Za-z])",
            text,
            flags=re.IGNORECASE,
        )
        if matches:
            findings.append({
                "code": "PROSE011", "artifact": artifact,
                "match": matches[0], "count": len(matches),
                "message": f"registered open compound is hyphenated; review against preferred form '{compound}'",
            })

    # Keep identifiers, years and signed values when testing exact repeats.
    # The general vocabulary tokenizer deliberately ignores all digits.
    repeat_tokens = re.compile(TOKEN_RE.pattern + r"|[+−-]?(?:\d+(?:\.\d+)*|\.\d+)%?")
    list_marker = re.compile(r"^(?:\d{1,3}[.)]|\(\d{1,3}\))\s+")
    normalized_sentences = [
        " ".join(repeat_tokens.findall(list_marker.sub("", sentence))).casefold().replace("’", "'")
        for sentence, item in zip(sentence_list, sentence_tokens) if len(item) >= 8
    ]
    for sentence, count in Counter(normalized_sentences).most_common():
        if count < 2:
            break
        findings.append({
            "code": "PROSE001", "artifact": artifact, "match": sentence,
            "count": count, "message": "exact or punctuation-only sentence repetition",
        })

    opening_words = max(2, int(profile.get("sentence_opening_words", 4)))
    openings: defaultdict[str, set[int]] = defaultdict(set)
    for index, item in enumerate(sentence_tokens):
        if len(item) >= opening_words:
            openings[" ".join(item[:opening_words])].add(index)
    for opening, locations in sorted(openings.items(), key=lambda pair: (-len(pair[1]), pair[0])):
        if len(locations) >= 3 and not phrase_is_protected(opening, protected):
            findings.append({
                "code": "PROSE002", "artifact": artifact, "match": opening,
                "count": len(locations), "message": "repeated sentence opening",
            })

    stock_phrases = DEFAULT_STOCK_PHRASES | {
        normalized(str(value)) for value in profile.get("discouraged_phrases", [])
    }
    lowered = normalized(text)
    protected_spans: list[tuple[int, int]] = []
    for prot in protected:
        for match in re.finditer(rf"(?<!\w){re.escape(prot)}(?!\w)", lowered):
            protected_spans.append((match.start(), match.end()))

    for phrase in sorted(item for item in stock_phrases if item):
        if phrase in protected or any(_token_contained(phrase, prot) for prot in protected):
            continue
        count = 0
        for match in re.finditer(rf"(?<!\w){re.escape(phrase)}(?!\w)", lowered):
            s, e = match.start(), match.end()
            if any(ps <= s and e <= pe for ps, pe in protected_spans):
                continue
            count += 1
        if count:
            findings.append({
                "code": "PROSE003", "artifact": artifact, "match": phrase,
                "count": count, "message": "stock or project-discouraged phrase; inspect in context",
            })

    raw_protected_cjk = {
        str(val).strip()
        for val in (
            list(profile.get("protected_terms", []))
            + list(profile.get("allowed_repetitions", []))
            + [item.get("preferred", "") for item in state.get("terminology", [])]
        )
        if str(val).strip()
    }
    for cjk_phrase in CJK_STOCK_PHRASES:
        if any(cjk_phrase in rp for rp in raw_protected_cjk):
            continue
        count = text.count(cjk_phrase)
        if count:
            findings.append({
                "code": "PROSE003", "artifact": artifact, "match": cjk_phrase,
                "count": count, "message": "stock or buzzword Chinese phrase; inspect in context",
            })

    allow_parallel = {
        str(val).strip().casefold()
        for val in profile.get("allow_parallel_openers", [])
        if str(val).strip()
    }
    min_opener_entropy = float(profile.get("min_opener_entropy", 0.55))
    min_stdev = float(profile.get("min_sentence_length_stdev", 2.8))
    paragraphs = re.split(r"\n\s*\n", text)
    prev_para_non_cjk: str | None = None
    for paragraph_index, paragraph in enumerate(paragraphs, start=1):
        if not paragraph.strip():
            prev_para_non_cjk = None
            continue
        if _is_cjk_dominant(paragraph):
            prev_para_non_cjk = None
            findings.extend(_check_cjk_paragraph_diagnostics(paragraph, artifact, paragraph_index))
            continue

        pm = _analyze_paragraph_metrics(paragraph)
        block_match = BLOCK_PREFIX_RE.match(paragraph)
        block_label = block_match.group(1).casefold() if block_match else ""
        label_keys = {
            artifact.casefold(),
            f"{artifact}:p{paragraph_index}".casefold(),
            f"{artifact}#{paragraph_index}".casefold(),
            f"p{paragraph_index}".casefold(),
        }
        if block_label:
            label_keys.add(block_label)

        if not (label_keys & allow_parallel):
            is_balanced_cycle = pm["max_class_share"] <= 0.25 and pm["max_same_run"] == 1
            if not is_balanced_cycle and pm["sentence_count"] >= 3:
                reasons: list[str] = []
                if pm["max_same_run"] >= 3:
                    reasons.append(f"consecutive-run={pm['max_same_run']}")
                if pm["win4_count"] >= 3:
                    reasons.append(f"4-sent-window={pm['win4_count']} ({pm['win4_label']})")
                if pm["opener_entropy_norm"] is not None and pm["opener_entropy_norm"] < min_opener_entropy:
                    reasons.append(f"H_norm={pm['opener_entropy_norm']:.2f}<{min_opener_entropy:.2f}")
                if reasons:
                    findings.append({
                        "code": "PROSE019",
                        "severity": "diagnostic",
                        "artifact": artifact,
                        "paragraph": paragraph_index,
                        "match": f"p{paragraph_index}: opener monotony",
                        "count": max(pm["max_same_run"], pm["win4_count"], 1),
                        "message": f"opener-monotony-diagnostic: {', '.join(reasons)}; vary grammatical subjects or Given-to-New leads",
                        "metrics": {
                            "max_we_run": pm["max_we_run"],
                            "max_the_run": pm["max_the_run"],
                            "max_same_run": pm["max_same_run"],
                            "opener_entropy_norm": pm["opener_entropy_norm"],
                            "opener_counts": pm["opener_counts"],
                            "bucket_counts": pm["bucket_counts"],
                            "the_head_counts": pm["the_head_counts"],
                            "sentence_count": pm["sentence_count"],
                        },
                    })

        if pm["sentence_count"] >= 5 and pm["sample_stdev"] is not None:
            span = pm["max_words"] - pm["min_words"]
            if pm["mean_words"] >= 16.0 and pm["sample_stdev"] < min_stdev and span < 8:
                findings.append({
                    "code": "PROSE020",
                    "severity": "diagnostic",
                    "artifact": artifact,
                    "paragraph": paragraph_index,
                    "match": f"p{paragraph_index}: cadence metronome",
                    "count": pm["sentence_count"],
                    "message": (
                        f"cadence-diagnostic: uniform sentence length across {pm['sentence_count']} sentences "
                        f"(mean={pm['mean_words']:.1f}, stdev={pm['sample_stdev']:.2f}, range={span}); "
                        "mix shorter anchor sentences with analytical sentences"
                    ),
                    "metrics": {
                        "sentence_count": pm["sentence_count"],
                        "word_counts": pm["word_counts"],
                        "mean_words": pm["mean_words"],
                        "sample_stdev": pm["sample_stdev"],
                        "min_words": pm["min_words"],
                        "max_words": pm["max_words"],
                    },
                })

        if prev_para_non_cjk is not None and pm["sentences"]:
            first_sent = BLOCK_PREFIX_RE.sub("", pm["sentences"][0]).strip()
            if re.match(r"^while\b", first_sent, re.IGNORECASE):
                head_clause = first_sent.split(",", 1)[0]
                while_clause = head_clause if ("," in first_sent and len(tokens(head_clause)) >= 5) else first_sent
                while_segs = _masked_token_segments(while_clause, protected)
                prev_segs = _masked_token_segments(prev_para_non_cjk, protected)
                overlap_cnt, overlap_phrase = _longest_shared_content_span(
                    while_segs, prev_segs, protected_words,
                )
                if overlap_cnt >= 5:
                    findings.append({
                        "code": "PROSE020",
                        "severity": "diagnostic",
                        "artifact": artifact,
                        "paragraph": paragraph_index,
                        "match": f"p{paragraph_index}: {overlap_phrase}",
                        "count": overlap_cnt,
                        "message": (
                            f"cadence-diagnostic: While-clause echoes {overlap_cnt} content tokens verbatim "
                            "from the preceding paragraph; compress into a brief functional contrast"
                        ),
                        "metrics": {
                            "while_overlap_content_tokens": overlap_cnt,
                            "paragraph": paragraph_index,
                        },
                    })

        prev_para_non_cjk = paragraph

    phrase_words = max(4, int(profile.get("phrase_words", 5)))
    minimum = max(2, int(profile.get("phrase_min_occurrences", 3)))
    phrase_locations: defaultdict[str, set[int]] = defaultdict(set)
    for sentence_index, item in enumerate(sentence_tokens):
        for start in range(0, len(item) - phrase_words + 1):
            gram = item[start:start + phrase_words]
            phrase = " ".join(gram)
            if sum(word not in STOPWORDS for word in gram) < 2:
                continue
            if phrase_is_protected(phrase, protected):
                continue
            phrase_locations[phrase].add(sentence_index)
    for phrase, locations in sorted(phrase_locations.items(), key=lambda pair: (-len(pair[1]), pair[0])):
        if len(locations) >= minimum:
            findings.append({
                "code": "PROSE004", "artifact": artifact, "match": phrase,
                "count": len(locations), "message": "repeated multiword phrase across sentences",
            })

    all_tokens = tokens(text)
    eligible = [
        word for word in all_tokens
        if len(word) >= 4 and word not in STOPWORDS and word not in protected_words
    ]
    threshold = max(8, math.ceil(len(all_tokens) * 0.02))
    for word, count in Counter(eligible).most_common(10):
        if count < threshold:
            break
        findings.append({
            "code": "PROSE005", "artifact": artifact, "match": word,
            "count": count, "message": "candidate nontechnical word overuse; preserve it if conceptually required",
        })
    return findings


def clean_latex_prose(text: str, *, reader_boundaries: bool = False) -> str:
    """Strip LaTeX comments, preamble, equations, tabular blocks, and cite/label commands while unwrapping prose text."""
    lines = [re.sub(r"(?<!\\)%.*$", "", line) for line in text.splitlines()]
    body = "\n".join(lines)
    doc_match = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", body, re.DOTALL)
    if doc_match:
        body = doc_match.group(1)
    if reader_boundaries:
        # Exclude display contents only from reader cues, retaining a boundary.
        body = re.sub(r"\\begin\{((?:table|figure|tabular|tabularx|longtable)\*?)\}.*?\\end\{\1\}",
                      "\n\n<display>\n\n", body, flags=re.DOTALL)
    for env in ("equation", r"equation\*", "align", r"align\*", "gather", r"gather\*", "tabular", r"tabular\*", "tabularx", "longtable", "thebibliography"):
        body = re.sub(rf"\\begin\{{{env}\}}.*?\\end\{{{env}\}}", "\n", body, flags=re.DOTALL)
    body = re.sub(r"\\(?:documentclass|usepackage|bibliographystyle|citestyle|bibliography|addbibresource)(?:\[[^\]]*\])?\{[^}]*\}", "", body)
    body = re.sub(r"\\(?:label|ref|eqref|autoref|pageref|hspace|vspace)\{[^}]*\}", "", body)
    body = re.sub(r"\\[a-zA-Z]*cite[a-zA-Z*]*\s*(?:\[[^\]]*\]\s*)*\{[^}]*\}", "", body)
    body = re.sub(r"\\(?:begin|end)\{(?:abstract|figure\*?|table\*?|itemize|enumerate)\}(?:\[[^\]]*\])?", "\n", body)
    unwrap_re = re.compile(
        r"\\(?:(?:sub)*section\*?|paragraph|textbf|textit|emph|textrm|text|caption)(?:\[[^\]]*\])?\{([^{}]*)\}"
    )

    def unwrap(match: re.Match) -> str:
        if reader_boundaries and match[0].startswith(r"\caption"):
            return "\n\n<display>\n\n"
        if reader_boundaries and re.match(r"\\(?:(?:sub)*section|paragraph)\b", match[0]):
            return "\n\n#\n\n"
        return match[1]

    for _ in range(5):
        updated = unwrap_re.sub(unwrap, body)
        if updated == body:
            break
        body = updated
    body = re.sub(r"\$([^$]+)\$", r"\1", body)
    body = body.replace("---", "—").replace(r"\%", "%").replace(r"\$", "$").replace(r"\&", "&")
    body = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", body)
    return body


def audit(state: dict[str, Any], project_root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    scanned = False
    for item, text, error in active_scan_inputs(state, project_root):
        artifact = str(item.get("id", item.get("path", "project")))
        if error is not None:
            findings.append({"code": "PROSE000", "artifact": artifact, "message": error})
        else:
            scanned = True
            suffix = Path(item["path"]).suffix.lower()
            # DOCX extraction emits one line per paragraph; wrapped text files do not.
            if suffix == ".docx":
                text = text.replace("\n", "\n\n")
            elif suffix == ".tex":
                text = clean_latex_prose(text)
            findings.extend(audit_text(text, artifact, state))
    if not scanned and not findings:
        findings.append({"code": "PROSE000", "artifact": "project",
                         "message": "no active artifact text was scanned"})
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state")
    parser.add_argument("--project-root", default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    state_path = Path(args.state).expanduser().resolve()
    root = Path(args.project_root).expanduser().resolve() if args.project_root else state_path.parent
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        findings = audit(state, root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        findings = [{"code": "PROSE000", "artifact": "project", "message": str(exc)}]
    result = {"status": "FINDINGS" if findings else "PASS", "findings": findings}
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['status']}: {len(findings)} finding(s)")
        for item in findings:
            print(f"{item['code']}: {item['message']} ({item.get('match', item.get('artifact', 'project'))})")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
