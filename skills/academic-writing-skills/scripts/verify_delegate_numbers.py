#!/usr/bin/env python3
"""Verify numeric provenance, sign polarity, partitioned conservation, and downstream sync for Agent A -> Agent B passes.

Supports two verification contracts:
  1. strict_preservation: exact multiset conservation of numbers/signs (allowing explicit
     negative-sign <-> negative-polarity-verb equivalence) for proofread / Class D passes, plus a
     word-level check that negation, scope, certainty, causal strength, direction and citations survive.
  2. curated_salience: entity + sign provenance check, Mode R partitioned conservation
     (every number in `before` must be either retained in `after` or declared in
     `declared_omitted_to_display`), downstream Class B orphan detection against
     `downstream_empirical_dependencies`, and meta-commentary leakage detection.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import re
import sys
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_epistemic_diff import meaning_drift  # noqa: E402
from build_context_envelope import (  # noqa: E402
    _CI_QUALIFIER_WORDS,
    ATTACHED_MEASUREMENT_UNIT_BODY,
    ATTACHED_MEASUREMENT_UNIT_LOOKAHEAD,
    COORD_DISPLAY_LOCATOR_BODY,
    DISPLAY_CAPTION_START_RE,
    DISPLAY_ID_TOKEN,
    DISPLAY_REF_RE,
    _normalize_display_id_prefix,
    _normalize_display_key,
    annotate_manuscript_blocks,
    extract_from_markdown,
    load_manuscript_blocks,
    strip_citation_and_calendar_years,
    strip_ieee_citation_brackets,
)

STRUCTURAL_LOCATOR_RE = re.compile(
    COORD_DISPLAY_LOCATOR_BODY
    + r"|\b(?:RQ|SQ|(?-i:H)|Hypothesis|Proposition|Study|Wave|Step|Pass|Stage|Tier|Model|Experiment|Exp\.?|Group|Cohort|Condition|Scenario|Cluster|Arm)\s*\d+[A-Za-z]?\b(?!\.\d|,\d{3}\b|%)"
    + rf"|\b\d{{2}}(?:\.\d+)?%\s*{_CI_QUALIFIER_WORDS}(?:CIs?|CrIs?|HDIs?|PIs?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)\b"
    + r"|\[\s*(?:[PT]\d{2,5}(?:\|[^\]]*)?|Note\s+\d+)\s*\]"
    + r"|(?:^|(?<=\n))[1-9]\.\s+(?:GLOBAL SECTION ARCHITECTURE|LOCKED RESEARCH FRAMING|UPSTREAM METHODS|PROJECT STATE|VERIFIED DISPLAY|INFERENCE BOUNDARIES|ABSTRACT,\s+HIGHLIGHTS)"
    + r"|\(\d+\s+more\s+rows\s+omitted\s+for\s+packet\s+budget",
    re.IGNORECASE,
)

OMISSION_DISPLAY_LOCATOR_RE = re.compile(
    COORD_DISPLAY_LOCATOR_BODY
    + rf"|\b\d{{2}}(?:\.\d+)?%\s*{_CI_QUALIFIER_WORDS}(?:CIs?|CrIs?|HDIs?|PIs?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)\b"
    + r"|\[\s*(?:[PT]\d{2,5}|Note\s+\d+)\s*\]",
    re.IGNORECASE,
)

CI_LEVEL_RE = re.compile(
    rf"\b(\d{{2}}(?:\.\d+)?)%\s*{_CI_QUALIFIER_WORDS}(?:CIs?|CrIs?|HDIs?|PIs?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)\b",
    re.IGNORECASE,
)

COMPOUND_ANALYTICAL_ENTITY_RE = re.compile(
    r"\b(?:(?i:RQ|SQ|Hypothesis|Proposition|Study|Wave|Step|Pass|Stage|Tier|Model|Experiment|Exp\.?|Group|Cohort|Condition|Scenario|Cluster|Arm)\s*\d+[A-Za-z]?"
    r"|H\s*\d+[A-Za-z]?)\b(?!\.\d|,\d{3}\b|%)"
)

SCALE_RANGE_RE = re.compile(r"\b[01]\s*[–\u2012-]\s*[4579](?=-point|\s+scale)\b", re.IGNORECASE)
MODEL_SIZE_TOKEN_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9.]*(?:-[A-Za-z0-9.]+)*-\d+(?:\.\d+)?[BMKbmk]\b")
MATH_SUBSCRIPT_RE = re.compile(
    r"(?<=[A-Za-z\u0370-\u03ff\u0300-\u036f\u2211\u220f\u2113\u2016\u2032\u2033\u2019'|)}\]])_(?:"
    r"\d+\b"
    r"|\{[A-Za-z\u0370-\u03ff0-9\s,=+\-]{1,24}\}"
    r"|\([A-Za-z\u0370-\u03ff0-9\s,=+\-]{1,24}\)"
    r")"
    r"|(?<=[A-Za-z\u0370-\u03ff\u0300-\u036f\u2113\u2016\u2032\u2033\u2019'|)}\]])\^(?:\(\s*\d+\s*\)|\{\s*\(\s*\d+\s*\)\s*\})"
)
UNARY_ENDASH_RE = re.compile(r"(?:^|(?<=[\s(\[{<:=,;|/]))\u2013(?=\$?(?:\d|\.\d))")
FORBIDDEN_STATE_NOTE_RE = re.compile(r"\s*\((?:forbid|prohibit):\s*.*\)\s*$", re.IGNORECASE | re.MULTILINE)
STATE_SCOPE_TAG_RE = re.compile(r"\s*\[scope:\s*[^\]]*\]", re.IGNORECASE)
UNSUPPORTED_MEMORY_CLAIM_RE = re.compile(
    r"^\s*(?:[-*+]\s+)?\[[^:\]]+:(?:gap|unsupported|unverified|open|pending|todo|draft|refuted|rejected|contradicted|hypothes(?:is|ized)|speculative)\][^\n]*$",
    re.IGNORECASE | re.MULTILINE,
)
ENVELOPE_BUDGET_NOTE_RE = re.compile(
    r"^\s*(?:[-*+]\s+)?\[Note\]\s+\+\d+\s+lower-relevance\s+locks/claims/figures\s+omitted\s+for\s+budget\b[^\r\n]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)
BLOCK_PREFIX_RE = re.compile(
    r"^(?:\[(?:[PT]\d{2,5}(?:\|[^\]]*)?|[^\]]*\b[PT]\d{2,5}|Companion\s+[^\]]+|Note\s+\d+)\]\s*)+",
    re.IGNORECASE,
)
LINE_BLOCK_PREFIX_RE = re.compile(
    r"^(?:[-*+]\s+)?(?:(?:Gap|Locked\s+RQ/Goal|Supplement|Abstract(?:\s*\(core\))?|Highlight/KeyPoint"
    rf"|(?:Figure|Figures|Fig\.|Figs\.|Table|Tables|Tab\.|Tabs\.|Equation|Equations|Eq\.|Eqs\.)\s*\(?{DISPLAY_ID_TOKEN}\)?)\s*:\s+)?"
    r"(?:\[(?:[PT]\d{2,5}(?:\|[^\]]*)?|[^\]]*\b[PT]\d{2,5}|Companion\s+[^\]]+|Note\s+\d+|[A-Za-z0-9_-]+:[^\]]+|[CF][^:\]]*(?::[^\]]*)?)\]\s*)+",
    re.IGNORECASE,
)

_INT_GROUP_BODY = r"(?:[1-9]\d{0,2}(?:,\d{3})+(?!\d)|\d+)"

NUMERIC_TOKEN_RE = re.compile(
    r"(?<![A-Za-z\u0370-\u03ff\u0300-\u036f0-9.%)\]])"
    r"([+−-]?)"
    r"("
    rf"\$(?:{_INT_GROUP_BODY}(?:\.\d+)?|\.\d+)[KMBkmb]?"
    rf"|(?:{_INT_GROUP_BODY}(?:\.\d+)?|\.\d+)(?:[eE][+−-]?\d+)?%?"
    r")"
    rf"(?:{ATTACHED_MEASUREMENT_UNIT_LOOKAHEAD}|(?![A-Za-z0-9]|\.\d))",
)

ABBREV_PROTECT_RE = re.compile(
    r"\b(?:et\s+al|e\.g|i\.e|Fig|Figs|Eq|Eqs|Sec|Secs|Tab|Exp|Exps|Dr|Prof|Mr|Ms|vs|cf|ca|approx|No|pp|p)\.",
    re.IGNORECASE,
)

_CLAUSE_VERB_ALT = (
    r"had|has|have|was|were|is|are|showed|shows|rose|fell|increased|decreased|dropped|declined"
    r"|remained|reached|achieved|yielded|shifted|changed|improved|worsened|trailed|exceeded"
    r"|averaged|stood|equaled|totaled|held|persisted|stabilized"
    r"|gained|gains|shrank|shrinks|reduced|reduces|lowered|lowers|grew|grows|lost|loses"
    r"|peaked|peaks|hovered|hovers|fluctuated|fluctuates|varied|varies|spanned|spans|stayed|stays|lay|lies"
)

CLAUSE_FINITE_VERB_RE = re.compile(rf"\b(?:{_CLAUSE_VERB_ALT})\b", re.IGNORECASE)

_FRONTED_PREP_CLAUSE_LOOKAHEAD = (
    rf"(?:for|in|under|among|within|across|with)\s+(?:(?:the|a|an|its|their)\s+)?"
    rf"[A-Za-z][A-Za-z0-9_-]*(?:\s+[A-Za-z0-9_-]+){{0,4}},\s+"
    rf"(?:(?:the|a|an|its|their)\s+)?[A-Za-z][A-Za-z0-9_-]*(?:\s+[A-Za-z0-9_-]+){{0,2}}\s+(?:{_CLAUSE_VERB_ALT})\b"
)

CONTRAST_CONJ_RE = re.compile(
    r"(?:(?:,\s*|\s+)(?:whereas|while|but|yet|although|though)\b"
    r"|,\s*and\s+(?=[A-Z])"
    rf"|,\s+(?=(?:{_FRONTED_PREP_CLAUSE_LOOKAHEAD}|(?:(?:the|a|an|its|their)\s+)?(?!(?:which|that|who|whom|whose|where|when|and|or|but|yet|while|whereas|although|though)\b)[A-Za-z][A-Za-z0-9_-]*(?:\s+[A-Za-z0-9_-]+){{0,2}}\s+(?:{_CLAUSE_VERB_ALT})\b))"
    rf"|\s+and\s+(?=(?:{_FRONTED_PREP_CLAUSE_LOOKAHEAD}|(?:(?:the|a|an|its|their)\s+)?[A-Za-z][A-Za-z0-9_-]*(?:\s+[A-Za-z0-9_-]+){{0,2}}\s+(?:{_CLAUSE_VERB_ALT})\b))"
    r"|;\s*|\s+[—–]\s+)",
    re.IGNORECASE,
)

FRONTED_CONTRAST_RE = re.compile(
    r"^\s*(?:whereas|while|although|though|unlike|despite|in\s+spite\s+of|compared\s+(?:with|to)|relative\s+to|in\s+contrast\s+to)\b",
    re.IGNORECASE,
)

NEGATIVE_POLARITY_CUES = re.compile(
    r"\b(?:decreas(?:e|ed|es|ing)|drop(?:ped|s|ping)?|declin(?:e|ed|es|ing)"
    r"|reduc(?:e|ed|es|ing|tion|tions)|lower(?:ed|ing|s)?|fell|fall(?:s|ing)?"
    r"|loss(?:es)?|lost|los(?:e|es|ing)|deficit(?:s)?|shrink(?:s|ing)?|shrank|shrunk|trail(?:ed|s|ing)?"
    r"|worse|worsen(?:ed|s|ing)?|below|minus|(?<!non-)negative|subtract(?:ed|ing)?)\b",
    re.IGNORECASE,
)

POSITIVE_POLARITY_CUES = re.compile(
    r"\b(?:increas(?:e|ed|es|ing)|gain(?:ed|s|ing)?|ris(?:e|es|ing)|rose|risen"
    r"|grew|grow(?:s|ing|n|th)?"
    r"|improv(?:e|ed|es|ing|ement)|higher|exceed(?:ed|s|ing)?|above|plus|(?<!non-)positive)\b",
    re.IGNORECASE,
)

DOUBLE_NEGATED_CUE_RE = re.compile(
    r"(?:\b(?:not|never|cannot)|n['\u2019]t)\s+(?:(?!(?:and|but|or|while|whereas|yet)\b)[A-Za-z-]+\s+){0,2}"
    r"(?:without\s+|non-|non\s+|fail(?:ed|s|ing)?\s+to\s+|unable\s+to\s+)"
    r"(?:(?!(?:and|but|or|while|whereas|yet)\b)[A-Za-z0-9$.%+−-]+\s+){0,4}$",
    re.IGNORECASE,
)

NEGATED_CUE_PREFIX_RE = re.compile(
    r"(?:(?:\b(?:not|no|never|neither|nor|without|cannot|non)|n['\u2019]t)\s+"
    r"(?:(?!(?:and|but|or|while|whereas|yet)\b)[A-Za-z0-9$.%+−-]+\s+){0,4}"
    r"|\bnon-"
    r"|\b(?:fail(?:ed|s|ing)?\s+to|unable\s+to|rather\s+than|instead\s+of)\s+"
    r"(?:(?!(?:and|but|or|while|whereas|yet)\b)[A-Za-z0-9$.%+−-]+\s+){0,3})$",
    re.IGNORECASE,
)

MAGNITUDE_QUALIFIER_RE = re.compile(r"\b(?:absolute|magnitude|width)\b", re.IGNORECASE)

SUBTRACTION_FLIP_CUES = re.compile(
    r"\b(?:Base\s*[-–−]\s*Memory|MAE_Base\s*-\s*MAE_Memory|smaller\s+(?:change\s+)?(?:MAE|RMSE|error)"
    r"|error\s+reduction|positive\s+(?:values?\s+)?(?:denote|indicate|represent)s?\s+(?:smaller|lower|reduced))\b",
    re.IGNORECASE,
)

META_LEAKAGE_RE = re.compile(
    r"\b(?:not\s+specified\s+in\s+this\s+(?:subsection|excerpt|passage)"
    r"|cannot\s+(?:be\s+)?verif(?:y|ied)\s+from\s+(?:this|the\s+supplied)\s+(?:excerpt|subsection|passage)"
    r"|please\s+(?:verify|confirm|clarify)\s+whether"
    r"|author\s+should\s+(?:verify|check|confirm)"
    r"|\[TODO\b|\[VERIFY\b|\[CHECK\b)\b",
    re.IGNORECASE,
)

GENERATIVE_CONFUSION_RE = re.compile(
    r"\b(\d[\d,]*)\s+(?:generative\s+runs?|LLM\s+runs?|model\s+runs?|climate\s+simulations?|hydrological\s+(?:climate\s+)?simulations?)\b",
    re.IGNORECASE,
)

_BOOTSTRAP_SAFE_MOD_WORD = (
    r"(?!(?:and|or|but|yet|nor|with|using|via|in|on|at|to|from|for|by|of|under|over|across|among|within|between"
    r"|before|after|during|through|while|whereas|where|when|without|despite"
    r"|was|were|is|are|had|has|have|included|including|analyzed|analyzing|surveyed|sampled|observed|recorded"
    r"|(?:participants?|respondents?|households?|homeowners?|renters?|patients?|subjects?|individuals?|cases?|events?"
    r"|observations?|firms?|schools?|trials?|items?|models?|subgroups?|cohorts?|arms?)(?!-))\b)[A-Za-z-]+"
)

BOOTSTRAP_ECHO_RE = re.compile(
    rf"\b(\d[\d,]*)\s+(?:{_BOOTSTRAP_SAFE_MOD_WORD}\s+){{0,3}}bootstrap\s+(?:resamples?|replications?|samples?|draws?|iterations?)\b"
    r"|\bbootstrap(?:\s+(?:resamples?|replications?|samples?|draws?|iterations?))?\s*\(\s*(?:[Bb]\s*=\s*)?(\d[\d,]*)\s*\)",
    re.IGNORECASE,
)

_BOOTSTRAP_NON_DRAW_UNIT_LOOKAHEAD = (
    r"(?:participants?|respondents?|households?|homeowners?|renters?|patients?|subjects?|individuals?|adults?"
    r"|observations?|cases?|events?|firms?|schools?|trials?|items?|models?|subgroups?|cohorts?|arms?|samples?\s+of)"
)

RETAINED_BOOTSTRAP_SHORT_RE = re.compile(
    rf"\b(\d[\d,]*)(?:\s+|[-–\u2010\u2011\u2012−])(?:{_BOOTSTRAP_SAFE_MOD_WORD}\s+){{0,2}}"
    r"(?:resamples?|replications?|bootstrap|resampling(?:\s+(?:iterations?|draws?|runs?|samples?|replicates?))?)\b"
    r"|\b[Bb]\s*=\s*(\d[\d,]*)\b"
    r"|\bbootstrap(?:ping|ped)?\b(?:(?!(?:\bfor|\bin|\bamong|\bwithin)\s+(?!the\s+\d)[A-Za-z])[^,.;!?()\n]){0,32}?"
    r"(?:\([^.;!?()\n]{0,24}?)?(?<![.,\d])\b(\d[\d,]*)\b(?![.,%\d])"
    rf"(?!\s+{_BOOTSTRAP_NON_DRAW_UNIT_LOOKAHEAD}\b)",
    re.IGNORECASE,
)

PLAIN_ZERO_INEQUALITY_PREFIX_RE = re.compile(
    r"(?:\b(?:above|below|over|under|greater\s+than|less\s+than|more\s+than|higher\s+than|lower\s+than"
    r"|exceed(?:s|ed|ing)?|cross(?:ed|es|ing)?|exclud(?:e|es|ed|ing)|span(?:s|ned|ning)?|straddl(?:e|es|ed|ing)"
    r"|overlap(?:s|ped|ping)?|(?:did|does|do)\s+not\s+(?:include|contain|overlap|cross)"
    r"|not\s+(?:including|containing|overlapping|crossing)"
    r"|(?:intervals?|CIs?|CrIs?|HDIs?|PIs?|bounds?)(?:\s+(?:for|of|in)\s+(?:(?:the|a|an|our|their|its)\s+)?[A-Za-z0-9_'\u2019-]+(?:\s+[A-Za-z0-9_'\u2019-]+){0,2})?(?:\s+(?:still|also|narrowly|barely|just|briefly|marginally))?\s+(?:includ(?:e|es|ed|ing)|contain(?:s|ed|ing)|touch(?:ed|es|ing))"
    r"|centered\s+(?:at|on|around)|anchored\s+at|benchmark\s+of|null\s+(?:value\s+)?of"
    r"|away\s+from|different\s+from|distinct\s+from)"
    r"|(?<![-=!<>])(?:<=|>=|[<>≤≥]|!=|≠))\s*$",
    re.IGNORECASE,
)

_NON_NOUN_POST_TOKEN_WORDS = {
    "and", "or", "but", "yet", "nor", "while", "whereas", "although", "though",
    "in", "on", "at", "to", "for", "from", "with", "by", "of", "as", "into",
    "across", "among", "within", "under", "over", "between", "through", "during",
    "before", "after", "without", "despite", "versus", "vs", "per", "each", "overall", "total",
    "compared", "relative", "prior", "due", "including", "excluding", "following", "using", "via",
    "than", "that", "which", "who", "where", "when", "was", "were", "is", "are",
    "had", "has", "have", "remained", "reached", "fell", "rose", "increased", "decreased",
    "showed", "shows", "yielded", "averaged", "equaled", "totaled", "recorded", "reported", "observed",
}


def _has_plain_zero_inequality_prefix(after_text: str, tok_start: int) -> bool:
    pre = after_text[max(0, tok_start - 130):tok_start]
    for _ in range(2):
        nxt = re.sub(r"\([^()]{0,80}\)|\[[^\[\]]{0,80}\]", " ", pre)
        if nxt == pre:
            break
        pre = nxt
    pre = re.sub(r"\s+", " ", pre)
    return PLAIN_ZERO_INEQUALITY_PREFIX_RE.search(pre[-80:]) is not None


def _count_bootstrap_confusion_mags(text: str | None, bootstrap_only_ints: set[str]) -> Counter[str]:
    counts: Counter[str] = Counter()
    if not text or not bootstrap_only_ints:
        return counts
    seen_spans: set[tuple[int, int]] = set()
    for pat in (GENERATIVE_CONFUSION_RE, BOOTSTRAP_ECHO_RE):
        for m in pat.finditer(text):
            grp_idx = 1 if m.group(1) is not None else 2
            sp = m.span(grp_idx)
            if sp in seen_spans:
                continue
            mag = _canonical_magnitude(m.group(grp_idx))
            if mag in bootstrap_only_ints:
                seen_spans.add(sp)
                counts[mag] += 1
    return counts


def _count_retained_bootstrap_mags(text: str | None, bootstrap_only_ints: set[str]) -> Counter[str]:
    counts: Counter[str] = Counter()
    if not text or not bootstrap_only_ints:
        return counts
    seen_spans: set[tuple[int, int]] = set()
    for pat in (GENERATIVE_CONFUSION_RE, BOOTSTRAP_ECHO_RE, RETAINED_BOOTSTRAP_SHORT_RE):
        for m in pat.finditer(text):
            grp_idx = next((i for i in range(1, (m.lastindex or 0) + 1) if m.group(i) is not None), 0)
            if not grp_idx:
                continue
            sp = m.span(grp_idx)
            if sp in seen_spans:
                continue
            mag = _canonical_magnitude(m.group(grp_idx))
            if mag in bootstrap_only_ints:
                seen_spans.add(sp)
                counts[mag] += 1
    return counts


def _is_plural_count_word(word: str) -> bool:
    w_low = word.lower()
    return len(w_low) >= 4 and w_low.endswith("s") and not w_low.endswith(("ss", "ous", "is", "us"))


_IRREGULAR_COUNT_NOUN_STEMS = {
    "criteria": "criterion",
    "strata": "stratum",
    "phenomena": "phenomenon",
    "indices": "index",
    "matrices": "matrix",
    "vertices": "vertex",
    "appendices": "appendix",
    "vortices": "vortex",
    "apices": "apex",
}


def _normalize_count_noun_stem(word: str) -> str:
    w_low = word.lower()
    if w_low in _IRREGULAR_COUNT_NOUN_STEMS:
        return _IRREGULAR_COUNT_NOUN_STEMS[w_low]
    if w_low in {"series", "species"} or not _is_plural_count_word(w_low):
        return w_low
    if w_low.endswith(("analyses", "hypotheses", "diagnoses", "syntheses", "parentheses", "theses", "crises", "axes", "ellipses")):
        return w_low[:-2] + "is"
    if len(w_low) >= 5 and w_low.endswith("ies") and w_low[-4] not in "aeiou":
        return w_low[:-3] + "y"
    if w_low.endswith("ches"):
        if w_low.endswith(("tches", "nches", "rches", "eaches", "oaches", "eeches", "ouches", "uches")):
            return w_low[:-2]
        return w_low[:-1]
    if w_low.endswith(("sses", "shes", "xes", "zes")):
        return w_low[:-2]
    return w_low[:-1]


def _extract_immediate_count_noun_stem(post_text: str, peer_entities: set[str]) -> str | None:
    m_post = re.match(
        r"^\s+([A-Za-z][A-Za-z-]{2,})(?:\s+([A-Za-z][A-Za-z-]{2,})(?:\s+([A-Za-z][A-Za-z-]{2,}))?)?",
        post_text,
    )
    if m_post is None:
        return None
    cand_words: list[str] = []
    for raw_w in m_post.groups():
        if not raw_w:
            break
        w_low = raw_w.lower()
        if w_low in _NON_NOUN_POST_TOKEN_WORDS or _contains_known_entity(raw_w, peer_entities):
            break
        cand_words.append(raw_w)
    while cand_words and cand_words[-1].lower().endswith("ly"):
        cand_words.pop()
    if not cand_words:
        return None
    head = cand_words[0]
    for nxt_w in cand_words[1:]:
        if nxt_w.lower().endswith("ly"):
            continue
        if _is_plural_count_word(head) and not _is_plural_count_word(nxt_w):
            break
        head = nxt_w
    return _normalize_count_noun_stem(head)


_METHODOLOGICAL_MOD_FRAME_RE = re.compile(
    r"\b(?:across|using|with|over|under|via|through|during|after|before|from|per|within"
    r"|in\s+all|based\s+on|conditional\s+on|averaged\s+(?:across|over)|pooled\s+(?:across|over)"
    r"|evaluated\s+(?:across|over|on|with|using)|estimated\s+(?:across|over|with|using)"
    r"|computed\s+(?:across|over|from|with|using)|bootstrapped\s+(?:across|over|with))"
    r"\s+(?:(?:(?:the|all|each|both|these|those|our|same|fixed|approximately|about|roughly)\s+)*"
    r"(?:(?:[Nn]\s*=\s*)?\d[\d,]*\s+[A-Za-z-]+\s+and\s+)?)*$",
    re.IGNORECASE,
)

_PEER_DIRECT_PREDICATE_VERB_BODY = (
    r"(?:had|has|have|recorded|reported|showed|shows|yielded|totaled|equaled|averaged"
    r"|reached|experienced|suffered|registered|logged|counted|included|contained|comprised"
    r"|was|were|is|are)"
)

_METHODOLOGICAL_WITH_VERB_RE = re.compile(
    r"\b(?:evaluated|estimated|computed|bootstrapped|modeled|modelled|fitted|trained|tested"
    r"|validated|calibrated|cross-validated|paired|combined|analyzed|analysed|simulated|run)\s+with\b",
    re.IGNORECASE,
)


def _in_methodological_modifier_frame(after_text: str, tok_start: int, mentioned_peers: list[str]) -> bool:
    pre_win = after_text[max(0, tok_start - 110):tok_start]
    pre_clause = re.split(r"[.!?;]", pre_win)[-1]
    if _METHODOLOGICAL_MOD_FRAME_RE.search(pre_clause) is None:
        return False
    m_with = re.search(
        r"\bwith\b(?:\s+(?:(?:the|all|each|both|these|those|our|same|fixed|approximately|about|roughly)\s+)*"
        r"(?:(?:[Nn]\s*=\s*)?\d[\d,]*\s+[A-Za-z-]+\s+and\s+)?)*$",
        pre_clause,
        re.IGNORECASE,
    )
    if m_with:
        before_with = pre_clause[:m_with.start()]
        with_seg = pre_clause[max(0, m_with.start() - 35):m_with.start() + 4]
        if any(_entity_token_in_text(peer, before_with) for peer in mentioned_peers) and not _METHODOLOGICAL_WITH_VERB_RE.search(with_seg):
            return False
    return True


def _peer_directly_predicates_token(
    after_text: str,
    tok: dict[str, Any],
    mentioned_peers: list[str],
) -> bool:
    pre_win = after_text[max(0, tok["start"] - 110):tok["start"]]
    pre_clause = re.split(
        r"[.!?;]|\b(?:whereas|while|although|though|but|yet)\b",
        pre_win,
        flags=re.IGNORECASE,
    )[-1]
    for peer in mentioned_peers:
        m_iter = list(re.finditer(rf"(?<!\w){re.escape(peer)}(?!\w)", pre_clause, re.IGNORECASE))
        for pm in m_iter:
            after_peer = pre_clause[pm.end():]
            if re.match(
                rf"^(?:['\u2019]s\b|(?:\s+[A-Za-z-]+){{0,3}}?\s*(?:\b{_PEER_DIRECT_PREDICATE_VERB_BODY}\b|[=:(]))"
                r"(?!.*\b(?:across|using|via|during|based\s+on|conditional\s+on"
                r"|(?:evaluated|estimated|computed|averaged|pooled|measured|assessed|tracked|tested|observed|analyzed|analysed)\s+over"
                r"|(?:evaluated|estimated|computed|bootstrapped|modeled|modelled|fitted|trained|tested|validated|calibrated|cross-validated|paired|combined|analyzed|analysed|simulated|run)\s+with)\b)[^,;]*$",
                after_peer,
                re.IGNORECASE,
            ):
                return True
            if re.match(r"^(?:,\s*|\s+(?:[A-Za-z-]+\s+){0,2})with\b", after_peer, re.IGNORECASE) and not _METHODOLOGICAL_WITH_VERB_RE.search(after_peer):
                return True
    post_win = after_text[tok["end"]:tok["end"] + 90]
    m_prep = re.match(
        r"^\s+(?:[A-Za-z-]+\s+){1,3}(?:in|for|among|under|within|of)\s+(.+)$",
        post_win,
        flags=re.IGNORECASE,
    )
    if m_prep:
        rhs = re.split(r"[.,;!?)]", m_prep.group(1))[0][:55]
        if any(_entity_token_in_text(peer, rhs) for peer in mentioned_peers):
            return True
    return False


def _matches_unstructured_constant_noun(
    post_after: str,
    unstructured_entries: list[tuple[str, str]],
    owner_ents: list[str],
    peer_entities: set[str],
    table_header_stems: set[str],
) -> bool:
    after_stem = _extract_immediate_count_noun_stem(post_after, peer_entities)
    if after_stem is None or after_stem in table_header_stems:
        return False
    return any(
        src_stem == after_stem and not any(_entity_token_in_text(oe, src_ln) for oe in owner_ents)
        for src_ln, src_stem in unstructured_entries
    )


def _has_unnegated_cue(pattern: re.Pattern[str], clause: str) -> bool:
    for m in pattern.finditer(clause):
        prefix = re.sub(r"\s+", " ", clause[max(0, m.start() - 80):m.start()])
        if DOUBLE_NEGATED_CUE_RE.search(prefix):
            return True
        if NEGATED_CUE_PREFIX_RE.search(prefix):
            continue
        return True
    return False


def _is_valid_magnitude_qualification(clause: str) -> bool:
    if not MAGNITUDE_QUALIFIER_RE.search(clause):
        return False
    has_any_dir_word = bool(NEGATIVE_POLARITY_CUES.search(clause) or POSITIVE_POLARITY_CUES.search(clause))
    has_unneg_dir = _has_unnegated_cue(NEGATIVE_POLARITY_CUES, clause) or _has_unnegated_cue(POSITIVE_POLARITY_CUES, clause)
    if has_any_dir_word and not has_unneg_dir:
        return False
    return True


def _strip_ieee_citation_brackets(text: str) -> str:
    return strip_ieee_citation_brackets(text)


def _strip_non_data_tokens(text: str) -> str:
    normalized = text.replace("\u2212", "-")
    normalized = MODEL_SIZE_TOKEN_RE.sub(lambda m: " " * len(m.group(0)), normalized)
    normalized = MATH_SUBSCRIPT_RE.sub(lambda m: " " * len(m.group(0)), normalized)
    normalized = SCALE_RANGE_RE.sub(lambda m: " " * len(m.group(0)), normalized)
    normalized = strip_citation_and_calendar_years(normalized)
    normalized = _strip_ieee_citation_brackets(normalized)
    normalized = STRUCTURAL_LOCATOR_RE.sub(lambda m: " " * len(m.group(0)), normalized)
    normalized = UNARY_ENDASH_RE.sub("-", normalized)
    return normalized


def _build_clause_split_basis(raw_text: str, cleaned_text: str) -> str:
    """Preserve COMPOUND_ANALYTICAL_ENTITY_RE spans as equal-length alphabetic identifiers for _subclause_spans."""
    if len(raw_text) != len(cleaned_text):
        return cleaned_text
    chars = list(cleaned_text)
    for m in COMPOUND_ANALYTICAL_ENTITY_RE.finditer(raw_text):
        s, e = m.span()
        if all(ch == " " for ch in chars[s:e]):
            lead = m.group(0)[0]
            chars[s:e] = [lead] + ["x"] * (e - s - 1)
    return "".join(chars)


def _canonical_magnitude(raw_mag: str) -> str:
    cleaned = raw_mag.replace(",", "").replace("\u2212", "-").strip()
    prefix = ""
    if cleaned.startswith("$"):
        prefix = "$"
        cleaned = cleaned[1:]
    if cleaned.startswith("."):
        cleaned = "0" + cleaned
    sci_m = re.fullmatch(r"(\d+(?:\.\d+)?)[eE]([+-]?)0*(\d+)(%?)", cleaned)
    if sci_m:
        mant, exp_sgn, exp_num, pct = sci_m.groups()
        exp_prefix = "-" if exp_sgn == "-" else ""
        cleaned = f"{mant}e{exp_prefix}{exp_num or '0'}{pct}"
    if prefix:
        return "$" + cleaned.upper()
    return cleaned


def _is_zero_magnitude(mag: str) -> bool:
    s = mag.strip().lstrip("$").rstrip("%KMBkmb").strip()
    if not s:
        return False
    try:
        return float(s) == 0.0
    except ValueError:
        return False


def _zero_family(mag: str) -> str | None:
    if re.fullmatch(r"0(?:\.0+)?", mag):
        return "plain"
    if re.fullmatch(r"0(?:\.0+)?%", mag):
        return "pct"
    if re.fullmatch(r"\$0(?:\.0+)?", mag):
        return "usd"
    return None


def _same_zero_family(mag_a: str, mag_b: str) -> bool:
    fam = _zero_family(mag_a)
    return fam is not None and fam == _zero_family(mag_b)


def _zero_plain_alias(mag: str) -> str | None:
    if re.fullmatch(r"0\.0+", mag):
        return "0"
    if re.fullmatch(r"0\.0+%", mag):
        return "0%"
    if re.fullmatch(r"\$0\.0+", mag):
        return "$0"
    return None


COMPARATOR_PREP_RE = re.compile(
    r"(?:\b(?:from|than|relative\s+to|compared\s+(?:with|to)|versus|despite|in\s+spite\s+of|against)\b"
    r"|\bvs\.(?=\s|$|[(\[{+\-−$\d.,;)])|\bvs\b)",
    re.IGNORECASE,
)

RIGHT_POLARITY_BOUNDARY_RE = re.compile(
    r"(?:\b(?:from|than|relative\s+to|compared\s+(?:with|to)|versus|despite|in\s+spite\s+of|against|across|among|under|within|while|whereas|although|though|after|before|with)\b"
    r"|\bvs\.(?=\s|$|[(\[{+\-−$\d.,;)])|\bvs\b)",
    re.IGNORECASE,
)

PRIOR_NUM_PREP_BOUNDARY_RE = re.compile(
    r"\$?(?:\d[\d,]*(?:\.\d+)?|\.\d+)[KMBkmb]?%?(?:\s+[A-Za-z-]+){0,5}[\s),]*"
    r"(?:\b(?:from|than|relative\s+to|compared\s+(?:with|to)|versus|despite|in\s+spite\s+of|against|across|among|under|within|with)\b"
    r"|\bvs\.(?=\s|$|[(\[{+\-−$\d.,;)])|\bvs\b)",
    re.IGNORECASE,
)

POST_COMMA_FINITE_VERB_RE = re.compile(
    r"\b(?:was|were|is|are|had|has|have|averaged|remained|stood|equaled|totaled|reached|changed|shifted|held|persisted|stabilized)\b",
    re.IGNORECASE,
)

PAREN_ISOLATION_MARKER_RE = re.compile(
    r"(?i:\b(?:baseline|benchmark|control|reference|versus|compared\s+(?:with|to)|relative\s+to|from|SD|SE|IQR)\b"
    r"|\bvs\.(?=\s|$|[(\[{+\-−$\d.,;)])|\bvs\b)"
    r"|\b(?:[Ff]or|[Ii]n)\s+[A-Z][A-Za-z0-9_-]{2,}"
    r"|(?:^|[,;]\s*)(?!(?:CI|CIs|CrI|CrIs|HDI|HDIs|PI|PIs)\b)[A-Z][A-Za-z0-9_-]{2,}\s*[:=]"
)

PAREN_SUBJ_VERB_RE = re.compile(
    rf"\b(?:(?:[Tt]he|[Aa]|[Aa]n|[Ii]ts|[Tt]heir)\s+[A-Za-z0-9_-]+(?:\s+[A-Za-z0-9_-]+){{0,2}}|[A-Z][A-Za-z0-9_-]*(?:\s+[A-Za-z0-9_-]+){{0,2}})\s+(?:{_CLAUSE_VERB_ALT})\b"
)

ATTRIBUTION_SPLIT_RE = re.compile(
    r"(?:\b(?:relative\s+to|compared\s+(?:with|to)|versus|in\s+contrast\s+to|unlike|despite|in\s+spite\s+of|against)\b"
    r"|\bvs\.(?=\s|$|[(\[{+\-−$\d.,;)])|\bvs\b)",
    re.IGNORECASE,
)

STAT_IDENTIFIER_PREFIX_RE = re.compile(
    r"\b(?:[Nn]|df|p|r|t|F|z|SD|SE)\s*[=<≤≥]\s*$",
)


def _enclosing_bracket_span(
    text: str,
    start: int,
    end: int,
    tok_start: int,
    tok_end: int,
) -> tuple[int, int] | None:
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {")", "]", "}"}
    stack: list[tuple[str, int]] = []
    for idx in range(start, tok_start):
        ch = text[idx]
        if ch in pairs:
            stack.append((ch, idx))
        elif ch in closing and stack and pairs[stack[-1][0]] == ch:
            stack.pop()
    if not stack:
        return None
    open_ch, open_idx = stack[-1]
    want_close = pairs[open_ch]
    depth = 1
    close_idx = end
    for idx in range(tok_end, end):
        ch = text[idx]
        if ch == open_ch:
            depth += 1
        elif ch == want_close:
            depth -= 1
            if depth == 0:
                close_idx = idx
                break
    return open_idx, close_idx


def _mask_bracket_interiors(segment: str) -> str:
    chars = list(segment)
    depth = 0
    for idx, ch in enumerate(chars):
        if ch in "([{":
            depth += 1
            chars[idx] = " "
        elif ch in ")]}" and depth > 0:
            chars[idx] = " "
            depth -= 1
        elif depth > 0:
            chars[idx] = " "
    return "".join(chars)


def _find_top_level_comma(segment: str) -> int:
    depth = 0
    for idx, ch in enumerate(segment):
        if ch in "([{":
            depth += 1
        elif ch in ")]}" and depth > 0:
            depth -= 1
        elif ch == "," and depth == 0:
            return idx
    return -1


def _find_last_top_level_comma(segment: str) -> int:
    depth = 0
    last_idx = -1
    for idx, ch in enumerate(segment):
        if ch in "([{":
            depth += 1
        elif ch in ")]}" and depth > 0:
            depth -= 1
        elif ch == "," and depth == 0:
            last_idx = idx
    return last_idx


def _min_unnegated_cue_distance(
    pattern: re.Pattern[str],
    cleaned: str,
    c_start: int,
    left_start: int,
    tok_start: int,
    tok_end: int,
    right_end: int,
) -> int | None:
    best: int | None = None
    for seg_start, seg_end, is_left in ((left_start, tok_start, True), (tok_end, right_end, False)):
        if seg_end <= seg_start:
            continue
        for cm in pattern.finditer(cleaned, seg_start, seg_end):
            prefix = re.sub(r"\s+", " ", cleaned[max(c_start, cm.start() - 80):cm.start()])
            if not DOUBLE_NEGATED_CUE_RE.search(prefix) and NEGATED_CUE_PREFIX_RE.search(prefix):
                continue
            dist = (tok_start - cm.end()) if is_left else (cm.start() - tok_end)
            if best is None or dist < best:
                best = dist
    return best


def _last_unclosed_open_offset(segment: str) -> int:
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {")", "]", "}"}
    stack: list[tuple[str, int]] = []
    for idx, ch in enumerate(segment):
        if ch in pairs:
            stack.append((ch, idx))
        elif ch in closing and stack and pairs[stack[-1][0]] == ch:
            stack.pop()
    return stack[-1][1] if stack else -1


def _subclause_spans(text: str) -> list[tuple[int, int]]:
    """Partition prose into abbreviation- and decimal-safe local contrast sub-clauses."""
    if not text:
        return []
    protected = ABBREV_PROTECT_RE.sub(lambda m: m.group(0)[:-1] + "_", text)
    sent_spans: list[tuple[int, int]] = []
    start = 0
    for m in re.finditer(r"(?<!\d)[.!?](?!\d)\s+|\n+", protected):
        sent_spans.append((start, m.start() + (1 if text[m.start()] in ".!?" else 0)))
        start = m.end()
    if start < len(text):
        sent_spans.append((start, len(text)))

    clause_spans: list[tuple[int, int, bool]] = []
    for s_start, s_end in sent_spans:
        if s_end <= s_start:
            continue
        cur = s_start
        can_be_fronted = True
        for cm in CONTRAST_CONJ_RE.finditer(text, s_start, s_end):
            if cm.start() <= cur:
                continue
            matched_conj = cm.group(0)
            conj_stripped = matched_conj.lstrip(", \t")
            if matched_conj.startswith(",") and not conj_stripped:
                raw_pre = text[cur:cm.start()]
                unclosed_off = _last_unclosed_open_offset(raw_pre)
                active_pre = raw_pre[unclosed_off + 1:] if unclosed_off != -1 else raw_pre
                masked_pre = _mask_bracket_interiors(active_pre)
                if not (CLAUSE_FINITE_VERB_RE.search(masked_pre) and NUMERIC_TOKEN_RE.search(masked_pre)):
                    continue
            elif not matched_conj.startswith(",") and conj_stripped.lower().startswith("and"):
                raw_pre = text[cur:cm.start()]
                unclosed_off = _last_unclosed_open_offset(raw_pre)
                active_pre = raw_pre[unclosed_off + 1:] if unclosed_off != -1 else raw_pre
                last_c = _find_last_top_level_comma(active_pre)
                clause_pre = active_pre[last_c + 1:] if last_c != -1 else active_pre
                masked_pre = _mask_bracket_interiors(clause_pre)
                if not (CLAUSE_FINITE_VERB_RE.search(masked_pre) or NUMERIC_TOKEN_RE.search(masked_pre)):
                    continue
            clause_spans.append((cur, cm.start(), can_be_fronted))
            is_semi = text[cm.start()] == ";"
            cur = cm.start() + (1 if text[cm.start()] in ",;" else 0)
            can_be_fronted = is_semi
        if cur < s_end:
            clause_spans.append((cur, s_end, can_be_fronted))

    refined: list[tuple[int, int]] = []
    for c_start, c_end, can_be_fronted in clause_spans:
        seg = text[c_start:c_end]
        if can_be_fronted and FRONTED_CONTRAST_RE.match(seg):
            comma_off = _find_top_level_comma(seg)
            if comma_off != -1 and comma_off + 1 < len(seg):
                refined.append((c_start, c_start + comma_off))
                refined.append((c_start + comma_off + 1, c_end))
                continue
        refined.append((c_start, c_end))
    return refined


def _split_contrast_clauses(text: str) -> list[str]:
    return [text[s:e].strip() for s, e in _subclause_spans(text) if text[s:e].strip()]


def extract_numeric_tokens(text: str) -> list[dict[str, Any]]:
    """Extract data-bearing numeric tokens with explicit sign and local clause polarity."""
    cleaned = _strip_non_data_tokens(text)
    spans = _subclause_spans(_build_clause_split_basis(text, cleaned))
    tokens: list[dict[str, Any]] = []
    for m in NUMERIC_TOKEN_RE.finditer(cleaned):
        raw_sign = m.group(1)
        raw_mag = m.group(2)
        mag = _canonical_magnitude(raw_mag)

        sign: str | None = None
        if raw_sign in {"-", "−"}:
            sign = "-"
        elif raw_sign == "+":
            sign = "+"

        c_start, c_end = 0, len(cleaned)
        span_id = 0
        for sp_idx, (s_idx, e_idx) in enumerate(spans):
            if s_idx <= m.start() < e_idx:
                c_start, c_end = s_idx, e_idx
                span_id = sp_idx
                break
        clause = cleaned[max(c_start, m.start() - 95):min(c_end, m.end() + 75)]
        is_stat_neutral = sign is None and bool(
            STAT_IDENTIFIER_PREFIX_RE.search(cleaned[max(0, m.start() - 10):m.start()])
        )

        if is_stat_neutral:
            polarity = "neutral"
        elif sign == "-":
            polarity = "negative"
        elif sign == "+":
            polarity = "positive"
        else:
            left_abs = max(c_start, m.start() - 95)
            right_abs = min(c_end, m.end() + 75)

            enclosing = _enclosing_bracket_span(cleaned, c_start, c_end, m.start(), m.end())
            if enclosing is not None:
                open_idx, close_idx = enclosing
                right_abs = min(right_abs, close_idx)
                pre_open_clause = cleaned[c_start:open_idx]
                last_pre_comma = _find_last_top_level_comma(pre_open_clause)
                pre_open_seg = pre_open_clause[last_pre_comma + 1:] if last_pre_comma != -1 else pre_open_clause
                paren_inner = cleaned[open_idx + 1:close_idx]
                if (
                    NUMERIC_TOKEN_RE.search(pre_open_seg)
                    or _has_unnegated_cue(NEGATIVE_POLARITY_CUES, paren_inner)
                    or _has_unnegated_cue(POSITIVE_POLARITY_CUES, paren_inner)
                    or PAREN_ISOLATION_MARKER_RE.search(paren_inner)
                    or PAREN_SUBJ_VERB_RE.search(paren_inner)
                ):
                    left_abs = max(left_abs, open_idx + 1)

            right_seg = cleaned[m.end():right_abs]
            r_comma = _find_top_level_comma(right_seg)
            if r_comma != -1:
                right_abs = m.end() + r_comma
                right_seg = cleaned[m.end():right_abs]
            r_prep = RIGHT_POLARITY_BOUNDARY_RE.search(right_seg)
            if r_prep is not None:
                right_abs = m.end() + r_prep.start()
                right_seg = cleaned[m.end():right_abs]

            left_seg = cleaned[left_abs:m.start()]
            last_comma = _find_last_top_level_comma(left_seg)
            if last_comma != -1:
                post_comma_abs = left_abs + last_comma + 1
                top_post_comma = _mask_bracket_interiors(cleaned[post_comma_abs:right_abs])
                if (
                    NUMERIC_TOKEN_RE.search(left_seg[:last_comma])
                    or POST_COMMA_FINITE_VERB_RE.search(top_post_comma)
                    or _min_unnegated_cue_distance(
                        NEGATIVE_POLARITY_CUES, cleaned, c_start, post_comma_abs, m.start(), m.end(), m.end()
                    ) is not None
                    or _min_unnegated_cue_distance(
                        POSITIVE_POLARITY_CUES, cleaned, c_start, post_comma_abs, m.start(), m.end(), m.end()
                    ) is not None
                ):
                    left_abs = post_comma_abs
                    left_seg = cleaned[left_abs:m.start()]

            advance_off = 0
            for pm in PRIOR_NUM_PREP_BOUNDARY_RE.finditer(left_seg):
                tail = left_seg[pm.end():]
                pm_text = pm.group(0)
                pm_has_gov_cue = _has_unnegated_cue(NEGATIVE_POLARITY_CUES, pm_text) or _has_unnegated_cue(
                    POSITIVE_POLARITY_CUES, pm_text
                )
                if not (pm_has_gov_cue and re.search(r"\bby\b", tail, re.IGNORECASE)):
                    advance_off = max(advance_off, pm.end())
            for cm in COMPARATOR_PREP_RE.finditer(left_seg):
                tail = left_seg[cm.end():]
                if not re.search(r"\bby\b", tail, re.IGNORECASE) and not POST_COMMA_FINITE_VERB_RE.search(tail):
                    advance_off = max(advance_off, cm.end())
            if advance_off > 0:
                left_abs += advance_off

            r_open_m = re.search(r"[(\[{]", cleaned[m.end():right_abs])
            if r_open_m is not None:
                r_open_abs = m.end() + r_open_m.start()
                r_open_ch = cleaned[r_open_abs]
                r_close_ch = {"(": ")", "[": "]", "{": "}"}[r_open_ch]
                r_depth = 1
                r_close_abs = c_end
                for r_idx in range(r_open_abs + 1, c_end):
                    if cleaned[r_idx] == r_open_ch:
                        r_depth += 1
                    elif cleaned[r_idx] == r_close_ch:
                        r_depth -= 1
                        if r_depth == 0:
                            r_close_abs = r_idx
                            break
                r_paren_inner = cleaned[r_open_abs + 1:r_close_abs]
                r_raw_paren_inner = text[r_open_abs + 1:r_close_abs]
                if (
                    PAREN_ISOLATION_MARKER_RE.search(r_paren_inner)
                    or PAREN_SUBJ_VERB_RE.search(r_paren_inner)
                    or (
                        NUMERIC_TOKEN_RE.search(r_paren_inner)
                        and (
                            STRUCTURAL_LOCATOR_RE.search(r_raw_paren_inner)
                            or _min_unnegated_cue_distance(
                                NEGATIVE_POLARITY_CUES, cleaned, c_start, left_abs, m.start(), m.end(), m.end()
                            ) is not None
                            or _min_unnegated_cue_distance(
                                POSITIVE_POLARITY_CUES, cleaned, c_start, left_abs, m.start(), m.end(), m.end()
                            ) is not None
                        )
                    )
                ):
                    right_abs = r_open_abs

            min_neg = _min_unnegated_cue_distance(
                NEGATIVE_POLARITY_CUES, cleaned, c_start, left_abs, m.start(), m.end(), right_abs
            )
            min_pos = _min_unnegated_cue_distance(
                POSITIVE_POLARITY_CUES, cleaned, c_start, left_abs, m.start(), m.end(), right_abs
            )
            if min_neg is not None and (min_pos is None or min_neg < min_pos):
                polarity = "negative"
            elif min_pos is not None and (min_neg is None or min_pos < min_neg):
                polarity = "positive"
            else:
                polarity = "neutral"

        tokens.append(
            {
                "raw": (raw_sign or "") + raw_mag,
                "sign": sign,
                "magnitude": mag,
                "polarity": polarity,
                "context": re.sub(r"\s+", " ", clause).strip(),
                "span_id": span_id,
                "start": m.start(),
                "end": m.end(),
            }
        )
    return tokens


_LABELED_GROUP_ENTITY_RE = re.compile(
    r"\b(?:Group|Groups|Cohort|Condition|Arm|Model|Scenario|Cluster|Tier|Wave|Phase|Stage"
    r"|Experiment|Exp\.?|Study|Sample|Subgroup|Class|Type|Variant|System|Agent|Method"
    r"|Panel|Track|Site|Team|Set|Treatment|Control|Intervention|Baseline|Placebo)\s+"
    r"(?:[A-Z0-9][A-Za-z0-9._-]*|[IVXLCDM]+)\b"
    r"|\b(?:RQ|SQ|H)\s*\d+[A-Za-z]?\b",
)
_GROUP_MODIFIER_PREFIX_RE = re.compile(
    r"\b([A-Za-z][A-Za-z0-9._-]{1,})\s+(group|cohort|condition|arm|subgroup|cluster|sample)\b",
    re.IGNORECASE,
)
_GROUP_MODIFIER_EXCLUDED = {
    "the", "a", "an", "this", "that", "these", "those", "each", "every", "both", "all",
    "any", "no", "one", "two", "three", "four", "five", "other", "another", "same",
    "first", "second", "third", "final", "our", "their", "its", "your", "my",
    "per", "for", "in", "of", "with", "between", "among", "within", "across",
    "overall", "total", "entire", "whole", "full", "main", "primary", "subsequent",
}
_HYPHENATED_ENTITY_RE = re.compile(r"\b[A-Z][A-Za-z0-9.]*(?:-[A-Za-z0-9.]+)+\b")
_CAP_ENTITY_PHRASE_RE = re.compile(r"\b[A-Z][A-Za-z0-9]{1,}(?:\s+[A-Z][A-Za-z0-9]{1,}){0,2}\b")
_GROUP_ENTITY_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "across", "between", "among", "within",
    "under", "over", "while", "whereas", "although", "though", "however", "moreover",
    "furthermore", "additionally", "meanwhile", "overall", "total", "mean", "median",
    "both", "each", "all", "some", "most", "many", "few", "several", "these", "those",
    "this", "that", "here", "there", "then", "when", "where", "since", "during",
    "after", "before", "relative", "compared", "unlike", "despite", "given", "using",
    "following", "table", "tables", "figure", "figures", "fig", "figs", "section",
    "sections", "sec", "secs", "equation", "equations", "eq", "eqs", "appendix",
    "supplement", "supplementary", "note", "notes", "panel", "panels", "results",
    "methods", "discussion", "introduction", "abstract", "conclusion", "conclusions",
    "limitations", "data", "analysis", "respondents", "participants", "households",
    "individuals", "subjects", "patients", "observations", "cases", "items", "scores",
    "score", "values", "value", "percent", "percentage", "confidence", "interval",
    "intervals", "credible", "standard", "deviation", "error", "ci", "cis", "cri",
    "cris", "hdi", "hdis", "sd", "se", "iqr", "mae", "rmse", "mse", "aic", "bic",
    "or", "hr", "rr", "irr", "df", "r2", "anova", "ols", "sem", "usa", "us", "uk",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december", "in", "on", "at", "by", "to", "of",
    "as", "if", "it", "they", "we", "our", "their", "its", "not", "no", "yes",
}


def _extract_group_entities(text: str) -> list[tuple[int, int, str]]:
    """Extract non-overlapping named group/entity mentions with canonical keys."""
    candidates: list[tuple[int, int, str, int]] = []
    for m in _LABELED_GROUP_ENTITY_RE.finditer(text):
        key = re.sub(r"\s+", " ", m.group(0).strip()).casefold()
        candidates.append((m.start(), m.end(), key, 3))
    for m in _GROUP_MODIFIER_PREFIX_RE.finditer(text):
        mod = m.group(1).strip()
        if mod.casefold() in _GROUP_MODIFIER_EXCLUDED:
            continue
        key = re.sub(r"\s+", " ", m.group(0).strip()).casefold()
        candidates.append((m.start(), m.end(), key, 3))
    for m in MODEL_SIZE_TOKEN_RE.finditer(text):
        candidates.append((m.start(), m.end(), m.group(0).casefold(), 2))
    for m in _HYPHENATED_ENTITY_RE.finditer(text):
        key = m.group(0).casefold()
        if key not in _GROUP_ENTITY_STOPWORDS:
            candidates.append((m.start(), m.end(), key, 2))
    for m in _CAP_ENTITY_PHRASE_RE.finditer(text):
        raw_phrase = m.group(0).strip()
        words = [w.casefold() for w in raw_phrase.split()]
        if all(w in _GROUP_ENTITY_STOPWORDS for w in words):
            continue
        if len(words) == 1 and words[0] in _GROUP_ENTITY_STOPWORDS:
            continue
        # Trim leading stopword (e.g., "In Alpha" -> skip leading "In")
        start = m.start()
        trimmed = raw_phrase
        while words and words[0] in _GROUP_ENTITY_STOPWORDS:
            first_len = len(trimmed.split(None, 1)[0])
            start += first_len
            rest = trimmed[first_len:]
            ws_len = len(rest) - len(rest.lstrip())
            start += ws_len
            trimmed = rest.lstrip()
            words = [w.casefold() for w in trimmed.split()]
        if not trimmed or len(trimmed) < 2:
            continue
        key = re.sub(r"\s+", " ", trimmed).casefold()
        if key not in _GROUP_ENTITY_STOPWORDS:
            candidates.append((start, m.end(), key, 1))

    # Keep highest priority then longest span without overlaps
    candidates.sort(key=lambda item: (-item[3], -(item[1] - item[0]), item[0]))
    accepted: list[tuple[int, int, str]] = []
    for start, end, key, _ in candidates:
        if any(not (end <= a_s or start >= a_e) for a_s, a_e, _ in accepted):
            continue
        accepted.append((start, end, key))
    accepted.sort(key=lambda item: item[0])
    return accepted


def _extract_entity_number_bindings(
    text: str,
    toks: list[dict[str, Any]],
) -> dict[str, Counter[tuple[str, str]]]:
    """Bind extracted numeric tokens to local governing named group/entity mentions."""
    if not text or not toks:
        return {}
    entities = _extract_group_entities(text)
    if not entities:
        return {}

    def _eff_pol(tok: dict[str, Any]) -> str:
        if tok["sign"] == "-" or tok["polarity"] == "negative":
            return "negative"
        if tok["sign"] == "+" or tok["polarity"] == "positive":
            return "positive"
        return "neutral"

    cleaned = _strip_non_data_tokens(text)
    spans = _subclause_spans(_build_clause_split_basis(text, cleaned))

    # Collect local attribution segments (subclauses split further at peer separators / attribution markers)
    local_segments: list[tuple[list[tuple[int, int, str]], list[dict[str, Any]]]] = []
    peer_sep_re = re.compile(r"\s*(?:;\s*|,\s*(?:and\s+)?|\s+and\s+|\s+(?:vs\.?|versus|compared\s+(?:with|to)|relative\s+to)\s+)", re.IGNORECASE)

    for s_idx, e_idx in spans:
        seg_ents = [e for e in entities if s_idx <= e[0] and e[1] <= e_idx]
        seg_toks = [t for t in toks if s_idx <= t["start"] < e_idx]
        if not seg_ents or not seg_toks:
            continue
        sub_text = text[s_idx:e_idx]
        # Only split on top-level separators (depth 0) where both sides carry an entity and a token
        depth = 0
        depths = [0] * (len(sub_text) + 1)
        for idx_c, ch in enumerate(sub_text):
            depths[idx_c] = depth
            if ch in "([{":
                depth += 1
            elif ch in ")]}" and depth > 0:
                depth -= 1
        depths[len(sub_text)] = depth

        cut_start = s_idx
        for sm in peer_sep_re.finditer(sub_text):
            if depths[sm.start()] != 0:
                continue
            sep_abs_s = s_idx + sm.start()
            sep_abs_e = s_idx + sm.end()
            if sep_abs_s <= cut_start:
                continue
            l_ents = [e for e in seg_ents if cut_start <= e[0] and e[1] <= sep_abs_s]
            l_toks = [t for t in seg_toks if cut_start <= t["start"] < sep_abs_s]
            r_ents = [e for e in seg_ents if sep_abs_e <= e[0] and e[1] <= e_idx]
            r_toks = [t for t in seg_toks if sep_abs_e <= t["start"] < e_idx]
            if l_ents and l_toks and r_ents and r_toks:
                local_segments.append((cut_start, sep_abs_s, l_ents, l_toks))
                cut_start = sep_abs_e
        tail_ents = [e for e in seg_ents if cut_start <= e[0] and e[1] <= e_idx]
        tail_toks = [t for t in seg_toks if cut_start <= t["start"] < e_idx]
        if tail_ents and tail_toks:
            local_segments.append((cut_start, e_idx, tail_ents, tail_toks))

    _resp_re = re.compile(r"\brespectively\b", re.IGNORECASE)
    _val_sep_re = re.compile(r"\s*(?:;\s*|,\s*(?:and\s+)?|\s+and\s+)\s*", re.IGNORECASE)

    def _split_value_chunks(span_start: int, span_end: int, seg_toks: list[dict[str, Any]]) -> list[list[dict[str, Any]]] | None:
        snippet = text[span_start:span_end]
        d_cur = 0
        d_map = [0] * (len(snippet) + 1)
        for ic, ch in enumerate(snippet):
            d_map[ic] = d_cur
            if ch in "([{":
                d_cur += 1
            elif ch in ")]}" and d_cur > 0:
                d_cur -= 1
        d_map[len(snippet)] = d_cur
        chunks: list[list[dict[str, Any]]] = []
        c_pos = span_start
        for vm in _val_sep_re.finditer(snippet):
            if d_map[vm.start()] != 0:
                continue
            cut_abs = span_start + vm.start()
            next_abs = span_start + vm.end()
            part_toks = [t for t in seg_toks if c_pos <= t["start"] < cut_abs]
            if part_toks:
                chunks.append(part_toks)
                c_pos = next_abs
        tail_part = [t for t in seg_toks if c_pos <= t["start"] < span_end]
        if tail_part:
            chunks.append(tail_part)
        return chunks if chunks else None

    bindings: dict[str, Counter[tuple[str, str]]] = {}
    for seg_s, seg_e, u_ents, u_toks in local_segments:
        distinct_keys = list(dict.fromkeys(e[2] for e in u_ents))
        if len(distinct_keys) == 1:
            key = distinct_keys[0]
            bucket = bindings.setdefault(key, Counter())
            for t in u_toks:
                bucket[(t["magnitude"], _eff_pol(t))] += 1
        elif len(distinct_keys) >= 2:
            seg_str = text[seg_s:seg_e]
            resp_m = _resp_re.search(seg_str)
            ordered_paired = False
            # Handle ordered "... A and B ... v1 and v2, respectively" (or trailing entity list "... v1 and v2 for A and B, respectively")
            if resp_m is not None and len(distinct_keys) == len(u_ents):
                resp_abs = seg_s + resp_m.start()
                if u_ents[-1][1] <= u_toks[0]["start"]:
                    chunks = _split_value_chunks(u_toks[0]["start"], max(u_toks[-1]["end"], resp_abs), u_toks)
                    if chunks is not None and len(chunks) == len(distinct_keys):
                        for ekey, c_toks in zip(distinct_keys, chunks):
                            bucket = bindings.setdefault(ekey, Counter())
                            for t in c_toks:
                                bucket[(t["magnitude"], _eff_pol(t))] += 1
                        ordered_paired = True
                    elif len(u_toks) == len(distinct_keys):
                        for ekey, t in zip(distinct_keys, u_toks):
                            bindings.setdefault(ekey, Counter())[(t["magnitude"], _eff_pol(t))] += 1
                        ordered_paired = True
                elif u_toks[-1]["end"] <= u_ents[0][0]:
                    chunks = _split_value_chunks(u_toks[0]["start"], u_ents[0][0], u_toks)
                    if chunks is not None and len(chunks) == len(distinct_keys):
                        for ekey, c_toks in zip(distinct_keys, chunks):
                            bucket = bindings.setdefault(ekey, Counter())
                            for t in c_toks:
                                bucket[(t["magnitude"], _eff_pol(t))] += 1
                        ordered_paired = True
                    elif len(u_toks) == len(distinct_keys):
                        for ekey, t in zip(distinct_keys, u_toks):
                            bindings.setdefault(ekey, Counter())[(t["magnitude"], _eff_pol(t))] += 1
                        ordered_paired = True
            if ordered_paired:
                continue
            # Partition at entity start boundaries only when >= 2 entities each have following tokens
            seg_pairs: list[tuple[str, list[dict[str, Any]]]] = []
            for idx_e, (es, _ee, ekey) in enumerate(u_ents):
                next_es = u_ents[idx_e + 1][0] if idx_e + 1 < len(u_ents) else max(t["end"] for t in u_toks) + 1
                sub_toks = [t for t in u_toks if es <= t["start"] < next_es]
                if sub_toks:
                    seg_pairs.append((ekey, sub_toks))
            if len({k for k, _ in seg_pairs}) >= 2:
                for ekey, sub_toks in seg_pairs:
                    bucket = bindings.setdefault(ekey, Counter())
                    for t in sub_toks:
                        bucket[(t["magnitude"], _eff_pol(t))] += 1
    return bindings


def _detect_group_value_swaps(
    before_text: str,
    after_text: str,
    before_toks: list[dict[str, Any]],
    after_toks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Detect swapped numeric bindings across two or more named groups/entities."""
    b_bindings = _extract_entity_number_bindings(before_text, before_toks)
    a_bindings = _extract_entity_number_bindings(after_text, after_toks)
    shared = sorted(set(b_bindings) & set(a_bindings))
    if len(shared) < 2:
        return []

    lost: dict[str, Counter[tuple[str, str]]] = {}
    gained: dict[str, Counter[tuple[str, str]]] = {}
    for ent in shared:
        l_cnt = b_bindings[ent] - a_bindings[ent]
        g_cnt = a_bindings[ent] - b_bindings[ent]
        if l_cnt and g_cnt:
            lost[ent] = l_cnt
            gained[ent] = g_cnt

    candidates = sorted(lost.keys())
    if len(candidates) < 2:
        return []

    swaps: list[dict[str, Any]] = []
    paired_entities: set[str] = set()
    for i, e1 in enumerate(candidates):
        for e2 in candidates[i + 1:]:
            v1_pool = list((lost[e1] & gained[e2]).elements())
            v2_pool = list((lost[e2] & gained[e1]).elements())
            if not v1_pool or not v2_pool:
                continue
            v1 = v1_pool[0]
            v2 = next((v for v in v2_pool if v != v1), None)
            if v2 is not None:
                paired_entities.update((e1, e2))
                swaps.append(
                    {
                        "code": "GROUP_VALUE_SWAP",
                        "entities": [e1, e2],
                        "swapped_values": [v1[0], v2[0]],
                        "detail": (
                            f"Numeric values swapped between {e1!r} ({v1[0]} -> {v2[0]}) "
                            f"and {e2!r} ({v2[0]} -> {v1[0]})."
                        ),
                    }
                )

    # Also detect 3+-entity cyclic swaps if no pairwise swap covered those entities
    remaining = [e for e in candidates if e not in paired_entities]
    if len(remaining) >= 3:
        adj: dict[str, list[tuple[str, tuple[str, str]]]] = {e: [] for e in remaining}
        for e1 in remaining:
            for e2 in remaining:
                if e1 == e2:
                    continue
                common = lost[e1] & gained[e2]
                if common:
                    adj[e1].append((e2, next(iter(common.elements()))))

        visited: set[str] = set()

        def _find_cycle(start: str, cur: str, path: list[tuple[str, str, tuple[str, str]]]) -> list[tuple[str, str, tuple[str, str]]] | None:
            for nxt, val in adj[cur]:
                edge = (cur, nxt, val)
                if nxt == start and len(path) >= 2:
                    cyc = path + [edge]
                    if len({v for _, _, v in cyc}) >= 2:
                        return cyc
                elif nxt not in visited and len(path) < 6:
                    visited.add(nxt)
                    found = _find_cycle(start, nxt, path + [edge])
                    if found:
                        return found
                    visited.remove(nxt)
            return None

        for s_ent in remaining:
            visited = {s_ent}
            cyc = _find_cycle(s_ent, s_ent, [])
            if cyc:
                swaps.append(
                    {
                        "code": "GROUP_VALUE_SWAP",
                        "entities": [e for e, _, _ in cyc],
                        "swapped_values": [v[0] for _, _, v in cyc],
                        "detail": "Cyclic swap of numeric bindings across entities: "
                        + ", ".join(f"{e1!r}->{e2!r}({v[0]})" for e1, e2, v in cyc),
                    }
                )
                break
    return swaps


def verify_strict_preservation(
    before_text: str,
    after_text: str,
    allow_sign_verb_pairs: bool = True,
    check_meaning: bool = True,
) -> dict[str, Any]:
    """Mode 1: strict multiset conservation of all data numbers and signs, and of stated meaning.

    check_meaning=False limits the report to numbers.
    """
    before_toks = extract_numeric_tokens(before_text) if isinstance(before_text, str) else []
    if not isinstance(after_text, str) or not after_text.strip():
        return {
            "status": "FAIL",
            "mode": "strict_preservation",
            "before_token_count": len(before_toks),
            "after_token_count": 0,
            "paired_sign_verb_equivalences": [],
            "findings": [{"code": "EMPTY_CANDIDATE_PROSE", "detail": "Candidate prose must not be empty."}],
        }
    after_toks = extract_numeric_tokens(after_text)

    b_pool = list(before_toks)
    a_pool = list(after_toks)

    def _eff_pol(tok: dict[str, Any]) -> str:
        if tok["sign"] == "-" or tok["polarity"] == "negative":
            return "negative"
        if tok["sign"] == "+" or tok["polarity"] == "positive":
            return "positive"
        return "neutral"

    # Pass 1a: consume exact (sign, magnitude, polarity, is_mag_qualified) matches one-for-one
    for bt in list(b_pool):
        bt_mq = _is_valid_magnitude_qualification(bt["context"])
        match_a = next(
            (
                at for at in a_pool
                if (at["sign"], at["magnitude"], at["polarity"], _is_valid_magnitude_qualification(at["context"]))
                == (bt["sign"], bt["magnitude"], bt["polarity"], bt_mq)
            ),
            None,
        )
        if match_a is not None:
            b_pool.remove(bt)
            a_pool.remove(match_a)

    # Pass 1b: consume exact (sign, magnitude, polarity) matches one-for-one
    for bt in list(b_pool):
        match_a = next(
            (
                at for at in a_pool
                if (at["sign"], at["magnitude"], at["polarity"])
                == (bt["sign"], bt["magnitude"], bt["polarity"])
            ),
            None,
        )
        if match_a is not None:
            b_pool.remove(bt)
            a_pool.remove(match_a)

    # Pass 1c: zero-magnitude sign/polarity invariance (+0 == -0 == 0 for identical canonical representation)
    for bt in list(b_pool):
        if not _is_zero_magnitude(bt["magnitude"]):
            continue
        match_a = next((at for at in a_pool if at["magnitude"] == bt["magnitude"]), None)
        if match_a is not None:
            b_pool.remove(bt)
            a_pool.remove(match_a)

    paired_equivalences: list[dict[str, str]] = []
    sign_flips: list[dict[str, str]] = []

    if allow_sign_verb_pairs and (b_pool or a_pool):
        b_span_converted_pols: dict[int, Counter[str]] = {}
        a_span_converted_pols: dict[int, Counter[str]] = {}

        # Pass 2a: explicit sign <-> matching directional polarity verb equivalences
        for bt in list(b_pool):
            b_sign, b_mag, b_pol = bt["sign"], bt["magnitude"], bt["polarity"]
            if b_sign == "-":
                match_a = next(
                    (at for at in a_pool if at["magnitude"] == b_mag and at["sign"] is None and at["polarity"] == "negative"),
                    None,
                )
                if match_a is not None:
                    b_pool.remove(bt)
                    a_pool.remove(match_a)
                    a_span_converted_pols.setdefault(match_a["span_id"], Counter())["negative"] += 1
                    paired_equivalences.append({"before": f"-{b_mag}", "after": match_a["context"]})
            elif b_sign == "+":
                match_a = next(
                    (at for at in a_pool if at["magnitude"] == b_mag and at["sign"] is None and at["polarity"] == "positive"),
                    None,
                )
                if match_a is not None:
                    b_pool.remove(bt)
                    a_pool.remove(match_a)
                    a_span_converted_pols.setdefault(match_a["span_id"], Counter())["positive"] += 1
                    paired_equivalences.append({"before": f"+{b_mag}", "after": match_a["context"]})
            elif b_sign is None and b_pol == "negative":
                match_a = next(
                    (at for at in a_pool if at["magnitude"] == b_mag and at["sign"] == "-"),
                    None,
                )
                if match_a is not None:
                    b_pool.remove(bt)
                    a_pool.remove(match_a)
                    b_span_converted_pols.setdefault(bt["span_id"], Counter())["negative"] += 1
                    paired_equivalences.append({"before": bt["context"], "after": f"-{b_mag}"})
            elif b_sign is None and b_pol == "positive":
                match_a = next(
                    (at for at in a_pool if at["magnitude"] == b_mag and at["sign"] == "+"),
                    None,
                )
                if match_a is not None:
                    b_pool.remove(bt)
                    a_pool.remove(match_a)
                    b_span_converted_pols.setdefault(bt["span_id"], Counter())["positive"] += 1
                    paired_equivalences.append({"before": bt["context"], "after": f"+{b_mag}"})

        # Pass 2b: signed/directional -> magnitude-qualified neutral (respecting MAGNITUDE_QUALIFIER_RE)
        for bt in list(b_pool):
            if _eff_pol(bt) in {"negative", "positive"}:
                b_mag = bt["magnitude"]
                match_a = next(
                    (
                        at for at in a_pool
                        if at["magnitude"] == b_mag
                        and at["sign"] is None
                        and at["polarity"] == "neutral"
                        and _is_valid_magnitude_qualification(at["context"])
                    ),
                    None,
                )
                if match_a is not None:
                    b_pool.remove(bt)
                    a_pool.remove(match_a)
                    paired_equivalences.append(
                        {"before": f"{bt['sign']}{b_mag}" if bt["sign"] else bt["context"], "after": match_a["context"]}
                    )

        # Pass 2c: unsigned bystander tokens in the same sub-clause colored solely by a Pass 2a sign<->verb conversion
        if b_span_converted_pols or a_span_converted_pols:
            def _count_unneg_cues(pol: str, ctx: str) -> int:
                pat = NEGATIVE_POLARITY_CUES if pol == "negative" else POSITIVE_POLARITY_CUES
                cnt = 0
                for cm in pat.finditer(ctx):
                    pref = ctx[max(0, cm.start() - 55):cm.start()]
                    if DOUBLE_NEGATED_CUE_RE.search(pref) or not NEGATED_CUE_PREFIX_RE.search(pref):
                        cnt += 1
                return cnt

            for bt in list(b_pool):
                if bt["sign"] is not None:
                    continue
                b_mag = bt["magnitude"]
                match_a = next(
                    (
                        at for at in a_pool
                        if at["magnitude"] == b_mag
                        and at["sign"] is None
                        and (
                            (
                                bt["polarity"] == "neutral"
                                and at["polarity"] in a_span_converted_pols.get(at["span_id"], {})
                                and _count_unneg_cues(at["polarity"], at["context"])
                                <= a_span_converted_pols[at["span_id"]][at["polarity"]]
                            )
                            or (
                                at["polarity"] == "neutral"
                                and bt["polarity"] in b_span_converted_pols.get(bt["span_id"], {})
                                and _count_unneg_cues(bt["polarity"], bt["context"])
                                <= b_span_converted_pols[bt["span_id"]][bt["polarity"]]
                            )
                        )
                    ),
                    None,
                )
                if match_a is not None:
                    b_pool.remove(bt)
                    a_pool.remove(match_a)

    # Pass 3a: opposite-polarity flips (including unsigned negative_verb <-> positive_verb)
    for bt in list(b_pool):
        b_eff = _eff_pol(bt)
        if b_eff not in {"negative", "positive"}:
            continue
        opp_eff = "positive" if b_eff == "negative" else "negative"
        match_a = next(
            (at for at in a_pool if at["magnitude"] == bt["magnitude"] and _eff_pol(at) == opp_eff),
            None,
        )
        if match_a is not None:
            b_pool.remove(bt)
            a_pool.remove(match_a)
            sign_flips.append(
                {
                    "magnitude": bt["magnitude"],
                    "before_sign": bt["sign"] or f"{bt['polarity']}_verb",
                    "after_sign": match_a["sign"] or f"{match_a['polarity']}_verb",
                }
            )

    # Pass 3b: neutral sign-drops (e.g., "-3.8%" -> "had a mean change of 3.8%") or ungrounded sign/polarity additions
    for bt in list(b_pool):
        b_eff = _eff_pol(bt)
        match_a = next(
            (
                at for at in a_pool
                if at["magnitude"] == bt["magnitude"]
                and ((b_eff != "neutral" and _eff_pol(at) == "neutral") or (b_eff == "neutral" and _eff_pol(at) != "neutral"))
            ),
            None,
        )
        if match_a is not None:
            b_pool.remove(bt)
            a_pool.remove(match_a)
            sign_flips.append(
                {
                    "magnitude": bt["magnitude"],
                    "before_sign": bt["sign"] or (f"{bt['polarity']}_verb" if bt["polarity"] != "neutral" else "unsigned_neutral"),
                    "after_sign": match_a["sign"] or (f"{match_a['polarity']}_verb" if match_a["polarity"] != "neutral" else "unsigned_neutral"),
                }
            )

    missing = [
        f"{t['sign'] or ''}{t['magnitude']}"
        for t in sorted(b_pool, key=lambda tok: (tok["sign"] or "", tok["magnitude"]))
    ]
    added = [
        f"{t['sign'] or ''}{t['magnitude']}"
        for t in sorted(a_pool, key=lambda tok: (tok["sign"] or "", tok["magnitude"]))
    ]
    b_ci_counts = Counter(f"{_canonical_magnitude(m.group(1))}%" for m in CI_LEVEL_RE.finditer(before_text))
    a_ci_counts = Counter(f"{_canonical_magnitude(m.group(1))}%" for m in CI_LEVEL_RE.finditer(after_text))
    if set(b_ci_counts) != set(a_ci_counts) or (len(b_ci_counts) >= 2 and b_ci_counts != a_ci_counts):
        ci_missing = sorted((b_ci_counts - a_ci_counts).elements()) or sorted(set(b_ci_counts) - set(a_ci_counts))
        ci_added = sorted((a_ci_counts - b_ci_counts).elements()) or sorted(set(a_ci_counts) - set(b_ci_counts))
        missing.extend(ci_missing)
        added.extend(ci_added)
    group_swaps = _detect_group_value_swaps(before_text, after_text, before_toks, after_toks)
    meta_leaks = [m.group(0) for m in META_LEAKAGE_RE.finditer(after_text)]

    findings: list[dict[str, Any]] = []
    for flip in sign_flips:
        findings.append({"code": "NUM_SIGN_FLIP", "detail": flip})
    if missing:
        findings.append({"code": "NUM_MISSING_IN_STRICT_MODE", "tokens": missing})
    if added:
        findings.append({"code": "NUM_ADDED_IN_STRICT_MODE", "tokens": added})
    findings.extend(group_swaps)
    for drift in meaning_drift(before_text, after_text) if check_meaning else []:
        findings.append({
            "code": "MEANING_DRIFT", **drift,
            "detail": f"A proofread must not change {drift['kind']}. Restore it, or use a revise pass the author approved.",
        })
    if meta_leaks:
        findings.append({"code": "META_COMMENTARY_LEAKAGE", "matches": meta_leaks})

    return {
        "status": "PASS" if not findings else "FAIL",
        "mode": "strict_preservation",
        "before_token_count": len(before_toks),
        "after_token_count": len(after_toks),
        "paired_sign_verb_equivalences": paired_equivalences,
        "findings": findings,
    }


_CSV_PROSE_PARTICIPLE_RE = re.compile(
    r"\b(?:computed|derived|estimated|evaluated|calculated|obtained|generated|sampled|pooled|stratified"
    r"|adjusted|clustered|measured|observed|recorded|reported|conducted|performed|held|kept)\s+"
    r"(?:via|from|using|by|across|over|under|in|with|for|fixed|constant)\b"
    r"|\b[A-Za-z0-9_)]+\s+(?<!-)(?:follow(?:s|ed)?|us(?:e|es|ed)|includ(?:e|es|ed)|requir(?:e|es|ed)"
    r"|appl(?:y|ies|ied)|depend(?:s|ed)?|confirm(?:s|ed)?|provid(?:e|es|ed)|reflect(?:s|ed)?)\b(?!-)\s+[A-Za-z0-9_(]"
    r"|(?<!-)\b(?:following|using|including|requiring|applying|depending|confirming|providing|reflecting)\b(?!-)\s+"
    r"(?!year\b|month\b|week\b|day\b)[A-Za-z0-9_(]"
    r"|(?<!-)\b(?:followed|used|included|required|applied|depended|confirmed|provided|reflected)\s+"
    r"(?:by|in|to|for|with|from|on|across|under|into)\b",
    re.IGNORECASE,
)

_CSV_SECTION_PREFIX_RE = re.compile(
    r"^(?:Methods?|Results?|Introduction|Background|Discussion|Limitations?|Conclusions?|Supplement|Abstract|Gap|Locked\s+RQ/Goal|Title)\s*:",
    re.IGNORECASE,
)


def _extract_envelope_authoritative_slice(env_str: str) -> str:
    """Slice raw context-envelope text to authoritative Sections 2..7 (excluding header/Sec 1 and Secs 8..11)."""
    s = env_str
    start_m = re.search(r"(?:^|\r?\n)(2\.\s+LOCKED RESEARCH FRAMING\b)", s)
    if start_m:
        s = s[start_m.start(1):]
    cut_m = re.search(r"(?:^|\r?\n)8\.\s+IMMEDIATE NEIGHBORING CONTEXT\b", s)
    sliced = s[:cut_m.start()] if cut_m else s
    return ENVELOPE_BUDGET_NOTE_RE.sub("", sliced)


def _extract_envelope_downstream_deps(env_str: str) -> list[dict[str, Any]]:
    """Reconstruct Section 7 downstream dependency locks when verifying from plain-text context envelopes."""
    deps: list[dict[str, Any]] = []
    for m in re.finditer(
        r"^\s*\*\s+(numeric_value|named_subgroup_or_entity)\s+`([^`]+)`\s+->\s+(.+)$",
        env_str,
        re.MULTILINE,
    ):
        locs = [
            {"block_id": lm.group(1), "section_role": lm.group(2)}
            for lm in re.finditer(r"\b([PT]\d{2,5})\(([^)]+)\)", m.group(3))
        ]
        if locs:
            deps.append({"kind": m.group(1), "item": m.group(2), "downstream_locations": locs})
    return deps


def _is_numeric_header_cell(cell_text: str, cell_nums: list[dict[str, Any]]) -> bool:
    """Require positive header-qualifier evidence before treating a digit-bearing cell as a table header."""
    s = BLOCK_PREFIX_RE.sub("", cell_text).strip().strip("\"'").strip()
    if not s or CLAUSE_FINITE_VERB_RE.search(s):
        return False
    outside_parens = re.sub(r"\([^)]*\)", " ", s).strip()
    outside_nums = extract_numeric_tokens(outside_parens)
    if not outside_nums:
        return (
            bool(re.search(r"[A-Za-z]{2,}", outside_parens))
            and "=" not in outside_parens
            and not NEGATIVE_POLARITY_CUES.search(s)
            and not POSITIVE_POLARITY_CUES.search(s)
        )
    if "=" in outside_parens or any(
        t["sign"] is not None or "." in t["magnitude"] or t["magnitude"].startswith("$")
        for t in outside_nums
    ):
        return False
    if re.match(
        rf"^(?:(?:Pre|Post|Follow-up|Top|Bottom)\s+)?\d+(?:st|nd|rd|th)?(?:\s*[-–]\s*|\s+)?"
        rf"(?:(?:day|week|wk|month|mo|year|yr|hr|hour|min|minute|sec|second|item|point|fold|wave|stage|tier|phase|step|dose)s?"
        rf"|{ATTACHED_MEASUREMENT_UNIT_BODY})"
        r"(?:\s*[-–]\s*|\s+)[A-Za-z]",
        outside_parens,
        re.IGNORECASE,
    ):
        return True
    if (
        not NEGATIVE_POLARITY_CUES.search(s)
        and not POSITIVE_POLARITY_CUES.search(s)
        and re.match(
            r"^(?:\d+(?:st|nd|rd|th)\s+[A-Za-z]|(?:Top|Bottom)\s+\d+%\s+[A-Za-z]"
            r"|\d+%\s+(?:Quantiles?|Percentiles?|Limits?|Bounds?|Ranges?|Cutoffs?|Thresholds?|Bands?|IQRs?)\b)",
            outside_parens,
            re.IGNORECASE,
        )
    ):
        return True
    if re.match(
        r"^(?:Time|Visit|Period|Phase|Year|Month|Week|Day|Lag|Lead|Quarter|Round|Cycle|Session|Block|Factor|Component|Dimension|Latent|Spec|Specification|Column|Col|Tier|Wave|Stage|Step)\s+\d+"
        r"(?:(?:\s*[-–:]\s*|\s+)[A-Za-z][A-Za-z0-9/-]*){0,5}$",
        outside_parens,
        re.IGNORECASE,
    ):
        return True
    return False


def _analyze_tabular_sources(
    source_texts: list[str],
) -> tuple[list[dict[str, Any]], set[str], set[str]]:
    """Parse block-level table headers and entity-bound data rows across pipe, TSV, and CSV blocks."""
    blocks: list[list[dict[str, Any]]] = []
    tabular_raw_lines: set[str] = set()

    for raw_src in source_texts:
        src = _extract_envelope_authoritative_slice(raw_src)
        current_block: list[dict[str, Any]] = []
        current_kind: str | None = None

        def _flush() -> None:
            nonlocal current_block, current_kind
            if current_block:
                blocks.append(current_block)
                current_block = []
            current_kind = None

        for line in src.splitlines():
            raw_ln = line.strip()
            if not raw_ln or raw_ln.startswith(("===", "Source SHA-256:")):
                _flush()
                continue
            stripped_ln = LINE_BLOCK_PREFIX_RE.sub("", raw_ln).strip()
            if not stripped_ln:
                _flush()
                continue
            if "|" in stripped_ln and re.fullmatch(r"[\s:|-]+", stripped_ln) and "-" in stripped_ln:
                tabular_raw_lines.add(raw_ln)
                if current_block and current_kind == "pipe":
                    current_block[-1]["followed_by_sep"] = True
                continue

            row_kind: str | None = None
            cells: list[str] = []
            if "|" in stripped_ln:
                raw_cells = [c.strip() for c in stripped_ln.strip("|").split("|") if c.strip()]
                if (
                    (
                        stripped_ln.startswith("|")
                        or (
                            not re.search(r"\[P\d{2,5}(?:\]|\|)", raw_ln)
                            and not _CSV_SECTION_PREFIX_RE.match(raw_ln)
                        )
                    )
                    and not (
                        not stripped_ln.startswith("|")
                        and stripped_ln.endswith((".", "?", "!"))
                        and any(len(c.split()) > 12 for c in raw_cells)
                    )
                    and len(raw_cells) >= 2
                    and not re.fullmatch(r"[\s:|-]+", stripped_ln)
                ):
                    row_kind = "pipe"
                    cells = raw_cells
            elif "\t" in stripped_ln:
                parsed = next(csv.reader([stripped_ln], delimiter="\t"), [])
                cand_cells = [c.strip().strip("\"'").strip() for c in parsed if c.strip().strip("\"'").strip()]
                if len(cand_cells) >= 2:
                    row_kind = "tab"
                    cells = cand_cells
            elif (
                "," in stripped_ln
                and not raw_ln.startswith(("-", "*", "+", "#"))
                and not stripped_ln.startswith(("-", "*", "+", "#"))
            ):
                if (
                    "=" not in stripped_ln
                    and not re.search(r"\[P\d{2,5}(?:\]|\|)", raw_ln)
                    and not _CSV_SECTION_PREFIX_RE.match(raw_ln)
                    and not _CSV_SECTION_PREFIX_RE.match(stripped_ln)
                    and not re.search(r"\(\d+[a-z]?\)\s*$", stripped_ln)
                    and not stripped_ln.endswith((".", "?", "!", ";", ":"))
                    and not DISPLAY_CAPTION_START_RE.match(stripped_ln)
                ):
                    try:
                        parsed = next(csv.reader([stripped_ln]), [])
                    except csv.Error:
                        parsed = stripped_ln.split(",")
                    non_empty = [c.strip() for c in parsed if c.strip()]
                    if len(non_empty) >= 2 and not any(len(c.split()) > 7 for c in non_empty):
                        cand_cells = [c.strip("\"'").strip() for c in non_empty if c.strip("\"'").strip()]
                        has_prose_clause_verb = any(
                            bool(sc) and bool(CLAUSE_FINITE_VERB_RE.search(sc) or _CSV_PROSE_PARTICIPLE_RE.search(sc))
                            for c in cand_cells
                            for sc in (BLOCK_PREFIX_RE.sub("", c).strip(),)
                        )
                        if len(cand_cells) >= 2 and not has_prose_clause_verb:
                            row_kind = "csv"
                            cells = cand_cells

            if row_kind is None:
                _flush()
                continue
            if current_kind is not None and current_kind != row_kind:
                _flush()
            current_kind = row_kind
            current_block.append(
                {
                    "raw": raw_ln,
                    "stripped_ln": stripped_ln,
                    "kind": row_kind,
                    "cells": cells,
                    "followed_by_sep": False,
                }
            )
        _flush()

    rows: list[dict[str, Any]] = []
    header_stems: set[str] = set()
    for blk in blocks:
        is_multi_row = len(blk) >= 2
        for idx_r, cand in enumerate(blk):
            clean_cells = [BLOCK_PREFIX_RE.sub("", c).strip().strip("\"'").strip() for c in cand["cells"]]
            non_empty_cells = [c for c in clean_cells if c]
            if len(non_empty_cells) < 2:
                continue
            cell_num_lists = [extract_numeric_tokens(c) for c in non_empty_cells]
            has_num_toks = any(bool(nl) for nl in cell_num_lists)
            if cand["kind"] == "csv" and not is_multi_row and not has_num_toks:
                if any(len(c.split()) > 3 for c in non_empty_cells):
                    continue
            tabular_raw_lines.add(cand["raw"])
            is_header = (
                not has_num_toks
                or cand["followed_by_sep"]
                or (
                    idx_r == 0
                    and is_multi_row
                    and all(bool(re.search(r"[A-Za-z]", c)) for c in non_empty_cells)
                    and all(
                        _is_numeric_header_cell(c, c_nums)
                        for c, c_nums in zip(non_empty_cells, cell_num_lists)
                        if c_nums
                    )
                )
            )
            if is_header:
                for hc in non_empty_cells:
                    for hw in re.findall(r"[A-Za-z][A-Za-z-]{2,}", hc):
                        header_stems.add(_normalize_count_noun_stem(hw.lower()))
                        if "-" in hw:
                            for part in hw.split("-"):
                                if len(part) >= 3 and part.isalpha():
                                    header_stems.add(_normalize_count_noun_stem(part.lower()))
                continue

            entity_labels: list[str] = []
            row_tokens: list[tuple[str | None, str]] = []
            row_token_polarities: list[tuple[str | None, str, str]] = []
            for clean_cell, cell_nums in zip(non_empty_cells, cell_num_lists):
                if cell_nums:
                    for t in cell_nums:
                        row_tokens.append((t["sign"], t["magnitude"]))
                        row_token_polarities.append((t["sign"], t["magnitude"], t["polarity"]))
                else:
                    if (
                        len(clean_cell) <= 45
                        and "[" not in clean_cell
                        and "]" not in clean_cell
                        and "=" not in clean_cell
                        and re.search(r"[A-Za-z]", clean_cell)
                    ):
                        entity_labels.append(clean_cell)
            if entity_labels and row_tokens:
                rows.append(
                    {
                        "entities": entity_labels,
                        "tokens": row_tokens,
                        "token_polarities": row_token_polarities,
                        "raw": cand["raw"],
                    }
                )

    deduped_rows: list[dict[str, Any]] = []
    seen_row_keys: set[tuple[tuple[str, ...], tuple[tuple[str | None, str, str], ...]]] = set()
    for row in rows:
        rkey = (tuple(row["entities"]), tuple(row["token_polarities"]))
        if rkey not in seen_row_keys:
            seen_row_keys.add(rkey)
            deduped_rows.append(row)
    return deduped_rows, header_stems, tabular_raw_lines


def _parse_structured_rows(source_texts: list[str]) -> list[dict[str, Any]]:
    """Extract entity-bound signed numbers from Markdown/CSV/TSV/spine table rows."""
    return _analyze_tabular_sources(source_texts)[0]


def _extract_bootstrap_locks(source_texts: list[str]) -> set[str]:
    """Find integers explicitly locked to bootstrap/resample draws rather than generative runs."""
    locked: set[str] = set()
    pattern = re.compile(
        rf"\b(\d[\d,]*)\s+(?:{_BOOTSTRAP_SAFE_MOD_WORD}\s+){{0,3}}bootstrap\b"
        r"|\bbootstrap(?:\s+(?:resamples?|replications?|samples?|draws?|iterations?))?\s*\(\s*(?:[Bb]\s*=\s*)?(\d[\d,]*)\s*\)",
        re.IGNORECASE,
    )
    for src in source_texts:
        for m in pattern.finditer(src):
            raw_n = m.group(1) or m.group(2)
            if raw_n:
                locked.add(_canonical_magnitude(raw_n))
    return locked


def _contains_known_entity(segment: str, entities: set[str]) -> bool:
    return any(_entity_token_in_text(ent, segment) for ent in entities)


def _build_attribution_units(
    after_text: str,
    cleaned: str,
    after_toks: list[dict[str, Any]],
    all_known_peer_entities: set[str],
) -> list[tuple[str, list[dict[str, Any]]]]:
    """Slice after_toks (retaining full-sentence polarities) into local entity-number attribution units."""
    split_basis = _build_clause_split_basis(after_text, cleaned)
    spans = _subclause_spans(split_basis)
    working_chars = list(after_text)
    raw_units: list[tuple[int, str, list[dict[str, Any]], bool]] = []
    b_pairs = {"(": ")", "[": "]"}
    matched_close: dict[int, int] = {}
    g_stack: list[tuple[str, int]] = []
    for idx, ch in enumerate(after_text):
        if ch in b_pairs:
            g_stack.append((ch, idx))
        elif ch in {")", "]"} and g_stack and b_pairs[g_stack[-1][0]] == ch:
            _, open_pos = g_stack.pop()
            matched_close[open_pos] = idx

    for s_idx, e_idx in spans:
        span_toks = [t for t in after_toks if s_idx <= t["start"] < e_idx]
        if not span_toks:
            continue
        paren_spans = sorted(
            [
                (
                    max(b_open, s_idx),
                    b_open + 1 if b_open >= s_idx else s_idx,
                    min(g_close, e_idx),
                    min(g_close + 1, e_idx) if g_close < e_idx else e_idx,
                )
                for b_open, g_close in matched_close.items()
                if b_open < e_idx and g_close >= s_idx
            ],
            key=lambda quad: (quad[2] - quad[1], quad[1]),
        )

        claimed_tok_ids: set[int] = set()
        extracted_inner: list[tuple[int, str, list[dict[str, Any]], bool]] = []
        for mask_start, inner_start, inner_end, mask_end in paren_spans:
            inner_str = "".join(working_chars[inner_start:inner_end])
            inner_toks = [
                t for t in span_toks
                if id(t) not in claimed_tok_ids and inner_start <= t["start"] and t["end"] <= inner_end
            ]
            if inner_toks and _contains_known_entity(inner_str, all_known_peer_entities):
                for t in inner_toks:
                    claimed_tok_ids.add(id(t))
                extracted_inner.append((inner_start, inner_str, inner_toks, True))
                working_chars[mask_start:mask_end] = [" "] * (mask_end - mask_start)
            elif (
                not inner_toks
                and _contains_known_entity(inner_str, all_known_peer_entities)
                and FRONTED_CONTRAST_RE.match(inner_str)
            ):
                working_chars[mask_start:mask_end] = [" "] * (mask_end - mask_start)

        outer_toks = [t for t in span_toks if id(t) not in claimed_tok_ids]
        if outer_toks:
            outer_str = "".join(working_chars[s_idx:e_idx])
            raw_units.append((s_idx, outer_str, outer_toks, False))
        raw_units.extend(extracted_inner)

    stage1_units: list[tuple[int, str, list[dict[str, Any]], bool]] = []
    for u_base, u_text, u_toks, is_inner in raw_units:
        match_iter = list(ATTRIBUTION_SPLIT_RE.finditer(u_text))
        if not match_iter:
            stage1_units.append((u_base, u_text, u_toks, is_inner))
            continue
        depth = 0
        depths = [0] * (len(u_text) + 1)
        for idx, ch in enumerate(u_text):
            depths[idx] = depth
            if ch in "([{":
                depth += 1
            elif ch in ")]}" and depth > 0:
                depth -= 1
        depths[len(u_text)] = depth
        top_split_matches = [sm for sm in match_iter if depths[sm.start()] == 0]
        if not top_split_matches:
            stage1_units.append((u_base, u_text, u_toks, is_inner))
            continue

        cur_local = 0
        for sm in top_split_matches:
            if sm.start() <= cur_local:
                continue
            left_abs_s = u_base + cur_local
            left_abs_e = u_base + sm.start()
            right_abs_s = u_base + sm.end()
            right_abs_e = u_base + len(u_text)
            left_toks = [t for t in u_toks if left_abs_s <= t["start"] < left_abs_e]
            right_toks = [t for t in u_toks if right_abs_s <= t["start"] < right_abs_e]
            left_seg = u_text[cur_local:sm.start()]
            right_seg = u_text[sm.end():]
            should_split = bool(left_toks and right_toks) or (
                bool(left_toks and not right_toks)
                and _contains_known_entity(left_seg, all_known_peer_entities)
                and _contains_known_entity(right_seg, all_known_peer_entities)
            )
            if should_split:
                stage1_units.append((u_base + cur_local, left_seg, left_toks, is_inner))
                cur_local = sm.end()
        tail_abs_s = u_base + cur_local
        tail_abs_e = u_base + len(u_text)
        tail_toks = [t for t in u_toks if tail_abs_s <= t["start"] < tail_abs_e]
        if tail_toks:
            stage1_units.append((u_base + cur_local, u_text[cur_local:], tail_toks, is_inner))

    peer_list_sep_re = re.compile(r",\s*(?:and\b\s*)?|\s+and\s+", re.IGNORECASE)
    final_units: list[tuple[str, list[dict[str, Any]]]] = []
    for u_base, u_text, u_toks, is_inner in stage1_units:
        if len(u_toks) < 2:
            final_units.append((u_text, u_toks))
            continue
        depth = 0
        depths = [0] * (len(u_text) + 1)
        for idx, ch in enumerate(u_text):
            depths[idx] = depth
            if ch in "([{":
                depth += 1
            elif ch in ")]}" and depth > 0:
                depth -= 1
        depths[len(u_text)] = depth
        peer_seps = [sm for sm in peer_list_sep_re.finditer(u_text) if depths[sm.start()] == 0]
        if not peer_seps:
            final_units.append((u_text, u_toks))
            continue
        cur_local = 0
        for idx_s, sm in enumerate(peer_seps):
            if sm.start() <= cur_local:
                continue
            left_seg = u_text[cur_local:sm.start()]
            left_toks = [t for t in u_toks if (u_base + cur_local) <= t["start"] < (u_base + sm.start())]
            next_end = peer_seps[idx_s + 1].start() if idx_s + 1 < len(peer_seps) else len(u_text)
            next_seg = u_text[sm.end():next_end]
            next_toks = [t for t in u_toks if (u_base + sm.end()) <= t["start"] < (u_base + next_end)]
            allow_peer_split = is_inner or bool(
                re.match(
                    r"^\s*(?:"
                    r"(?:(?!(?:and|or|but)\b)[A-Za-z0-9._-]+\s*){1,5}(?:[:=(\[]|(?:at|with|of)\s+[+−\u2013-]?\$?(?:\d|\.\d))"
                    r"|[+−\u2013-]?\$?(?:\d[\d,]*(?:\.\d+)?|\.\d+)%?(?:\s+[A-Za-z%-]+){0,2}\s+(?:for|in|among|under|within|on|across)\b"
                    r")",
                    next_seg,
                    re.IGNORECASE,
                )
            )
            if (
                allow_peer_split
                and left_toks
                and next_toks
                and _contains_known_entity(left_seg, all_known_peer_entities)
                and _contains_known_entity(next_seg, all_known_peer_entities)
            ):
                final_units.append((left_seg, left_toks))
                cur_local = sm.end()
        tail_toks = [t for t in u_toks if (u_base + cur_local) <= t["start"] < (u_base + len(u_text))]
        if tail_toks:
            final_units.append((u_text[cur_local:], tail_toks))

    return final_units


OMISSION_GENERIC_WORDS = {
    "ci", "cis", "cri", "cris", "sd", "se", "iqr", "mae", "rmse", "mean", "means",
    "median", "medians", "interval", "intervals", "confidence", "credible", "bound",
    "bounds", "width", "range", "value", "values", "estimate", "estimates", "score",
    "scores", "rate", "rates", "pct", "percent", "percentage", "pp", "point", "points",
    "shift", "shifts", "change", "changes", "diff", "difference", "differences", "delta",
    "effect", "effects", "beta", "coef", "coefficient", "ratio", "error", "errors",
    "gain", "gains", "gained", "loss", "losses", "lost", "lose", "loses", "losing",
    "drop", "drops", "dropped", "increase", "increases", "increased", "decrease",
    "decreases", "decreased", "rose", "risen", "grew", "grow", "grows", "growing",
    "grown", "growth", "fell", "declined", "shrank", "shrunk", "worsened", "improved",
    "reduction", "reductions", "routine", "conforming",
    "subscale", "subscales", "subgroup", "subgroups", "item", "items", "group", "groups",
    "secondary", "wave", "waves", "cell", "cells", "row", "rows", "column", "columns",
    "panel", "panels", "other", "archived", "display", "table", "tables", "figure",
    "figures", "supplement", "supplementary", "appendix", "vs", "versus", "and", "or",
    "for", "in", "on", "at", "by", "of", "to", "from", "with", "under", "across",
    "between", "within", "the", "a", "an", "all", "both", "each", "paired", "raw",
    "exact", "full", "detailed", "level", "model", "condition", "baseline", "df",
    "p-value", "p-values", "pvalue", "pvalues", "t-value", "t-values", "t-stat",
    "t-stats", "t-statistic", "t-statistics", "z-score", "z-scores", "z-value",
    "z-values", "f-value", "f-values", "f-stat", "f-stats", "f-statistic",
    "f-statistics", "r-squared", "chi-square", "chi-squared", "chisq", "stderr",
    "stdev", "stat", "stats", "statistic", "statistics",
}


def _collect_omitted_strings(declared_omitted: list[Any]) -> list[str]:
    strings: list[str] = []
    for item in declared_omitted:
        if isinstance(item, str):
            strings.append(item)
        elif isinstance(item, dict):
            for k in ("value_or_entity", "values", "value", "entity", "omitted"):
                if k in item and item[k] is not None:
                    val = item[k]
                    if isinstance(val, list):
                        strings.extend(str(x) for x in val)
                    else:
                        strings.append(str(val))
    return strings


def _merge_display_text(store: dict[str, str], key: str, val: str) -> None:
    k = key.strip()
    v = val.strip()
    if not k or not v:
        return
    if k not in store:
        store[k] = v
    elif v not in store[k]:
        if store[k] in v:
            store[k] = v
        else:
            store[k] = store[k] + "\n" + v


def _register_companion_tag_aliases(store: dict[str, str], val: str) -> None:
    m_comp = re.match(r"^\[(?:Companion\s+([^\]]+)|([^\s\]]+)\s+T\d+)\]", val.strip())
    if m_comp:
        cname = (m_comp.group(1) or m_comp.group(2) or "").strip()
        if cname:
            _merge_display_text(store, cname, val)
            cstem = Path(cname).stem
            if cstem:
                _merge_display_text(store, cstem, val)


def _extract_displays_from_envelope_or_text(text: str, store: dict[str, str]) -> None:
    if not text or not text.strip():
        return
    sec5_m = re.search(
        r"5\.\s+VERIFIED DISPLAY & SUPPLEMENTARY EVIDENCE SLICE:\s*\n(.*?)(?=\n6\.\s+INFERENCE BOUNDARIES|\Z)",
        text,
        flags=re.DOTALL,
    )
    if sec5_m:
        sec5_body = sec5_m.group(1)
        cur_key: str | None = None
        cur_lines: list[str] = []
        for ln in sec5_body.splitlines():
            hdr_m = re.match(r"^  - ([^:\n]{1,90}):\s*(.*)$", ln)
            if hdr_m:
                if cur_key is not None and cur_lines:
                    joined_v = "\n".join(cur_lines).strip()
                    _merge_display_text(store, cur_key, joined_v)
                    _register_companion_tag_aliases(store, joined_v)
                cur_key = hdr_m.group(1).strip()
                cur_lines = [hdr_m.group(2)] if hdr_m.group(2) else []
            elif cur_key is not None:
                cur_lines.append(ln)
        if cur_key is not None and cur_lines:
            joined_v = "\n".join(cur_lines).strip()
            _merge_display_text(store, cur_key, joined_v)
            _register_companion_tag_aliases(store, joined_v)
        return

    cut_m = re.search(r"\n8\.\s+IMMEDIATE NEIGHBORING CONTEXT", text)
    safe_text = text[:cut_m.start()] if cut_m else text
    _register_companion_tag_aliases(store, safe_text)
    tid_m = re.match(r"^\[(T(\d{2,4}))\]", safe_text.strip())
    if tid_m:
        _merge_display_text(store, tid_m.group(1), safe_text)
        _merge_display_text(store, f"Table ({tid_m.group(1)})", safe_text)
        first_body = BLOCK_PREFIX_RE.sub("", safe_text.strip().splitlines()[0]).strip()
        if not DISPLAY_CAPTION_START_RE.match(first_body):
            tnum = int(tid_m.group(2))
            if f"Table {tnum}" not in store:
                _merge_display_text(store, f"Table {tnum}", safe_text)

    lines = safe_text.splitlines()
    idx = 0
    while idx < len(lines):
        s_ln = lines[idx].strip()
        if re.match(r"^\[P\d+\|[^\]]*(?:supplement|supporting\s+information|appendix)[^\]]*\]", s_ln, re.IGNORECASE):
            _merge_display_text(store, "Supplement", s_ln)
        cap_probe = BLOCK_PREFIX_RE.sub("", s_ln).strip()
        cap_m = DISPLAY_CAPTION_START_RE.match(cap_probe)
        if cap_m:
            parts = cap_m.group(1).split(None, 1)
            if len(parts) == 2:
                dkey = _normalize_display_key(parts[0], parts[1])
                chunk = [s_ln]
                j = idx + 1
                while j < len(lines):
                    nxt_ln = lines[j].strip()
                    if not nxt_ln:
                        if j + 1 < len(lines) and ("|" in lines[j + 1] or "\t" in lines[j + 1]):
                            j += 1
                            continue
                        break
                    if DISPLAY_CAPTION_START_RE.match(BLOCK_PREFIX_RE.sub("", nxt_ln).strip()) or nxt_ln.startswith("#"):
                        break
                    if "|" in nxt_ln or "\t" in nxt_ln or nxt_ln.startswith("[T"):
                        chunk.append(nxt_ln)
                        j += 1
                    else:
                        break
                _merge_display_text(store, dkey, "\n".join(chunk))
                idx = j
                continue
        eq_m = re.search(r"\(([A-Z]{0,3}\d{1,3}[a-z]?)\)\s*$", cap_probe)
        if eq_m and len(cap_probe) <= 220 and any(op in cap_probe for op in ("=", "≤", "≥", "<", ">", "≈", "≠", "≡", "∼", "∝", "∈")):
            eq_norm = _normalize_display_id_prefix(eq_m.group(1))
            _merge_display_text(store, f"Equation ({eq_norm})", s_ln)
        idx += 1


def _is_prefixed_supp_display_key(key: str) -> bool:
    return bool(re.match(r"^(?:Table|Figure)\s+[A-Z]+\d", key))


def build_available_displays(
    spine: dict[str, Any] | None = None,
    envelope_meta: dict[str, Any] | None = None,
    source_paths: list[Path] | None = None,
    extra_source_texts: list[str] | None = None,
    envelope_text: str | None = None,
    allow_single_unlabeled_table_fallback: bool = False,
) -> dict[str, str]:
    """Assemble verified display destinations from spine, envelope metadata, and companion/source files."""
    displays: dict[str, str] = {}
    if isinstance(spine, dict) and spine:
        inv = spine.get("display_inventory", {})
        if isinstance(inv, dict):
            for k, v in inv.items():
                vs = str(v)
                _merge_display_text(displays, str(k), vs)
                _register_companion_tag_aliases(displays, vs)
            for k, v in inv.items():
                m_uncap = re.fullmatch(r"Table \((T(\d+))\)", str(k))
                if m_uncap:
                    tid, tnum = m_uncap.group(1), int(m_uncap.group(2))
                    _merge_display_text(displays, tid, str(v))
                    if f"Table {tnum}" not in inv:
                        _merge_display_text(displays, f"Table {tnum}", str(v))
        supp_anchors = spine.get("supplement_evidence_anchors", [])
        if isinstance(supp_anchors, list) and supp_anchors:
            joined_supp = "\n".join(str(x) for x in supp_anchors)
            _merge_display_text(displays, "Supplement", joined_supp)
            for sa in supp_anchors:
                sa_s = str(sa)
                for dm in DISPLAY_REF_RE.finditer(sa_s):
                    dk = _normalize_display_key(dm.group(1), dm.group(2))
                    if _is_prefixed_supp_display_key(dk):
                        _merge_display_text(displays, dk, sa_s)
        ext = spine.get("external_memory", {})
        if isinstance(ext, dict):
            for pf in ext.get("paper_figures", []):
                pf_s = str(pf)
                if UNSUPPORTED_MEMORY_CLAIM_RE.search(pf_s):
                    continue
                fm = re.match(r"^\[([^\]]+)\]\s*(.*)$", pf_s, flags=re.DOTALL)
                if fm:
                    fid = fm.group(1).split(":", 1)[0].strip()
                    if not fid:
                        continue
                    _merge_display_text(displays, fid, pf_s)
                    fnum_m = re.fullmatch(r"(?:Fig(?:ure)?[_\s-]*)?([A-Za-z]{0,3}\d+[A-Za-z]?)", fid, re.IGNORECASE)
                    if fnum_m:
                        _merge_display_text(displays, _normalize_display_key("Figure", fnum_m.group(1)), pf_s)
                    tnum_m = re.fullmatch(r"(?:Tab(?:le)?[_\s-]+)([A-Za-z]{0,3}\d+[A-Za-z]?)", fid, re.IGNORECASE)
                    if tnum_m:
                        _merge_display_text(displays, _normalize_display_key("Table", tnum_m.group(1)), pf_s)

    if isinstance(envelope_meta, dict):
        rel_slices = envelope_meta.get("relevant_display_slices")
        if isinstance(rel_slices, dict):
            for k, v in rel_slices.items():
                vs = str(v)
                _merge_display_text(displays, str(k), vs)
                _register_companion_tag_aliases(displays, vs)

    unlabeled_tabular_texts: list[str] = []
    for sp in (source_paths or []):
        sp_txt = read_source_file_text(sp)
        _merge_display_text(displays, sp.name, sp_txt)
        _merge_display_text(displays, sp.stem, sp_txt)
        stem_m = re.search(r"(table|tab|figure|fig)[_\s-]*((?:[a-z]{1,3}\d+|\d+)[a-z]?)", sp.stem, re.IGNORECASE)
        if stem_m:
            _merge_display_text(displays, _normalize_display_key(stem_m.group(1), stem_m.group(2)), sp_txt)
        if re.search(r"(?:supp|(?<!\w)sm(?!\w)|appendix)", sp.stem, re.IGNORECASE):
            _merge_display_text(displays, "Supplement", sp_txt)
        found_explicit = bool(stem_m)
        suf = sp.suffix.lower()
        if re.search(r"(?:^|\n)5\.\s+VERIFIED DISPLAY & SUPPLEMENTARY EVIDENCE SLICE:", sp_txt) or re.search(
            r"(?:^|\n)2\.\s+LOCKED RESEARCH FRAMING\b", sp_txt
        ):
            _extract_displays_from_envelope_or_text(sp_txt, displays)
            found_explicit = True
        elif suf in {".docx", ".tex", ".md", ".txt"}:
            sp_blocks = load_manuscript_blocks(sp)[0] if suf in {".docx", ".tex"} else extract_from_markdown(sp_txt)[0]
            sp_caps: dict[str, str] = {}
            annotate_manuscript_blocks(sp_blocks, table_captions=sp_caps)
            uncaptioned_sp_tables: list[tuple[str, str]] = []
            for b in sp_blocks:
                if b["is_heading"]:
                    continue
                if b.get("section_role") == "supplement":
                    _merge_display_text(displays, "Supplement", b["text"])
                    found_explicit = True
                if b["kind"] == "table":
                    t_dkey = b.get("display_key") or f"Table ({b['id']})"
                    cap_t = sp_caps.get(b["id"]) or b.get("caption", "")
                    full_t = f"{cap_t}\n{b['text']}".strip()
                    _merge_display_text(displays, t_dkey, full_t)
                    _merge_display_text(displays, b["id"], full_t)
                    if t_dkey != f"Table ({b['id']})":
                        found_explicit = True
                    else:
                        uncaptioned_sp_tables.append((b["id"], full_t))
                else:
                    cm = DISPLAY_CAPTION_START_RE.match(b["text"])
                    if cm:
                        pts = cm.group(1).split(None, 1)
                        if len(pts) == 2:
                            _merge_display_text(displays, _normalize_display_key(pts[0], pts[1]), b["text"])
                            found_explicit = True
            for tid, full_t in uncaptioned_sp_tables:
                if tid[1:].isdigit():
                    fallback_k = f"Table {int(tid[1:])}"
                    if fallback_k not in displays and len(source_paths or []) == 1:
                        _merge_display_text(displays, fallback_k, full_t)
        if not found_explicit and (suf in {".csv", ".tsv"} or _parse_structured_rows([sp_txt])):
            unlabeled_tabular_texts.append(sp_txt)

    if (
        allow_single_unlabeled_table_fallback
        and len(source_paths or []) == 1
        and len(unlabeled_tabular_texts) == 1
        and not any(k.startswith("Table ") and not k.startswith("Table (") for k in displays)
    ):
        _merge_display_text(displays, "Table 1", unlabeled_tabular_texts[0])

    for et in (extra_source_texts or []):
        _extract_displays_from_envelope_or_text(et, displays)
    if envelope_text and not (isinstance(spine, dict) and spine):
        _extract_displays_from_envelope_or_text(envelope_text, displays)

    return displays


def _resolve_omission_destination(display_ref: str, available_displays: dict[str, str]) -> list[tuple[str, str]] | None:
    ref = display_ref.strip()
    if not ref or not available_displays:
        return None

    def _key_rank(k: str) -> tuple[int, str]:
        if re.match(r"^(?:Table|Figure|Equation)\s+(?!\()", k):
            return (0, k)
        if k == "Supplement":
            return (1, k)
        if k.startswith("Table ("):
            return (2, k)
        return (3, k)

    canonical_for_slice: dict[str, str] = {}
    for k in sorted(available_displays.keys(), key=_key_rank):
        v = available_displays[k]
        canonical_for_slice.setdefault(v, k)

    ci_map: dict[str, tuple[str, str]] = {}
    for k in sorted(available_displays.keys(), key=_key_rank):
        v = available_displays[k]
        canon_k = canonical_for_slice[v]
        ci_map.setdefault(k.lower(), (canon_k, v))
        ci_map.setdefault(k.strip("[]").lower(), (canon_k, v))

    explicit_refs = list(DISPLAY_REF_RE.finditer(ref))
    if explicit_refs:
        matched_items: list[tuple[str, str]] = []
        seen_canon: set[str] = set()
        for em in explicit_refs:
            norm_k = _normalize_display_key(em.group(1), em.group(2))
            up_panel_k = re.sub(
                r"(\d)([a-z])(\)?)$",
                lambda m: m.group(1) + m.group(2).upper() + m.group(3),
                norm_k,
            )
            base_k = re.sub(r"(\d)[A-Za-z](\)?)$", r"\1\2", norm_k)
            found_pair: tuple[str, str] | None = None
            for cand_k in (norm_k.lower(), up_panel_k.lower(), base_k.lower()):
                if cand_k in ci_map:
                    found_pair = ci_map[cand_k]
                    break
            if found_pair is None and _is_prefixed_supp_display_key(base_k) and "supplement" in ci_map:
                raw_id = re.sub(r"[A-Za-z]$", "", em.group(2))
                supp_canon, supp_txt = ci_map["supplement"]
                if re.search(rf"\b{re.escape(raw_id)}\b", supp_txt, re.IGNORECASE):
                    found_pair = (supp_canon, supp_txt)
            if found_pair is None:
                return None
            if found_pair[0] not in seen_canon:
                seen_canon.add(found_pair[0])
                matched_items.append(found_pair)
        return matched_items if matched_items else None

    low_ref = ref.lower()
    if low_ref in ci_map:
        return [ci_map[low_ref]]
    stripped_ref = ref.strip("[]").lower()
    if stripped_ref in ci_map:
        return [ci_map[stripped_ref]]

    short_m = re.fullmatch(r"\[?([FT])([A-Za-z]{0,3}\d+[A-Za-z]?)\]?", ref.strip(), re.IGNORECASE)
    if short_m:
        prefix_ch, s_num = short_m.group(1).upper(), short_m.group(2)
        cand = _normalize_display_key("Figure" if prefix_ch == "F" else "Table", s_num).lower()
        if cand in ci_map:
            return [ci_map[cand]]

    if re.fullmatch(
        r"\(?\s*(?:see\s+)?(?:SM|Supplement(?:ary|al)?(?:\s+(?:Materials?|Information|Data|Tables?|Figures?|Appendix))?(?:\s*\(SM\))?"
        r"|Supporting\s+Information|Appendix(?:\s+[A-Z0-9]+)?)\s*\)?",
        ref,
        re.IGNORECASE,
    ):
        supp_items: list[tuple[str, str]] = []
        seen_supp_canon: set[str] = set()
        if "supplement" in ci_map:
            sc_k, sc_v = ci_map["supplement"]
            seen_supp_canon.add(sc_k)
            supp_items.append((sc_k, sc_v))
        for k in sorted(available_displays.keys(), key=_key_rank):
            if _is_prefixed_supp_display_key(k):
                v = available_displays[k]
                ck = canonical_for_slice[v]
                if ck not in seen_supp_canon and not any(v in existing_v for _, existing_v in supp_items):
                    seen_supp_canon.add(ck)
                    supp_items.append((ck, v))
        if not supp_items:
            return None
        if len(supp_items) == 1:
            return supp_items
        return [("Supplement", "\n".join(v for _, v in supp_items))]

    return None


def _extract_omission_entity_tokens(value_or_entity: str) -> list[str]:
    without_cites = _strip_ieee_citation_brackets(value_or_entity)
    without_loc = OMISSION_DISPLAY_LOCATOR_RE.sub(" ", without_cites)
    model_ids = [m.group(0) for m in MODEL_SIZE_TOKEN_RE.finditer(without_loc)]
    masked = MODEL_SIZE_TOKEN_RE.sub(" ", without_loc)
    words: list[str] = list(model_ids)
    for cm in COMPOUND_ANALYTICAL_ENTITY_RE.finditer(masked):
        norm_comp = re.sub(r"\s+", " ", cm.group(0).strip())
        if norm_comp not in words:
            words.append(norm_comp)
    masked = COMPOUND_ANALYTICAL_ENTITY_RE.sub(" ", masked)
    without_nums = NUMERIC_TOKEN_RE.sub(" ", masked)
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9._-]*", without_nums):
        tok = m.group(0).strip("._-")
        if len(tok) < 2 or not re.search(r"[A-Za-z]{2,}", tok):
            continue
        if tok.lower() in OMISSION_GENERIC_WORDS:
            continue
        if tok not in words:
            words.append(tok)
    return words


def _entity_token_in_text(ent_tok: str, dest_text: str) -> bool:
    comp_m = re.fullmatch(r"([A-Za-z]+)\.?\s*(\d+[A-Za-z]?)", ent_tok.strip())
    if comp_m:
        head, num_part = comp_m.group(1), comp_m.group(2)
        if head.lower() == "exp":
            return bool(
                re.search(
                    rf"(?<!\w)(?:Exp\.?|Experiment)\s*{re.escape(num_part)}(?!\w|\.\d|,\d{{3}}\b|%)",
                    dest_text,
                    re.IGNORECASE,
                )
            )
        if head.lower() == "experiment":
            return bool(
                re.search(
                    rf"(?<!\w)(?:Experiment\s+|Exp\.?\s*){re.escape(num_part)}(?!\w|\.\d|,\d{{3}}\b|%)",
                    dest_text,
                    re.IGNORECASE,
                )
            )
        sep = r"\s*" if head.upper() in {"RQ", "SQ", "H"} else (r"\s+" if " " in ent_tok.strip() else r"\s*")
        flags = 0 if head == "H" else re.IGNORECASE
        return bool(
            re.search(rf"(?<!\w){re.escape(head)}{sep}{re.escape(num_part)}(?!\w|\.\d|,\d{{3}}\b|%)", dest_text, flags)
        )
    if re.search(rf"(?<!\w){re.escape(ent_tok)}(?!\w)", dest_text, re.IGNORECASE):
        return True
    if len(ent_tok) >= 4:
        stem = ent_tok[:-1] if ent_tok.lower().endswith("s") else ent_tok
        if re.search(rf"(?<!\w){re.escape(stem)}s?(?!\w)", dest_text, re.IGNORECASE):
            return True
    return False


def _verify_omission_entry(
    item: Any,
    eff_displays: dict[str, str],
    used_dest_mags: dict[str, Counter[str]] | None = None,
    used_dest_row_mags: dict[tuple[str, int], Counter[str]] | None = None,
) -> tuple[bool, list[dict[str, Any]], dict[str, Any] | None]:
    if isinstance(item, dict):
        if item.get("value_or_entity") is not None:
            val_or_ent = str(item.get("value_or_entity")).strip()
        else:
            parts_ve: list[str] = []
            for k in ("entity", "value", "values", "omitted"):
                v_k = item.get(k)
                if v_k is not None:
                    if isinstance(v_k, list):
                        parts_ve.extend(str(x).strip() for x in v_k if str(x).strip())
                    elif str(v_k).strip():
                        parts_ve.append(str(v_k).strip())
            val_or_ent = " ".join(parts_ve).strip()
        disp_ref = str(item.get("display_ref") or "").strip()
    elif isinstance(item, str):
        val_or_ent = item.strip()
        dm = DISPLAY_REF_RE.search(item)
        disp_ref = dm.group(0) if dm else ""
    else:
        return False, [], {
            "code": "UNVERIFIED_OMISSION_DESTINATION",
            "entry": str(item),
            "detail": "Invalid omission entry structure.",
        }

    resolved_dests = _resolve_omission_destination(disp_ref, eff_displays)
    if not resolved_dests:
        return False, [], {
            "code": "UNVERIFIED_OMISSION_DESTINATION",
            "value_or_entity": val_or_ent,
            "display_ref": disp_ref,
            "detail": f"Omission destination {disp_ref!r} could not be resolved to any supplied display.",
        }

    entry_toks = extract_numeric_tokens(val_or_ent)
    entity_toks = _extract_omission_entity_tokens(val_or_ent)
    if not entry_toks and not entity_toks:
        return False, [], {
            "code": "UNVERIFIED_OMISSION_DESTINATION",
            "value_or_entity": val_or_ent,
            "display_ref": disp_ref,
            "detail": "Omission entry contains neither a verifiable number nor a specific entity token.",
        }

    per_dest_toks: dict[str, list[dict[str, Any]]] = {}
    per_dest_mag_counts: dict[str, Counter[str]] = {}
    per_dest_all_ents: dict[str, bool] = {}
    per_dest_rows: dict[str, list[dict[str, Any]]] = {}
    for dk, dtxt in resolved_dests:
        dtoks = extract_numeric_tokens(dtxt)
        per_dest_toks[dk] = dtoks
        per_dest_mag_counts[dk] = Counter(dt["magnitude"] for dt in dtoks)
        has_num_match = any(
            et["magnitude"] in per_dest_mag_counts[dk]
            or any(_same_zero_family(dm, et["magnitude"]) for dm in per_dest_mag_counts[dk])
            for et in entry_toks
        )
        has_any_ent_match = any(_entity_token_in_text(ent_tok, dtxt) for ent_tok in entity_toks)
        per_dest_all_ents[dk] = (
            True if not entity_toks else all(_entity_token_in_text(ent_tok, dtxt) for ent_tok in entity_toks)
        )
        per_dest_rows[dk] = _parse_structured_rows([dtxt]) if entity_toks else []
        if not (has_num_match or has_any_ent_match):
            return False, [], {
                "code": "UNVERIFIED_OMISSION_DESTINATION",
                "value_or_entity": val_or_ent,
                "display_ref": disp_ref,
                "unmatched_display": dk,
                "detail": f"Cited display {dk!r} in {disp_ref!r} matches neither any omitted value nor any entity in {val_or_ent!r}.",
            }

    dest_text = "\n".join(dtxt for _, dtxt in resolved_dests)
    planned_alloc: dict[str, Counter[str]] = {}
    planned_row_alloc: dict[tuple[str, int], Counter[str]] = {}
    is_entry_mag_qualified = _is_valid_magnitude_qualification(val_or_ent)

    def _slice_sign_and_row_error(
        dk: str, et: dict[str, Any], target_dm: str | None = None
    ) -> tuple[dict[str, Any] | None, list[int] | None]:
        eff_dm = target_dm if target_dm is not None else et["magnitude"]
        dts = [d for d in per_dest_toks[dk] if d["magnitude"] == eff_dm]
        if not dts:
            return {
                "code": "UNVERIFIED_OMISSION_DESTINATION",
                "value_or_entity": val_or_ent,
                "display_ref": disp_ref,
                "missing_values": [et["raw"]],
                "detail": f"Destination {dk!r} does not contain omitted value {et['raw']!r}.",
            }, None
        is_zero_et = _is_zero_magnitude(et["magnitude"])
        et_neg = (not is_zero_et) and (
            et["sign"] == "-" or (et["sign"] is None and et["polarity"] == "negative" and not is_entry_mag_qualified)
        )
        et_pos = (not is_zero_et) and (
            et["sign"] == "+" or (et["sign"] is None and et["polarity"] == "positive" and not is_entry_mag_qualified)
        )
        dest_signs = {d["sign"] for d in dts}
        dest_pols = {
            "negative"
            if (d["sign"] == "-" or d["polarity"] == "negative")
            else ("positive" if (d["sign"] == "+" or d["polarity"] == "positive") else "unsigned_nonneg")
            for d in dts
        }
        if et_neg and "negative" not in dest_pols and "-" not in dest_signs:
            return {
                "code": "UNVERIFIED_OMISSION_DESTINATION",
                "value_or_entity": val_or_ent,
                "display_ref": disp_ref,
                "detail": f"Destination {disp_ref!r} contradicts negative sign/polarity on {et['raw']!r}.",
            }, None
        if et_pos and dest_pols == {"negative"}:
            return {
                "code": "UNVERIFIED_OMISSION_DESTINATION",
                "value_or_entity": val_or_ent,
                "display_ref": disp_ref,
                "detail": f"Destination {disp_ref!r} has negative sign on {et['raw']!r}, contradicting positive sign/polarity.",
            }, None

        dest_rows = per_dest_rows.get(dk) or []
        if dest_rows and entity_toks:
            compound_ent_toks = [etok for etok in entity_toks if COMPOUND_ANALYTICAL_ENTITY_RE.fullmatch(etok)]
            for cetok in compound_ent_toks:
                cetok_rows = [r for r in dest_rows if _entity_token_in_text(cetok, " ".join(r["entities"]))]
                if cetok_rows:
                    cetok_mags = {m for r in cetok_rows for _, m in r["tokens"]}
                    other_cetok_mags = {m for r in dest_rows if r not in cetok_rows for _, m in r["tokens"]}
                    if eff_dm not in cetok_mags and eff_dm in other_cetok_mags:
                        return {
                            "code": "UNVERIFIED_OMISSION_DESTINATION",
                            "value_or_entity": val_or_ent,
                            "display_ref": disp_ref,
                            "detail": f"In {disp_ref!r}, {et['raw']!r} belongs to a different specification/row than {cetok!r}.",
                        }, None
                else:
                    head_m = re.match(r"^([A-Za-z]+)", cetok.strip())
                    if head_m:
                        head_str = head_m.group(1)
                        p_flags = 0 if head_str == "H" else re.IGNORECASE
                        head_pat = (
                            r"(?:Exp\.?|Experiment)"
                            if head_str.lower() in {"exp", "experiment"}
                            else re.escape(head_str)
                        )
                        peer_rows = [
                            r for r in dest_rows
                            if re.search(rf"(?<!\w){head_pat}\s*\d", " ".join(r["entities"]), p_flags)
                        ]
                        if peer_rows:
                            return {
                                "code": "UNVERIFIED_OMISSION_DESTINATION",
                                "value_or_entity": val_or_ent,
                                "display_ref": disp_ref,
                                "detail": f"In {disp_ref!r}, structured rows enumerate peer {head_str} specifications without {cetok!r}.",
                            }, None

            row_entity_vocab = [
                etok
                for etok in entity_toks
                if any(_entity_token_in_text(etok, " ".join(r["entities"])) for r in dest_rows)
            ]
            if row_entity_vocab:
                ent_row_indices = [
                    r_idx
                    for r_idx, r in enumerate(dest_rows)
                    if all(_entity_token_in_text(etok, " ".join(r["entities"])) for etok in row_entity_vocab)
                ]
                if not ent_row_indices:
                    return {
                        "code": "UNVERIFIED_OMISSION_DESTINATION",
                        "value_or_entity": val_or_ent,
                        "display_ref": disp_ref,
                        "detail": f"In {disp_ref!r}, no single row matches all entity qualifiers {row_entity_vocab} for {et['raw']!r}.",
                    }, None
                ent_rows = [dest_rows[r_idx] for r_idx in ent_row_indices]
                ent_row_idx_set = set(ent_row_indices)
                ent_row_mags = {m for r in ent_rows for _, m in r["tokens"]}
                other_row_mags = {
                    m for r_idx, r in enumerate(dest_rows) if r_idx not in ent_row_idx_set for _, m in r["tokens"]
                }
                if eff_dm not in ent_row_mags and eff_dm in other_row_mags:
                    return {
                        "code": "UNVERIFIED_OMISSION_DESTINATION",
                        "value_or_entity": val_or_ent,
                        "display_ref": disp_ref,
                        "detail": f"In {disp_ref!r}, {et['raw']!r} belongs to a different row than {val_or_ent!r}.",
                    }, None
                if eff_dm in ent_row_mags:
                    compat_row_indices: list[int] = []
                    for r_idx in ent_row_indices:
                        r_obj = dest_rows[r_idx]
                        r_toks_m = [(s, p) for s, m, p in r_obj["token_polarities"] if m == eff_dm]
                        if not r_toks_m:
                            continue
                        r_signs = {s for s, _ in r_toks_m}
                        r_pols = {
                            "negative"
                            if (s == "-" or p == "negative")
                            else ("positive" if (s == "+" or p == "positive") else "unsigned_nonneg")
                            for s, p in r_toks_m
                        }
                        if et_neg and "negative" not in r_pols and "-" not in r_signs:
                            continue
                        if et_pos and r_pols == {"negative"}:
                            continue
                        compat_row_indices.append(r_idx)
                    if not compat_row_indices:
                        return {
                            "code": "UNVERIFIED_OMISSION_DESTINATION",
                            "value_or_entity": val_or_ent,
                            "display_ref": disp_ref,
                            "detail": f"In {disp_ref!r}, row for {val_or_ent!r} contradicts sign/polarity on {et['raw']!r}.",
                        }, None
                    return None, compat_row_indices
        return None, None

    if entry_toks:
        if entity_toks and not any(per_dest_all_ents.values()):
            for ent_tok in entity_toks:
                if not _entity_token_in_text(ent_tok, dest_text):
                    return False, [], {
                        "code": "UNVERIFIED_OMISSION_DESTINATION",
                        "value_or_entity": val_or_ent,
                        "display_ref": disp_ref,
                        "missing_entity": ent_tok,
                        "detail": f"Destination {disp_ref!r} does not contain omitted entity {ent_tok!r}.",
                    }
            return False, [], {
                "code": "UNVERIFIED_OMISSION_DESTINATION",
                "value_or_entity": val_or_ent,
                "display_ref": disp_ref,
                "detail": f"No single destination in {disp_ref!r} contains all omitted entity qualifiers {entity_toks}.",
            }
        for et in entry_toks:
            mag_k = et["magnitude"]
            allocated = False
            first_specific_err: dict[str, Any] | None = None
            saw_mag_in_all_ent_slice = False
            saw_valid_slice_or_row = False
            for dk, _ in resolved_dests:
                if not per_dest_all_ents[dk]:
                    continue
                cand_dest_mags = (
                    ([mag_k] if mag_k in per_dest_mag_counts[dk] else [])
                    + sorted(
                        dm
                        for dm in per_dest_mag_counts[dk]
                        if dm != mag_k and _same_zero_family(dm, mag_k)
                    )
                )
                if not cand_dest_mags:
                    continue
                saw_mag_in_all_ent_slice = True
                for dm_k in cand_dest_mags:
                    err, cand_row_idxs = _slice_sign_and_row_error(dk, et, dm_k)
                    if err is not None:
                        if first_specific_err is None:
                            first_specific_err = err
                        continue
                    saw_valid_slice_or_row = True
                    used_in_dk = (
                        (used_dest_mags.get(dk, Counter())[dm_k] if used_dest_mags is not None else 0)
                        + planned_alloc.get(dk, Counter())[dm_k]
                    )
                    avail_in_dk = per_dest_mag_counts[dk][dm_k] - used_in_dk
                    if avail_in_dk <= 0:
                        continue
                    if cand_row_idxs is not None:
                        chosen_row_idx: int | None = None
                        for r_idx in cand_row_idxs:
                            row_cap = sum(1 for _, m in per_dest_rows[dk][r_idx]["tokens"] if m == dm_k)
                            used_row = (
                                (used_dest_row_mags.get((dk, r_idx), Counter())[dm_k] if used_dest_row_mags is not None else 0)
                                + planned_row_alloc.get((dk, r_idx), Counter())[dm_k]
                            )
                            if row_cap - used_row > 0:
                                chosen_row_idx = r_idx
                                break
                        if chosen_row_idx is not None:
                            planned_row_alloc.setdefault((dk, chosen_row_idx), Counter())[dm_k] += 1
                            planned_alloc.setdefault(dk, Counter())[dm_k] += 1
                            allocated = True
                            break
                        continue
                    planned_alloc.setdefault(dk, Counter())[dm_k] += 1
                    allocated = True
                    break
                if allocated:
                    break
            if not allocated:
                if not saw_valid_slice_or_row and first_specific_err is not None:
                    return False, [], first_specific_err
                if saw_mag_in_all_ent_slice:
                    total_cap = 0
                    total_prior = 0
                    for dk, _ in resolved_dests:
                        if not per_dest_all_ents[dk]:
                            continue
                        dk_cands = (
                            ([mag_k] if mag_k in per_dest_mag_counts[dk] else [])
                            + sorted(
                                dm
                                for dm in per_dest_mag_counts[dk]
                                if dm != mag_k and _same_zero_family(dm, mag_k)
                            )
                        )
                        for dm in dk_cands:
                            total_cap += per_dest_mag_counts[dk][dm]
                            if used_dest_mags is not None:
                                total_prior += used_dest_mags.get(dk, Counter())[dm]
                    req_in_entry = sum(
                        1
                        for t in entry_toks
                        if t["magnitude"] == mag_k or _same_zero_family(t["magnitude"], mag_k)
                    )
                    return False, [], {
                        "code": "UNVERIFIED_OMISSION_DESTINATION",
                        "value_or_entity": val_or_ent,
                        "display_ref": disp_ref,
                        "detail": (
                            f"Destination {disp_ref!r} contains {total_cap} occurrence(s) of {mag_k!r}, "
                            f"cannot verify {total_prior + req_in_entry} omitted occurrences for matching row/display."
                        ),
                    }
                return False, [], {
                    "code": "UNVERIFIED_OMISSION_DESTINATION",
                    "value_or_entity": val_or_ent,
                    "display_ref": disp_ref,
                    "missing_values": [et["raw"]],
                    "detail": f"Destination {disp_ref!r} does not contain omitted value(s) {[et['raw']]} alongside matching entity context.",
                }
    else:
        for ent_tok in entity_toks:
            if not _entity_token_in_text(ent_tok, dest_text):
                return False, [], {
                    "code": "UNVERIFIED_OMISSION_DESTINATION",
                    "value_or_entity": val_or_ent,
                    "display_ref": disp_ref,
                    "missing_entity": ent_tok,
                    "detail": f"Destination {disp_ref!r} does not contain omitted entity {ent_tok!r}.",
                }
        if not any(per_dest_all_ents.values()):
            return False, [], {
                "code": "UNVERIFIED_OMISSION_DESTINATION",
                "value_or_entity": val_or_ent,
                "display_ref": disp_ref,
                "detail": f"No single destination in {disp_ref!r} contains all omitted entity qualifiers {entity_toks}.",
            }
        matched_single_dest = False
        for dk, _ in resolved_dests:
            if not per_dest_all_ents[dk]:
                continue
            dest_rows = per_dest_rows.get(dk) or []
            if dest_rows:
                compound_ent_toks = [etok for etok in entity_toks if COMPOUND_ANALYTICAL_ENTITY_RE.fullmatch(etok)]
                row_entity_vocab = [
                    etok
                    for etok in entity_toks
                    if any(_entity_token_in_text(etok, " ".join(r["entities"])) for r in dest_rows)
                ]
                if row_entity_vocab:
                    cand_rows_1d = [
                        r
                        for r in dest_rows
                        if all(_entity_token_in_text(etok, " ".join(r["entities"])) for etok in row_entity_vocab)
                    ]
                    if not cand_rows_1d:
                        continue
                else:
                    cand_rows_1d = list(dest_rows)
                peer_conflict = False
                for cetok in compound_ent_toks:
                    if any(_entity_token_in_text(cetok, " ".join(r["entities"])) for r in dest_rows):
                        continue
                    head_m = re.match(r"^([A-Za-z]+)", cetok.strip())
                    if head_m:
                        head_str = head_m.group(1)
                        p_flags = 0 if head_str == "H" else re.IGNORECASE
                        head_pat = (
                            r"(?:Exp\.?|Experiment)"
                            if head_str.lower() in {"exp", "experiment"}
                            else re.escape(head_str)
                        )
                        peer_rows = [
                            r for r in dest_rows
                            if re.search(rf"(?<!\w){head_pat}\s*\d", " ".join(r["entities"]), p_flags)
                        ]
                        if peer_rows:
                            peer_conflict = True
                            break
                if peer_conflict:
                    continue
            matched_single_dest = True
            break
        if not matched_single_dest:
            return False, [], {
                "code": "UNVERIFIED_OMISSION_DESTINATION",
                "value_or_entity": val_or_ent,
                "display_ref": disp_ref,
                "detail": f"In {disp_ref!r}, no single row/display matches all omitted entity qualifiers {entity_toks}.",
            }

    if used_dest_mags is not None and planned_alloc:
        for dk, cnts in planned_alloc.items():
            used_dest_mags.setdefault(dk, Counter()).update(cnts)
    if used_dest_row_mags is not None and planned_row_alloc:
        for rk_pair, cnts in planned_row_alloc.items():
            used_dest_row_mags.setdefault(rk_pair, Counter()).update(cnts)

    return True, entry_toks, None


def verify_curated_salience(
    after_text: str,
    source_texts: list[str],
    before_text: str | None = None,
    declared_omitted_to_display: list[Any] | None = None,
    downstream_dependencies: list[dict[str, Any]] | None = None,
    cross_section_sync_alerts: list[Any] | None = None,
    available_displays: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Mode 2: entity+sign provenance, Mode R partitioned conservation, and Class B orphan detection."""
    declared_omitted_to_display = declared_omitted_to_display or []
    downstream_dependencies = downstream_dependencies or []
    cross_section_sync_alerts = cross_section_sync_alerts or []

    if not isinstance(after_text, str) or not after_text.strip():
        return {
            "status": "FAIL",
            "mode": "curated_salience",
            "after_token_count": 0,
            "declared_omitted_token_count": 0,
            "undeclared_drops": [],
            "class_b_downstream_sync_checklist": [],
            "findings": [{"code": "EMPTY_CANDIDATE_PROSE", "detail": "Candidate prose must not be empty."}],
        }

    findings: list[dict[str, Any]] = []

    # Build authoritative pool of allowed magnitudes & signs (upstream/display sources take precedence over draft `before_text`)
    sanitized_sources = [
        UNSUPPORTED_MEMORY_CLAIM_RE.sub(
            "",
            STATE_SCOPE_TAG_RE.sub("", FORBIDDEN_STATE_NOTE_RE.sub("", _extract_envelope_authoritative_slice(src))),
        )
        for src in source_texts
    ]
    auth_source_toks: list[dict[str, Any]] = []
    for src in sanitized_sources:
        auth_source_toks.extend(extract_numeric_tokens(src))
    before_toks = extract_numeric_tokens(before_text) if before_text else []

    bootstrap_only_ints = _extract_bootstrap_locks(sanitized_sources)
    allowed_magnitudes = {t["magnitude"] for t in auth_source_toks} | {t["magnitude"] for t in before_toks}
    for _m in list(allowed_magnitudes):
        _z_alias = _zero_plain_alias(_m)
        if _z_alias is not None:
            allowed_magnitudes.add(_z_alias)
    signs_by_mag: dict[str, set[str | None]] = {}
    eff_polarities_by_mag: dict[str, set[str]] = {}

    def _eff_source_polarity(tok: dict[str, Any]) -> str:
        if tok["sign"] == "-" or tok["polarity"] == "negative":
            return "negative"
        if tok["sign"] == "+" or tok["polarity"] == "positive":
            return "positive"
        return "unsigned_nonneg"

    for t in auth_source_toks:
        signs_by_mag.setdefault(t["magnitude"], set()).add(t["sign"])
        eff_polarities_by_mag.setdefault(t["magnitude"], set()).add(_eff_source_polarity(t))
    auth_magnitudes = set(signs_by_mag.keys())
    for t in before_toks:
        if t["magnitude"] not in auth_magnitudes:
            signs_by_mag.setdefault(t["magnitude"], set()).add(t["sign"])
            eff_polarities_by_mag.setdefault(t["magnitude"], set()).add(_eff_source_polarity(t))

    after_toks = extract_numeric_tokens(after_text)

    # Check A1: 100% numeric provenance (including stated CI/CrI/HDI/PI coverage levels)
    allowed_ci_levels = {
        f"{_canonical_magnitude(m.group(1))}%"
        for src in [*sanitized_sources, before_text or ""]
        for m in CI_LEVEL_RE.finditer(src)
    }
    after_ci_levels = {f"{_canonical_magnitude(m.group(1))}%" for m in CI_LEVEL_RE.finditer(after_text)}
    unverified_ci: list[str] = []
    if after_ci_levels:
        if allowed_ci_levels:
            unverified_ci = sorted(after_ci_levels - allowed_ci_levels)
        elif re.search(
            r"\b(?:lo|hi|ll|ul|lcl|ucl|lower|upper|bounds?|intervals?|limits?|cis?|cris?|hdis?|pis?)\b",
            " ".join(sanitized_sources),
            re.IGNORECASE,
        ):
            unverified_ci = sorted(after_ci_levels - {"95%"})
        else:
            unverified_ci = sorted(after_ci_levels)
    unverified = sorted({t["raw"] for t in after_toks if t["magnitude"] not in allowed_magnitudes} | set(unverified_ci))
    if unverified:
        findings.append({"code": "UNVERIFIED_NUMBER_IN_PROSE", "tokens": unverified})

    # Check A2: Generative-run vs. bootstrap resample drift
    for m_gen in GENERATIVE_CONFUSION_RE.finditer(after_text):
        mag = _canonical_magnitude(m_gen.group(1))
        if mag in bootstrap_only_ints:
            findings.append(
                {
                    "code": "POPULATION_INTEGER_DRIFT",
                    "match": m_gen.group(0),
                    "detail": f"{mag} is locked to bootstrap resamples in Methods, not generative/simulation runs",
                }
            )

    # Check A3: Entity + Sign provenance against structured source rows and unambiguous global signs
    structured_rows, table_header_stems, tabular_raw_lines = _analyze_tabular_sources(sanitized_sources)
    has_doc_subtraction_flip = bool(SUBTRACTION_FLIP_CUES.search(" ".join(sanitized_sources) + " " + after_text))

    def _has_local_subtraction_flip(ctx: str, tok_sign: str | None, tok_polarity: str) -> bool:
        if tok_sign == "-" or tok_polarity == "neutral":
            return False
        if SUBTRACTION_FLIP_CUES.search(ctx):
            return True
        return bool(has_doc_subtraction_flip and re.search(r"\b(?:MAE|RMSE|error)\b", ctx, re.IGNORECASE))

    for t in after_toks:
        mag = t["magnitude"]
        if _is_zero_magnitude(mag):
            continue
        known_signs = signs_by_mag.get(mag, set())
        known_eff_pols = eff_polarities_by_mag.get(mag, set())
        is_mag_qualified = _is_valid_magnitude_qualification(t["context"])
        tok_sub_flip = _has_local_subtraction_flip(t["context"], t["sign"], t["polarity"])
        # Unambiguously negative across all source occurrences (no unsigned/positive counterpart)
        if known_eff_pols == {"negative"} and not is_mag_qualified and not tok_sub_flip:
            if (
                t["sign"] == "+"
                or (t["sign"] is None and t["polarity"] == "positive")
                or (known_signs == {"-"} and t["sign"] is None and t["polarity"] != "negative")
            ):
                findings.append(
                    {
                        "code": "ENTITY_SIGN_REVERSAL",
                        "token": t["raw"],
                        "expected_sign": "-",
                        "context": t["context"],
                    }
                )
        elif (known_signs == {"+"} or known_eff_pols == {"positive"}) and not tok_sub_flip:
            if t["sign"] == "-" or (t["sign"] is None and t["polarity"] == "negative" and not is_mag_qualified):
                findings.append(
                    {
                        "code": "ENTITY_SIGN_REVERSAL",
                        "token": t["raw"],
                        "expected_sign": "+",
                        "context": t["context"],
                    }
                )
        elif (
            known_eff_pols
            and known_eff_pols <= {"positive", "unsigned_nonneg"}
            and "-" not in known_signs
            and not tok_sub_flip
        ):
            if t["sign"] == "-":
                findings.append(
                    {
                        "code": "ENTITY_SIGN_REVERSAL",
                        "token": t["raw"],
                        "expected_sign": "+",
                        "context": t["context"],
                    }
                )

    # Sub-clause entity-sign & peer-entity swap check
    if structured_rows:
        rows_by_mag: dict[str, list[dict[str, Any]]] = {}
        all_known_peer_entities: set[str] = set()
        for row in structured_rows:
            for ent in row["entities"]:
                if len(ent) >= 3 or COMPOUND_ANALYTICAL_ENTITY_RE.fullmatch(ent.strip()):
                    all_known_peer_entities.add(ent)
            for sgn, mag, pol in row.get(
                "token_polarities",
                [(s, m, "negative" if s == "-" else ("positive" if s == "+" else "neutral")) for s, m in row["tokens"]],
            ):
                eff_pol = (
                    "negative"
                    if (sgn == "-" or pol == "negative")
                    else ("positive" if (sgn == "+" or pol == "positive") else "unsigned_nonneg")
                )
                rows_by_mag.setdefault(mag, []).append({"entities": row["entities"], "sign": sgn, "eff_pol": eff_pol})

        unstructured_mag_contexts: dict[str, list[tuple[str, str]]] = {}
        for src in sanitized_sources:
            for line in src.splitlines():
                raw_ln = line.strip()
                if not raw_ln or raw_ln in tabular_raw_lines:
                    continue
                stripped_ln = LINE_BLOCK_PREFIX_RE.sub("", raw_ln).strip()
                if (
                    not stripped_ln
                    or "|" in stripped_ln
                    or "\t" in stripped_ln
                    or DISPLAY_CAPTION_START_RE.match(stripped_ln)
                    or _parse_structured_rows([raw_ln])
                ):
                    continue
                for ut in extract_numeric_tokens(stripped_ln):
                    if ut["sign"] is None and re.fullmatch(r"\d", ut["magnitude"]):
                        src_stem = _extract_immediate_count_noun_stem(
                            stripped_ln[ut["end"]:ut["end"] + 45],
                            all_known_peer_entities,
                        )
                        if src_stem is not None and src_stem not in table_header_stems:
                            unstructured_mag_contexts.setdefault(ut["magnitude"], []).append(
                                (stripped_ln, src_stem)
                            )

        cleaned_after = _strip_non_data_tokens(after_text)
        attribution_units = _build_attribution_units(after_text, cleaned_after, after_toks, all_known_peer_entities)
        for unit_text, unit_toks in attribution_units:
            unit_ctx = re.sub(r"\s+", " ", unit_text).strip()[:180]
            for t in unit_toks:
                mag = t["magnitude"]
                cand_rows = rows_by_mag.get(mag, [])
                if _zero_family(mag) is not None:
                    cand_rows = [
                        r
                        for r_mag, r_list in rows_by_mag.items()
                        if r_mag == mag or _same_zero_family(r_mag, mag)
                        for r in r_list
                    ]
                if not cand_rows:
                    continue
                matched_rows = [
                    r for r in cand_rows
                    if any(_entity_token_in_text(ent, unit_text) for ent in r["entities"])
                ]
                if matched_rows:
                    if _is_zero_magnitude(mag):
                        continue
                    req_signs = {r["sign"] for r in matched_rows}
                    req_eff_pols = {r["eff_pol"] for r in matched_rows}
                    is_sub_mag_qualified = _is_valid_magnitude_qualification(unit_text)
                    sub_tok_flip = _has_local_subtraction_flip(unit_text, t["sign"], t["polarity"])
                    if (
                        req_eff_pols == {"negative"}
                        and not is_sub_mag_qualified
                        and not sub_tok_flip
                        and (
                            t["sign"] == "+"
                            or (t["sign"] is None and t["polarity"] == "positive")
                            or (req_signs == {"-"} and t["sign"] is None and t["polarity"] != "negative")
                        )
                    ):
                        findings.append(
                            {
                                "code": "ENTITY_SIGN_REVERSAL",
                                "token": t["raw"],
                                "expected_sign": "-",
                                "context": unit_ctx,
                            }
                        )
                    elif (
                        req_eff_pols <= {"positive", "unsigned_nonneg"}
                        and "-" not in req_signs
                        and not sub_tok_flip
                        and (
                            t["sign"] == "-"
                            or (
                                (req_signs == {"+"} or req_eff_pols == {"positive"})
                                and not is_sub_mag_qualified
                                and t["sign"] is None
                                and t["polarity"] == "negative"
                            )
                        )
                    ):
                        findings.append(
                            {
                                "code": "ENTITY_SIGN_REVERSAL",
                                "token": t["raw"],
                                "expected_sign": "+",
                                "context": unit_ctx,
                            }
                        )
                elif len({tuple(r["entities"]) for r in cand_rows}) == 1:
                    owner_ents = cand_rows[0]["entities"]
                    if (
                        t["sign"] is None
                        and _zero_family(mag) is not None
                        and _has_plain_zero_inequality_prefix(after_text, t["start"])
                    ):
                        continue
                    mentioned_peers = [
                        pe for pe in all_known_peer_entities
                        if pe not in owner_ents
                        and not any(_entity_token_in_text(pe, oe) for oe in owner_ents)
                        and _entity_token_in_text(pe, unit_text)
                    ]
                    owner_mentioned = any(_entity_token_in_text(oe, unit_text) for oe in owner_ents)
                    if not mentioned_peers or owner_mentioned:
                        continue
                    if (
                        t["sign"] is None
                        and re.fullmatch(r"\d", mag)
                        and mag in unstructured_mag_contexts
                        and not _peer_directly_predicates_token(after_text, t, mentioned_peers)
                        and _in_methodological_modifier_frame(after_text, t["start"], mentioned_peers)
                        and _matches_unstructured_constant_noun(
                            after_text[t["end"]:t["end"] + 45],
                            unstructured_mag_contexts[mag],
                            owner_ents,
                            all_known_peer_entities,
                            table_header_stems,
                        )
                    ):
                        continue
                    findings.append(
                        {
                            "code": "CROSS_ENTITY_NUMBER_SWAP",
                            "token": t["raw"],
                            "owner_entities": owner_ents,
                            "attributed_to": mentioned_peers,
                            "context": unit_ctx,
                        }
                    )

    # Deduplicate any overlapping global vs sub-clause ENTITY_SIGN_REVERSAL on the same token
    deduped_findings: list[dict[str, Any]] = []
    seen_reversals: set[tuple[str, str]] = set()
    for f in findings:
        if f["code"] == "ENTITY_SIGN_REVERSAL":
            key = (str(f.get("token", "")), str(f.get("expected_sign", "")))
            if key in seen_reversals:
                continue
            seen_reversals.add(key)
        deduped_findings.append(f)
    findings = deduped_findings

    # Check B: Destination verification for declared_omitted_to_display + Mode R Partitioned Conservation
    if available_displays is not None:
        eff_displays = available_displays
    else:
        eff_displays = {}
        for src in sanitized_sources:
            _extract_displays_from_envelope_or_text(src, eff_displays)
        if not eff_displays and sanitized_sources and _parse_structured_rows(sanitized_sources):
            eff_displays["Table 1"] = "\n".join(sanitized_sources)

    verified_omitted_toks: list[dict[str, Any]] = []
    used_dest_mags: dict[str, Counter[str]] = {}
    used_dest_row_mags: dict[tuple[str, int], Counter[str]] = {}
    for om_item in declared_omitted_to_display:
        ok_om, item_toks, om_err = _verify_omission_entry(
            om_item,
            eff_displays,
            used_dest_mags=used_dest_mags,
            used_dest_row_mags=used_dest_row_mags,
        )
        if ok_om:
            verified_omitted_toks.extend(item_toks)
        elif om_err is not None:
            findings.append(om_err)

    undeclared_drops: list[str] = []
    omitted_strings = _collect_omitted_strings(declared_omitted_to_display)

    if before_text is not None:
        before_mags = Counter(t["magnitude"] for t in before_toks)
        accounted_mags = Counter(t["magnitude"] for t in after_toks) + Counter(
            t["magnitude"] for t in verified_omitted_toks
        )
        # Exempt only confirmed count-confusion / Methods bootstrap-echo occurrences removed from `before_text`
        confirmed_bootstrap_err_counts = (
            _count_bootstrap_confusion_mags(before_text, bootstrap_only_ints)
            - _count_retained_bootstrap_mags(after_text, bootstrap_only_ints)
        )
        unaccounted = before_mags - accounted_mags
        surplus = accounted_mags - before_mags
        zero_surplus_by_family: Counter[str] = Counter()
        for s_mag, s_cnt in surplus.items():
            z_fam = _zero_family(s_mag)
            if z_fam is not None:
                zero_surplus_by_family[z_fam] += s_cnt
        for mag, count in sorted(unaccounted.items()):
            if confirmed_bootstrap_err_counts[mag] > 0:
                exempt_n = min(count, confirmed_bootstrap_err_counts[mag])
                confirmed_bootstrap_err_counts[mag] -= exempt_n
                count -= exempt_n
                if count <= 0:
                    continue
            z_fam = _zero_family(mag)
            if z_fam is not None and zero_surplus_by_family[z_fam] > 0:
                matched_z = min(count, zero_surplus_by_family[z_fam])
                zero_surplus_by_family[z_fam] -= matched_z
                count -= matched_z
            for _ in range(count):
                undeclared_drops.append(mag)
        if undeclared_drops:
            findings.append(
                {
                    "code": "UNDECLARED_OMITTED_NUMBER",
                    "tokens": undeclared_drops,
                    "detail": "Mode R requires every number removed from `before` to be accounted for in `declared_omitted_to_display`.",
                }
            )

    # Check C: Downstream cross-section orphan detection (Class B sync gate)
    omitted_raw_blob = " ".join(omitted_strings)
    omitted_num_mags = {t["magnitude"] for t in extract_numeric_tokens(omitted_raw_blob)} if omitted_raw_blob else set()
    alerts_raw_blob = json.dumps(cross_section_sync_alerts, ensure_ascii=False)
    alerts_blob = alerts_raw_blob.lower()
    alert_num_mags = {t["magnitude"] for t in extract_numeric_tokens(alerts_raw_blob)} if cross_section_sync_alerts else set()

    downstream_sync_required: list[dict[str, Any]] = []
    for dep in downstream_dependencies:
        item = str(dep.get("item", "")).strip()
        if not item:
            continue
        kind = dep.get("kind", "item")
        item_mag = _canonical_magnitude(item.lstrip("+−-\u2013\u2012"))
        after_has_item = (
            any(t["magnitude"] == item_mag or _same_zero_family(t["magnitude"], item_mag) for t in after_toks)
            if kind == "numeric_value"
            else _entity_token_in_text(item, after_text)
        )
        before_has_item = bool(
            before_text is not None
            and (
                any(t["magnitude"] == item_mag or _same_zero_family(t["magnitude"], item_mag) for t in before_toks)
                if kind == "numeric_value"
                else _entity_token_in_text(item, before_text)
            )
        )
        was_pruned_or_declared = (
            any(om_m == item_mag or _same_zero_family(om_m, item_mag) for om_m in omitted_num_mags)
            if kind == "numeric_value"
            else _entity_token_in_text(item, omitted_raw_blob)
        ) or (before_has_item and not after_has_item)
        if was_pruned_or_declared and not after_has_item:
            locs = dep.get("downstream_locations", [])
            ack = (
                (
                    (
                        any(al_m == item_mag or _same_zero_family(al_m, item_mag) for al_m in alert_num_mags)
                        or bool(
                            re.search(
                                rf"(?<![A-Za-z0-9.$%]){re.escape(item)}(?![A-Za-z0-9.%])",
                                alerts_raw_blob,
                                re.IGNORECASE,
                            )
                        )
                    )
                    if kind == "numeric_value"
                    else _entity_token_in_text(item, alerts_raw_blob)
                )
                or any(
                    bool(loc.get("block_id")) and str(loc["block_id"]).lower() in alerts_blob
                    for loc in locs
                )
            )
            alert_entry = {
                "code": "CLASS_B_SYNC_REQUIRED",
                "pruned_item": item,
                "kind": kind,
                "acknowledged_in_sync_alerts": ack,
                "downstream_locations": locs,
            }
            downstream_sync_required.append(alert_entry)
            if not ack:
                findings.append(
                    {
                        "code": "UNACKNOWLEDGED_DOWNSTREAM_ORPHAN",
                        "pruned_item": item,
                        "downstream_locations": [f"{loc.get('block_id')}:{loc.get('section_role')}" for loc in locs],
                        "detail": "Item pruned from Results is still referenced downstream without a matching `cross_section_sync_alerts` entry.",
                    }
                )

    # Check D: Meta-leakage check
    meta_leaks = [m.group(0) for m in META_LEAKAGE_RE.finditer(after_text)]
    if meta_leaks:
        findings.append({"code": "META_COMMENTARY_LEAKAGE", "matches": meta_leaks})

    status = "PASS"
    if findings:
        status = "FAIL"
    elif downstream_sync_required:
        status = "PASS_WITH_CLASS_B_SYNC_CHECKLIST"

    return {
        "status": status,
        "mode": "curated_salience",
        "after_token_count": len(after_toks),
        "declared_omitted_token_count": len(verified_omitted_toks),
        "undeclared_drops": undeclared_drops,
        "class_b_downstream_sync_checklist": downstream_sync_required,
        "findings": findings,
    }


def extract_authoritative_spine_texts(spine: dict[str, Any]) -> list[str]:
    """Extract verified upstream/display/memory texts from a spine object without neighbor/target contamination."""
    texts: list[str] = []
    for val in spine.get("display_inventory", {}).values():
        texts.append(str(val))
    texts.extend(str(x) for x in spine.get("methods_and_identification_locks", []))
    texts.extend(str(x) for x in spine.get("supplement_evidence_anchors", []))
    framing = spine.get("research_framing_contract", {})
    if isinstance(framing, dict):
        texts.extend(str(x) for x in framing.get("locked_questions_and_goals", []))
        texts.extend(str(x) for x in framing.get("gap_and_motivation", []))
    texts.extend(str(x) for x in spine.get("inference_boundaries_and_nonclaims", []))
    ext = spine.get("external_memory", {})
    if isinstance(ext, dict):
        for x in ext.get("state_locks", []):
            texts.append(STATE_SCOPE_TAG_RE.sub("", FORBIDDEN_STATE_NOTE_RE.sub("", str(x))))
        for k in ("paper_claims", "paper_figures"):
            texts.extend(str(x) for x in ext.get(k, []) if not UNSUPPORTED_MEMORY_CLAIM_RE.search(str(x)))
    return texts


def read_source_file_text(path: Path) -> str:
    """Read authoritative source/companion text, using structured extraction for .docx/.tex and .csv/.tsv."""
    if not path.is_file():
        raise FileNotFoundError(f"Source file not found: {path}")
    suffix = path.suffix.lower()
    if suffix in {".docx", ".tex"}:
        blocks, _, _ = load_manuscript_blocks(path)
        annotate_manuscript_blocks(blocks)
        parts = [
            chunk
            for b in blocks
            if (chunk := f"{b.get('caption', '')}\n{b['text']}".strip())
        ]
        return "\n\n".join(parts)
    if suffix in {".csv", ".tsv"}:
        delim = "," if suffix == ".csv" else "\t"
        raw_text = path.read_text(encoding="utf-8-sig", errors="replace")
        reader = csv.reader(io.StringIO(raw_text), delimiter=delim)
        return "\n".join(
            " | ".join(re.sub(r"\s+", " ", cell).strip() for cell in row)
            for row in reader
            if any(cell.strip() for cell in row)
        )
    return _extract_envelope_authoritative_slice(path.read_text(encoding="utf-8", errors="replace"))


def _load_source_bundle_with_displays(
    source_paths: list[Path],
    spine_path: Path | None,
) -> tuple[list[str], list[dict[str, Any]], dict[str, str]]:
    texts: list[str] = []
    deps: list[dict[str, Any]] = []
    spine_obj: dict[str, Any] = {}
    meta_obj: dict[str, Any] = {}
    env_fallback: str | None = None
    for sp in source_paths:
        texts.append(read_source_file_text(sp))
    if spine_path is not None:
        if not spine_path.is_file():
            raise FileNotFoundError(f"Spine file not found: {spine_path}")
        raw = json.loads(spine_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"Spine file must contain a JSON object: {spine_path}")
        cand_spine = raw.get("spine", raw if "display_inventory" in raw else {})
        cand_meta = raw.get("meta", {})
        if isinstance(cand_meta, dict):
            meta_obj = cand_meta
            if isinstance(cand_meta.get("downstream_dependencies"), list):
                deps.extend(cand_meta["downstream_dependencies"])
            rel_slices = cand_meta.get("relevant_display_slices")
            if isinstance(rel_slices, dict):
                texts.extend(str(v) for v in rel_slices.values())
        if isinstance(cand_spine, dict) and cand_spine:
            spine_obj = cand_spine
            if isinstance(cand_spine.get("downstream_empirical_dependencies"), list):
                deps.extend(cand_spine["downstream_empirical_dependencies"])
            texts.extend(extract_authoritative_spine_texts(cand_spine))
        if not spine_obj and isinstance(raw.get("envelope"), str):
            env_str = raw["envelope"]
            env_fallback = env_str
            texts.append(_extract_envelope_authoritative_slice(env_str))
    if not deps:
        seen_dep_keys: set[tuple[str, str]] = set()
        for cand_env in texts:
            if "7. ABSTRACT, HIGHLIGHTS & DOWNSTREAM DEPENDENCY LOCKS" in cand_env:
                for d_entry in _extract_envelope_downstream_deps(cand_env):
                    dk = (d_entry["kind"], d_entry["item"])
                    if dk not in seen_dep_keys:
                        seen_dep_keys.add(dk)
                        deps.append(d_entry)
    displays = build_available_displays(
        spine=spine_obj,
        envelope_meta=meta_obj,
        source_paths=source_paths,
        envelope_text=env_fallback,
        allow_single_unlabeled_table_fallback=(spine_path is None),
    )
    return texts, deps, displays


def _load_source_bundle(source_paths: list[Path], spine_path: Path | None) -> tuple[list[str], list[dict[str, Any]]]:
    texts, deps, _ = _load_source_bundle_with_displays(source_paths, spine_path)
    return texts, deps


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("strict_preservation", "curated_salience"), default="curated_salience")
    parser.add_argument("--before", type=Path, default=None, help="Original target passage file (required for strict_preservation and Mode R)")
    parser.add_argument("--after", type=Path, default=None, help="Revised prose text file")
    parser.add_argument("--reply-json", type=Path, default=None, help="Structured Agent B JSON reply containing revised_target_prose and declared_omitted_to_display")
    parser.add_argument("--source", type=Path, nargs="*", default=[], help="Authoritative table/CSV/text source files")
    parser.add_argument("--spine", type=Path, default=None, help="Spine or envelope JSON produced by build_context_envelope.py")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report")
    args = parser.parse_args(argv)

    try:
        for sp in args.source:
            if not sp.is_file():
                raise FileNotFoundError(f"Source file not found: {sp}")
        if args.spine is not None and not args.spine.is_file():
            raise FileNotFoundError(f"Spine file not found: {args.spine}")
        if args.before is not None and not args.before.is_file():
            raise FileNotFoundError(f"--before file not found: {args.before}")
        before_text = args.before.read_text(encoding="utf-8") if args.before is not None else None
        declared_omitted: list[Any] = []
        sync_alerts: list[Any] = []
        if args.reply_json is not None:
            if not args.reply_json.is_file():
                raise FileNotFoundError(f"--reply-json file not found: {args.reply_json}")
            reply_obj = json.loads(args.reply_json.read_text(encoding="utf-8"))
            if not isinstance(reply_obj, dict):
                raise ValueError("--reply-json root must be a JSON object")
            raw_prose = reply_obj.get("revised_target_prose")
            if raw_prose is None:
                after_text = ""
            elif isinstance(raw_prose, str):
                after_text = raw_prose
            else:
                raise ValueError("revised_target_prose in --reply-json must be a string")
            raw_omitted = reply_obj.get("declared_omitted_to_display")
            if raw_omitted is None:
                declared_omitted = []
            elif isinstance(raw_omitted, list):
                declared_omitted = list(raw_omitted)
            else:
                raise ValueError("declared_omitted_to_display in --reply-json must be a list or null")
            raw_alerts = reply_obj.get("cross_section_sync_alerts")
            if raw_alerts is None:
                sync_alerts = []
            elif isinstance(raw_alerts, list):
                sync_alerts = list(raw_alerts)
            else:
                raise ValueError("cross_section_sync_alerts in --reply-json must be a list or null")
        elif args.after is not None:
            if not args.after.is_file():
                raise FileNotFoundError(f"--after file not found: {args.after}")
            after_text = args.after.read_text(encoding="utf-8")
        else:
            raise ValueError("Provide either --after <prose.txt> or --reply-json <reply.json>")

        if args.mode == "strict_preservation":
            if before_text is None:
                raise ValueError("--before is required for --mode strict_preservation")
            report = verify_strict_preservation(before_text, after_text)
        else:
            source_texts, deps, avail_displays = _load_source_bundle_with_displays(args.source, args.spine)
            report = verify_curated_salience(
                after_text=after_text,
                source_texts=source_texts,
                before_text=before_text,
                declared_omitted_to_display=declared_omitted,
                downstream_dependencies=deps,
                cross_section_sync_alerts=sync_alerts,
                available_displays=avail_displays,
            )

        if args.as_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"{report['status']} ({report['mode']}): {len(report['findings'])} finding(s)")
            for item in report["findings"]:
                print(f"  - {item['code']}: {json.dumps(item, ensure_ascii=False)}")
        return 0 if report["status"].startswith("PASS") else 1
    except (OSError, ValueError, TypeError, json.JSONDecodeError, BadZipFile, ET.ParseError, KeyError) as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
