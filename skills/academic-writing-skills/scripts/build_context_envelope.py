#!/usr/bin/env python3
"""Deterministic Manuscript Architecture Spine & Scoped Context Envelope builder.

Extracts a compact, structured global context anchor (<= 4,500 estimated tokens by
default, SHA-256 cacheable) from a full manuscript (.docx, .tex, or .md) plus
optional companion files (CSV/TSV tables, SM, Highlights, manuscript_state.json,
and read-only .paper/claims.yml + .paper/figures.yml), so that any single-agent
scoped pass or Agent A -> Agent B delegated paragraph/subsection pass retains
whole-paper architectural invariants and downstream empirical dependency locks.
"""

from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_text_consistency import expand_text_macros  # noqa: E402

TOOL_VERSION = "2.4.0"

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))
try:
    from audit_prose_patterns import split_sentences_unified as _split_sentences_unified
except ImportError:
    _split_sentences_unified = None

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

SKIP_XML_LOCAL_TAGS = {"del", "moveFrom", "instrText", "delText", "rt", "Fallback", "sdtPr", "sdtEndPr"}

HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+.+"
    r"|(?:"
    r"(?:(?:Section|Subsection|Chapter|Part)\s+\d+(?:\.\d+)*\.?(?:\s*[:—–-]\s*|\s+)"
    r"|(?!(?:19|20)\d{2}\.)\d+\.\s+"
    r"|\d+(?:\.\d+)+\.?\s+"
    r"|(?-i:(?:I{1,3}|IV|V|VI{1,3}|IX|X|XI{1,3}|XIV|XV))\.\s+)"
    r"(?-i:[A-Z])[^\n]{1,100})"
    r"|(?:Abstract|Highlights?|Key\s+Points?|Introduction|Background|Study\s+Area(?:\s+and\s+Data)?"
    r"|Data(?:\s+and\s+Measures?)?|Materials?\s+and\s+Methods?|Methods?|Methodology"
    r"|Results?(?:\s+and\s+Discussion)?|Findings?|Discussion(?:\s+and\s+Limitations?)?"
    r"|Limitations?(?:\s+and\s+Future\s+(?:Work|Research))?|Conclusions?(?:\s+and\s+Implications?)?"
    r"|Tables?|Figures?|Figure\s+Captions?"
    r"|Appendix(?:\s+[A-Z0-9]+(?:\.\d+)*)?(?:\s*[:.—–-]\s*(?-i:[A-Z])[^\n]{1,90})?"
    r"|(?:Online\s+|Electronic\s+)?(?:Supplement(?:ary|al)?\s+(?:Materials?|Information|Data|Tables?|Figures?|Texts?|Notes?|Methods?|Results?|Discussions?|Sections?|Appendices|Appendix)|Supporting\s+Information))\s*:?)$",
    re.IGNORECASE,
)

EXCLUDED_BACK_MATTER_RE = re.compile(
    r"^(?:#{1,6}\s+)?(?:\d+(?:\.\d+)*\.?\s+)?"
    r"(?:References?(?:\s+from\s+the\s+Supporting\s+Information)?|Bibliography|Works\s+Cited|Literature\s+Cited"
    r"|Acknowledgements?|Acknowledgments?|Open\s+Research"
    r"|Data\s+Availability(?:\s+Statement)?|Code\s+Availability"
    r"|Author\s+Contributions?|CRediT\s+Authorship.*"
    r"|Competing\s+Interests?|Conflict\s+of\s+Interest.*"
    r"|Declaration\s+of\s+(?:Competing\s+Interests?|Generative\s+AI.*)"
    r"|Funding(?:\s+Sources?)?|Ethics\s+Statement)\s*:?$",
    re.IGNORECASE,
)

RESUMABLE_BACK_SECTION_RE = re.compile(
    r"^(?:#{1,6}\s+)?(?:\d+(?:\.\d+)*\.?\s+)?"
    r"(?:Tables?|Figures?|Figure\s+Captions?"
    r"|Appendix\b(?:\s+[A-Z0-9]+)?.*|Appendices\b.*"
    r"|(?:Online\s+|Electronic\s+)?(?:Supplement(?:ary|al)?\s+(?:Materials?|Information|Data|Tables?|Figures?|Texts?|Notes?|Methods?|Results?|Discussions?|Sections?|Appendices|Appendix)\b.*"
    r"|Supporting\s+Information\b.*))\s*:?$",
    re.IGNORECASE,
)

_FINITE_HEADING_BLOCKER_RE = re.compile(
    r"\b(?:is|are|was|were|have|has|had|do|does|did|confirm|confirms|confirmed|show|shows|showed"
    r"|indicate|indicates|reveal|reveals|denote|denotes|represent|represents|provide|provides"
    r"|contain|contains|summarize|summarizes)\b",
    re.IGNORECASE,
)


_REFERENCE_CITATION_MARKER_RE = re.compile(
    r"\(\s*[12]\d{3}[a-z]?(?:\s*[,;]\s*[12]\d{3}[a-z]?)*\s*\)"
    r"|https?://|\bdoi\s*:|\barxiv\s*:\s*\d|\bpmid\s*:\s*\d|\bet\s+al\."
    r"|\b(?:vol|no|iss|pp)\.\s*\d"
    r"|;\s*\d+\s*(?:\([^()]+\))?\s*:\s*\d"
    r"|,\s*\d+\s*,\s*(?:[ep]?\d{1,6}(?:\s*[–-]\s*\d{1,6})?|e[12]\d{3}[A-Za-z]{2,}\d+)\b",
    re.IGNORECASE,
)

_EXPLICIT_NUMBERED_MAIN_HEADING_RE = re.compile(
    r"^(?!(?:19|20)\d{2}\b)\d+(?:\.\d+)*\.?\s+"
    r"(?:Abstract|Highlights?|Key\s+Points?|Introduction|Background|Motivation"
    r"|Literature\s+Review|Related\s+Work|(?:Theoretical|Conceptual|Analytical)\s+Framework"
    r"|Research\s+Design|Study\s+Area\b|Data\b|Materials?\b|Methods?\b|Methodology\b"
    r"|(?:Experimental|Empirical|Simulation)\s+(?:Setup|Design|Strategy|Framework|Evaluation|Results?|Analysis)\b"
    r"|Model(?:\s+(?:Formulation|Design|Specification|Setup|Architecture|Diagnostics?))?\b"
    r"|(?:Main\s+|Empirical\s+|Primary\s+)?(?:Results?|Findings?)\b"
    r"|(?:General\s+)?Discussion\b|(?:Policy\s+|Practical\s+|Theoretical\s+)?Implications?\b"
    r"|(?:Study\s+|Methodological\s+)?Limitations?\b"
    r"|(?:Summary\s+and\s+)?(?:Conclusions?|Concluding\s+Remarks?)\b|Summary\b)",
    re.IGNORECASE,
)

_DOTLESS_TITLE_CONNECTOR = (
    r"(?:of|in|on|at|to|for|from|with|by|under|over|across|between|among|within|into|via|and|or|the|a|an|vs\.?|versus)"
)
_DOTLESS_TITLE_WORD = r"(?-i:[A-Z])[A-Za-z0-9'\u2019/-]*"
_DOTLESS_NUMBERED_TITLE_HEADING_RE = re.compile(
    rf"^(?:[1-9]|1[0-5])\s+{_DOTLESS_TITLE_WORD}(?:\s+(?:{_DOTLESS_TITLE_CONNECTOR}|{_DOTLESS_TITLE_WORD})){{1,9}}\s*:?$"
)


def _is_explicit_numbered_main_heading(text: str) -> bool:
    s = text.lstrip("#").strip()
    if (
        not s
        or s.endswith((".", ";", "?", "!"))
        or _FINITE_HEADING_BLOCKER_RE.search(s)
        or _REFERENCE_CITATION_MARKER_RE.search(s)
        or re.search(r",\s*(?:19|20)\d{2}\b", s)
    ):
        return False
    if _EXPLICIT_NUMBERED_MAIN_HEADING_RE.match(s) is not None:
        return True
    if _DOTLESS_NUMBERED_TITLE_HEADING_RE.match(s) is not None and not re.match(
        r"^\d+\s+" + EMPIRICAL_COUNT_NOUN_BODY, s, re.IGNORECASE
    ):
        return True
    return False


def _matches_plain_heading_line(text: str) -> bool:
    s = text.strip()
    if not s or len(s) > 105:
        return False
    if s.startswith("#"):
        return HEADING_RE.match(s) is not None or _is_explicit_numbered_main_heading(s)
    if (
        s.rstrip().endswith((".", ";", "?", "!"))
        or _FINITE_HEADING_BLOCKER_RE.search(s)
        or _REFERENCE_CITATION_MARKER_RE.search(s)
    ):
        return False
    return HEADING_RE.match(s) is not None or _is_explicit_numbered_main_heading(s)

RQ_RE = re.compile(
    r"(?:^|\b)(?:RQ|SQ|H|Hypothesis|Research\s+Question|Scientific\s+Question|Proposition)\s*\d*[a-z]?[\.:)\s]"
    r"|\b(?:overarching\s+goal|primary\s+objective|main\s+objective|aim\s+of\s+this\s+(?:study|paper|work)"
    r"|this\s+(?:study|paper)\s+(?:examines|evaluates|investigates|tests|asks|develops|compares|addresses)"
    r"|we\s+(?:ask|test|examine|evaluate|investigate)\s+(?:whether|how|to\s+what\s+extent|two|three|four)"
    r"|specifically,\s+we\s+(?:test|examine|evaluate|ask|compare)"
    r"|(?:our|the)\s+(?:main\s+|primary\s+)?(?:goal|aim|objective|purpose)\s+(?:is|was|of\s+this\s+(?:study|paper|work)\s+(?:is|was))\s+to"
    r"|we\s+(?:therefore\s+|then\s+)?ask\s+(?:the\s+following|two|three|four|five))\b"
    r"|本(?:研究|文)(?:旨在|的?目的|探討|探讨|檢驗|检验|比較|比较|評估|评估)|研究(?:問題|问题)\s*[一二三四五\d]",
    re.IGNORECASE,
)

GAP_RE = re.compile(
    r"\b(?:remains?\s+(?:unclear|untested|unresolved|underexplored|unknown|open)"
    r"|leave[s]?\s+(?:open|untested|unresolved|unclear)"
    r"|little\s+is\s+known|yet\s+to\s+be\s+(?:evaluated|tested|quantified)"
    r"|few\s+studies\s+have|rarely\s+(?:examine|quantify|compare|test)"
    r"|however,\s+(?:prior|existing|few|most|previous|current)"
    r"|gap\s+in\s+(?:existing|prior|the\s+literature|understanding)|lack[s]?\s+(?:direct|empirical|systematic))\b",
    re.IGNORECASE,
)

METHODS_STRUCTURAL_RE = re.compile(
    r"(?:=|±|≤|≥|×|÷|\bEq(?:uation)?s?\.?\s*\(?\d+|\bdefined\s+as\b|\bcalculated\s+as\b|\bcomputed\s+as\b"
    r"|\bsubtract(?:ed|ing|ion)?\b|\bminus\b|\bdifference\s+between\b|\bratio\s+of\b|\bnormaliz(?:ed|ation)\b|\bz-score\b"
    r"|\bbaseline\b|\bbenchmark\b|\bzero-change\b|\bcarry-forward\b|\bheld\s+fixed\b|\bidentical\s+across\b"
    r"|\bbootstrap\b|\bresampl(?:e|es|ing)\b|\brepetition[s]?\b|\breplicate[s]?\b|\bseed[s]?\b|\bensemble\b|\brun[s]?\b"
    r"|\bconfidence\s+interval[s]?\b|\b95%\s*CI\b|\bcredible\s+interval[s]?\b|\buncertaint(?:y|ies)\b"
    r"|\bbundl(?:e|ed|es|ing)\b|\bsimultaneously\b|\bcondition[s]?\b|\bscenario[s]?\b|\bprompt\s+length\b|\btoken[s]?\b"
    r"|\bscale\s+(?:from|of|ranging)\b|\b[01]\s*[–-]\s*[4579]\b|\bthreshold[s]?\b|\bcutoff[s]?\b"
    r"|\bN\s*=\s*[\d,]+|\bn\s*=\s*[\d,]+|\binconclusive\b|\bequivalence\b|\bcannot\s+isolate\b"
    r"|\b(?:higher|larger|positive|negative|lower|smaller)\s+(?:values?|scores?)\s+(?:mean|indicate|denote|represent)s?\b"
    r"|定義為|定义为|計算為|计算为|減去|减去|除以|[正負负]值|數值越|数值越|值越[大小高低]|越[大小高低][，,]?\s*(?:表示|代表)|標準化|标准化"
    r"|信賴區間|信赖区间|置信区间|門檻|门槛|閾值|阈值|不確定性|不确定性|重複\s*\d+\s*次)",
    re.IGNORECASE,
)

NONCLAIM_RE = re.compile(
    r"\b(?:does\s+not\s+(?:establish|identify|measure|imply|predict|validate|justify|prove|isolate|capture|replace)"
    r"|do\s+not\s+(?:establish|identify|measure|imply|predict|validate|justify|prove|isolate|capture|replace)"
    r"|cannot\s+(?:isolate|replace|establish|be\s+interpreted\s+as|distinguish|identify)"
    r"|rather\s+than\s+(?:isolated|causal|clinical|actual|verified|forecasting|predicting)"
    r"|not\s+(?:future\s+prediction|clinical|diagnostic|actual\s+adoption|verified|equivalence)"
    r"|stated\s+[a-z\s]{1,25}\s+intention[s]?|retrospective\s+(?:self-report\s+)?agreement"
    r"|bounded\s+by|limit[s]?\s+(?:what\s+can\s+be\s+inferred|inference|generalizability))\b"
    r"|\b(?:cannot|should\s+not|could\s+not)\s+be\s+(?:attributed|generali[sz]ed|extended|extrapolated|taken)\b"
    r"|[不無无][能法宜應应](?:直接)?(?:推論|推论|推及|推廣|推广|歸因|归因|視為|视为|證明|证明|區分|区分|判斷|判断|代表|外推|解釋為|解释为)"
    r"|不能(?:全部|完全|直接|單獨|单独)|(?:研究|主要)限制",
    re.IGNORECASE,
)

ACRONYM_DEF_RE = re.compile(r"\b([A-Z][A-Za-z0-9/-]+(?:\s+[A-Za-z0-9/-]+){1,6})\s*\(([A-Z][A-Z0-9-]{1,9})\)")

DISPLAY_ID_TOKEN = r"(?:(?-i:[A-Z]+)\d+|[A-Za-z]{1,3}\d+|\d+)[A-Za-z]?"

DISPLAY_CAPTION_START_RE = re.compile(
    rf"^(?:\*\*|__)?((?:Figure|Fig\.|Table|Tab\.)\s+{DISPLAY_ID_TOKEN})(?:\*\*|__)?\s*[\.:—–-]\s*(.+)$",
    re.IGNORECASE,
)

DISPLAY_REF_RE = re.compile(
    rf"\b(Figure|Figures|Fig\.|Figs\.|Table|Tables|Tab\.|Tabs\.|Equation|Equations|Eq\.|Eqs\.)\s*\(?({DISPLAY_ID_TOKEN})\)?",
    re.IGNORECASE,
)

ABBREV_PATTERNS = (
    r"\bet al\.",
    r"\be\.g\.",
    r"\bi\.e\.",
    r"\bFig\.",
    r"\bFigs\.",
    r"\bEq\.",
    r"\bEqs\.",
    r"\bSec\.",
    r"\bSecs\.",
    r"\bTab\.",
    r"\bDr\.",
    r"\bProf\.",
    r"\bMr\.",
    r"\bMs\.",
    r"\bvs\.",
    r"\bcf\.",
    r"\bca\.",
    r"\bapprox\.",
    r"\bNo\.",
    r"\bp\.",
    r"\bpp\.",
    r"\bU\.S\.",
    r"\bU\.K\.",
)

UNARY_ENDASH_RE = re.compile(r"(?:^|(?<=[\s(\[{<:=,;|/]))\u2013(?=\$?(?:\d|\.\d))")

EMPIRICAL_COUNT_NOUN_BODY = (
    r"(?:respondents?|participants?|households?|homeowners?|renters?|residents?|voters?"
    r"|workers?|employees?|students?|teachers?|farmers?|consumers?|users?|clients?"
    r"|adults?|patients?|subjects?|individuals?|females?|males?|women|men|children|youths?|seniors?"
    r"|controls?|treatments?|subgroups?|subscales?|strata|stratum"
    r"|observations?|samples?|resamples?|runs?|simulations?|draws?|replicates?"
    r"|iterations?|seeds?|tokens?|prompts?|queries|query|responses?|completions?|utterances?"
    r"|documents?|articles?|papers?|abstracts?|sentences?|paragraphs?"
    r"|items?|cases?|events?|buildings?|gauges?|tracts?|cells?|grids?|pixels?|patches?|blocks?"
    r"|parcels?|properties|property|claims?|policies|policy|loans?|contracts?"
    r"|records?|bootstrap|models?|trials?|clusters?|firms?|schools?|sites?"
    r"|counties|county|cities|city|municipalities|municipality|villages?"
    r"|basins?|catchments?|watersheds?|reaches?|stations?|sensors?"
    r"|epochs?|batches|batch|folds?|splits?|scenarios?|trajectories|trajectory|episodes?|agents?|nodes?|edges?)\b"
)

_INT_GROUP_BODY = r"(?:[1-9]\d{0,2}(?:,\d{3})+(?!\d)|\d+)"

ATTACHED_MEASUREMENT_UNIT_BODY = (
    r"(?-i:mg|kg|mcg|ug|μg|ng|pg|g|mL|ml|dL|dl|uL|μL|nL|L|mmol|μmol|umol|nmol|pmol|mol"
    r"|mM|uM|μM|nM|pM|km|cm|mm|um|μm|nm|pm|ms|us|μs|ns|ps|hr|hrs|min|mins|sec|secs"
    r"|(?<!(?:18|19|20)\d0)s|h|m|Hz|kHz|MHz|GHz|THz|mV|kV|V|mA|uA|μA|mW|kW|MW|GW|W"
    r"|kJ|MJ|J|kcal|cal|Pa|hPa|kPa|MPa|GPa|mmHg|mbar|psi|dB|ppm|ppb|ppt"
    r"|GB|MB|KB|TB|GiB|MiB|KiB|bps|kbps|Mbps|Gbps)"
)
ATTACHED_MEASUREMENT_UNIT_LOOKAHEAD = rf"(?={ATTACHED_MEASUREMENT_UNIT_BODY}(?![A-Za-z0-9_]))"

_CI_QUALIFIER_WORDS = (
    r"(?:(?:bias[-–\u2011]corrected\s+and\s+accelerated"
    r"|bootstrap(?:ped)?|non[-–\u2011]?parametric|semi[-–\u2011]?parametric|parametric"
    r"|pooled|meta[-–\u2011]analytic|random[-–\u2011]effects|fixed[-–\u2011]effects|mixed[-–\u2011]effects"
    r"|stratified|weighted|unweighted|inverse[-–\u2011]variance|mantel[-–\u2011]haenszel|hartung[-–\u2011]knapp"
    r"|small[-–\u2011]sample|finite[-–\u2011]sample|large[-–\u2011]sample|delta[-–\u2011]method|equi[-–\u2011]tailed"
    r"|asymptotic|exact|simultaneous|joint|pointwise|marginal|conditional"
    r"|two[-–\u2011](?:sided|tailed)|one[-–\u2011](?:sided|tailed)|equal[-–\u2011]tailed|symmetric"
    r"|profile(?:[-–\u2011]likelihood)?|likelihood[-–\u2011]ratio|fiducial|empirical|percentile|studentized"
    r"|normal(?:[-–\u2011]theory)?|log[-–\u2011]normal|logit|probit|robust|cluster(?:ed|[-–\u2011]robust)?"
    r"|heteroskedasticity[-–\u2011]robust|block(?:[-–\u2011]bootstrap)?|wild(?:[-–\u2011]bootstrap)?"
    r"|jackknife|permutation|posterior|bayesian|frequentist|central"
    r"|highest[-–\u2011](?:posterior[-–\u2011])?density|family[-–\u2011]?wise|multiplicity[-–\u2011]adjusted"
    r"|adjusted|unadjusted|bonferroni(?:[-–\u2011]corrected)?|holm|scheff[eé]|tukey|[sš]id[aá]k|dunnett"
    r"|wald(?:[-–\u2011]type)?|wilson|agresti[-–\u2011]coull|clopper[-–\u2011]pearson|jeffreys|newcombe|cornfield|fieller|bca)\s+){0,3}"
)
_INFO_INTERVAL_MOD_WORDS = (
    r"(?:(?:bias[-–\u2011]corrected\s+and\s+accelerated"
    r"|(?!(?:and|or|but|yet|nor|while|whereas|when|although|though|if|unless|because|since|where)\b)"
    r"[A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f][A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f\u0300-\u036f'\u2019\u2011\u2013-]*)\s+){0,3}"
)

INFORMATIVE_NUMBER_RE = re.compile(
    r"(?<![A-Za-z\u0370-\u03ff\u0300-\u036f0-9.%)\]])"
    rf"(?:[-+−]?\$(?:{_INT_GROUP_BODY}(?:\.\d+)?|\.\d+)[KMBkmb]?"
    rf"|[-+−]?(?:{_INT_GROUP_BODY}\.\d+|\.\d+)(?:[eE][+−-]?\d+)?%?"
    rf"|[-+−]?{_INT_GROUP_BODY}(?:[eE][+−-]?\d+)%?"
    rf"|[-+−]{_INT_GROUP_BODY}%?"
    rf"|[-+−]?{_INT_GROUP_BODY}{ATTACHED_MEASUREMENT_UNIT_LOOKAHEAD}"
    r"|\b\d+%"
    rf"|\b[Nn]\s*=\s*{_INT_GROUP_BODY}"
    r"|\b[1-9]\d{0,2}(?:,\d{3})+(?!\d)"
    r"|\b\d{2,}(?=\s+(?:out\s+)?of\s+(?:(?:the|all|our|their|these|those)\s+)?\d)"
    rf"|\b\d{{2,}}(?=(?:\s+[A-Za-z\u2011\u2013-]+){{0,2}}\s*,?\s*(?:with\s+)?\(?\s*(?:\d{{2}}(?:\.\d+)?%\s*)?{_INFO_INTERVAL_MOD_WORDS}(?:CIs?|CrIs?|HDIs?|PIs?|IQRs?|Ranges?|Intervals?|Bounds?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)\b)"
    r"|\b\d{2,}(?=\s+(?:[A-Za-z-]+\s+){0,2}" + EMPIRICAL_COUNT_NOUN_BODY + r"))"
    rf"(?:{ATTACHED_MEASUREMENT_UNIT_LOOKAHEAD}|(?![A-Za-z0-9]|\.\d))",
    re.IGNORECASE,
)

COMMON_CAP_STOPWORDS = {
    "The", "This", "These", "Those", "That", "In", "On", "At", "To", "For", "From", "With",
    "Under", "Across", "Between", "Within", "Among", "After", "Before", "During", "While",
    "Whereas", "Although", "However", "Moreover", "Furthermore", "Therefore", "Thus",
    "Overall", "Specifically", "First", "Second", "Third", "Finally", "Figure", "Figures",
    "Fig", "Figs", "Table", "Tables", "Section", "Sections", "Equation", "Eq", "Panel",
    "Panels", "Model", "Models", "Wave", "Waves", "Group", "Groups", "Study", "Results",
    "Methods", "Discussion", "Conclusion", "Abstract", "Highlights", "Supplementary",
    "Supporting", "Material", "Materials", "Information", "Appendix", "Mean", "Median",
    "Standard", "Confidence", "Interval", "Intervals", "Error", "Comparison", "Contrasts",
    "Base", "Analysis", "Data", "Survey", "Respondents", "Households", "Participants",
}


def estimate_tokens(text: str) -> int:
    """Conservative UTF-8 byte/3 estimator aligned with strict host packet gates."""
    if not text:
        return 0
    return math.ceil(len(text.encode("utf-8")) / 3.0)


_FALLBACK_SENTENCE_STARTER_WORDS = {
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


def compute_block_sha256(text: str) -> str:
    """Return full UTF-8 SHA-256 hex digest of a block's exact text."""
    return sha256(text.encode("utf-8")).hexdigest()


def compute_content_anchor(text: str) -> str:
    """Return a deterministic 16-hex content anchor from normalized opening text."""
    norm = re.sub(r"\s+", " ", text).strip()
    return sha256(norm[:160].encode("utf-8")).hexdigest()[:16]


def split_sentences(text: str) -> list[str]:
    """Split academic prose into sentences using unified abbreviation-aware rules."""
    if _split_sentences_unified is not None:
        return _split_sentences_unified(text)
    flattened = re.sub(r"\s+", " ", text).strip()
    if not flattened:
        return []
    protected = flattened
    for pattern in (r"\be\.g\.", r"\bi\.e\.", r"\bvs\.", r"\bcf\."):
        protected = re.sub(
            pattern,
            lambda match: match.group(0).replace(".", "<DOT>"),
            protected,
            flags=re.IGNORECASE,
        )
    protected = re.sub(r"\b(?:Dr|Mr|Ms)\.", lambda match: match.group(0).replace(".", "<DOT>"), protected)

    def _protect_st(match: re.Match[str]) -> str:
        nxt = match.group(1)
        if nxt and nxt.casefold() in _FALLBACK_SENTENCE_STARTER_WORDS:
            return match.group(0)
        return "St<DOT>" + match.group(0)[3:]

    protected = re.sub(r"\bSt\.(?=\s+([A-Za-z]+))", _protect_st, protected)
    protected = re.sub(r"\bSt\.(?!\s+[A-Z])", "St<DOT>", protected)
    protected = re.sub(
        r"\b(?:Secs?|Tabs?|Figs?|Eqs?|Ch|Refs?|Vol)\.(?=\s*(?:S?\d|\(|\[|[IVXLCDM]+\b|[A-Z](?![a-z])|[a-z]))",
        lambda match: match.group(0).replace(".", "<DOT>"),
        protected,
    )
    protected = re.sub(r"\bvol\.(?=\s*\d)", lambda match: match.group(0).replace(".", "<DOT>"), protected)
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

    def _protect_et_al(match: re.Match[str]) -> str:
        after = match.group(1)
        if after and after[0].isupper():
            return match.group(0)
        return match.group(0).replace(".", "<DOT>")

    protected = re.sub(r"\bet\s+al\.(?:\s+([A-Za-z]+))?", _protect_et_al, protected, flags=re.IGNORECASE)

    def _protect_country_abbr(match: re.Match[str]) -> str:
        abbr = match.group(1)
        nxt = match.group(2)
        if nxt and nxt[0].isupper() and nxt.casefold() in _FALLBACK_SENTENCE_STARTER_WORDS:
            return abbr[:-1].replace(".", "<DOT>") + "." + match.group(0)[len(abbr):]
        return abbr.replace(".", "<DOT>") + match.group(0)[len(abbr):]

    protected = re.sub(r"\b(U\.(?:S\.(?:A\.)?|K\.))(?:\s+([A-Za-z]+))?", _protect_country_abbr, protected)
    items = [item.strip() for item in re.split(r"(?<=[.!?])\s+", protected) if item.strip()]
    return [item.replace("<DOT>", ".") for item in items]


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


OMML_PROP_LOCAL_TAGS = {
    "rPr", "ctrlPr", "fPr", "sSupPr", "sSubPr", "sSubSupPr", "sPrePr", "radPr",
    "dPr", "naryPr", "funcPr", "eqArrPr", "mPr", "mcPr", "boxPr", "barPr", "accPr",
    "groupChrPr", "limLowPr", "limUppPr", "phantPr", "borderBoxPr", "argPr",
}

OMML_ACCENT_NAMES = {
    "\u0305": "bar",
    "\u0304": "bar",
    "¯": "bar",
    "‾": "bar",
    "\u0302": "hat",
    "^": "hat",
    "ˆ": "hat",
    "\u0303": "tilde",
    "~": "tilde",
    "˜": "tilde",
    "\u0307": "dot",
    "\u0308": "ddot",
    "\u20d7": "vec",
    "→": "vec",
}


def _m_attr(el: ET.Element | None, attr_local: str = "val", default: str = "") -> str:
    if el is None:
        return default
    for k in (f"{{{M_NS}}}{attr_local}", f"{{{W_NS}}}{attr_local}", attr_local):
        if k in el.attrib:
            return el.attrib[k]
    return default


def _omml_bool_prop(pr_el: ET.Element | None, child_local: str) -> bool:
    if pr_el is None:
        return False
    child = pr_el.find(f"./{{{M_NS}}}{child_local}")
    if child is None:
        return False
    raw = _m_attr(child, "val", "1").strip().lower()
    return raw not in {"0", "off", "false"}


def _is_balanced_outer(text: str, open_ch: str = "(", close_ch: str = ")") -> bool:
    if len(text) < 2 or text[0] != open_ch or text[-1] != close_ch:
        return False
    depth = 0
    for idx, ch in enumerate(text):
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0 and idx < len(text) - 1:
                return False
    return depth == 0


def _wrap_frac_operand(text: str) -> str:
    s = text.strip()
    if not s:
        return ""
    if _is_balanced_outer(s) or _is_balanced_outer(s, "[", "]") or _is_balanced_outer(s, "{", "}"):
        return s
    if re.fullmatch(r"[A-Za-z0-9\u0370-\u03ff._^]+(?:\([^()]*\))?", s):
        return s
    return f"({s})"


def _wrap_script_operand(text: str) -> str:
    s = text.strip()
    if not s:
        return ""
    if _is_balanced_outer(s):
        return s
    if re.fullmatch(r"[A-Za-z0-9\u0370-\u03ff.]+", s):
        return s
    return f"({s})"


def _wrap_script_base(text: str) -> str:
    s = text.strip()
    if not s:
        return ""
    if _is_balanced_outer(s) or _is_balanced_outer(s, "[", "]") or _is_balanced_outer(s, "{", "}"):
        return s
    if re.search(r"[\s/+*−-]", s):
        return f"({s})"
    return s


def _serialize_omml(mnode: ET.Element) -> str:
    """Serialize structured Word OMML constructs into unambiguous linear math notation."""

    def render_children(node: ET.Element) -> str:
        parts: list[str] = []
        for ch in node:
            clocal = _local_tag(ch.tag)
            if clocal in SKIP_XML_LOCAL_TAGS or clocal in OMML_PROP_LOCAL_TAGS:
                continue
            parts.append(render_node(ch))
        return "".join(parts)

    def child_str(node: ET.Element, local_name: str) -> str:
        for ch in node:
            if _local_tag(ch.tag) == local_name:
                return render_children(ch).strip()
        return ""

    def render_node(node: ET.Element) -> str:
        local = _local_tag(node.tag)
        if local in SKIP_XML_LOCAL_TAGS or local in OMML_PROP_LOCAL_TAGS:
            return ""
        if node.tag in (f"{{{M_NS}}}t", f"{{{W_NS}}}t"):
            return node.text or ""
        if local in {"tab", "br", "cr"}:
            return " "
        if local == "f":
            num = child_str(node, "num")
            den = child_str(node, "den")
            f_pr = node.find(f"./{{{M_NS}}}fPr")
            f_type = _m_attr(f_pr.find(f"./{{{M_NS}}}type") if f_pr is not None else None, "val", "bar")
            if f_type == "noBar" and num and den:
                return f"binom({num}, {den})"
            if num and den:
                return f"{_wrap_frac_operand(num)}/{_wrap_frac_operand(den)}"
            return num or den
        if local == "sSub":
            base = child_str(node, "e")
            sub = child_str(node, "sub")
            return f"{_wrap_script_base(base)}_{_wrap_script_operand(sub)}" if sub else base
        if local == "sSup":
            base = child_str(node, "e")
            sup = child_str(node, "sup")
            return f"{_wrap_script_base(base)}^{_wrap_script_operand(sup)}" if sup else base
        if local == "sSubSup":
            base = child_str(node, "e")
            sub = child_str(node, "sub")
            sup = child_str(node, "sup")
            out = _wrap_script_base(base) if (sub or sup) else base
            if sub:
                out += f"_{_wrap_script_operand(sub)}"
            if sup:
                out += f"^{_wrap_script_operand(sup)}"
            return out
        if local == "sPre":
            base = child_str(node, "e")
            sub = child_str(node, "sub")
            sup = child_str(node, "sup")
            pref = (f"^{_wrap_script_operand(sup)}" if sup else "") + (f"_{_wrap_script_operand(sub)}" if sub else "")
            return f"{pref}{base}"
        if local == "rad":
            rad_pr = node.find(f"./{{{M_NS}}}radPr")
            deg_hidden = _omml_bool_prop(rad_pr, "degHide")
            deg = "" if deg_hidden else child_str(node, "deg")
            body_e = child_str(node, "e")
            return f"root({deg}, {body_e})" if deg else f"sqrt({body_e})"
        if local == "d":
            d_pr = node.find(f"./{{{M_NS}}}dPr")
            beg_el = d_pr.find(f"./{{{M_NS}}}begChr") if d_pr is not None else None
            end_el = d_pr.find(f"./{{{M_NS}}}endChr") if d_pr is not None else None
            sep_el = d_pr.find(f"./{{{M_NS}}}sepChr") if d_pr is not None else None
            beg = _m_attr(beg_el, "val", "(") if beg_el is not None else "("
            end = _m_attr(end_el, "val", ")") if end_el is not None else ")"
            sep = _m_attr(sep_el, "val", ", ") if sep_el is not None else ", "
            if sep in {",", ";"}:
                sep = sep + " "
            elif sep == "|":
                sep = " | "
            if beg == "{" and end == "":
                end = "}"
            elems = [render_children(ch).strip() for ch in node if _local_tag(ch.tag) == "e"]
            return f"{beg}{sep.join(elems)}{end}"
        if local == "func":
            fname = child_str(node, "fName")
            body_e = child_str(node, "e")
            if not fname:
                return body_e
            if _is_balanced_outer(body_e):
                return f"{fname}{body_e}"
            return f"{fname}({body_e})"
        if local == "nary":
            n_pr = node.find(f"./{{{M_NS}}}naryPr")
            chr_el = n_pr.find(f"./{{{M_NS}}}chr") if n_pr is not None else None
            chr_sym = (_m_attr(chr_el, "val", "∑") if chr_el is not None else "∑") or "∑"
            sub = "" if _omml_bool_prop(n_pr, "subHide") else child_str(node, "sub")
            sup = "" if _omml_bool_prop(n_pr, "supHide") else child_str(node, "sup")
            body_e = child_str(node, "e")
            head = chr_sym
            if sub:
                head += f"_{_wrap_script_operand(sub)}"
            if sup:
                head += f"^{_wrap_script_operand(sup)}"
            return f"{head} {body_e}".strip()
        if local in {"limLow", "limUpp"}:
            body_e = child_str(node, "e")
            lim = child_str(node, "lim")
            op = "_" if local == "limLow" else "^"
            return f"{body_e}{op}{_wrap_script_operand(lim)}" if lim else body_e
        if local == "bar":
            body_e = child_str(node, "e")
            b_pr = node.find(f"./{{{M_NS}}}barPr")
            pos = _m_attr(b_pr.find(f"./{{{M_NS}}}pos") if b_pr is not None else None, "val", "top")
            return f"underline({body_e})" if pos == "bot" else f"bar({body_e})"
        if local == "acc":
            body_e = child_str(node, "e")
            a_pr = node.find(f"./{{{M_NS}}}accPr")
            chr_el = a_pr.find(f"./{{{M_NS}}}chr") if a_pr is not None else None
            chr_val = _m_attr(chr_el, "val", "\u0302") if chr_el is not None else "\u0302"
            acc_fn = OMML_ACCENT_NAMES.get(chr_val, "hat")
            return f"{acc_fn}({body_e})"
        if local == "eqArr":
            eqs = [render_children(ch).strip() for ch in node if _local_tag(ch.tag) == "e"]
            return "; ".join(eq for eq in eqs if eq)
        if local == "m":
            rows: list[str] = []
            for mr in node:
                if _local_tag(mr.tag) == "mr":
                    cells = [render_children(ch).strip() for ch in mr if _local_tag(ch.tag) == "e"]
                    rows.append(", ".join(cells))
            return "[" + "; ".join(rows) + "]"
        if local == "phant":
            p_pr = node.find(f"./{{{M_NS}}}phantPr")
            show_el = p_pr.find(f"./{{{M_NS}}}show") if p_pr is not None else None
            if show_el is not None and _m_attr(show_el, "val", "1").strip().lower() in {"0", "off", "false"}:
                return ""
            return render_children(node)
        return render_children(node)

    return re.sub(r"\s+", " ", render_node(mnode)).strip()


def _extract_ooxml_text(elem: ET.Element, stats: dict[str, int] | None = None) -> str:
    chunks: list[str] = []
    last_was_math = False

    def _last_nonempty_char() -> str:
        for seg in reversed(chunks):
            if seg:
                return seg[-1]
        return ""

    def walk(node: ET.Element) -> None:
        nonlocal last_was_math
        local = _local_tag(node.tag)
        if local in SKIP_XML_LOCAL_TAGS:
            return
        if node.tag == f"{{{M_NS}}}oMath":
            math_str = _serialize_omml(node)
            if math_str:
                if stats is not None:
                    stats["omath_count"] = stats.get("omath_count", 0) + 1
                prev_ch = _last_nonempty_char()
                if (
                    prev_ch
                    and not prev_ch.isspace()
                    and prev_ch not in "([{/$"
                    and (prev_ch.isalnum() or prev_ch in ")]},;:=<>≤≥±")
                    and math_str[0] not in ".,;:!?%)]}"
                ):
                    chunks.append(" ")
                chunks.append(math_str)
                last_was_math = True
            return
        if node.tag == f"{{{W_NS}}}t" and node.text:
            txt = node.text
            if last_was_math:
                prev_ch = _last_nonempty_char()
                if (
                    prev_ch
                    and not prev_ch.isspace()
                    and prev_ch not in "([{/$"
                    and txt[:1]
                    and not txt[:1].isspace()
                    and txt[:1] not in ".,;:!?%)]}-"
                ):
                    chunks.append(" ")
            chunks.append(txt)
            last_was_math = False
            return
        if local in {"tab", "br", "cr"}:
            chunks.append(" ")
            last_was_math = False
        for child in node:
            walk(child)
        if node is not elem and local in {"p", "tc", "tr"}:
            chunks.append(" ")
            last_was_math = False

    walk(elem)
    return re.sub(r"\s+", " ", "".join(chunks)).strip()


def _iter_unwrapped_ooxml_children(container: ET.Element) -> list[ET.Element]:
    """Recursively unwrap sdt/sdtContent/ins/moveTo/customXml wrappers while skipping deleted subtrees."""
    out: list[ET.Element] = []
    for child in container:
        local = _local_tag(child.tag)
        if local in SKIP_XML_LOCAL_TAGS:
            continue
        if local in {"sdt", "sdtContent", "ins", "moveTo", "customXml"}:
            out.extend(_iter_unwrapped_ooxml_children(child))
        else:
            out.append(child)
    return out


def _infer_heading_level_from_text(text: str, default: int = 1) -> int:
    stripped = text.strip()
    if stripped.startswith("#"):
        return min(6, len(stripped) - len(stripped.lstrip("#")))
    m = re.match(
        r"^(?:(?:Online|Electronic)\s+)?(?:(?:Supplement(?:ary|al)?|Supporting)\s+)?(?:(?:Section|Subsection|Chapter|Part|Text|Note)\s+)?S?(\d+(?:\.\d+)*)(?:\.?\s+|\s*[:—–-]\s*|$)",
        stripped,
        re.IGNORECASE,
    )
    if m:
        return min(6, m.group(1).count(".") + 1)
    return default


def _parse_docx_styles(zf: ZipFile) -> dict[str, dict[str, Any]]:
    styles: dict[str, dict[str, Any]] = {}
    if "word/styles.xml" not in zf.namelist():
        return styles
    root = ET.fromstring(zf.read("word/styles.xml"))
    raw_parents: dict[str, str] = {}
    for st in root.findall(f".//{{{W_NS}}}style"):
        sid = st.attrib.get(f"{{{W_NS}}}styleId", "")
        if not sid:
            continue
        nm_el = st.find(f"./{{{W_NS}}}name")
        nm = nm_el.attrib.get(f"{{{W_NS}}}val", sid) if nm_el is not None else sid
        out_el = st.find(f".//{{{W_NS}}}outlineLvl")
        out_val: int | None = None
        if out_el is not None:
            raw_v = out_el.attrib.get(f"{{{W_NS}}}val", "")
            if raw_v.isdigit():
                iv = int(raw_v)
                if 0 <= iv <= 8:
                    out_val = iv
        num_id_val: str | None = None
        ilvl_val: int | None = None
        num_pr_el = st.find(f"./{{{W_NS}}}pPr/{{{W_NS}}}numPr")
        if num_pr_el is not None:
            nid_el = num_pr_el.find(f"./{{{W_NS}}}numId")
            if nid_el is not None:
                raw_nid = nid_el.attrib.get(f"{{{W_NS}}}val", "").strip()
                if raw_nid:
                    num_id_val = raw_nid
            ilv_el = num_pr_el.find(f"./{{{W_NS}}}ilvl")
            if ilv_el is not None:
                raw_ilv = ilv_el.attrib.get(f"{{{W_NS}}}val", "").strip()
                if raw_ilv.isdigit():
                    ilvl_val = int(raw_ilv)
        based_el = st.find(f"./{{{W_NS}}}basedOn")
        if based_el is not None:
            parent_id = based_el.attrib.get(f"{{{W_NS}}}val", "")
            if parent_id:
                raw_parents[sid] = parent_id
        styles[sid] = {
            "name": nm,
            "outline_lvl": out_val,
            "raw_outline_lvl": out_val,
            "outline_explicit": out_val is not None,
            "num_id": num_id_val,
            "raw_num_id": num_id_val,
            "num_id_explicit": num_id_val is not None,
            "ilvl": ilvl_val,
            "raw_ilvl": ilvl_val,
            "ilvl_explicit": ilvl_val is not None,
            "parent_id": raw_parents.get(sid),
        }
    # Resolve single-hop/multi-hop inherited outlineLvl and numPr order-independently
    for sid, info in styles.items():
        seen = {sid}
        cur = raw_parents.get(sid)
        while cur and cur not in seen and cur in styles:
            seen.add(cur)
            parent_info = styles[cur]
            if info["outline_lvl"] is None and parent_info["raw_outline_lvl"] is not None:
                info["outline_lvl"] = parent_info["raw_outline_lvl"]
            if info["num_id"] is None and parent_info["raw_num_id"] is not None:
                info["num_id"] = parent_info["raw_num_id"]
                if info["ilvl"] is None and parent_info["raw_ilvl"] is not None:
                    info["ilvl"] = parent_info["raw_ilvl"]
            cur = raw_parents.get(cur)
    return styles


def _to_roman(val: int) -> str:
    if val <= 0:
        return str(val)
    table = (
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    )
    out: list[str] = []
    rem = val
    for unit, sym in table:
        while rem >= unit:
            out.append(sym)
            rem -= unit
    return "".join(out)


def _to_alpha(val: int) -> str:
    if val <= 0:
        return str(val)
    out: list[str] = []
    rem = val
    while rem > 0:
        rem, mod = divmod(rem - 1, 26)
        out.append(chr(ord("A") + mod))
    return "".join(reversed(out))


def _format_docx_num_value(val: int, num_fmt: str) -> str:
    if num_fmt == "decimal":
        return str(val)
    if num_fmt == "decimalZero":
        return f"{val:02d}"
    if num_fmt == "upperRoman":
        return _to_roman(val)
    if num_fmt == "lowerRoman":
        return _to_roman(val).lower()
    if num_fmt == "upperLetter":
        return _to_alpha(val)
    if num_fmt == "lowerLetter":
        return _to_alpha(val).lower()
    return str(val)


def _parse_docx_lvl_element(lvl_el: ET.Element, default_ilvl: int = 0) -> tuple[int, dict[str, Any]]:
    raw_ilvl = lvl_el.attrib.get(f"{{{W_NS}}}ilvl", str(default_ilvl)).strip()
    ilvl = int(raw_ilvl) if raw_ilvl.isdigit() else default_ilvl
    start_el = lvl_el.find(f"./{{{W_NS}}}start")
    raw_start = start_el.attrib.get(f"{{{W_NS}}}val", "1").strip() if start_el is not None else "1"
    start = int(raw_start) if re.fullmatch(r"\d+", raw_start) else 1
    fmt_el = lvl_el.find(f"./{{{W_NS}}}numFmt")
    num_fmt = fmt_el.attrib.get(f"{{{W_NS}}}val", "decimal").strip() if fmt_el is not None else "decimal"
    txt_el = lvl_el.find(f"./{{{W_NS}}}lvlText")
    lvl_text = txt_el.attrib.get(f"{{{W_NS}}}val", f"%{ilvl + 1}.") if txt_el is not None else f"%{ilvl + 1}."
    pstyle_el = lvl_el.find(f"./{{{W_NS}}}pStyle")
    p_style = pstyle_el.attrib.get(f"{{{W_NS}}}val", "").strip() if pstyle_el is not None else None
    restart_el = lvl_el.find(f"./{{{W_NS}}}lvlRestart")
    lvl_restart: int | None = None
    if restart_el is not None:
        raw_r = restart_el.attrib.get(f"{{{W_NS}}}val", "").strip()
        if raw_r.isdigit():
            lvl_restart = int(raw_r)
    is_lgl_el = lvl_el.find(f"./{{{W_NS}}}isLgl")
    is_lgl = is_lgl_el is not None and is_lgl_el.attrib.get(f"{{{W_NS}}}val", "1").strip().lower() not in {"0", "off", "false"}
    return ilvl, {
        "start": start,
        "num_fmt": num_fmt,
        "lvl_text": lvl_text,
        "p_style": p_style or None,
        "lvl_restart": lvl_restart,
        "is_lgl": is_lgl,
    }


def _parse_docx_numbering(zf: ZipFile, styles: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if "word/numbering.xml" not in zf.namelist():
        return {"abstract_nums": {}, "nums": {}, "style_to_num": {}}
    root = ET.fromstring(zf.read("word/numbering.xml"))
    abstract_nums: dict[str, dict[str, Any]] = {}
    num_style_links: dict[str, str] = {}
    style_links: dict[str, str] = {}
    for ab_el in root.findall(f".//{{{W_NS}}}abstractNum"):
        ab_id = ab_el.attrib.get(f"{{{W_NS}}}abstractNumId", "").strip()
        if not ab_id:
            continue
        levels: dict[int, dict[str, Any]] = {}
        for lvl_el in ab_el.findall(f"./{{{W_NS}}}lvl"):
            ilvl, lvl_info = _parse_docx_lvl_element(lvl_el)
            levels[ilvl] = lvl_info
        link_el = ab_el.find(f"./{{{W_NS}}}numStyleLink")
        if link_el is not None:
            link_sid = link_el.attrib.get(f"{{{W_NS}}}val", "").strip()
            if link_sid:
                num_style_links[ab_id] = link_sid
        slink_el = ab_el.find(f"./{{{W_NS}}}styleLink")
        if slink_el is not None:
            slink_sid = slink_el.attrib.get(f"{{{W_NS}}}val", "").strip()
            if slink_sid and levels:
                style_links[slink_sid] = ab_id
        abstract_nums[ab_id] = {"levels": levels}

    nums: dict[str, dict[str, Any]] = {}
    for num_el in root.findall(f".//{{{W_NS}}}num"):
        num_id = num_el.attrib.get(f"{{{W_NS}}}numId", "").strip()
        if not num_id:
            continue
        ab_ref = num_el.find(f"./{{{W_NS}}}abstractNumId")
        if ab_ref is None:
            continue
        ab_id = ab_ref.attrib.get(f"{{{W_NS}}}val", "").strip()
        if not ab_id:
            continue
        overrides: dict[int, dict[str, Any]] = {}
        for ov_el in num_el.findall(f"./{{{W_NS}}}lvlOverride"):
            raw_ilvl = ov_el.attrib.get(f"{{{W_NS}}}ilvl", "0").strip()
            if not raw_ilvl.isdigit():
                continue
            ov_ilvl = int(raw_ilvl)
            ov_entry: dict[str, Any] = {}
            so_el = ov_el.find(f"./{{{W_NS}}}startOverride")
            if so_el is not None:
                raw_so = so_el.attrib.get(f"{{{W_NS}}}val", "").strip()
                if re.fullmatch(r"\d+", raw_so):
                    ov_entry["start_override"] = int(raw_so)
            ov_lvl_el = ov_el.find(f"./{{{W_NS}}}lvl")
            if ov_lvl_el is not None:
                _, ov_lvl_info = _parse_docx_lvl_element(ov_lvl_el, default_ilvl=ov_ilvl)
                ov_entry["lvl"] = ov_lvl_info
            if ov_entry:
                overrides[ov_ilvl] = ov_entry
        nums[num_id] = {"abstract_num_id": ab_id, "overrides": overrides}

    for ab_id, link_sid in num_style_links.items():
        if abstract_nums.get(ab_id, {}).get("levels"):
            continue
        target_ab_id: str | None = style_links.get(link_sid)
        if target_ab_id is None:
            linked_num_id = (styles.get(link_sid) or {}).get("num_id")
            if linked_num_id and linked_num_id in nums:
                target_ab_id = nums[linked_num_id]["abstract_num_id"]
        if target_ab_id and target_ab_id in abstract_nums and abstract_nums[target_ab_id]["levels"]:
            abstract_nums[ab_id]["levels"] = dict(abstract_nums[target_ab_id]["levels"])

    style_to_num: dict[str, tuple[str, int]] = {}
    ordered_nums = sorted(
        nums.items(),
        key=lambda kv: (0 if not kv[1].get("overrides") else 1, int(kv[0]) if kv[0].isdigit() else 999999, kv[0]),
    )
    for num_id, num_entry in ordered_nums:
        ab_levels = (abstract_nums.get(num_entry["abstract_num_id"]) or {}).get("levels") or {}
        ov_map = num_entry.get("overrides") or {}
        for ilvl_k in sorted(set(ab_levels.keys()) | set(ov_map.keys())):
            ov_lvl = (ov_map.get(ilvl_k) or {}).get("lvl")
            eff_linfo = ov_lvl if ov_lvl is not None else ab_levels.get(ilvl_k)
            if eff_linfo and eff_linfo.get("p_style"):
                style_to_num.setdefault(str(eff_linfo["p_style"]), (num_id, ilvl_k))

    return {"abstract_nums": abstract_nums, "nums": nums, "style_to_num": style_to_num}


def extract_from_docx(raw_bytes: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Parse OOXML paragraphs, custom heading styles, <w:numPr>, <m:oMath>, <w:tbl>, and substantive footnotes."""
    stats: dict[str, int] = {"omath_count": 0, "table_count": 0, "skipped_reference_blocks": 0}
    note_texts: list[str] = []
    with ZipFile(BytesIO(raw_bytes)) as zf:
        styles = _parse_docx_styles(zf)
        numbering = _parse_docx_numbering(zf, styles)
        doc = ET.fromstring(zf.read("word/document.xml"))
        for xml_name, tag_name in (("word/footnotes.xml", "footnote"), ("word/endnotes.xml", "endnote")):
            if xml_name not in zf.namelist():
                continue
            note_root = ET.fromstring(zf.read(xml_name))
            for note_el in note_root.findall(f".//{{{W_NS}}}{tag_name}"):
                if note_el.attrib.get(f"{{{W_NS}}}type") in {"separator", "continuationSeparator", "continuationNotice"}:
                    continue
                ntxt = _extract_ooxml_text(note_el, stats)
                if ntxt and re.search(r"[A-Za-z\u3400-\u9fff]", ntxt):
                    nid = note_el.attrib.get(f"{{{W_NS}}}id", "")
                    note_texts.append(f"[Note {nid}] {ntxt}" if nid else ntxt)

    body = doc.find(f"./{{{W_NS}}}body")
    if body is None:
        return [], stats

    blocks: list[dict[str, Any]] = []
    idx = 0
    in_excluded_back_matter = False
    in_highlights_or_abstract = False
    seen_main_section = False
    in_supplement_section = False
    supp_section_level: int | None = None
    docx_role_stack: list[tuple[int, str]] = []
    num_counters: dict[str, dict[int, int]] = {}
    seen_start_overrides: set[tuple[str, int]] = set()

    def _get_lvl_def(num_id: str, ilvl: int) -> tuple[str | None, dict[str, Any] | None]:
        num_entry = numbering["nums"].get(num_id)
        if num_entry is None:
            return None, None
        ab_id = num_entry["abstract_num_id"]
        ab_entry = numbering["abstract_nums"].get(ab_id, {})
        base_lvl = (ab_entry.get("levels") or {}).get(ilvl)
        ov_entry = (num_entry.get("overrides") or {}).get(ilvl, {})
        eff_lvl = dict(ov_entry["lvl"]) if "lvl" in ov_entry else (dict(base_lvl) if base_lvl is not None else None)
        if eff_lvl is not None and "start_override" in ov_entry:
            eff_lvl["start_override"] = ov_entry["start_override"]
        return ab_id, eff_lvl

    def _find_style_ilvl(num_id: str, style_id: str) -> int | None:
        num_entry = numbering["nums"].get(num_id)
        if num_entry is not None:
            ab_levels = (numbering["abstract_nums"].get(num_entry["abstract_num_id"], {}) or {}).get("levels") or {}
            ov_map = num_entry.get("overrides") or {}
            for cand_ilvl in sorted(set(ab_levels.keys()) | set(ov_map.keys())):
                ov_lvl = (ov_map.get(cand_ilvl) or {}).get("lvl")
                eff_linfo = ov_lvl if ov_lvl is not None else ab_levels.get(cand_ilvl)
                if eff_linfo and eff_linfo.get("p_style") == style_id:
                    return cand_ilvl
        return None

    def _resolve_style_ilvl(num_id: str, style_id: str) -> int:
        found = _find_style_ilvl(num_id, style_id)
        return found if found is not None else 0

    def _step_numbering(num_id: str, ilvl: int, mutate: bool) -> str | None:
        ab_id, lvl_def = _get_lvl_def(num_id, ilvl)
        if ab_id is None or lvl_def is None:
            return None
        if lvl_def.get("num_fmt") in {"bullet", "none"}:
            return None
        state = dict(num_counters.get(ab_id, {}))
        local_seen = set(seen_start_overrides)
        for parent_k in range(ilvl):
            _, p_def = _get_lvl_def(num_id, parent_k)
            p_start = int((p_def or {}).get("start", 1))
            if p_def is not None and "start_override" in p_def and (num_id, parent_k) not in local_seen:
                state[parent_k] = int(p_def["start_override"])
                local_seen.add((num_id, parent_k))
            elif parent_k not in state:
                state[parent_k] = p_start
        if "start_override" in lvl_def and (num_id, ilvl) not in local_seen:
            state[ilvl] = int(lvl_def["start_override"])
            local_seen.add((num_id, ilvl))
        elif ilvl not in state:
            state[ilvl] = int(lvl_def.get("start", 1))
        else:
            state[ilvl] += 1

        for deeper_k in [k for k in list(state.keys()) if k > ilvl]:
            _, d_def = _get_lvl_def(num_id, deeper_k)
            r_spec = (d_def or {}).get("lvl_restart")
            if r_spec == 0:
                continue
            restart_after = (r_spec - 1) if (isinstance(r_spec, int) and r_spec >= 1) else (deeper_k - 1)
            if ilvl <= restart_after:
                del state[deeper_k]

        if mutate:
            num_counters[ab_id] = state
            seen_start_overrides.update(local_seen)

        lvl_text = str(lvl_def.get("lvl_text") or f"%{ilvl + 1}.")
        is_lgl = bool(lvl_def.get("is_lgl"))

        def _sub_placeholder(m: re.Match[str]) -> str:
            ref_idx = int(m.group(1)) - 1
            _, r_def = _get_lvl_def(num_id, ref_idx)
            r_val = state.get(ref_idx, int((r_def or {}).get("start", 1)))
            r_fmt = "decimal" if (is_lgl and ref_idx < ilvl) else str((r_def or {}).get("num_fmt", "decimal"))
            return _format_docx_num_value(r_val, r_fmt)

        rendered = re.sub(r"%([1-9])", _sub_placeholder, lvl_text).strip()
        return rendered or None

    def _peek_numbering(num_id: str, ilvl: int) -> str | None:
        return _step_numbering(num_id, ilvl, mutate=False)

    def _advance_numbering(num_id: str, ilvl: int) -> str | None:
        return _step_numbering(num_id, ilvl, mutate=True)

    def _with_num_prefix(raw_txt: str, num_pref: str | None) -> str:
        if not num_pref:
            return raw_txt
        already_prefixed = bool(
            re.match(
                r"^(?:(?:Section|Chapter|Appendix)\s+(?:\d+(?:\.\d+)*|[A-Z0-9]+)"
                r"|(?!(?:19|20)\d{2}(?:\s|$))\d+(?:\.\d+)+\.?"
                r"|(?!(?:19|20)\d{2}(?:\s|$))\d{1,3}\.?"
                r"|[IVXLCDM]+\.|[A-Z]\.)(?:\s|$)",
                raw_txt.strip(),
            )
        )
        return raw_txt if already_prefixed else f"{num_pref} {raw_txt}"

    for xml_child_pos, child in enumerate(_iter_unwrapped_ooxml_children(body)):
        local = _local_tag(child.tag)
        if local == "p":
            text = _extract_ooxml_text(child, stats)
            if not text:
                continue
            p_pr = child.find(f"./{{{W_NS}}}pPr")
            style_id = "Normal"
            p_out_lvl: int | None = None
            p_num_id: str | None = None
            p_ilvl: int | None = None
            raw_has_p_num_pr = False
            if p_pr is not None:
                st_el = p_pr.find(f"./{{{W_NS}}}pStyle")
                if st_el is not None:
                    style_id = st_el.attrib.get(f"{{{W_NS}}}val", "Normal")
                out_el = p_pr.find(f"./{{{W_NS}}}outlineLvl")
                if out_el is not None:
                    rv = out_el.attrib.get(f"{{{W_NS}}}val", "")
                    if rv.isdigit() and 0 <= int(rv) <= 8:
                        p_out_lvl = int(rv)
                num_pr_el = p_pr.find(f"./{{{W_NS}}}numPr")
                if num_pr_el is not None:
                    raw_has_p_num_pr = True
                    nid_el = num_pr_el.find(f"./{{{W_NS}}}numId")
                    if nid_el is not None:
                        rnid = nid_el.attrib.get(f"{{{W_NS}}}val", "").strip()
                        if rnid:
                            p_num_id = rnid
                    ilv_el = num_pr_el.find(f"./{{{W_NS}}}ilvl")
                    if ilv_el is not None:
                        rilv = ilv_el.attrib.get(f"{{{W_NS}}}val", "").strip()
                        if rilv.isdigit():
                            p_ilvl = int(rilv)

            st_info = styles.get(
                style_id,
                {
                    "name": style_id,
                    "outline_lvl": None,
                    "outline_explicit": False,
                    "num_id": None,
                    "num_id_explicit": False,
                    "ilvl": None,
                    "ilvl_explicit": False,
                    "parent_id": None,
                },
            )
            style_name = str(st_info["name"])
            sname_low = style_name.lower()
            eff_outline = p_out_lvl if p_out_lvl is not None else st_info["outline_lvl"]

            style_to_num_map = numbering.get("style_to_num") or {}
            style_num_binding = style_to_num_map.get(style_id)
            inherited_pstyle_binding: tuple[str, int] | None = None
            if style_num_binding is None and not st_info.get("num_id_explicit"):
                seen_anc = {style_id}
                anc_id = st_info.get("parent_id")
                while anc_id and anc_id not in seen_anc and anc_id in styles:
                    seen_anc.add(anc_id)
                    anc_info = styles[anc_id]
                    if anc_info.get("raw_num_id") is not None:
                        break
                    if anc_id in style_to_num_map:
                        inherited_pstyle_binding = style_to_num_map[anc_id]
                        break
                    anc_id = anc_info.get("parent_id")

            eff_num_id = (
                p_num_id
                if p_num_id is not None
                else (
                    st_info.get("num_id")
                    if st_info.get("num_id_explicit") and st_info.get("num_id") is not None
                    else (
                        style_num_binding[0]
                        if style_num_binding is not None
                        else (
                            st_info.get("num_id")
                            if st_info.get("num_id") is not None
                            else (inherited_pstyle_binding[0] if inherited_pstyle_binding is not None else None)
                        )
                    )
                )
            )
            if eff_num_id == "0":
                eff_num_id = None
            eff_ilvl: int = 0
            is_bullet_num = False
            if eff_num_id is not None:
                if p_ilvl is not None:
                    eff_ilvl = p_ilvl
                elif p_num_id is None and st_info.get("ilvl_explicit") and st_info.get("ilvl") is not None:
                    eff_ilvl = int(st_info["ilvl"])
                elif (bound_ilvl := _find_style_ilvl(eff_num_id, style_id)) is not None:
                    eff_ilvl = bound_ilvl
                elif p_num_id is None and style_num_binding is not None and style_num_binding[0] == eff_num_id:
                    eff_ilvl = style_num_binding[1]
                elif p_num_id is None and st_info.get("ilvl") is not None and st_info.get("num_id") == eff_num_id:
                    eff_ilvl = int(st_info["ilvl"])
                elif p_num_id is None and inherited_pstyle_binding is not None and inherited_pstyle_binding[0] == eff_num_id:
                    eff_ilvl = inherited_pstyle_binding[1]
                else:
                    eff_ilvl = _resolve_style_ilvl(eff_num_id, style_id)
                _, peek_lvl = _get_lvl_def(eff_num_id, eff_ilvl)
                if peek_lvl is not None and peek_lvl.get("num_fmt") in {"bullet", "none"}:
                    is_bullet_num = True

            has_num_pr = (eff_num_id is not None and not is_bullet_num) or (
                raw_has_p_num_pr and p_num_id is None and st_info.get("num_id") != "0"
            )

            peek_num_prefix = _peek_numbering(eff_num_id, eff_ilvl) if (eff_num_id is not None and not is_bullet_num) else None
            candidate_heading_text = _with_num_prefix(text, peek_num_prefix)

            if sname_low in {"bibliography", "references", "reference"}:
                if EXCLUDED_BACK_MATTER_RE.match(text.lstrip("#").strip()) or EXCLUDED_BACK_MATTER_RE.match(
                    candidate_heading_text.lstrip("#").strip()
                ):
                    in_excluded_back_matter = True
                    in_highlights_or_abstract = False
                    in_supplement_section = False
                    supp_section_level = None
                    docx_role_stack.clear()
                stats["skipped_reference_blocks"] += 1
                continue

            is_heading = False
            heading_level = 1
            if sname_low == "title":
                is_heading = True
                heading_level = 0
            elif eff_outline is not None and 0 <= eff_outline <= 5:
                if (
                    idx == 0
                    and eff_outline == 0
                    and len(text) > 45
                    and not HEADING_RE.match(text)
                    and not HEADING_RE.match(candidate_heading_text)
                    and not _is_explicit_numbered_main_heading(text)
                    and not _is_explicit_numbered_main_heading(candidate_heading_text)
                    and not _is_non_title_top_heading(text)
                    and not _is_non_title_top_heading(candidate_heading_text)
                ):
                    # Manuscript title styled as Heading 1 at block 0
                    is_heading = False
                else:
                    is_heading = True
                    heading_level = eff_outline + 1
            elif "heading" in sname_low:
                is_heading = True
                m_lvl = re.search(r"(\d+)", sname_low)
                heading_level = int(m_lvl.group(1)) if m_lvl else 2
            elif (
                len(text) <= 105
                and (_matches_plain_heading_line(text) or EXCLUDED_BACK_MATTER_RE.match(text))
            ) or (
                (in_excluded_back_matter or in_supplement_section or not seen_main_section)
                and not is_bullet_num
                and len(text) <= 85
                and not text.rstrip().endswith((".", ";", "?", "!", ":"))
                and _is_s_prefixed_supplement_heading(text)
                and re.match(
                    r"^(?i:(?:Online|Electronic)\s+)?(?i:(?:Supplement(?:ary|al)?|Supporting)\s+)?(?i:(?:Section|Subsection|Chapter|Part|Text|Note)\s+)?S\d+(?:\.\d+)*(?:(?:\s*[\.:—–-]\s*|\s+)[A-Z][^\n]*)?$",
                    text.strip(),
                )
                and not _FINITE_HEADING_BLOCKER_RE.search(text)
            ):
                is_heading = True
                heading_level = _infer_heading_level_from_text(text, 1)
            elif (
                has_num_pr
                and not in_highlights_or_abstract
                and "abstract" not in sname_low
                and len(text) <= 90
                and not text.endswith((".", ";", "?", "!"))
                and not re.search(
                    r"\b(?:is|are|was|were|have|has|had|can|could|may|might|reduce|reduces|show|shows)\b",
                    text.lower(),
                )
            ):
                is_heading = True
                heading_level = min(6, eff_ilvl + 1)

            resumed_after_back_matter = False
            if is_heading:
                clean_h = text.lstrip("#").strip()
                clean_prefixed_h = candidate_heading_text.lstrip("#").strip()
                if EXCLUDED_BACK_MATTER_RE.match(clean_h) or EXCLUDED_BACK_MATTER_RE.match(clean_prefixed_h):
                    in_excluded_back_matter = True
                    in_highlights_or_abstract = False
                    in_supplement_section = False
                    supp_section_level = None
                    docx_role_stack.clear()
                    stats["skipped_reference_blocks"] += 1
                    continue
                if in_excluded_back_matter:
                    if _is_resumable_back_heading(clean_h) or _is_resumable_back_heading(clean_prefixed_h):
                        in_excluded_back_matter = False
                        resumed_after_back_matter = True
                    else:
                        stats["skipped_reference_blocks"] += 1
                        continue
                in_highlights_or_abstract = bool(
                    re.search(r"\b(?:key\s+points?|highlights?|abstract)\b", clean_prefixed_h, re.IGNORECASE)
                )
            else:
                if in_excluded_back_matter:
                    stats["skipped_reference_blocks"] += 1
                    continue

            resolved_num_prefix: str | None = None
            if eff_num_id is not None and not is_bullet_num:
                resolved_num_prefix = _advance_numbering(eff_num_id, eff_ilvl)

            if is_heading and resolved_num_prefix:
                text = _with_num_prefix(text, resolved_num_prefix)
                if eff_outline is None and sname_low != "title" and "heading" not in sname_low:
                    heading_level = min(6, max(eff_ilvl + 1, _infer_heading_level_from_text(text, eff_ilvl + 1)))
                elif p_out_lvl is None and not st_info.get("outline_explicit") and sname_low != "title":
                    heading_level = min(6, max(heading_level, eff_ilvl + 1))

            if is_heading and heading_level == 0:
                docx_role_stack.clear()
            elif is_heading and heading_level >= 1:
                if resumed_after_back_matter:
                    docx_role_stack.clear()
                while docx_role_stack and docx_role_stack[-1][0] >= heading_level:
                    docx_role_stack.pop()
                docx_parent_role = next(
                    (r for _, r in reversed(docx_role_stack) if r not in {"other", "front_matter"}),
                    "other",
                )
                h_role_probe = classify_section_role(text, docx_parent_role)
                if h_role_probe == "supplement":
                    in_supplement_section = True
                    supp_section_level = (
                        heading_level if supp_section_level is None else min(supp_section_level, heading_level)
                    )
                    docx_role_stack.append((heading_level, h_role_probe))
                elif in_supplement_section and supp_section_level is not None and heading_level > supp_section_level:
                    docx_role_stack.append((heading_level, "supplement"))
                else:
                    in_supplement_section = False
                    supp_section_level = None
                    is_possible_block0_title = (
                        idx == 0
                        and heading_level == 1
                        and not HEADING_RE.match(text)
                        and not _is_explicit_numbered_main_heading(text)
                        and not _is_non_title_top_heading(text)
                        and not re.match(r"^(?:\d+|[IVXLCDM]+)\b", text.strip())
                    )
                    if not is_possible_block0_title:
                        seen_main_section = True
                        docx_role_stack.append((heading_level, h_role_probe))

            p_blk: dict[str, Any] = {
                "id": f"P{idx:03d}",
                "index": idx,
                "kind": "heading" if is_heading else "paragraph",
                "style": style_name,
                "style_id": style_id,
                "is_heading": is_heading,
                "heading_level": heading_level if is_heading else None,
                "xml_child_index": xml_child_pos,
                "text": text,
            }
            if resumed_after_back_matter:
                p_blk["resumed_after_back_matter"] = True
            blocks.append(p_blk)
            idx += 1

        elif local == "tbl":
            if in_excluded_back_matter:
                continue
            rows_out: list[list[str]] = []
            for tr in _iter_unwrapped_ooxml_children(child):
                if _local_tag(tr.tag) != "tr":
                    continue
                cells = [
                    _extract_ooxml_text(tc, stats)
                    for tc in _iter_unwrapped_ooxml_children(tr)
                    if _local_tag(tc.tag) == "tc"
                ]
                if any(cells):
                    rows_out.append(cells)
            if not rows_out:
                continue
            stats["table_count"] += 1
            rendered_rows = [" | ".join(r) for r in rows_out]
            blocks.append(
                {
                    "id": f"T{stats['table_count']:02d}",
                    "index": idx,
                    "kind": "table",
                    "style": "Table",
                    "style_id": "Table",
                    "is_heading": False,
                    "heading_level": None,
                    "rows": rows_out,
                    "text": "\n".join(rendered_rows),
                }
            )
            idx += 1

    if note_texts:
        blocks.append(
            {
                "id": f"P{idx:03d}",
                "index": idx,
                "kind": "heading",
                "style": "Heading 2",
                "style_id": "Heading2",
                "is_heading": True,
                "heading_level": 2,
                "is_synthetic_back_matter": True,
                "text": "Supporting Information: Footnotes",
            }
        )
        idx += 1
        for ntxt in note_texts:
            blocks.append(
                {
                    "id": f"P{idx:03d}",
                    "index": idx,
                    "kind": "paragraph",
                    "style": "Footnote Text",
                    "style_id": "FootnoteText",
                    "is_heading": False,
                    "heading_level": None,
                    "text": ntxt,
                }
            )
            idx += 1

    return blocks, stats


def _expand_latex_inputs(
    path: Path,
    allowed_root: Path,
    seen: set[Path] | None = None,
    depth: int = 0,
    child_digests: dict[str, str] | None = None,
    expansion_budget: list[int] | None = None,
) -> str:
    ancestors = set() if seen is None else set(seen)
    if expansion_budget is None:
        expansion_budget = [64]
    resolved = path.resolve()
    if (
        depth > 5
        or expansion_budget[0] <= 0
        or resolved in ancestors
        or not resolved.is_relative_to(allowed_root)
        or not resolved.is_file()
    ):
        return ""
    expansion_budget[0] -= 1
    next_ancestors = ancestors | {resolved}
    raw_bytes = resolved.read_bytes()
    if depth > 0 and child_digests is not None:
        child_digests[resolved.relative_to(allowed_root).as_posix()] = sha256(raw_bytes).hexdigest()
    raw_text = raw_bytes.decode("utf-8", errors="replace")
    lines = [re.sub(r"(?<!\\)%.*$", "", ln) for ln in raw_text.splitlines()]
    stripped = "\n".join(lines)

    def repl(match: re.Match[str]) -> str:
        rel = match.group(1).strip()
        if not rel or ".." in Path(rel).parts:
            return ""
        cand_res: Path | None = None
        for base_dir in (allowed_root, resolved.parent):
            raw_cand = base_dir / rel
            candidates = (
                (raw_cand, raw_cand.with_name(raw_cand.name + ".tex"))
                if raw_cand.suffix.lower() != ".tex"
                else (raw_cand,)
            )
            for candidate in candidates:
                try:
                    resolved_cand = candidate.resolve()
                except OSError:
                    continue
                if resolved_cand.is_relative_to(allowed_root) and resolved_cand.is_file():
                    cand_res = resolved_cand
                    break
            if cand_res is not None:
                break
        if cand_res is None:
            return ""
        return (
            "\n"
            + _expand_latex_inputs(
                cand_res,
                allowed_root,
                next_ancestors,
                depth + 1,
                child_digests=child_digests,
                expansion_budget=expansion_budget,
            )
            + "\n"
        )

    return re.sub(r"\\(?:input|include)\s*\{([^}]+)\}", repl, stripped)


def _normalize_display_id_prefix(raw_num: str) -> str:
    s = raw_num.strip()
    m = re.match(r"^([A-Za-z]+)(\d+.*)$", s)
    return (m.group(1).upper() + m.group(2)) if m else s


def _find_tex_command_span_ex(text: str, cmd_names: tuple[str, ...]) -> tuple[int, int, str, bool] | None:
    pattern = re.compile(rf"\\(?:{'|'.join(cmd_names)})(\*?)(?:\[[^\]]*\])?\s*\{{", flags=re.DOTALL)
    m = pattern.search(text)
    if not m:
        return None
    is_starred = bool(m.group(1))
    arg_start = m.end()
    depth = 1
    idx = arg_start
    while idx < len(text) and depth > 0:
        ch = text[idx]
        if ch == "\\":
            idx += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return m.start(), idx + 1, text[arg_start:idx], is_starred
        idx += 1
    return None


def _find_tex_command_span(text: str, cmd_names: tuple[str, ...]) -> tuple[int, int, str] | None:
    res = _find_tex_command_span_ex(text, cmd_names)
    return res[:3] if res is not None else None


def _strip_tex_commands(text: str, cmd_names: tuple[str, ...]) -> str:
    cur = text
    for _ in range(32):
        span = _find_tex_command_span(cur, cmd_names)
        if span is None:
            break
        s_idx, e_idx, _ = span
        cur = cur[:s_idx] + " " + cur[e_idx:]
    return cur


def _clean_tex_inline(text: str) -> str:
    cur = _strip_tex_commands(text, ("thanks", "footnote"))
    unwrap_re = re.compile(r"\\(?:textbf|textit|emph|textrm|texttt|text)\{([^{}]*)\}")
    for _ in range(6):
        nxt = unwrap_re.sub(r"\1", cur)
        if nxt == cur:
            break
        cur = nxt
    cur = re.sub(r"\$([^$]+)\$", r"\1", cur)
    cur = cur.replace(r"\\", " ")
    return re.sub(r"\s+", " ", cur).strip()


def _normalize_tex_math_fragment(expr: str) -> str:
    cur = expr
    frac_re = re.compile(r"\\d?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
    for _ in range(6):
        nxt = frac_re.sub(lambda m: f"{_wrap_frac_operand(m.group(1))}/{_wrap_frac_operand(m.group(2))}", cur)
        if nxt == cur:
            break
        cur = nxt
    replacements = (
        (r"\\leq\b|\\le\b", "≤"),
        (r"\\geq\b|\\ge\b", "≥"),
        (r"\\neq\b|\\ne\b", "≠"),
        (r"\\approx\b", "≈"),
        (r"\\equiv\b", "≡"),
        (r"\\sim\b", "∼"),
        (r"\\propto\b", "∝"),
        (r"\\in\b", "∈"),
        (r"\\pm\b", "±"),
        (r"\\times\b", "×"),
        (r"\\cdot\b", "⋅"),
    )
    for pat, sym in replacements:
        cur = re.sub(pat, f" {sym} ", cur)
    return cur


def extract_from_tex(path: Path, raw_text: str | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    child_digests: dict[str, str] = {}
    stats: dict[str, Any] = {
        "omath_count": 0,
        "table_count": 0,
        "skipped_reference_blocks": 0,
        "child_tex_digests": child_digests,
    }
    allowed_root = path.resolve().parent
    body = _expand_latex_inputs(path, allowed_root, child_digests=child_digests) if raw_text is None and path.is_file() else (
        "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in (raw_text or "").splitlines())
    )
    body = expand_text_macros(body)   # "\\speedup faster" must not reach a delegate as " faster"
    abstract_env_re = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", flags=re.DOTALL)

    title_span = _find_tex_command_span(body, ("title",))
    extracted_title = _clean_tex_inline(title_span[2]) if title_span else ""

    preamble = ""
    preamble_abstract = ""
    doc_m = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", body, flags=re.DOTALL)
    if doc_m:
        preamble = body[:doc_m.start()]
        body = doc_m.group(1)
        if not abstract_env_re.search(body):
            pre_abs_m = abstract_env_re.search(preamble)
            if pre_abs_m:
                preamble_abstract = pre_abs_m.group(1).strip()
            else:
                abs_span = _find_tex_command_span(preamble, ("abstract",))
                if abs_span:
                    preamble_abstract = abs_span[2].strip()

    def _parse_thecounter_rhs(rhs: str, active_appendix_sec: str = "") -> tuple[str, bool]:
        expanded = re.sub(r"\{?\\thesection\}?(?![A-Za-z])", active_appendix_sec, rhs.strip())
        expanded = re.sub(r"\{?\\Alph\{section\}\}?", active_appendix_sec or "A", expanded)
        for wrapper in ("textbf", "textrm", "mathrm", "text"):
            expanded = re.sub(rf"\\{wrapper}\{{([^{{}}]*)\}}", r"\1", expanded)
        expanded = expanded.strip().strip("()")
        if not active_appendix_sec:
            expanded = re.sub(r"^[.\s-]+(?=\\arabic\b)", "", expanded)
        alpha_m = re.search(r"^([A-Z]+)[.\s-]*\\arabic\{(?:table|figure|equation)\}$", expanded)
        if alpha_m:
            return alpha_m.group(1), False
        if r"\Alph" in expanded:
            return (active_appendix_sec or "A"), False
        if r"\arabic" in expanded:
            return "", False
        return "", True

    counters_by_kind: dict[str, list[int]] = {"table": [0], "figure": [0], "equation": [0]}
    prefixes_by_kind: dict[str, list[str]] = {"table": [""], "figure": [""], "equation": [""]}
    disabled_by_kind: dict[str, list[bool]] = {"table": [False], "figure": [False], "equation": [False]}
    raw_rhs_by_kind: dict[str, str | None] = {"table": None, "figure": None, "equation": None}

    for pre_m in re.finditer(
        r"\\setcounter\{(?P<sc_name>table|figure|equation)\}\{(?P<sc_val>-?\d+)\}"
        r"|\\(?:numberwithin|counterwithin)\*?\s*\{(?P<nw_name>table|figure|equation)\}\s*\{section\}"
        r"|\\renewcommand\*?\s*\{\\the(?P<rc_name>table|figure|equation)\}\s*\{(?P<rc_rhs>(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}",
        preamble,
    ):
        if pre_m.group("sc_name") is not None:
            counters_by_kind[pre_m.group("sc_name")][0] = int(pre_m.group("sc_val"))
        elif pre_m.group("nw_name") is not None:
            nw_k = pre_m.group("nw_name")
            raw_rhs_by_kind[nw_k] = rf"\thesection.\arabic{{{nw_k}}}"
            pref_nw, dis_nw = _parse_thecounter_rhs(raw_rhs_by_kind[nw_k] or "", "")
            prefixes_by_kind[nw_k][0], disabled_by_kind[nw_k][0] = pref_nw, dis_nw
        elif pre_m.group("rc_name") is not None:
            kind_rc, rhs_rc = pre_m.group("rc_name"), pre_m.group("rc_rhs")
            raw_rhs_by_kind[kind_rc] = rhs_rc
            pref_rc, dis_rc = _parse_thecounter_rhs(rhs_rc, "")
            prefixes_by_kind[kind_rc][0], disabled_by_kind[kind_rc][0] = pref_rc, dis_rc

    body = _strip_tex_commands(body, ("title", "author", "affil", "affiliation", "address", "date", "thanks"))

    # Count display math environments before unwrapping
    math_envs = re.findall(r"\\begin\{(?:equation\*?|align\*?|gather\*?)\}.*?\\end\{(?:equation\*?|align\*?|gather\*?)\}", body, flags=re.DOTALL)
    inline_maths = re.findall(r"\$[^$\n]+\$", body)
    stats["omath_count"] = len(math_envs) + len(inline_maths)

    # Cut explicit bibliography environments
    bib_m = re.search(r"\\(?:begin\{thebibliography\}|bibliography\{|printbibliography\b)", body)
    if bib_m:
        tail = body[bib_m.start():]
        stats["skipped_reference_blocks"] += max(1, len(re.findall(r"\\bibitem\b|\n\s*\n", tail)))
        appendix_m = re.search(
            r"\\appendix\b|\\section\*?\{(?:Appendix|Supplement|Supporting\s+Information|Tables?|Figures?|(?:(?:Section|Text|Note)\s+)?[^\w{}]*S\d+(?:\.\d+)*\b)",
            tail,
            re.IGNORECASE,
        )
        body = body[:bib_m.start()] + ("\n\n" + tail[appendix_m.start():] if appendix_m else "")

    if preamble_abstract:
        body = f"\n\n\\begin{{abstract}}\n{preamble_abstract}\n\\end{{abstract}}\n\n" + body

    # Normalize unescaped LaTeX non-breaking spaces (~)
    body = re.sub(r"(?<!\\)~", " ", body)

    label_map: dict[str, tuple[str, str]] = {}

    # Lift \caption / \caption* and \label out of standalone longtable environments into a synthetic table wrapper
    def _longtable_wrap(m: re.Match[str]) -> str:
        colspec = m.group(1) or ""
        lt_body = m.group(2)
        if "\\caption" not in lt_body and "\\label" not in lt_body:
            return m.group(0)
        extracted_caps: list[str] = []
        cur = lt_body
        for _ in range(8):
            cspan = _find_tex_command_span_ex(cur, ("caption",))
            if cspan is None:
                break
            cs, ce, cinner, c_starred = cspan
            star_tok = "*" if c_starred else ""
            extracted_caps.append(f"\\caption{star_tok}{{{cinner}}}")
            cur = cur[:cs] + " " + cur[ce:]
        extra_labels = [lm.group(0) for lm in re.finditer(r"\\label(?:\[[^\]]*\])*\{[^}]+\}", cur)]
        cur = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]+\}", " ", cur)
        cur = re.sub(r"^\s*\\\\", "", cur)
        cap_block = "\n".join(extracted_caps + extra_labels)
        return f"\\begin{{table}}\n{cap_block}\n\\begin{{tabular}}{colspec}\n{cur}\n\\end{{tabular}}\n\\end{{table}}"

    body = re.sub(
        r"\\begin\{longtable\}(?:\[[^\]]*\])?(\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\})?(.*?)\\end\{longtable\}",
        _longtable_wrap,
        body,
        flags=re.DOTALL,
    )

    # Extract tabular tables as markdown-style pipe blocks
    tables_captured: list[list[list[str]]] = []

    def _tbl_repl(m: re.Match[str]) -> str:
        content = m.group(1)
        rows: list[list[str]] = []
        for raw_row in content.split(r"\\"):
            cleaned_row = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|cline\{[^}]*\})", " ", raw_row)
            for _ in range(4):
                cleaned_row = re.sub(r"\\(?:textbf|textit|emph|textrm|texttt|text)\{([^{}]*)\}", r"\1", cleaned_row)
            cleaned_row = re.sub(r"\$([^$]+)\$", lambda im: _normalize_tex_math_fragment(im.group(1)), cleaned_row).strip()
            if not cleaned_row or not re.search(r"(?<!\\)&", cleaned_row):
                continue
            cells = [
                re.sub(
                    r"\s+",
                    " ",
                    c.replace(r"\%", "%").replace(r"\$", "$").replace(r"\&", "&").replace("---", "—").replace("--", "–"),
                ).strip()
                for c in re.split(r"(?<!\\)&", cleaned_row)
            ]
            if any(cells):
                rows.append(cells)
        if not rows:
            return "\n"
        tables_captured.append(rows)
        return f"\n\n<<LATEX_TABLE_{len(tables_captured) - 1}>>\n\n"

    body = re.sub(
        r"\\begin\{(?:tabular\*?|tabularx|longtable)\}(?:\[[^\]]*\])?(?:\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\})*(.*?)\\end\{(?:tabular\*?|tabularx|longtable)\}",
        _tbl_repl,
        body,
        flags=re.DOTALL,
    )
    body = re.sub(
        r"\\begin\{abstract\}(.*?)\\end\{abstract\}",
        lambda m: f"\n\n# Abstract\n\n{m.group(1).strip()}\n\n",
        body,
        flags=re.DOTALL,
    )

    def _process_math_env(env_nm: str, env_body: str) -> str:
        is_starred = env_nm.endswith("*")
        eq_counter = counters_by_kind["equation"]
        eq_prefix = prefixes_by_kind["equation"][0]
        eq_disabled = disabled_by_kind["equation"][0]
        out_lines: list[str] = []
        raw_lines = env_body.split(r"\\") if env_nm.startswith(("align", "gather")) else [env_body]
        for raw_ln in raw_lines:
            if not raw_ln.strip():
                continue
            has_nonumber = is_starred or bool(re.search(r"\\(?:nonumber|notag)\b", raw_ln))
            tag_m = re.search(r"\\tag\*?\{([^}]+)\}", raw_ln)
            ln_labels = [
                lm.group(1).strip()
                for lm in re.finditer(r"\\label(?:\[[^\]]*\])*\{([^}]+)\}", raw_ln)
                if lm.group(1).strip()
            ]
            cleaned_ln = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]*\}", " ", raw_ln)
            cleaned_ln = re.sub(r"\\tag\*?\{[^}]*\}", " ", cleaned_ln)
            cleaned_ln = re.sub(r"\\(?:nonumber|notag)\b", " ", cleaned_ln)
            cleaned_ln = re.sub(r"(?<!\\)&", " ", cleaned_ln)
            cleaned_ln = _normalize_tex_math_fragment(cleaned_ln)
            cleaned_ln = re.sub(r"\s+", " ", cleaned_ln).strip()
            if not cleaned_ln:
                continue
            if tag_m is not None or (not has_nonumber and not eq_disabled):
                if tag_m is not None:
                    eq_num = _normalize_display_id_prefix(tag_m.group(1).strip().strip("()"))
                else:
                    eq_counter[0] += 1
                    eq_num = f"{eq_prefix}{eq_counter[0]}"
                for lbl in ln_labels:
                    label_map[lbl] = ("Equation", eq_num)
                out_lines.append(f"{cleaned_ln} ({eq_num})")
            else:
                out_lines.append(cleaned_ln)
        return ("\n\n" + "\n\n".join(out_lines) + "\n\n") if out_lines else "\n"

    def _unwrap_captions(
        seg: str,
        auto_kind: str | None = None,
        counter: list[int] | None = None,
        num_prefix: str = "",
    ) -> tuple[str, list[str]]:
        cur = seg
        resolved_nums: list[str] = []
        for _ in range(64):
            span = _find_tex_command_span_ex(cur, ("caption",))
            if span is None:
                break
            s_idx, e_idx, inner, is_starred = span
            cap_labels = [
                lm.group(1).strip()
                for lm in re.finditer(r"\\label(?:\[[^\]]*\])*\{([^}]+)\}", inner)
                if lm.group(1).strip()
            ]
            inner_no_lbl = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]*\}", " ", inner)
            if is_starred:
                cur = cur[:s_idx] + f"\n\n{inner_no_lbl.strip()}\n\n" + cur[e_idx:]
                continue
            probe = _clean_tex_inline(inner_no_lbl)
            exp_m = re.match(
                rf"^(?:\*\*|__)?(?:Table|Tab\.|Figure|Fig\.|Figs\.)\s+({DISPLAY_ID_TOKEN})\b",
                probe,
                re.IGNORECASE,
            )
            resolved_num: str | None = None
            if exp_m:
                resolved_num = _normalize_display_id_prefix(exp_m.group(1))
                if counter is not None and not num_prefix and resolved_num.isdigit():
                    counter[0] = max(counter[0], int(resolved_num))
                inner_out = inner_no_lbl
            elif auto_kind is not None and counter is not None and inner_no_lbl.strip():
                counter[0] += 1
                resolved_num = f"{num_prefix}{counter[0]}"
                inner_out = f"{auto_kind} {resolved_num}: {inner_no_lbl.lstrip()}"
            else:
                inner_out = inner_no_lbl

            if auto_kind is not None and resolved_num is not None:
                resolved_nums.append(resolved_num)
                for lbl in cap_labels:
                    label_map[lbl] = (auto_kind, resolved_num)
            cur = cur[:s_idx] + f"\n\n{inner_out}\n\n" + cur[e_idx:]
        return cur, resolved_nums

    in_appendix = [False]
    app_sec_counter = [0]
    active_appendix_sec = [""]
    latex_table_bindings: dict[int, str] = {}
    unnumbered_latex_tables: set[int] = set()

    def _process_float_env(env_nm: str, env_body: str) -> str:
        kind_key = "table" if env_nm.startswith("table") else "figure"
        auto_kind = "Table" if kind_key == "table" else "Figure"
        use_counter = None if disabled_by_kind[kind_key][0] else counters_by_kind[kind_key]
        use_prefix = prefixes_by_kind[kind_key][0]

        env_body = re.sub(
            r"\\begin\{(equation\*?|align\*?|gather\*?)\}(.*?)\\end\{\1\}",
            lambda mm: _process_math_env(mm.group(1), mm.group(2)),
            env_body,
            flags=re.DOTALL,
        )

        subfloats: list[str] = []

        def _capture_subfloat(sm: re.Match[str]) -> str:
            subfloats.append(sm.group(2))
            return f"\n<<LATEX_SUBFLOAT_{len(subfloats) - 1}>>\n"

        env_body = re.sub(
            r"\\begin\{(subfigure|subtable)\*?\}(?:\[[^\]]*\])*(?:\{[^{}]*\})?(.*?)\\end\{\1\*?\}",
            _capture_subfloat,
            env_body,
            flags=re.DOTALL,
        )
        env_body = re.sub(r"\\begin\{minipage\}(?:\[[^\]]*\])*\{[^{}]*\}", r"\\begin{minipage}", env_body)

        env_body, resolved_nums = _unwrap_captions(
            env_body,
            auto_kind=auto_kind,
            counter=use_counter,
            num_prefix=use_prefix,
        )
        parsed_subfloats: list[tuple[str, str, list[str]]] = []
        for raw_sub in subfloats:
            sub_cur = raw_sub
            sub_unstarred_caps: list[str] = []
            for _ in range(16):
                sc_span = _find_tex_command_span_ex(sub_cur, ("caption", "subcaption"))
                if sc_span is None:
                    break
                scs, sce, sc_inner, sc_starred = sc_span
                sc_no_lbl = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]*\}", " ", sc_inner).strip()
                if sc_starred:
                    sub_cur = sub_cur[:scs] + (f" {sc_no_lbl} " if sc_no_lbl else " ") + sub_cur[sce:]
                else:
                    sub_unstarred_caps.append(sc_no_lbl)
                    sub_cur = sub_cur[:scs] + " " + sub_cur[sce:]
            parsed_subfloats.append((raw_sub, sub_cur, sub_unstarred_caps))

        has_numbered_subfloat = any(bool(unstarred_caps) for _, _, unstarred_caps in parsed_subfloats)
        if not resolved_nums and subfloats and has_numbered_subfloat and use_counter is not None:
            use_counter[0] += 1
            resolved_nums = [f"{use_prefix}{use_counter[0]}"]

        target_num = resolved_nums[-1] if resolved_nums else None
        sub_panel_captions: list[str] = []
        numbered_sub_idx = 0
        for sub_idx, (raw_sub, sub_cur, sub_unstarred_caps) in enumerate(parsed_subfloats):
            if sub_unstarred_caps:
                numbered_sub_idx += 1
                sub_letter = _to_alpha(numbered_sub_idx).lower()
                for slm in re.finditer(r"\\label(?:\[[^\]]*\])*\{([^}]+)\}", raw_sub):
                    slbl = slm.group(1).strip()
                    if slbl and target_num is not None:
                        label_map[slbl] = (auto_kind, f"{target_num}{sub_letter}")
                for sc_txt in sub_unstarred_caps:
                    if sc_txt:
                        sub_panel_captions.append(f"({sub_letter}) {sc_txt}")
            sub_cur = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]*\}", " ", sub_cur)
            env_body = env_body.replace(f"<<LATEX_SUBFLOAT_{sub_idx}>>", sub_cur)

        if sub_panel_captions and target_num is not None:
            joined_panels = "; ".join(sub_panel_captions)
            cap_pat = re.compile(
                rf"((?:Table|Tab\.|Figure|Fig\.|Figs\.)\s+{re.escape(target_num)}\b[^\n]*)",
                re.IGNORECASE,
            )
            if cap_pat.search(env_body):
                env_body = cap_pat.sub(lambda cm: f"{cm.group(1).rstrip()} {joined_panels}", env_body, count=1)
            else:
                env_body = f"\n\n{auto_kind} {target_num}: {joined_panels}\n\n" + env_body

        if target_num is not None:
            for lm in re.finditer(r"\\label(?:\[[^\]]*\])*\{([^}]+)\}", env_body):
                lbl = lm.group(1).strip()
                if lbl and lbl not in label_map:
                    label_map[lbl] = (auto_kind, target_num)
        if auto_kind == "Table":
            tbl_phs = [int(tm.group(1)) for tm in re.finditer(r"<<LATEX_TABLE_(\d+)>>", env_body)]
            if target_num is not None and tbl_phs:
                latex_table_bindings[tbl_phs[0]] = f"Table {target_num}"
                for extra_ph in tbl_phs[1:]:
                    unnumbered_latex_tables.add(extra_ph)
            else:
                for ph_idx in tbl_phs:
                    unnumbered_latex_tables.add(ph_idx)
        env_body = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]*\}", " ", env_body)
        return f"\\begin{{{env_nm}}}{env_body}\\end{{{env_nm}}}"

    seq_doc_re = re.compile(
        r"(?P<app>\\appendix\b)"
        r"|(?P<sec>\\section(?P<sec_star>\*?)(?:\s*\[[^\]]*\])?\s*\{(?P<sec_title>[^{}]*(?:\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}[^{}]*)*)\})"
        r"|\\setcounter\s*\{(?P<sc_name>table|figure|equation)\}\s*\{(?P<sc_val>-?\d+)\}"
        r"|\\(?:numberwithin|counterwithin)\*?\s*\{(?P<nw_name>table|figure|equation)\}\s*\{section\}"
        r"|\\renewcommand\*?\s*\{\\the(?P<rc_name>table|figure|equation)\}\s*\{(?P<rc_rhs>(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}"
        r"|\\begin\{(?P<math_env>equation\*?|align\*?|gather\*?)\}(?P<math_body>.*?)\\end\{(?P=math_env)\}"
        r"|\\begin\{(?P<fl_env>table\*?|figure\*?)\}(?P<fl_body>.*?)\\end\{(?P=fl_env)\}",
        flags=re.DOTALL,
    )

    def _seq_doc_repl(m: re.Match[str]) -> str:
        if m.group("app") is not None:
            in_appendix[0] = True
            app_sec_counter[0] = 0
            active_appendix_sec[0] = "A"
            for k in ("table", "figure", "equation"):
                counters_by_kind[k][0] = 0
                rk = raw_rhs_by_kind[k]
                if rk is not None and ("\\thesection" in rk or "\\Alph" in rk):
                    prefixes_by_kind[k][0], disabled_by_kind[k][0] = _parse_thecounter_rhs(rk, active_appendix_sec[0])
                elif not prefixes_by_kind[k][0]:
                    prefixes_by_kind[k][0] = active_appendix_sec[0]
                    disabled_by_kind[k][0] = False
            return m.group(0)
        if m.group("sec") is not None:
            if in_appendix[0] and not m.group("sec_star"):
                prev_sec = active_appendix_sec[0]
                app_sec_counter[0] += 1
                active_appendix_sec[0] = _to_alpha(app_sec_counter[0])
                sec_advanced = app_sec_counter[0] > 1 and active_appendix_sec[0] != prev_sec
                for k in ("table", "figure", "equation"):
                    rk = raw_rhs_by_kind[k]
                    if rk is not None:
                        if "\\thesection" in rk or "\\Alph{section}" in rk:
                            prefixes_by_kind[k][0], disabled_by_kind[k][0] = _parse_thecounter_rhs(rk, active_appendix_sec[0])
                            if sec_advanced:
                                counters_by_kind[k][0] = 0
                    else:
                        prefixes_by_kind[k][0] = active_appendix_sec[0]
                        if sec_advanced:
                            counters_by_kind[k][0] = 0
            return m.group(0)
        if m.group("sc_name") is not None:
            counters_by_kind[m.group("sc_name")][0] = int(m.group("sc_val"))
            return " "
        if m.group("nw_name") is not None:
            nw_k = m.group("nw_name")
            raw_rhs_by_kind[nw_k] = rf"\thesection.\arabic{{{nw_k}}}"
            pref_v, dis_v = _parse_thecounter_rhs(raw_rhs_by_kind[nw_k] or "", active_appendix_sec[0])
            prefixes_by_kind[nw_k][0], disabled_by_kind[nw_k][0] = pref_v, dis_v
            return " "
        if m.group("rc_name") is not None:
            rc_name = m.group("rc_name")
            rc_rhs = m.group("rc_rhs")
            raw_rhs_by_kind[rc_name] = rc_rhs
            pref_v, dis_v = _parse_thecounter_rhs(rc_rhs, active_appendix_sec[0])
            prefixes_by_kind[rc_name][0], disabled_by_kind[rc_name][0] = pref_v, dis_v
            return " "
        if m.group("math_env") is not None:
            return _process_math_env(m.group("math_env"), m.group("math_body"))
        return _process_float_env(m.group("fl_env"), m.group("fl_body"))

    body = seq_doc_re.sub(_seq_doc_repl, body)
    body, _ = _unwrap_captions(body)

    app_split = re.search(r"\\appendix\b", body)
    pre_app = body[:app_split.start()] if app_split else body
    post_app = body[app_split.start():] if app_split else ""

    sec_heading_re = re.compile(
        r"\\(?P<cmd>section|subsection|subsubsection|paragraph)(?P<star>\*?)(?:\s*\[[^\]]*\])?"
        r"\s*\{(?P<title>[^{}]*(?:\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}[^{}]*)*)\}"
        r"(?P<trailing_labels>(?:\s*\\label(?:\[[^\]]*\])*\{[^}]+\})*)",
        flags=re.DOTALL,
    )
    sec_hashes = {"section": "#", "subsection": "##", "subsubsection": "###", "paragraph": "####"}

    def _unwrap_sec_title_probe(raw_s: str) -> str:
        probe_s = raw_s
        for _ in range(6):
            nxt_s = re.sub(r"\\(?:textbf|textit|emph|textrm|texttt|text)\{([^{}]*)\}", r"\1", probe_s)
            if nxt_s == probe_s:
                break
            probe_s = nxt_s
        return probe_s.strip()

    def _convert_tex_sections(seg: str, is_appendix: bool) -> str:
        counters = [0, 0, 0]

        def _sec_repl(m: re.Match[str]) -> str:
            cmd = m.group("cmd")
            starred = bool(m.group("star"))
            raw_title = m.group("title")
            trailing = m.group("trailing_labels") or ""
            sec_labels = [
                lm.group(1).strip()
                for lm in re.finditer(r"\\label(?:\[[^\]]*\])*\{([^}]+)\}", raw_title + " " + trailing)
                if lm.group(1).strip()
            ]
            clean_title = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]*\}", " ", raw_title)
            clean_title = re.sub(r"\s+", " ", clean_title).strip()
            title_probe = _unwrap_sec_title_probe(clean_title)
            if not starred and cmd in {"section", "subsection", "subsubsection"}:
                if cmd == "section":
                    counters[0] += 1
                    counters[1] = 0
                    counters[2] = 0
                    sec_num = _to_alpha(counters[0]) if is_appendix else str(counters[0])
                elif cmd == "subsection":
                    if counters[0] == 0:
                        counters[0] = 1
                    counters[1] += 1
                    counters[2] = 0
                    top = _to_alpha(counters[0]) if is_appendix else str(counters[0])
                    sec_num = f"{top}.{counters[1]}"
                else:
                    if counters[0] == 0:
                        counters[0] = 1
                    if counters[1] == 0:
                        counters[1] = 1
                    counters[2] += 1
                    top = _to_alpha(counters[0]) if is_appendix else str(counters[0])
                    sec_num = f"{top}.{counters[1]}.{counters[2]}"
                for lbl in sec_labels:
                    label_map.setdefault(lbl, ("Section", sec_num))
                if (
                    is_appendix
                    and cmd == "section"
                    and not RESUMABLE_BACK_SECTION_RE.match(title_probe)
                    and not EXCLUDED_BACK_MATTER_RE.match(title_probe)
                ):
                    return f"\n\n# Appendix {sec_num}: {clean_title}\n\n"
            elif (
                starred
                and is_appendix
                and cmd == "section"
                and clean_title
                and not RESUMABLE_BACK_SECTION_RE.match(title_probe)
                and not EXCLUDED_BACK_MATTER_RE.match(title_probe)
            ):
                return f"\n\n# Appendix: {clean_title}\n\n"
            return f"\n\n{sec_hashes[cmd]} {clean_title}\n\n"

        return sec_heading_re.sub(_sec_repl, seg)

    body = _convert_tex_sections(pre_app, False) + (_convert_tex_sections(post_app, True) if post_app else "")
    body = re.sub(r"\\label(?:\[[^\]]*\])*\{[^}]*\}", " ", body)
    body = re.sub(r"\\setcounter\{[^{}]*\}\{[^{}]*\}", " ", body)
    body = re.sub(r"\\(?:re)?newcommand\*?\s*\{[^{}]*\}(?:\[[^\]]*\])*\s*\{(?:[^{}]|\{[^{}]*\})*\}", " ", body)
    body = re.sub(r"\\begin\{minipage\}(?:\[[^\]]*\])*\{[^{}]*\}", r"\\begin{minipage}", body)

    # Resolve \ref, \autoref, and \eqref against label_map before generic fallback
    def _paren_eq_ref_repl(m: re.Match[str]) -> str:
        pref = m.group(1)
        key = m.group(2).strip()
        if key in label_map:
            _, num = label_map[key]
            return f"{pref} ({num})"
        return f"{pref} ({key})"

    body = re.sub(
        r"\b(Equations?|Eqs?\.)\s*\(\s*\\(?:eqref|ref|autoref)\*?(?:\[[^\]]*\])*\{([^}]+)\}\s*\)",
        _paren_eq_ref_repl,
        body,
        flags=re.IGNORECASE,
    )

    def _ref_repl(m: re.Match[str]) -> str:
        prefix = m.group("prefix")
        cmd = m.group("cmd").lower()
        raw_key = m.group("key").strip()
        keys = [k.strip() for k in raw_key.split(",") if k.strip()] if cmd == "cref" else [raw_key]
        rendered_parts: list[str] = []
        for idx_k, key in enumerate(keys):
            use_pref = prefix if idx_k == 0 else None
            if key not in label_map:
                rendered_parts.append(f"{use_pref} ({key})" if use_pref else f"({key})")
                continue
            kind, num = label_map[key]
            if cmd == "eqref":
                if use_pref and use_pref.lower().startswith("eq"):
                    rendered_parts.append(f"{use_pref} ({num})")
                elif use_pref:
                    rendered_parts.append(f"{use_pref} Equation ({num})")
                else:
                    rendered_parts.append(f"Equation ({num})")
            elif use_pref:
                pref_low = use_pref.lower()
                if kind == "Equation" and pref_low.startswith("eq"):
                    rendered_parts.append(f"{use_pref} ({num})")
                elif cmd in {"autoref", "cref"} and pref_low == "appendix" and kind in {"Equation", "Table", "Figure"}:
                    rendered_parts.append(f"{use_pref} Equation ({num})" if kind == "Equation" else f"{use_pref} {kind} {num}")
                else:
                    rendered_parts.append(f"{use_pref} {num}")
            else:
                rendered_parts.append(f"Equation ({num})" if kind == "Equation" else f"{kind} {num}")
        return ", ".join(rendered_parts)

    body = re.sub(
        r"(?:(?P<prefix>\b(?:Tables?|Tabs?\.|Figures?|Figs?\.|Equations?|Eqs?\.|Sections?|Secs?\.|Subsections?|Appendix))\s+)?"
        r"\\(?P<cmd>autoref|eqref|cref|ref)\*?(?:\[[^\]]*\])*\{(?P<key>[^}]+)\}",
        _ref_repl,
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(r"\\(?:pageref\*?|cite[a-zA-Z*]*)(?:\[[^\]]*\])*\{([^}]*)\}", r"(\1)", body)
    unwrap_re = re.compile(r"\\(?:textbf|textit|emph|textrm|texttt|text)\{([^{}]*)\}")
    for _ in range(6):
        nxt_body = unwrap_re.sub(r"\1", body)
        if nxt_body == body:
            break
        body = nxt_body
    body = re.sub(r"\$([^$]+)\$", lambda im: _normalize_tex_math_fragment(im.group(1)), body)
    body = body.replace(r"\%", "%").replace(r"\$", "$").replace(r"\&", "&").replace("---", "—").replace("--", "–")
    body = re.sub(r"\\(?:begin|end)\{[^}]+\}(?:\[[^\]]*\])?", "\n", body)
    body = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", body)

    if extracted_title:
        body = extracted_title + "\n\n" + body

    blocks, md_stats = extract_from_markdown(
        body,
        pre_extracted_tables=tables_captured,
        pre_bound_table_keys=latex_table_bindings,
        unnumbered_table_indices=unnumbered_latex_tables,
    )
    stats["table_count"] = md_stats["table_count"]
    stats["skipped_reference_blocks"] += md_stats["skipped_reference_blocks"]
    return blocks, stats


def extract_from_markdown(
    text: str,
    pre_extracted_tables: list[list[list[str]]] | None = None,
    pre_bound_table_keys: dict[int, str] | None = None,
    unnumbered_table_indices: set[int] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    stats: dict[str, int] = {"omath_count": len(re.findall(r"\$[^$\n]+\$", text)), "table_count": 0, "skipped_reference_blocks": 0}
    blocks: list[dict[str, Any]] = []
    raw_chunks: list[tuple[str, str]] = []
    buf: list[str] = []
    fence_buf: list[str] = []
    fence_marker: str | None = None
    in_pipe_table = False
    for raw_ln in text.strip().splitlines():
        s_ln = raw_ln.strip()
        if fence_marker is not None:
            fence_buf.append(raw_ln)
            if re.match(rf"^{re.escape(fence_marker[0])}{{{len(fence_marker)},}}\s*$", s_ln):
                raw_chunks.append(("fenced", "\n".join(fence_buf)))
                fence_buf = []
                fence_marker = None
            continue
        m_fence = re.match(r"^(?:(`{3,})[^`]*|(~{3,}).*)$", s_ln)
        if m_fence:
            if buf:
                raw_chunks.append(("normal", "\n".join(buf)))
                buf = []
            in_pipe_table = False
            fence_marker = m_fence.group(1) or m_fence.group(2)
            fence_buf = [raw_ln]
            continue
        if not s_ln:
            if buf:
                raw_chunks.append(("normal", "\n".join(buf)))
                buf = []
            in_pipe_table = False
            continue
        is_atx = bool(re.match(r"^#{1,6}\s+\S", s_ln))
        is_placeholder = bool(re.fullmatch(r"<<LATEX_TABLE_\d+>>", s_ln))
        is_pipe = s_ln.startswith("|") and s_ln.endswith("|")
        if is_atx or is_placeholder:
            if buf:
                raw_chunks.append(("normal", "\n".join(buf)))
                buf = []
            in_pipe_table = False
            raw_chunks.append(("normal", s_ln))
            continue
        if is_pipe != in_pipe_table:
            if buf:
                raw_chunks.append(("normal", "\n".join(buf)))
                buf = []
            in_pipe_table = is_pipe
        buf.append(s_ln)
    if fence_buf:
        raw_chunks.append(("fenced", "\n".join(fence_buf)))
    if buf:
        raw_chunks.append(("normal", "\n".join(buf)))
    idx = 0
    in_excluded_back_matter = False

    def emit_heading(h_line: str) -> None:
        nonlocal idx, in_excluded_back_matter
        clean_h = h_line.lstrip("#").strip()
        lvl = _infer_heading_level_from_text(h_line, 1)
        if (
            idx == 0
            and lvl == 1
            and len(clean_h) > 45
            and not HEADING_RE.match(clean_h)
            and not _is_explicit_numbered_main_heading(clean_h)
            and not _is_non_title_top_heading(clean_h)
        ):
            blocks.append(
                {
                    "id": f"P{idx:03d}",
                    "index": idx,
                    "kind": "paragraph",
                    "style": "Title",
                    "style_id": "Title",
                    "is_heading": False,
                    "heading_level": None,
                    "text": clean_h,
                }
            )
            idx += 1
            return
        if EXCLUDED_BACK_MATTER_RE.match(clean_h):
            in_excluded_back_matter = True
            stats["skipped_reference_blocks"] += 1
            return
        resumed_after_back_matter = False
        if in_excluded_back_matter:
            if _is_resumable_back_heading(clean_h):
                in_excluded_back_matter = False
                resumed_after_back_matter = True
            else:
                stats["skipped_reference_blocks"] += 1
                return
        h_blk: dict[str, Any] = {
            "id": f"P{idx:03d}",
            "index": idx,
            "kind": "heading",
            "style": f"Heading {lvl}",
            "style_id": f"Heading{lvl}",
            "is_heading": True,
            "heading_level": lvl,
            "text": clean_h,
        }
        if resumed_after_back_matter:
            h_blk["resumed_after_back_matter"] = True
        blocks.append(h_blk)
        idx += 1

    for chunk_kind, chunk in raw_chunks:
        cleaned = chunk.strip()
        if not cleaned:
            continue
        if chunk_kind == "fenced":
            if in_excluded_back_matter:
                stats["skipped_reference_blocks"] += 1
                continue
            blocks.append(
                {
                    "id": f"P{idx:03d}",
                    "index": idx,
                    "kind": "paragraph",
                    "style": "Code Block",
                    "style_id": "CodeBlock",
                    "is_heading": False,
                    "heading_level": None,
                    "text": cleaned,
                }
            )
            idx += 1
            continue
        m_placeholder = re.fullmatch(r"<<LATEX_TABLE_(\d+)>>", cleaned)
        if m_placeholder and pre_extracted_tables is not None:
            if in_excluded_back_matter:
                continue
            ph_idx = int(m_placeholder.group(1))
            rows = pre_extracted_tables[ph_idx]
            stats["table_count"] += 1
            tbl_block: dict[str, Any] = {
                "id": f"T{stats['table_count']:02d}",
                "index": idx,
                "kind": "table",
                "style": "Table",
                "style_id": "Table",
                "is_heading": False,
                "heading_level": None,
                "rows": rows,
                "text": "\n".join(" | ".join(r) for r in rows),
            }
            if pre_bound_table_keys and ph_idx in pre_bound_table_keys:
                tbl_block["pre_bound_display_key"] = pre_bound_table_keys[ph_idx]
            elif unnumbered_table_indices and ph_idx in unnumbered_table_indices:
                tbl_block["unnumbered_float_table"] = True
            blocks.append(tbl_block)
            idx += 1
            continue

        lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
        if not lines:
            continue

        # Markdown pipe table
        if len(lines) >= 2 and all(ln.startswith("|") and ln.endswith("|") for ln in lines[:2]):
            if in_excluded_back_matter:
                continue
            rows = []
            for ln in lines:
                if re.fullmatch(r"\|[\s:-]+\|([\s:-]+\|)*", ln):
                    continue
                cells = [c.strip() for c in ln.strip("|").split("|")]
                rows.append(cells)
            if rows:
                stats["table_count"] += 1
                blocks.append(
                    {
                        "id": f"T{stats['table_count']:02d}",
                        "index": idx,
                        "kind": "table",
                        "style": "Table",
                        "style_id": "Table",
                        "is_heading": False,
                        "heading_level": None,
                        "rows": rows,
                        "text": "\n".join(" | ".join(r) for r in rows),
                    }
                )
                idx += 1
                continue

        if lines[0].startswith("#"):
            emit_heading(lines[0])
            rest_lines = lines[1:]
            if rest_lines and not in_excluded_back_matter:
                rest = re.sub(r"\s+", " ", " ".join(rest_lines)).strip()
                if rest:
                    blocks.append(
                        {
                            "id": f"P{idx:03d}",
                            "index": idx,
                            "kind": "paragraph",
                            "style": "Normal",
                            "style_id": "Normal",
                            "is_heading": False,
                            "heading_level": None,
                            "text": rest,
                        }
                    )
                    idx += 1
            continue

        single = re.sub(r"\s+", " ", " ".join(lines)).strip()
        if len(single) <= 105 and (_matches_plain_heading_line(single) or EXCLUDED_BACK_MATTER_RE.match(single)):
            emit_heading(single)
            continue

        if in_excluded_back_matter:
            stats["skipped_reference_blocks"] += 1
            continue

        blocks.append(
            {
                "id": f"P{idx:03d}",
                "index": idx,
                "kind": "paragraph",
                "style": "Normal",
                "style_id": "Normal",
                "is_heading": False,
                "heading_level": None,
                "text": single,
            }
        )
        idx += 1

    return blocks, stats


def load_manuscript_blocks(path: Path) -> tuple[list[dict[str, Any]], str, dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Manuscript file not found: {path}")
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    suffix = path.suffix.lower()
    if suffix == ".docx":
        blocks, stats = extract_from_docx(raw)
        return blocks, digest, stats
    if suffix == ".tex":
        blocks, stats = extract_from_tex(path)
        child_digests = stats.get("child_tex_digests") or {}
        if child_digests:
            hasher = sha256()
            hasher.update(f"root:{digest}\n".encode("utf-8"))
            for child_rel, child_sha in sorted(child_digests.items()):
                hasher.update(f"child:{child_rel}:{child_sha}\n".encode("utf-8"))
            digest = hasher.hexdigest()
        return blocks, digest, stats
    blocks, stats = extract_from_markdown(raw.decode("utf-8", errors="replace"))
    return blocks, digest, stats


_LETTER_TOP_HEADING_RE = re.compile(
    r"^(?:(?:\d+(?:\.\d+)*|[IVXLCDM]+)\.?\s+)?"
    r"(?:"
    r"Responses?\s+to\s+(?:(?:the\s+)?(?:handling\s+|associate\s+|academic\s+|managing\s+|chief\s+)?editors?(?:\s+and\s+(?:the\s+)?(?:reviewers?|referees?))?|(?:the\s+)?(?:reviewers?|referees?|comments?))\b"
    r"|(?:Reviewer|Referee)\s+Responses?\b"
    r"|(?:Authors?(?:['\u2019]s?)?|Point-by-Point|Point\s+by\s+Point)\s+(?:Responses?|Reply|Replies|Rebuttal)\b"
    r"|Rebuttal(?:\s+(?:Letter|Memo|Document|to\s+(?:(?:the\s+)?(?:Editors?\s+and\s+)?(?:the\s+)?(?:Reviewers?|Referees?)))\b|\s*:?$)"
    r"|Cover(?:ing)?\s+Letter\b"
    r")",
    re.IGNORECASE,
)


def _is_s_prefixed_supplement_heading(heading: str) -> bool:
    h_clean = re.sub(r"^#{1,6}\s+", "", heading.strip()).strip()
    if not h_clean or h_clean[0] in "[{\"'":
        return False
    m_s = re.match(
        r"^(?:(?:online|electronic)\s+)?(?:(?:supplement(?:ary|al)?|supporting)\s+)?(?:(?:section|subsection|chapter|part|text|note)\s+)?(?:\(\s*s\d+(?:\.\d+)*\s*\)|s\d+(?:\.\d+)*\b)(.*)$",
        h_clean,
        flags=re.IGNORECASE,
    )
    if m_s is None:
        return False
    rest = m_s.group(1).strip()
    if not rest:
        return True
    rest_body = re.sub(r"^[\.:—–-]+\s*", "", rest).strip()
    if not rest_body:
        return True
    if re.match(r"^(?:and|or|vs\.?|versus|to|through)\b", rest_body, flags=re.IGNORECASE):
        return False
    return not _FINITE_HEADING_BLOCKER_RE.search(rest_body)


def _is_non_title_top_heading(heading: str) -> bool:
    clean_h = re.sub(r"^#{1,6}\s+", "", heading.strip()).strip()
    if not clean_h or clean_h.endswith((".", ";", "?", "!")):
        return False
    if (
        _is_s_prefixed_supplement_heading(clean_h) or RESUMABLE_BACK_SECTION_RE.match(clean_h) is not None
    ) and not _FINITE_HEADING_BLOCKER_RE.search(clean_h):
        return True
    role = classify_section_role(clean_h)
    if (
        role in {"response_letter", "cover_letter"}
        and _LETTER_TOP_HEADING_RE.match(clean_h) is not None
        and not _FINITE_HEADING_BLOCKER_RE.search(clean_h)
    ):
        return True
    return False


def _is_resumable_back_heading(heading: str) -> bool:
    clean_h = re.sub(r"^#{1,6}\s+", "", heading.strip()).strip()
    if not clean_h or clean_h.endswith((".", ";", "?", "!")):
        return False
    if _REFERENCE_CITATION_MARKER_RE.search(clean_h) or re.match(r"^[1-9]\d+\.\s+", clean_h):
        return False
    if RESUMABLE_BACK_SECTION_RE.match(clean_h) is not None and not _FINITE_HEADING_BLOCKER_RE.search(clean_h):
        return True
    return _is_non_title_top_heading(clean_h)


_ZH_HEADING_NUMBER_RE = re.compile(
    r"^#{0,6}\s*(?:第\s*[一二三四五六七八九十\d]+\s*[章節节]|[（(]?[一二三四五六七八九十]+[)）]?\s*[、.．]?(?=\s*[\u4e00-\u9fff])|\d+(?:\.\d+)*[.、]?)?\s*"
)
_ZH_HEADINGS: tuple[tuple[re.Pattern[str], str], ...] = tuple((re.compile(rf"^(?:{zh})$"), en) for zh, en in (
    (r"(?:中文|英文)?摘\s*要", "Abstract"),
    (r"前言|引言|緒論|绪论|導論|导论|緒言|绪言|研究背景|研究動機|研究动机|研究背景[與与和及].*", "Introduction"),
    (r"文獻(?:回顧|探討|綜述)|文献(?:回顾|探讨|综述)|相關(?:研究|工作)|相关(?:研究|工作)", "Literature Review"),
    (r"(?:研究|實驗|实验|分析)?方法|(?:材料|資料|数据|數據|研究區域?|研究区域?|资料)[與与和及](?:研究)?方法|研究設計|研究设计|實驗設計|实验设计|方法論|方法论", "Methods"),
    (r"(?:研究|實驗|实验|分析)?結果|(?:研究|实验|分析)?结果|結果分析|结果分析|實驗|实验|實驗結果[與与和及]分析|实验结果[與与和及]分析", "Results"),
    (r"(?:研究)?(?:結果|结果)[與与和及](?:討論|讨论)", "Results and Discussion"),
    (r"(?:綜合|综合)?(?:討論|讨论)", "Discussion"),
    (r"(?:研究)?限制|(?:研究)?局限(?:性)?", "Limitations"),
    (r"(?:結論|结论|結語|结语|總結|总结)(?:[與与和及].*)?", "Conclusion"),
    (r"(?:參考|参考|引用)(?:文獻|文献)", "References"),
    (r"附\s*[錄录].*", "Appendix"),
    (r"致\s*[謝谢]", "Acknowledgements"),
))


def _zh_heading_to_english(heading: str) -> str:
    """Give standard Chinese section headings the English name that the role rules use."""
    name = _ZH_HEADING_NUMBER_RE.sub("", heading.strip()).strip(" *：:")
    for pattern, english in _ZH_HEADINGS:
        if pattern.match(name):
            return english
    return heading


def classify_section_role(heading: str, parent_role: str = "other") -> str:
    heading = _zh_heading_to_english(heading)
    raw_h_clean = re.sub(r"^#{1,6}\s+", "", heading.strip()).strip()
    h = heading.lower().strip()
    h_clean = re.sub(r"^#{1,6}\s+", "", h).strip()
    is_s_prefixed_supp = _is_s_prefixed_supplement_heading(raw_h_clean)
    h_unnum = re.sub(
        r"^(?:(?:section|subsection|chapter|part)\s+)?"
        r"(?:[a-z]\d+(?:\.\d+)*\.?|[a-z](?:\.\d+)+\.?|[ivxlcdm]+\.|[a-z]\.|\d+(?:\.\d+)*\.?|\([a-z0-9]+\))\s+",
        "",
        h_clean,
        flags=re.IGNORECASE,
    ).strip()
    is_pure_displays = bool(re.match(r"^(?:tables?|figures?|figure\s+captions?)\s*:?$", h_unnum))
    has_decimal_sec_num = bool(re.match(r"^\d+(?:\.\d+)*\.?\s+", raw_h_clean))

    if parent_role != "other":
        if parent_role in {"response_letter", "cover_letter"}:
            return parent_role
        if (
            not is_pure_displays
            and not has_decimal_sec_num
            and not _FINITE_HEADING_BLOCKER_RE.search(raw_h_clean)
            and (
                is_s_prefixed_supp
                or re.match(r"^(?:appendix|appendices)\b", raw_h_clean, re.IGNORECASE) is not None
                or (
                    parent_role in {"discussion", "limitations", "conclusion"}
                    and RESUMABLE_BACK_SECTION_RE.match(raw_h_clean) is not None
                )
            )
        ):
            return "supplement"
        if parent_role == "supplement":
            return "displays" if is_pure_displays else "supplement"
        if parent_role == "methods":
            return "displays" if is_pure_displays else "methods"
        if parent_role == "introduction":
            return "introduction"
        if parent_role in {"displays", "abstract", "highlights"}:
            return parent_role
        if parent_role == "results":
            if is_pure_displays:
                return "displays"
            if re.match(r"^(?:study\s+|methodological\s+)?limitations?\b|^(?:caveats?|threats?\s+to\s+(?:\w+\s+)?validity)\b", h_unnum) and "discussion" not in h_unnum:
                return "limitations"
            if re.match(r"^(?:overall\s+|general\s+|summary\s+and\s+)?(?:conclusions?|concluding\b)", h_unnum):
                return "conclusion"
            if re.match(r"^discussion\b", h_unnum):
                return "discussion"
            return "results"
        if parent_role == "discussion":
            if is_pure_displays:
                return "displays"
            if re.search(r"\blimitations?\b|\bcaveats?\b|\bthreats?\s+to\s+(?:\w+\s+)?validity\b", h_unnum) and not h_unnum.startswith("discussion"):
                return "limitations"
            if re.search(r"\b(?:conclusions?|concluding)\b", h_unnum) and not h_unnum.startswith("discussion"):
                return "conclusion"
            return "discussion"
        if parent_role in {"limitations", "conclusion"}:
            if is_pure_displays:
                return "displays"
            if parent_role == "limitations" and re.match(
                r"^(?:overall\s+|general\s+|summary\s+and\s+)?(?:conclusions?|concluding\b)", h_unnum
            ):
                return "conclusion"
            return parent_role

    if (
        any(
            k in h_clean
            for k in (
                "response to reviewer",
                "reviewer response",
                "point-by-point response",
                "point by point response",
                "author response",
            )
        )
        or re.search(
            r"\b(?:responses?\s+to\s+(?:(?:the\s+)?(?:handling\s+|associate\s+|academic\s+|managing\s+)?editors?\s+and\s+)?(?:the\s+)?(?:reviewers?|referees?)|referee\s+responses?|authors?['\u2019]?s?\s+responses?|rebuttal)\b",
            h_clean,
        )
    ):
        return "response_letter"
    if re.search(r"\bcover\s+letter\b", h_clean):
        return "cover_letter"
    if is_s_prefixed_supp:
        return "supplement"
    if re.search(r"\b(?:highlights?|key\s+points?)\b", h):
        return "highlights"
    if re.match(r"^(?:\d+\.?\s*)?abstract\b", h):
        return "abstract"
    if is_pure_displays:
        return "displays"
    if "limitation" in h and "discussion" not in h:
        return "limitations"
    if any(k in h for k in ("supplement", "supporting information", "appendix")) or re.search(
        r"\b(?:table|figure)\s+[a-z]{1,3}\d", h
    ):
        return "supplement"
    if any(k in h for k in ("introduction", "background", "motivation", "literature review")):
        return "introduction"
    if any(k in h for k in ("conclusion", "concluding")):
        return "conclusion"
    if "discussion" in h:
        return "discussion"
    if any(k in h for k in ("result", "finding", "empirical evaluation", "model diagnostics")):
        return "results"
    if "methodology" in h or re.search(r"\bmethods?\b", h):
        return "methods"
    if any(
        k in h
        for k in (
            "study area", "data", "measure", "material", "experimental",
            "simulation", "estimand", "protocol", "questionnaire", "framework",
            "model", "module", "scenario",
        )
    ):
        return "methods"
    return "other"


def _normalize_display_key(kind: str, num: str) -> str:
    k = kind.lower().rstrip("s.")
    n = _normalize_display_id_prefix(num)
    if k.startswith("fig"):
        return f"Figure {n}"
    if k.startswith("tab"):
        return f"Table {n}"
    if k.startswith("eq"):
        return f"Equation ({n})"
    return f"{kind} {n}"


def _load_companion_displays(companion_paths: list[Path]) -> tuple[dict[str, str], dict[str, str]]:
    """Read companion CSV/TSV/MD/DOCX files into display slices and hashes."""
    slices: dict[str, str] = {}
    hashes: dict[str, str] = {}
    for cpath in companion_paths:
        if not cpath.is_file():
            raise FileNotFoundError(f"Companion file not found: {cpath}")
        raw = cpath.read_bytes()
        hashes[cpath.name] = sha256(raw).hexdigest()
        suf = cpath.suffix.lower()
        stem_m = re.search(r"(table|tab|figure|fig)[_\s-]*((?:[a-z]{1,3}\d+|\d+)[a-z]?)", cpath.stem, re.IGNORECASE)
        inferred_key = _normalize_display_key(stem_m.group(1), stem_m.group(2)) if stem_m else cpath.name
        if suf in {".csv", ".tsv"}:
            delim = "\t" if suf == ".tsv" else ","
            text = raw.decode("utf-8-sig", errors="replace")
            reader = csv.reader(StringIO(text), delimiter=delim)
            rendered = "\n".join(
                " | ".join(re.sub(r"\s+", " ", cell).strip() for cell in row)
                for row in reader
                if any(cell.strip() for cell in row)
            )
            slices[inferred_key] = f"[Companion {cpath.name}]\n{rendered}"
        else:
            c_blocks, c_digest, _ = load_manuscript_blocks(cpath)
            hashes[cpath.name] = c_digest
            c_table_caps: dict[str, str] = {}
            annotate_manuscript_blocks(c_blocks, table_captions=c_table_caps)
            for b in c_blocks:
                if b["is_heading"]:
                    continue
                if b["kind"] == "table":
                    t_dkey = b.get("display_key") or f"Table ({b['id']})"
                    cap_txt = c_table_caps.get(b["id"]) or b.get("caption", "")
                    cap_prefix = f"{cap_txt}\n" if cap_txt else ""
                    if t_dkey != f"Table ({b['id']})":
                        slices[t_dkey] = f"[{cpath.name} {b['id']}] {cap_prefix}{b['text']}"
                    else:
                        slices[f"{cpath.name}:{b['id']}"] = f"[{cpath.name} {b['id']}]\n{b['text']}"
            for b in c_blocks:
                if b["is_heading"] or b["kind"] == "table":
                    continue
                cap_m = DISPLAY_CAPTION_START_RE.match(b["text"])
                if cap_m:
                    parts = cap_m.group(1).split(None, 1)
                    if len(parts) == 2:
                        dkey = _normalize_display_key(parts[0], parts[1])
                        if dkey not in slices:
                            slices[dkey] = f"[{cpath.name} {b['id']}] {b['text']}"
            if inferred_key not in slices and c_blocks:
                joined = "\n".join(f"[{b['id']}] {b['text']}" for b in c_blocks if not b["is_heading"])
                if not joined:
                    joined = "\n".join(f"[{b['id']}] {b['text']}" for b in c_blocks)
                slices[inferred_key] = f"[Companion {cpath.name}]\n{joined}"
    return slices, hashes


def _load_simple_yaml_records(path: Path) -> list[dict[str, Any]]:
    """Read list-of-dicts YAML safely using PyYAML when installed or stdlib fallback."""
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        import yaml  # type: ignore
        loaded = yaml.safe_load(text)
        if isinstance(loaded, list):
            return [x for x in loaded if isinstance(x, dict)]
        if isinstance(loaded, dict):
            collected: list[dict[str, Any]] = []
            found_dict_list = False
            for v in loaded.values():
                if isinstance(v, list) and all(isinstance(x, dict) for x in v):
                    found_dict_list = True
                    collected.extend(v)
            if found_dict_list:
                return collected
            return [loaded]
    except Exception:
        pass

    records: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m_item = re.match(r"^\s*-\s+([A-Za-z0-9_]+)\s*:\s*(.*)$", line)
        if m_item:
            if current:
                records.append(current)
            current = {m_item.group(1): m_item.group(2).strip().strip("\"'")}
            continue
        m_kv = re.match(r"^\s+([A-Za-z0-9_]+)\s*:\s*(.*)$", line)
        if m_kv and current is not None:
            val = m_kv.group(2).strip().strip("\"'")
            if val:
                current[m_kv.group(1)] = val
    if current:
        records.append(current)
    return records


CI_LABEL_RE = re.compile(
    r"\b(?:90|95|99)%\s*(?:CIs?|CrIs?|confidence\s+intervals?|credible\s+intervals?)\b",
    re.IGNORECASE,
)

EMPIRICAL_COUNT_NOUN_RE = re.compile(r"\b" + EMPIRICAL_COUNT_NOUN_BODY, re.IGNORECASE)
POST_YEAR_COUNT_LOOKAHEAD_RE = re.compile(
    r"^\s+(?:"
    r"(?:out\s+)?of\s+(?:(?:the|all|our|their|these|those)\s+)?(?:\d[\d,]*\s+)?(?:[A-Za-z0-9_/-]+\s+){0,2}"
    + EMPIRICAL_COUNT_NOUN_BODY
    + r"|(?:(?!(?:across|among|between|within|for|from|with|under|after|before|where|when|while"
    r"|and|or|by|at|in|on|to|of|the|our|their|these|those|this|that"
    r"|was|were|is|are|had|has|have|showed|rose|fell)\b)(?![0-9]+\b)[A-Za-z0-9_/-]+\s+){0,3}"
    + EMPIRICAL_COUNT_NOUN_BODY
    + r")",
    re.IGNORECASE,
)
ISO_DATE_RE = re.compile(r"\b(?:19|20)\d{2}-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?\b")
MONTH_YEAR_RE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?"
    r"|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+"
    r"(?:(?:[0-2]?\d|3[01])(?:st|nd|rd|th)?,?\s+)?(?:19|20)\d{2}\b"
    r"|\b(?:[0-2]?\d|3[01])\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?"
    r"|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?,?\s+(?:19|20)\d{2}\b",
    re.IGNORECASE,
)
QUARTER_FISCAL_YEAR_RE = re.compile(r"\b(?:[1-4]Q|Q[1-4]|FY|CY|AY)\s*[-/]?\s*(?:19|20)\d{2}\b", re.IGNORECASE)
PAREN_CITE_SPAN_RE = re.compile(r"\([^()]{3,180}\)|\[[^\[\]]{3,180}\]")
_NON_AUTHOR_HEAD_STOPLIST = (
    r"(?:"
    r"(?:Table|Tables|Tab|Figure|Figures|Fig|Figs|Section|Sec|Equation|Eq|Model|Study|Wave|Stage|Step"
    r"|Tier|Panel|Sample|Total|Mean|Median|Baseline|Control|Treatment|Group|Cohort|CI|CrI|SD|SE|IQR"
    r"|Range|Interval|Bounds|Min|Max|Peak|Threshold|Cutoff|Urban|Rural|Scenario|Case|Cases|Count|Counts"
    r"|Size|Value|Values|Score|Scores)\b"
    r"|" + EMPIRICAL_COUNT_NOUN_BODY
    + r")"
)
PAREN_AUTHOR_YEAR_CHECK_RE = re.compile(
    r"\b(?!(?i:" + _NON_AUTHOR_HEAD_STOPLIST + r"))"
    r"[A-Z][A-Za-z'’.-]{1,}(?:[^0-9:=<>±≤≥%~≈]{0,45}?)(?:19|20)\d{2}[a-z]?\b"
)
NARRATIVE_CITE_RE = re.compile(
    r"\b(?!(?i:" + _NON_AUTHOR_HEAD_STOPLIST + r"))"
    r"[A-Z][A-Za-z'’.-]+(?:\s+(?!(?i:" + _NON_AUTHOR_HEAD_STOPLIST + r"))(?:et\s+al\.|(?:and|&)\s+(?!(?i:" + _NON_AUTHOR_HEAD_STOPLIST + r"))[A-Z][A-Za-z'’.-]+|[A-Z][A-Za-z'’.-]+)){0,3}"
    r"\s*(\(\s*(?:19|20)\d{2}[a-z]?(?:\s*[,;]\s*(?:19|20)\d{2}[a-z]?)*"
    r"(?:\s*[,:]\s*(?:pp?\.\s*)?\d+(?:\s*[–\u2012-]\s*\d+)?)?\s*\))"
)
YEAR_RANGE_CAND_RE = re.compile(r"\b((?:19|20)\d{2})\s*[–\u2012-]\s*((?:19|20)\d{2})\b")
YEAR_RANGE_TEMPORAL_CUE_RE = re.compile(
    r"\b(?:in|over|during|across|from|between|throughout|period|years?|waves?"
    r"|seasons?|decades?|historical|panel|survey(?:ed)?|spanning|calendar)\b",
    re.IGNORECASE,
)
YEAR_RANGE_EXPLICIT_TEMPORAL_RE = re.compile(
    r"\b(?:during|throughout|period|years?|waves?|seasons?|decades?|historical|panel|survey(?:ed)?|spanning|calendar)\b",
    re.IGNORECASE,
)
_PRE_RANGE_ADVERBS = (
    r"(?:\s+(?:approximately|roughly|nearly|about|around|almost|well|mostly|largely"
    r"|generally|typically|consistently|somewhere|anywhere|everywhere|strictly|just|only"
    r"|far|right|even|sharply|substantially|significantly|markedly|slightly|modestly"
    r"|rapidly|steadily|gradually|considerably|dramatically|marginally|moderately"
    r"|narrowly|widely|broadly|closely|tightly|entirely|wholly|purely|merely"
    r"|ca\.?|approx\.?))*"
)
_HEADING_COLON_PREFIX_RE = re.compile(
    r"\b(?:RQ\d*|SQ\d*|H\d+|(?:Hypothesis|Hypotheses)\s*\d*|Propositions?\s*\d*|Notes?\s*\d*|Summary|Abstract"
    r"|Highlights?(?:/KeyPoints?)?|Key\s*Points?|Gaps?|Locked\s+RQ/Goal|Supplement(?:ary)?"
    r"|Introduction|Background|Methods?|Results?|Discussion|Limitations?|Conclusions?"
    r"|(?:Figures?|Figs?\.?|Tables?|Tabs?\.?|Sections?|Secs?\.?|Subsections?|Chapters?|Equations?|Eqs?\.?|Panels?|Appendix|Appendices)"
    r"(?:\s*\(?[A-Za-z]{0,3}\d*(?:\.\d+)*[A-Za-z]?\)?(?:\s*(?:,|and|or|[–\u2012-])\s*\(?[A-Za-z]{0,3}\d+(?:\.\d+)*[A-Za-z]?\)?)*)?"
    r"|(?:Study|Studies|Waves?|Steps?|Pass(?:es)?|Stages?|Tiers?|Models?|Experiments?|Exps?\.?|Groups?|Cohorts?|Conditions?|Scenarios?|Clusters?|Arms?|Findings?)"
    r"(?:\s*\d+[A-Za-z]?(?:\s*(?:,|and|or|[–\u2012-])\s*\d+[A-Za-z]?)*)?)\s*:"
    + _PRE_RANGE_ADVERBS
    + r"\s*$",
    re.IGNORECASE,
)
_YEAR_RANGE_VERB_BODY = (
    r"(?:was|were|is|are|fell|rose|dropped|increased|decreased|declined|lay|lies|spanned"
    r"|varied|varies|varying|reached|averaged|totaled|equaled|peaked|remained|held|stayed"
    r"|stood|hovered|fluctuated)"
)
YEAR_RANGE_PRE_EXPLICIT_STAT_RE = re.compile(
    r"(?:\b(?:rang(?:e|ed|es|ing)|bound(?:s|ed)?|intervals?|CIs?|CrIs?|IQRs?|SDs?|SEs?"
    r"|Min|Max|Mean|Median)\b(?:\s*[:=±]|\s+" + _YEAR_RANGE_VERB_BODY + r"\b)?"
    r"|\b(?:Counts?|Values?|Scores?|Estimates?)\b\s*[:=±]"
    r"|[=±])"
    + _PRE_RANGE_ADVERBS
    + r"\s*$",
    re.IGNORECASE,
)
YEAR_RANGE_PRE_VERB_RE = re.compile(
    r"\b" + _YEAR_RANGE_VERB_BODY + r"\b"
    + _PRE_RANGE_ADVERBS
    + r"\s*$",
    re.IGNORECASE,
)
YEAR_RANGE_POST_EMPIRICAL_RE = re.compile(
    r"^\s*(?:ranges?|intervals?|bounds?|CIs?|CrIs?|IQRs?|confidence\s+intervals?|credible\s+intervals?"
    r"|m(?:\^?[23]|[²³])?(?:/s)?|cfs|cms|mm|cm|km(?:\^?2|²)?|ha"
    r"|kg|mg(?:/L)?|g/L|ppm|ppb|MW|kW|GW|Hz|kHz|MHz|ms|ns|bps|pts?|points?|USD|EUR)\b",
    re.IGNORECASE,
)
YEAR_RANGE_STAT_BLOCKER_RE = re.compile(
    r"(?:\b(?:Ranges?|ranged|ranging|Intervals?|Bounds?|bounded|CIs?|CrIs?|IQRs?|SDs?|SEs?"
    r"|Min|Max|Mean|Median|Counts?|Values?|Scores?"
    r"|was|were|is|are|had|has|have|reached|averaged|totaled|equaled|held|remained|showed|rose|fell)\b"
    r"|[:=<>±≤≥%~≈.,;!?)|\]]|\d)",
    re.IGNORECASE,
)
VERBAL_YEAR_SPAN_RE = re.compile(
    r"\b(?:"
    r"(?P<kind_from>from)\s+(?P<f1>(?:19|20)\d{2})(?!\.\d|,\d{3}\b|%|\s*[–\u2012-]\s*\d)\s+(?:to|through|until)\s+(?P<f2>(?:19|20)\d{2})(?!\.\d|,\d{3}\b|%|\s*[–\u2012-]\s*\d)"
    r"|(?P<kind_between>between)\s+(?P<b1>(?:19|20)\d{2})(?!\.\d|,\d{3}\b|%|\s*[–\u2012-]\s*\d)\s+and\s+(?P<b2>(?:19|20)\d{2})(?!\.\d|,\d{3}\b|%|\s*[–\u2012-]\s*\d)"
    r")\b",
    re.IGNORECASE,
)
VERBAL_BETWEEN_SCALAR_VERB_RE = re.compile(
    r"\b(?:was|were|is|are|remained|held|stayed|stood|hovered|fluctuated|lay|lies|averaged|equaled|totaled|varied|varies|spanned|spans)\b"
    + _PRE_RANGE_ADVERBS
    + r"\s*$",
    re.IGNORECASE,
)
VERBAL_STAT_SUBJ_MOTION_RE = re.compile(
    r"\b(?:mean|median|min(?:imum)?|max(?:imum)?|counts?|sample\s+sizes?|numbers?|values?|scores?|estimates?|mae|rmse|errors?|sds?|ses?|iqrs?)"
    r"(?:(?:\s+of)?(?:\s+(?:the|all|our|their|these|those|a|an|each|every))?(?:\s+(?!(?:period|years?|decades?|span|window|duration)\b)[A-Za-z-]+){1,3})?"
    + _PRE_RANGE_ADVERBS
    + r"(?:\s+(?:had|has|have|was|were))?\s+(?:rose|risen|increased|fell|fallen|falls?|decreased|dropped|declined|grew|grown|changed|shifted|varied"
    r"|was|were|is|are|remained|held|stayed|stood|hovered|fluctuated|lay|lies|averaged|equaled|totaled|spanned|spans)\b"
    + _PRE_RANGE_ADVERBS
    + r"\s*$",
    re.IGNORECASE,
)
VERBAL_PAREN_STAT_MARKER_RE = re.compile(
    r"\b(?:CIs?|CrIs?|IQRs?|Ranges?|Intervals?|Bounds?|SDs?|SEs?|Min|Max|Mean|Median|Counts?|Values?|Scores?|Estimates?)\b"
    r"|[:=<>±≤≥%~≈]",
    re.IGNORECASE,
)
TEMPORAL_PREP_YEAR_RE = re.compile(
    r"\b(?:in|during|since|until|through|year|years|surveyed\s+in|collected\s+in|published\s+in"
    r"|conducted\s+in|enacted\s+in|launched\s+in|from\s+year|circa|ca\.)\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)


def strip_citation_and_calendar_years(text: str) -> str:
    """Mask identifiable citation and calendar years with equal-length spaces while preserving empirical counts."""
    if not text:
        return text
    cur = ISO_DATE_RE.sub(lambda m: " " * len(m.group(0)), text)
    cur = MONTH_YEAR_RE.sub(lambda m: " " * len(m.group(0)), cur)
    cur = QUARTER_FISCAL_YEAR_RE.sub(lambda m: " " * len(m.group(0)), cur)

    def _mask_paren_cite(m: re.Match[str]) -> str:
        span = m.group(0)
        inner = span[1:-1]
        if not PAREN_AUTHOR_YEAR_CHECK_RE.search(inner):
            return span
        verbal_spans_in_paren = [(vm.start(), vm.end()) for vm in VERBAL_YEAR_SPAN_RE.finditer(inner)]
        inner_chars = list(inner)
        for ym in re.finditer(
            r"\b(?:19|20)\d{2}[a-z]?(?:\s*[–\u2012-]\s*(?:19|20)\d{2}[a-z]?)?"
            r"(?:\s*:\s*(?:pp?\.\s*)?\d+(?:\s*[–\u2012-]\s*\d+)?(?!\.\d|%))?\b",
            inner,
        ):
            if any(ym.start() < ve and ym.end() > vs for vs, ve in verbal_spans_in_paren):
                continue
            if re.search(r"\d\s*[–\u2012-]\s*$", inner[:ym.start()]) or re.match(r"^\s*[–\u2012-]\s*\d", inner[ym.end():]):
                continue
            clause_start = inner.rfind(";", 0, ym.start()) + 1
            semi_after = inner.find(";", ym.end())
            clause_end = semi_after if semi_after != -1 else len(inner)
            sub_clause = inner[clause_start:clause_end]
            if re.search(r"[=<>±≤≥%~≈]", sub_clause):
                continue
            if re.search(r":\s*[+−-]?(?:19|20)\d{2}\b", sub_clause):
                continue
            if re.search(r"\b[A-Za-z][A-Za-z0-9_-]*\s+(?:19|20)\d{2}\s*,\s*[A-Za-z][A-Za-z0-9_-]*\s+(?:19|20)\d{2}\b", sub_clause):
                continue
            if POST_YEAR_COUNT_LOOKAHEAD_RE.search(inner[ym.end():min(clause_end, ym.end() + 50)]):
                continue
            if re.search(r"\b" + EMPIRICAL_COUNT_NOUN_BODY + r"\s*(?:[:=]\s*)?$", inner[clause_start:ym.start()], re.IGNORECASE):
                continue
            if not PAREN_AUTHOR_YEAR_CHECK_RE.search(inner[clause_start:ym.end()]):
                continue
            inner_chars[ym.start():ym.end()] = [" "] * (ym.end() - ym.start())
        return span[0] + "".join(inner_chars) + span[-1]

    cur = PAREN_CITE_SPAN_RE.sub(_mask_paren_cite, cur)

    def _mask_narrative_cite(m: re.Match[str]) -> str:
        full = m.group(0)
        rel_s = m.start(1) - m.start(0)
        rel_e = m.end(1) - m.start(0)
        if EMPIRICAL_COUNT_NOUN_RE.search(full[:rel_s]):
            return full
        paren = full[rel_s:rel_e]
        return full[:rel_s] + "(" + (" " * (len(paren) - 2)) + ")" + full[rel_e:]

    cur = NARRATIVE_CITE_RE.sub(_mask_narrative_cite, cur)

    chars = list(cur)
    for ym in YEAR_RANGE_CAND_RE.finditer(cur):
        y1, y2 = int(ym.group(1)), int(ym.group(2))
        if y1 > y2 or (y2 - y1) > 120:
            continue
        pre_bracket = cur[:ym.start()]
        last_open_sq = pre_bracket.rfind("[")
        last_close_sq = pre_bracket.rfind("]")
        if last_open_sq > last_close_sq:
            continue
        post_win = cur[ym.end():ym.end() + 50]
        if POST_YEAR_COUNT_LOOKAHEAD_RE.search(post_win) or YEAR_RANGE_POST_EMPIRICAL_RE.search(post_win):
            continue
        win_start = max(0, ym.start() - 48)
        pre_win = cur[win_start:ym.start()]
        cues = list(YEAR_RANGE_TEMPORAL_CUE_RE.finditer(pre_win))
        if not cues:
            continue
        last_cue = cues[-1]
        gap = pre_win[last_cue.end():]
        before_cue = cur[max(0, win_start + last_cue.start() - 160):win_start + last_cue.start()]
        before_cue_unparen = before_cue
        for _ in range(3):
            nxt_bc = re.sub(r"\([^()]*\)|\[[^\[\]]*\]", " ", before_cue_unparen)
            if nxt_bc == before_cue_unparen:
                break
            before_cue_unparen = nxt_bc
        before_cue_unparen = re.sub(r"\b(?:ca|approx|e\.g|i\.e|vs|cf)\.", " ", before_cue_unparen, flags=re.IGNORECASE)
        before_cue_unparen = re.sub(
            r"\b(Figs?|Tabs?|Secs?|Eqs?|Exps?|Notes?)\.",
            r"\1",
            before_cue_unparen,
            flags=re.IGNORECASE,
        )
        clause_before_cue = re.split(r"[,;!?(\[]|(?<!\d)\.(?!\d)", before_cue_unparen)[-1]
        clause_before_cue_core = re.sub(
            r"(?:\b(?:from|in|between|over|across|the)\s+)+$",
            "",
            clause_before_cue,
            flags=re.IGNORECASE,
        )
        has_explicit_stat = bool(
            (
                YEAR_RANGE_PRE_EXPLICIT_STAT_RE.search(clause_before_cue)
                and not _HEADING_COLON_PREFIX_RE.search(clause_before_cue)
            )
            or (
                YEAR_RANGE_PRE_EXPLICIT_STAT_RE.search(clause_before_cue_core)
                and not _HEADING_COLON_PREFIX_RE.search(clause_before_cue_core)
            )
        )
        has_pre_verb = bool(
            YEAR_RANGE_PRE_VERB_RE.search(clause_before_cue)
            or YEAR_RANGE_PRE_VERB_RE.search(clause_before_cue_core)
        )
        cue_word = last_cue.group(0)
        if has_explicit_stat and not re.fullmatch(
            r"(?:during|throughout|historical|years?|decades?|calendar)", cue_word, re.IGNORECASE
        ):
            continue
        if has_pre_verb and re.fullmatch(r"(?:between|from|spanning)", cue_word, re.IGNORECASE):
            continue
        if YEAR_RANGE_STAT_BLOCKER_RE.search(gap) or EMPIRICAL_COUNT_NOUN_RE.search(gap):
            continue
        if len(re.findall(r"[A-Za-z-]+", gap)) > 2:
            continue
        chars[ym.start():ym.end()] = [" "] * (ym.end() - ym.start())
    cur = "".join(chars)

    def _enclosing_paren_span(s: str, pos_start: int, pos_end: int) -> tuple[int, int] | None:
        stack: list[int] = []
        for idx in range(pos_start):
            ch = s[idx]
            if ch == "(":
                stack.append(idx)
            elif ch == ")" and stack:
                stack.pop()
        if not stack:
            return None
        open_idx = stack[-1]
        depth = 1
        close_idx = len(s)
        for idx in range(pos_end, len(s)):
            ch = s[idx]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    close_idx = idx
                    break
        return open_idx + 1, close_idx

    def _paren_subclause_has_stat_marker(orig_s: str, cur_s: str, vm_start: int, vm_end: int) -> bool:
        pspan = _enclosing_paren_span(cur_s, vm_start, vm_end)
        if pspan is None:
            return False
        p_start, p_end = pspan
        semi_left = cur_s.rfind(";", p_start, vm_start)
        sub_start = (semi_left + 1) if semi_left != -1 else p_start
        semi_right = cur_s.find(";", vm_end, p_end)
        sub_end = semi_right if semi_right != -1 else p_end
        sub_orig = orig_s[sub_start:sub_end]
        for mm in VERBAL_PAREN_STAT_MARKER_RE.finditer(sub_orig):
            if mm.group(0) != ":":
                return True
            col_pos = mm.start()
            pre_col = sub_orig[:col_pos + 1]
            if _HEADING_COLON_PREFIX_RE.search(pre_col):
                continue
            if (
                re.search(r"\b(?:19|20)\d{2}[a-z]?\s*:$", pre_col)
                and PAREN_AUTHOR_YEAR_CHECK_RE.search(pre_col)
                and re.match(r"^\s*(?:pp?\.\s*)?[A-Za-z]?\d+", sub_orig[col_pos + 1:])
            ):
                continue
            return True
        return False

    chars = list(cur)
    protected_year_spans: set[tuple[int, int]] = set()
    for vm in VERBAL_YEAR_SPAN_RE.finditer(cur):
        is_from = vm.group("kind_from") is not None
        g1 = "f1" if is_from else "b1"
        g2 = "f2" if is_from else "b2"
        s1, e1 = vm.span(g1)
        s2, e2 = vm.span(g2)
        y1, y2 = int(vm.group(g1)), int(vm.group(g2))
        if not (1900 <= y1 < y2 <= 2099 and (y2 - y1) <= 120):
            protected_year_spans.add((s1, e1))
            protected_year_spans.add((s2, e2))
            continue
        pre_bracket = cur[:vm.start()]
        if pre_bracket.rfind("[") > pre_bracket.rfind("]"):
            protected_year_spans.add((s1, e1))
            protected_year_spans.add((s2, e2))
            continue
        if _paren_subclause_has_stat_marker(text, cur, vm.start(), vm.end()):
            protected_year_spans.add((s1, e1))
            protected_year_spans.add((s2, e2))
            continue
        post_y1 = cur[e1:e1 + 50]
        post_y2 = cur[e2:e2 + 50]
        if (
            POST_YEAR_COUNT_LOOKAHEAD_RE.search(post_y1)
            or POST_YEAR_COUNT_LOOKAHEAD_RE.search(post_y2)
            or YEAR_RANGE_POST_EMPIRICAL_RE.search(post_y2)
        ):
            protected_year_spans.add((s1, e1))
            protected_year_spans.add((s2, e2))
            continue
        before_cue = cur[max(0, vm.start() - 160):vm.start()]
        before_cue_unparen = before_cue
        for _ in range(3):
            nxt_bc = re.sub(r"\([^()]*\)|\[[^\[\]]*\]", " ", before_cue_unparen)
            if nxt_bc == before_cue_unparen:
                break
            before_cue_unparen = nxt_bc
        before_cue_unparen = re.sub(r"\b(?:ca|approx|e\.g|i\.e|vs|cf)\.", " ", before_cue_unparen, flags=re.IGNORECASE)
        before_cue_unparen = re.sub(
            r"\b(Figs?|Tabs?|Secs?|Eqs?|Exps?|Notes?)\.",
            r"\1",
            before_cue_unparen,
            flags=re.IGNORECASE,
        )
        clause_before_cue = re.split(r"[,;!?(\[]|(?<!\d)\.(?!\d)", before_cue_unparen)[-1]
        clause_before_cue_core = re.sub(
            r"(?:\b(?:from|in|between|over|across|the)\s+)+$",
            "",
            clause_before_cue,
            flags=re.IGNORECASE,
        )
        has_explicit_stat = bool(
            (
                YEAR_RANGE_PRE_EXPLICIT_STAT_RE.search(clause_before_cue)
                and not _HEADING_COLON_PREFIX_RE.search(clause_before_cue)
            )
            or (
                YEAR_RANGE_PRE_EXPLICIT_STAT_RE.search(clause_before_cue_core)
                and not _HEADING_COLON_PREFIX_RE.search(clause_before_cue_core)
            )
        )
        if has_explicit_stat:
            protected_year_spans.add((s1, e1))
            protected_year_spans.add((s2, e2))
            continue
        if VERBAL_STAT_SUBJ_MOTION_RE.search(clause_before_cue) or VERBAL_STAT_SUBJ_MOTION_RE.search(clause_before_cue_core):
            protected_year_spans.add((s1, e1))
            protected_year_spans.add((s2, e2))
            continue
        if not is_from and (
            VERBAL_BETWEEN_SCALAR_VERB_RE.search(clause_before_cue)
            or VERBAL_BETWEEN_SCALAR_VERB_RE.search(clause_before_cue_core)
        ):
            protected_year_spans.add((s1, e1))
            protected_year_spans.add((s2, e2))
            continue
        chars[s1:e1] = [" "] * (e1 - s1)
        chars[s2:e2] = [" "] * (e2 - s2)
    cur = "".join(chars)

    chars = list(cur)
    for tm in TEMPORAL_PREP_YEAR_RE.finditer(cur):
        ys, ye = tm.start(1), tm.end(1)
        if (ys, ye) in protected_year_spans:
            continue
        if re.search(r"\d\s*[–\u2012-]\s*$", cur[:ys]) or re.match(r"^\s*[–\u2012-]\s*\d", cur[ye:]):
            continue
        if POST_YEAR_COUNT_LOOKAHEAD_RE.search(cur[ye:ye + 50]):
            continue
        chars[ys:ye] = [" "] * (ye - ys)
    return "".join(chars)


IEEE_CITE_BRACKET_RE = re.compile(r"\[\s*\d+(?:\s*(?:,|[–\u2012\u2212-])\s*\d+)*\s*\]")
_PRE_BRACKET_STAT_LABEL_RE = re.compile(
    r"(?:\b(?:CIs?|CrIs?|HDIs?|PIs?|IQRs?|Ranges?|Intervals?|Bounds?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)|[=:])\s*$",
    re.IGNORECASE,
)
_PRE_BRACKET_LOCATOR_NUM_RE = re.compile(
    r"\b(?:Figures?|Figs?\.?|Tables?|Tabs?\.?|Sections?|Secs?\.?|Subsections?|Chapters?|Equations?|Eqs?\.?|Panels?|Appendix"
    r"|RQ|SQ|H|Hypothesis|Hypotheses|Proposition|Propositions|Study|Studies|Wave|Waves|Step|Steps|Pass|Stage|Stages"
    r"|Tier|Tiers|Model|Models|Experiment|Experiments|Exp\.?|Exps\.?|Group|Groups|Cohort|Cohorts|Condition|Conditions"
    r"|Scenario|Scenarios|Cluster|Clusters|Arm|Arms|Refs?|References?)"
    r"\s*(?:\(?[A-Za-z]{0,3}\d+(?:\.\d+)*[A-Za-z]?\)?\s*(?:,|and|or|[–\u2012-])\s*)*"
    r"\(?[A-Za-z]{0,3}\d+(?:\.\d+)*[A-Za-z]?\)?\s*\(?\s*$",
    re.IGNORECASE,
)
_PRE_BRACKET_POINT_EST_RE = re.compile(
    r"(?<![A-Za-z0-9.%)\]–\u2012\u2212-])((?:(?<=[\s(\[{<:=,;|/])\u2013|^\u2013|[+−-])?\$?(?:\d[\d,]*(?:\.\d+)?|\.\d+))\s*\(?\s*$"
)
_TWO_INT_SPAN_INNER_RE = re.compile(r"^\s*(\d+)\s*(?:,|[–\u2012\u2212-])\s*(\d+)\s*$")


def strip_ieee_citation_brackets(text: str) -> str:
    """Mask IEEE numeric citation brackets with equal-length spaces while preserving empirical intervals."""

    def _repl(m: re.Match[str]) -> str:
        span = m.group(0)
        inner = span[1:-1]
        pre = text[max(0, m.start() - 48):m.start()]
        if _PRE_BRACKET_STAT_LABEL_RE.search(pre):
            return span
        if re.search(r"\b\d{1,3}(?:,\d{3})+\b", inner):
            return span
        int_toks = re.findall(r"\d+", inner)
        if any(len(tok) >= 4 or int(tok) >= 1000 or int(tok) == 0 for tok in int_toks):
            return span
        two_m = _TWO_INT_SPAN_INNER_RE.match(inner)
        if two_m and not _PRE_BRACKET_LOCATOR_NUM_RE.search(pre):
            pm = _PRE_BRACKET_POINT_EST_RE.search(pre)
            if pm:
                try:
                    p_val = float(
                        pm.group(1).replace("−", "-").replace("\u2013", "-").replace(",", "").replace("$", "")
                    )
                    a_val = float(two_m.group(1))
                    b_val = float(two_m.group(2))
                    if a_val <= p_val <= b_val:
                        return span
                except ValueError:
                    pass
        return " " * len(span)

    return IEEE_CITE_BRACKET_RE.sub(_repl, text)


def _canonical_dep_number(raw_tok: str) -> tuple[str, str] | None:
    cleaned = raw_tok.replace("−", "-").replace("\u2013", "-").replace("\u2012", "-").strip().rstrip(",")
    if re.match(r"^[Nn]\s*=", cleaned):
        surface = re.sub(r"^[Nn]\s*=\s*", "", cleaned).strip().rstrip(",")
        digits = surface.replace(",", "")
        return (digits, surface) if digits else None
    unsigned = cleaned.lstrip("+-").replace(",", "").strip()
    if not unsigned:
        return None
    prefix = ""
    if unsigned.startswith("$"):
        prefix = "$"
        unsigned = unsigned[1:]
    if unsigned.startswith("."):
        unsigned = "0" + unsigned
    sci_m = re.fullmatch(r"(\d+(?:\.\d+)?)[eE]([+-]?)0*(\d+)(%?)", unsigned)
    if sci_m:
        mant, exp_sgn, exp_num, pct = sci_m.groups()
        exp_prefix = "-" if exp_sgn == "-" else ""
        unsigned = f"{mant}e{exp_prefix}{exp_num or '0'}{pct}"
    canon = (prefix + unsigned.upper()) if prefix else unsigned
    return canon, cleaned


_COORD_LOC_NOUN_PL = (
    r"(?:Figures|Figs\.|Tables|Tabs\.|Sections|Secs\.|Subsections|Chapters|Equations|Eqs\.|Panels|Appendices)"
)
_COORD_LOC_NOUN_SG = (
    r"(?:Figure|Fig\.|Table|Tab\.|Section|Sec\.|Subsection|Chapter|Equation|Eq\.|Panel|Appendix)"
)
_COORD_LOC_NOUN_ANY = rf"(?:{_COORD_LOC_NOUN_PL}|{_COORD_LOC_NOUN_SG})"

_COORD_ID_END_GUARD = r"(?![A-Za-z0-9_%]|\.\d|,\d{3}\b|\s*%)"
_COORD_MULTI_CHAR_UNIT_BODY = (
    r"(?-i:mg|kg|mcg|ug|μg|ng|pg|mL|ml|dL|dl|uL|μL|nL|mmol|μmol|umol|nmol|pmol|mol"
    r"|mM|uM|μM|nM|pM|km|cm|mm|um|μm|nm|pm|ms|us|μs|ns|ps|hr|hrs|min|mins|sec|secs"
    r"|Hz|kHz|MHz|GHz|THz|mV|kV|mA|uA|μA|mW|kW|MW|GW|kJ|MJ|kcal|cal"
    r"|Pa|hPa|kPa|MPa|GPa|mmHg|mbar|psi|dB|ppm|ppb|ppt"
    r"|GB|MB|KB|TB|GiB|MiB|KiB|bps|kbps|Mbps|Gbps)"
)
_COORD_UNIT_ONLY_GUARD = (
    rf"(?!\s+(?:(?:million|billion|trillion|thousand|fold|percent|percentage|pts?)\b"
    rf"|{_COORD_MULTI_CHAR_UNIT_BODY}\b"
    rf"|(?-i:[gLshmVWJ])/[A-Za-z0-9]+\b))"
)
_COORD_BARE_INT_POST_BOUNDARY = (
    r"(?=\s*(?:[,.;:)\]]|$|[–\u2012-]|\b(?:and|or|to|through|were|was|are|is"
    r"|show|shows|showed|shown|report|reports|reported|indicate|indicates|indicated"
    r"|summarize|summarizes|summarized|compare|compares|compared|illustrate|illustrates|illustrated"
    r"|display|displays|displayed|present|presents|presented|provide|provides|provided"
    r"|confirm|confirms|confirmed|reveal|reveals|revealed|depict|depicts|depicted|describe|describes|described)\b))"
)
_COORD_COMMA_SEP = r"\s*,(?!\d{3}\b)\s*"
_COORD_RANGE_OP = r"(?:[–\u2012-]|\s+[–\u2012-]\s+)"
_COORD_UNAMBIG_PANEL_LETTER = r"(?!(?-i:[gLshmVWJ])\b)[A-Za-z]"

_COORD_PAREN_ID = r"\((?:(?-i:[A-Z]{4,})|[A-Za-z]{1,3}|)\d+(?:\.\d+)*[A-Za-z]?\)"
_COORD_PREF_HEAD = r"(?:(?-i:[A-Z]{4,})|[A-Za-z]{1,3})\d+(?:\.\d+)*[A-Za-z]?" + _COORD_ID_END_GUARD
_COORD_PREF_TAIL = (
    r"(?!(?i:RQ|SQ|Exp)\d|(?-i:H)\d)(?:(?-i:[A-Z]{4,})|[A-Za-z]{1,3})\d+(?:\.\d+)*[A-Za-z]?"
    + _COORD_ID_END_GUARD
)
_COORD_UNAMBIG_PANEL_ID = rf"[1-9]\d*{_COORD_UNAMBIG_PANEL_LETTER}" + _COORD_ID_END_GUARD + _COORD_UNIT_ONLY_GUARD
_COORD_ANY_PANEL_ID = r"[1-9]\d*[A-Za-z]" + _COORD_ID_END_GUARD + _COORD_UNIT_ONLY_GUARD
_COORD_DOT_ID = r"[1-9]\d*\.\d+(?:\.\d+)*[A-Za-z]?" + _COORD_ID_END_GUARD + _COORD_UNIT_ONLY_GUARD
_COORD_INT_HEAD = r"\d+" + _COORD_ID_END_GUARD
_COORD_INT_TAIL = r"[1-9]\d*" + _COORD_ID_END_GUARD + _COORD_BARE_INT_POST_BOUNDARY
_COORD_SAFE_ALT_ID = rf"(?:{_COORD_PAREN_ID}|{_COORD_PREF_TAIL})"


def _coord_pl_tail(
    rng_item: str,
    pair_item: str,
    comma_item: str,
    allow_paren_close: bool = True,
) -> str:
    rng = rf"(?:{_COORD_RANGE_OP}{rng_item})"
    pair_seg = rf"{pair_item}{rng}?"
    c_seg = rf"{comma_item}{rng}?"
    no_rng_branches = [
        rf"(?:{_COORD_COMMA_SEP}{c_seg})+\s*,?\s+(?:and|or)\s+{c_seg}",
        rf"\s+(?:and|or|to|through)\s+{pair_seg}",
    ]
    after_rng_branches = [
        rf"(?:(?:{_COORD_COMMA_SEP}{c_seg}){{2,}}\s*,?\s+|{_COORD_COMMA_SEP}{c_seg}\s*,\s+)(?:and|or)\s+{c_seg}",
        rf"\s+(?:and|or)\s+{pair_seg}",
    ]
    if allow_paren_close:
        no_rng_branches.append(rf"(?:{_COORD_COMMA_SEP}{c_seg})+(?=\s*[\)\]])")
        after_rng_branches.append(rf"(?:{_COORD_COMMA_SEP}{c_seg})+(?=\s*[\)\]])")
    return rf"(?:{rng}(?:{'|'.join(after_rng_branches)})?|(?:{'|'.join(no_rng_branches)}))?"


def _coord_sg_tail(
    rng_pat: str,
    pair_item: str,
    comma_item: str | None = None,
    allow_paren_close: bool = False,
) -> str:
    pair_seg = rf"{pair_item}(?:{rng_pat})?"
    after_rng = rf"(?:\s+(?:and|or)\s+{pair_seg})?"
    no_rng_branches = [rf"\s+(?:and|or|to|through)\s+{pair_seg}"]
    if comma_item is not None:
        c_seg = rf"{comma_item}(?:{rng_pat})?"
        no_rng_branches.insert(0, rf"(?:{_COORD_COMMA_SEP}{c_seg})+\s*,?\s+(?:and|or)\s+{c_seg}")
        if allow_paren_close:
            no_rng_branches.append(rf"(?:{_COORD_COMMA_SEP}{c_seg})+(?=\s*[\)\]])")
    return rf"(?:{rng_pat}{after_rng}|(?:{'|'.join(no_rng_branches)}))?"


_PL_PANEL_COMMA_ITEM = (
    rf"(?:(?P=_pbase_pl)[A-Za-z]|(?!(?P=_pbase_pl)(?![0-9]))[1-9]\d*{_COORD_UNAMBIG_PANEL_LETTER})"
    rf"{_COORD_ID_END_GUARD}{_COORD_UNIT_ONLY_GUARD}"
)
_SG_PANEL_TAIL_ITEM = (
    rf"(?:(?P=_pbase_sg)[A-Za-z]|(?!(?P=_pbase_sg)(?![0-9]))[1-9]\d*{_COORD_UNAMBIG_PANEL_LETTER})"
    rf"{_COORD_ID_END_GUARD}{_COORD_UNIT_ONLY_GUARD}"
)
_SG_PANEL_SAME_BASE = rf"(?P=_pbase_sg)[A-Za-z]{_COORD_ID_END_GUARD}{_COORD_UNIT_ONLY_GUARD}"
_SG_INT_RNG = rf"(?:[–\u2012-]{_COORD_INT_HEAD}|\s+[–\u2012-]\s+{_COORD_INT_TAIL})"

COORD_DISPLAY_LOCATOR_BODY = (
    rf"\b{_COORD_LOC_NOUN_ANY}\s*{_COORD_PAREN_ID}{_coord_pl_tail(_COORD_PAREN_ID, _COORD_PAREN_ID, _COORD_PAREN_ID)}"
    rf"|\b{_COORD_LOC_NOUN_PL}\s*(?:"
    rf"{_COORD_PREF_HEAD}{_coord_pl_tail(_COORD_PREF_TAIL, _COORD_PREF_TAIL, _COORD_PREF_TAIL)}"
    rf"|(?P<_pbase_pl>[1-9]\d*)[A-Za-z]{_COORD_ID_END_GUARD}{_COORD_UNIT_ONLY_GUARD}"
    rf"{_coord_pl_tail(_COORD_ANY_PANEL_ID, rf'(?:{_COORD_ANY_PANEL_ID}|{_COORD_SAFE_ALT_ID})', rf'(?:{_PL_PANEL_COMMA_ITEM}|{_COORD_SAFE_ALT_ID})')}"
    rf"|{_COORD_DOT_ID}{_coord_pl_tail(_COORD_DOT_ID, rf'(?:{_COORD_DOT_ID}|{_COORD_SAFE_ALT_ID})', rf'(?:{_COORD_DOT_ID}|{_COORD_SAFE_ALT_ID})')}"
    rf"|{_COORD_INT_HEAD}{_coord_pl_tail(_COORD_INT_HEAD, rf'(?:{_COORD_INT_TAIL}|{_COORD_SAFE_ALT_ID}|{_COORD_UNAMBIG_PANEL_ID})', rf'(?:{_COORD_INT_TAIL}|{_COORD_SAFE_ALT_ID})')}"
    rf")"
    rf"|\b{_COORD_LOC_NOUN_SG}\s*(?:"
    rf"{_COORD_PREF_HEAD}{_coord_sg_tail(rf'{_COORD_RANGE_OP}{_COORD_PREF_TAIL}', _COORD_PREF_TAIL)}"
    rf"|(?P<_pbase_sg>[1-9]\d*)[A-Za-z]{_COORD_ID_END_GUARD}{_COORD_UNIT_ONLY_GUARD}"
    rf"{_coord_sg_tail(rf'{_COORD_RANGE_OP}{_SG_PANEL_TAIL_ITEM}', rf'(?:{_SG_PANEL_TAIL_ITEM}|{_COORD_SAFE_ALT_ID})', _SG_PANEL_SAME_BASE, allow_paren_close=True)}"
    rf"|{_COORD_DOT_ID}{_coord_sg_tail(rf'{_COORD_RANGE_OP}{_COORD_DOT_ID}', rf'(?:{_COORD_DOT_ID}|{_COORD_SAFE_ALT_ID})')}"
    rf"|{_COORD_INT_HEAD}{_coord_sg_tail(_SG_INT_RNG, rf'(?:{_COORD_INT_TAIL}|{_COORD_SAFE_ALT_ID}|{_COORD_UNAMBIG_PANEL_ID})')}"
    rf")"
)

DEP_LOCATOR_RE = re.compile(
    COORD_DISPLAY_LOCATOR_BODY
    + r"|\b(?:RQ|SQ|(?-i:H)|Hypothesis|Proposition|Study|Wave|Step|Pass|Stage|Tier|Model|Experiment|Exp\.?|Group|Cohort|Condition|Scenario|Cluster|Arm)\s*\d+[A-Za-z]?\b(?!\.\d|,\d{3}\b|%)"
    + r"|\[\s*(?:[PT]\d{2,5}|Note\s+\d+)\s*\]",
    re.IGNORECASE,
)
DEP_MODEL_SIZE_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9.]*(?:-[A-Za-z0-9.]+)*-\d+(?:\.\d+)?[BMKbmk]\b")
_CI_LEVEL_PCT_RE = re.compile(
    rf"\b\d{{2}}(?:\.\d+)?%(?=\s*{_CI_QUALIFIER_WORDS}(?:CIs?|CrIs?|HDIs?|PIs?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)\b)",
    re.IGNORECASE,
)
_DEP_NUM_BODY = (
    r"(?:[1-9]\d{0,2}(?:,\d{3})+(?!\d)(?:\.\d+)?"
    r"|(?:0|[1-9]\d{3,})(?:\.\d+)?"
    r"|[1-9]\d{0,2}(?:\.\d+)?(?!,\d{3}\b)"
    r"|\.\d+)"
)
_DEP_ATTACHED_UNIT_RE = re.compile(
    rf"(?<![A-Za-z\u0370-\u03ff\u0300-\u036f0-9.$%)\]])([+−-]?{_DEP_NUM_BODY}){ATTACHED_MEASUREMENT_UNIT_LOOKAHEAD}"
)
_DEP_COUNT_INT_BODY = r"(?:[1-9]\d{0,2}(?:,\d{3})+(?!\d)|[1-9]\d{3,}|[1-9]\d{1,2}(?!,\d{3}\b))"
_DEP_ANY_COUNT_INT_BODY = r"(?:[1-9]\d{0,2}(?:,\d{3})+(?!\d)|[1-9]\d{3,}|(?:0|[1-9]\d{0,2})(?!\.\d|,\d{3}\b|%))"
_DEP_EXPLICIT_INTERVAL_RE = re.compile(
    r"\b(?:CIs?|CrIs?|HDIs?|PIs?|IQRs?|Ranges?|Intervals?|Bounds?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)"
    r"\s*(?:[:=]\s*)?(?:(?:was|were|is|are|lay|ranged|ranging|spanned|spanning)\s+(?=(?:from|between)\b))?"
    r"[\[\(]?\s*(?:(?:from|in|between)\s+)?[\[\(]?\s*([+-]?" + _DEP_NUM_BODY + r")\s*(?:[–\u2012-]|,\s*|\s+to\s+|\s+and\s+)\s*([+-]?" + _DEP_NUM_BODY + r")"
    r"|\b(" + _DEP_NUM_BODY + r")\s*[–\u2012-]\s*(" + _DEP_NUM_BODY + r")\s*(?:ranges?|intervals?|bounds?|CIs?|CrIs?|HDIs?|PIs?|IQRs?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)\b",
    re.IGNORECASE,
)
_DEP_SURVIVING_BRACKET_SPAN_RE = re.compile(
    r"(?:(?<![A-Za-z0-9.%)\]])([+−-]?\$?" + _DEP_NUM_BODY + r")\s*\(?\s*)?"
    r"\[\s*([+−-]?" + _DEP_NUM_BODY + r")\s*(?:,|[–\u2012-])\s*([+−-]?" + _DEP_NUM_BODY + r")\s*\]"
)
_DEP_PARTITIVE_RE = re.compile(
    r"\b(" + _DEP_COUNT_INT_BODY + r")\s+(?:out\s+)?of\s+(?:(?:the|all|our|their|these|those)\s+)?(" + _DEP_COUNT_INT_BODY + r")\b",
    re.IGNORECASE,
)
_DEP_POST_NOUN_COUNT_RE = re.compile(
    r"\b" + EMPIRICAL_COUNT_NOUN_BODY + r"\s*[\(\[]\s*(?:[Nn]\s*=\s*)?(" + _DEP_ANY_COUNT_INT_BODY + r")\s*[\)\]]",
    re.IGNORECASE,
)
_DEP_PAREN_NOUN_COUNT_RE = re.compile(
    r"\b" + EMPIRICAL_COUNT_NOUN_BODY + r"(?:\s*[:=]\s*(" + _DEP_ANY_COUNT_INT_BODY + r")|\s+(" + _DEP_COUNT_INT_BODY + r"))\b",
    re.IGNORECASE,
)
_EXPLICIT_CI_LABEL_RE = re.compile(
    r"\b(?:CIs?|CrIs?|HDIs?|PIs?|IQRs?|Ranges?|confidence\s+intervals?|credible\s+intervals?|prediction\s+intervals?)\b",
    re.IGNORECASE,
)
_UNIT_INTERVAL_DEF_PREFIX_RE = re.compile(
    r"(?:\b(?:normaliz\w*|rescal\w*|standardiz\w*|map(?:ped|ping)?|bounded)\s+(?:to|into|onto|on|in|within)\b"
    r"(?:\s+(?:the|a|an)\b)?(?:\s+unit\b)?(?:\s+(?:intervals?|ranges?|scale|bounds?)\b)?"
    r"|\bunit\s+intervals?\b)\s*$",
    re.IGNORECASE,
)
_DEP_SINGLE_DIGIT_BOUND_OR_COUNT_RE = re.compile(
    r"\b(?:(?:lower|upper)\s+bounds?|bounds?|endpoints?|limits?|thresholds?|minimum|maximum|estimates?|values?)"
    r"(?:\s+of\s+(?:(?:the|a|an|our|their|its|this|that)\s+)?(?:(?:\d+(?:\.\d+)?%\s+)?(?:confidence|credible|prediction)\s+intervals?|CIs?|CrIs?|HDIs?|PIs?|intervals?|distributions?|estimates?))?"
    r"(?:\s+(?:for|in)\s+(?:(?:the|a|an|our|their|its)\s+)?[A-Za-z0-9_'\u2019-]+(?:\s+[A-Za-z0-9_'\u2019-]+){0,2})?"
    r"(?:\s+(?:of|at|was|is|were|are|reached|equaled|remained|near|around)\b|\s*[=:])\s*(?<![A-Za-z0-9.,$%])([+-]?\d)\b(?![.,/]\d|%)"
    r"|\b(?:intervals?|CIs?|CrIs?|HDIs?|PIs?|bounds?)"
    r"(?:\s+(?:for|of|in)\s+(?:(?:the|a|an|our|their|its)\s+)?[A-Za-z0-9_'\u2019-]+(?:\s+[A-Za-z0-9_'\u2019-]+){0,2})?"
    r"(?:\s*(?:\([^()]{1,40}\)|\[[^\[\]]{1,40}\]))?"
    r"(?:\s+(?:still|also|narrowly|barely|just|briefly|marginally|never))?"
    r"(?:\s+(?:includ(?:e|ed|es|ing)|exclud(?:e|ed|es|ing)|cross(?:ed|es|ing)?|touch(?:ed|es|ing)?|contain(?:ed|s|ing)?|straddl(?:e|ed|es|ing)|spann(?:ed|ing)|spans|overlap(?:s|ped|ping)?"
    r"|(?:did|does|do)\s+not\s+(?:include|exclude|contain|cross|overlap)"
    r"|not\s+(?:including|excluding|containing|crossing|overlapping)"
    r"|(?:remained|lay|was|were|is|are|stayed|fell|stood)\s+(?:strictly\s+)?(?:above|below|over|under))\b"
    r"|\s*(?:<=|>=|[<>≤≥]))\s*(?<![A-Za-z0-9.,$%])(0)\b(?![.,/]\d|%)"
    r"|(?<![A-Za-z0-9.,$%])([+-]?\d)\s+(?:events?|exceptions?|outliers?|failures?|cases?|deaths?|dropouts?|crossovers?)\b",
    re.IGNORECASE,
)


def _dep_zero_family(canon: str) -> str | None:
    if re.fullmatch(r"0(?:\.0+)?", canon):
        return "plain"
    if re.fullmatch(r"0(?:\.0+)?%", canon):
        return "pct"
    if re.fullmatch(r"\$0(?:\.0+)?", canon):
        return "usd"
    return None


def _extract_entities_and_numbers(text: str) -> tuple[dict[str, str], set[str]]:
    scrubbed = text.replace("\u2212", "-")
    scrubbed = DEP_MODEL_SIZE_RE.sub(" ", scrubbed)
    scrubbed = strip_citation_and_calendar_years(scrubbed)
    scrubbed = strip_ieee_citation_brackets(scrubbed)
    scrubbed = _CI_LEVEL_PCT_RE.sub("   ", scrubbed)
    scrubbed = DEP_LOCATOR_RE.sub(" ", scrubbed)
    scrubbed = re.sub(r"\b[01]\s*[–\u2012-]\s*[4579](?=-point|\s+scale)\b", " ", scrubbed, flags=re.IGNORECASE)
    scrubbed = UNARY_ENDASH_RE.sub("-", scrubbed)
    nums_by_canon: dict[str, str] = {}

    def _record_tok(raw_tok: str, allow_single_digit: bool = False) -> None:
        is_n_eq = bool(re.match(r"^[Nn]\s*=", raw_tok.strip()))
        parsed = _canonical_dep_number(raw_tok)
        if parsed is None:
            return
        canon, surface = parsed
        if not (allow_single_digit or is_n_eq) and re.fullmatch(r"\d", canon) and surface[:1] not in "+-":
            return
        # Prefer explicitly signed surface representation if present
        if canon not in nums_by_canon or (surface[:1] in "+-" and nums_by_canon[canon][:1] not in "+-"):
            nums_by_canon[canon] = surface

    for m in INFORMATIVE_NUMBER_RE.finditer(scrubbed):
        _record_tok(m.group(0))
    for um in _DEP_ATTACHED_UNIT_RE.finditer(scrubbed):
        _record_tok(um.group(1), allow_single_digit=True)
    for im in _DEP_EXPLICIT_INTERVAL_RE.finditer(scrubbed):
        lo_g = im.group(1) if im.group(1) is not None else im.group(3)
        hi_g = im.group(2) if im.group(1) is not None else im.group(4)
        lo_pos = im.start(1) if im.group(1) is not None else im.start(3)
        im_pre = scrubbed[max(0, im.start() - 65):im.start()]
        lo_pre = scrubbed[max(0, lo_pos - 65):lo_pos]
        has_intervening_punct = bool(re.search(r"[:=,;!?]", scrubbed[im.start():lo_pos]))
        if im.group(1) is not None and not has_intervening_punct:
            lo_pre = re.sub(r"(?:(?:from|in|between)\s+)?[\[\(]?\s*$", "", lo_pre, flags=re.IGNORECASE)
        if (
            (lo_g, hi_g) == ("0", "1")
            and not has_intervening_punct
            and not _EXPLICIT_CI_LABEL_RE.search(im.group(0))
            and not _EXPLICIT_CI_LABEL_RE.search(scrubbed[max(0, im.start() - 25):im.start()])
            and (
                _UNIT_INTERVAL_DEF_PREFIX_RE.search(lo_pre)
                or _UNIT_INTERVAL_DEF_PREFIX_RE.search(im_pre)
            )
        ):
            continue
        for g in im.groups():
            if g:
                _record_tok(g, allow_single_digit=True)
    for bm in _DEP_SURVIVING_BRACKET_SPAN_RE.finditer(scrubbed):
        br_pos = scrubbed.find("[", bm.start(), bm.end())
        br_pre = scrubbed[max(0, br_pos - 65):br_pos] if br_pos != -1 else ""
        if (
            bm.group(1) is None
            and br_pos != -1
            and re.fullmatch(r"\[\s*0\s*(?:,|[–\u2012-])\s*1\s*\]", scrubbed[br_pos:bm.end()])
            and not _EXPLICIT_CI_LABEL_RE.search(br_pre[-35:])
            and _UNIT_INTERVAL_DEF_PREFIX_RE.search(br_pre)
        ):
            continue
        for g in (bm.group(1), bm.group(2), bm.group(3)):
            if g:
                _record_tok(g, allow_single_digit=True)
    for sdm in _DEP_SINGLE_DIGIT_BOUND_OR_COUNT_RE.finditer(scrubbed):
        sd_tok = next((g for g in sdm.groups() if g is not None), None)
        if sd_tok:
            _record_tok(sd_tok, allow_single_digit=True)
    for prm in _DEP_PARTITIVE_RE.finditer(scrubbed):
        _record_tok(prm.group(1))
        _record_tok(prm.group(2))
    for pm in _DEP_POST_NOUN_COUNT_RE.finditer(scrubbed):
        _record_tok(pm.group(1), allow_single_digit=True)
    for enc_m in re.finditer(r"\([^()]{3,180}\)|\[[^\[\]]{3,180}\]", scrubbed):
        for nm in _DEP_PAREN_NOUN_COUNT_RE.finditer(enc_m.group(0)):
            nm_tok = nm.group(1) or nm.group(2)
            if nm_tok:
                _record_tok(nm_tok, allow_single_digit=nm.group(1) is not None)
    # Named subscales, models, groups, scenarios (capitalized tokens or hyphenated model/group IDs)
    entities: set[str] = set()
    for m in re.finditer(r"\b([A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+|[A-Z][a-z]{3,18}s?|[A-Z]{2,8})\b", text):
        tok = m.group(1)
        if tok in COMMON_CAP_STOPWORDS or tok.rstrip("s") in COMMON_CAP_STOPWORDS:
            continue
        if re.fullmatch(r"(?:19|20)\d{2}[a-z]?", tok):
            continue
        entities.add(tok)
    return nums_by_canon, entities


def compute_downstream_dependencies(
    blocks: list[dict[str, Any]],
    target_indices: list[int],
) -> list[dict[str, Any]]:
    """Find numbers and named analytical entities in target blocks also cited in Abstract/Highlights/Discussion/Conclusion."""
    target_set = set(target_indices)
    prose_indices = [
        i for i in target_indices
        if i < len(blocks) and not blocks[i]["is_heading"] and blocks[i].get("kind") != "table"
    ]
    eff_indices = prose_indices if prose_indices else [
        i for i in target_indices if i < len(blocks) and not blocks[i]["is_heading"]
    ]
    target_text = " ".join(blocks[i]["text"] for i in eff_indices)
    target_nums, target_entities = _extract_entities_and_numbers(target_text)
    if not target_nums and not target_entities:
        return []

    deps_by_item: dict[str, dict[str, Any]] = {}
    downstream_roles = {"abstract", "highlights", "discussion", "limitations", "conclusion", "results"}

    for idx, b in enumerate(blocks):
        if idx in target_set or b["is_heading"] or b["kind"] == "table":
            continue
        role = b.get("section_role", "other")
        if role not in downstream_roles:
            continue
        # For other results subsections, only track downstream subsections after target
        if role == "results" and target_indices and idx < max(target_indices):
            continue

        b_text = b["text"]
        b_nums, b_entities = _extract_entities_and_numbers(b_text)
        b_zero_fams = {zf for bk in b_nums if (zf := _dep_zero_family(bk)) is not None}
        shared_num_keys = sorted(
            tk
            for tk in target_nums
            if tk in b_nums or ((tzf := _dep_zero_family(tk)) is not None and tzf in b_zero_fams)
        )
        shared_ents = sorted(target_entities & b_entities)

        for canon_key in shared_num_keys:
            item = target_nums[canon_key]
            rec = deps_by_item.setdefault(
                canon_key,
                {"item": item, "kind": "numeric_value", "downstream_locations": []},
            )
            if len(rec["downstream_locations"]) < 4:
                rec["downstream_locations"].append(
                    {
                        "block_id": b["id"],
                        "section_role": role,
                        "section_heading": b.get("section_heading", ""),
                        "snippet": b_text[:200],
                    }
                )
        for ent in shared_ents:
            # Only flag entities that appear in substantive summary/discussion claims
            if role in {"abstract", "highlights", "discussion", "conclusion"}:
                rec = deps_by_item.setdefault(
                    ent,
                    {"item": ent, "kind": "named_subgroup_or_entity", "downstream_locations": []},
                )
                if len(rec["downstream_locations"]) < 4:
                    rec["downstream_locations"].append(
                        {
                            "block_id": b["id"],
                            "section_role": role,
                            "section_heading": b.get("section_heading", ""),
                            "snippet": b_text[:200],
                        }
                    )

    # Prioritize numeric matches first, then named entities
    ordered = sorted(
        deps_by_item.values(),
        key=lambda r: (0 if r["kind"] == "numeric_value" else 1, -len(r["downstream_locations"]), r["item"]),
    )
    return ordered[:30]


def annotate_manuscript_blocks(
    blocks: list[dict[str, Any]],
    table_captions: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Annotate blocks in-place with section_heading, section_role, and table display_key in O(blocks)."""
    current_heading = "Front Matter"
    current_role = "front_matter"
    role_stack: list[tuple[int, str]] = []
    sections: list[dict[str, Any]] = []

    heading_blocks = [b for b in blocks if b["is_heading"]]
    sole_h1_title_id: str | None = None
    if heading_blocks and heading_blocks[0].get("index") == 0:
        first_hb = heading_blocks[0]
        first_lvl = int(first_hb.get("heading_level") or 1)
        first_clean = first_hb["text"].lstrip("# ").strip()
        other_lvls: list[int] = []
        in_trailing_back_matter = False
        for hb in heading_blocks[1:]:
            hb_clean = hb["text"].lstrip("# ").strip()
            if (
                hb.get("is_synthetic_back_matter")
                or _is_resumable_back_heading(hb_clean)
                or EXCLUDED_BACK_MATTER_RE.match(hb_clean)
            ):
                if other_lvls:
                    in_trailing_back_matter = True
                continue
            if in_trailing_back_matter:
                continue
            other_lvls.append(int(hb.get("heading_level") or 1))
        first_is_non_title_role = _is_non_title_top_heading(first_clean)
        if (
            first_lvl == 1
            and other_lvls
            and all(ol >= 2 for ol in other_lvls)
            and not HEADING_RE.match(first_clean)
            and not _is_explicit_numbered_main_heading(first_clean)
            and not EXCLUDED_BACK_MATTER_RE.match(first_clean)
            and not first_is_non_title_role
        ):
            sole_h1_title_id = first_hb["id"]

    seen_main_matter = False
    in_trailing_supplement = False
    supp_top_lvl = 1

    for b in blocks:
        if b["is_heading"]:
            current_heading = b["text"].lstrip("# ").strip()
            raw_lvl = b.get("heading_level")
            lvl = int(raw_lvl) if raw_lvl is not None else 1
            if lvl <= 0:
                role_stack.clear()
                if _is_non_title_top_heading(current_heading):
                    current_role = classify_section_role(current_heading, "other")
                    role_stack.append((0, current_role))
                else:
                    current_role = "front_matter"
            elif b["id"] == sole_h1_title_id:
                role_stack.clear()
                current_role = "front_matter"
                role_stack.append((lvl, current_role))
            elif b.get("is_synthetic_back_matter"):
                role_stack.clear()
                current_role = "supplement"
                role_stack.append((lvl, current_role))
            else:
                if b.get("resumed_after_back_matter"):
                    role_stack.clear()
                while role_stack and role_stack[-1][0] >= lvl:
                    role_stack.pop()
                nearest_parent_role = next(
                    (r for _, r in reversed(role_stack) if r not in {"other", "front_matter"}),
                    "other",
                )
                if in_trailing_supplement and lvl <= supp_top_lvl:
                    nearest_parent_role = "supplement"
                current_role = classify_section_role(current_heading, nearest_parent_role)
                if not in_trailing_supplement:
                    if seen_main_matter and current_role == "supplement":
                        in_trailing_supplement = True
                        supp_top_lvl = lvl
                    elif current_role not in {
                        "front_matter",
                        "other",
                        "supplement",
                        "response_letter",
                        "cover_letter",
                    }:
                        seen_main_matter = True
                role_stack.append((lvl, current_role))
            sections.append(
                {
                    "id": b["id"],
                    "level": lvl,
                    "heading": current_heading,
                    "role": current_role,
                    "word_count": 0,
                }
            )
        else:
            b["section_heading"] = current_heading
            b["section_role"] = current_role
            if sections and b["kind"] != "table":
                sections[-1]["word_count"] += len(b["text"].split())

    pending_table_caption: tuple[str, str] | None = None
    claimed_table_keys: set[str] = set()
    pre_bound_by_dkey: dict[str, dict[str, Any]] = {}
    for b in blocks:
        if b.get("kind") == "table" and b.get("pre_bound_display_key"):
            dkey_pb = str(b["pre_bound_display_key"])
            b["display_key"] = dkey_pb
            b["caption"] = ""
            claimed_table_keys.add(dkey_pb)
            pre_bound_by_dkey.setdefault(dkey_pb, b)

    for i, b in enumerate(blocks):
        if b["is_heading"]:
            pending_table_caption = None
            continue
        txt = b["text"]

        if b["kind"] == "table":
            if b.get("pre_bound_display_key"):
                pending_table_caption = None
                continue
            if b.get("unnumbered_float_table"):
                b["display_key"] = f"Table ({b['id']})"
                b["caption"] = ""
                pending_table_caption = None
                continue
            if pending_table_caption is not None:
                t_label, cap_txt = pending_table_caption
                b["display_key"] = t_label
                b["caption"] = cap_txt
                claimed_table_keys.add(t_label)
                if table_captions is not None:
                    table_captions[b["id"]] = cap_txt
            else:
                b["display_key"] = f"Table ({b['id']})"
                b["caption"] = ""
            pending_table_caption = None
            continue

        cap_m = DISPLAY_CAPTION_START_RE.match(txt)
        if not cap_m:
            pending_table_caption = None
            continue
        parts = cap_m.group(1).split(None, 1)
        if len(parts) != 2:
            pending_table_caption = None
            continue

        dkey = _normalize_display_key(parts[0], parts[1])
        if dkey in pre_bound_by_dkey:
            pb_tbl = pre_bound_by_dkey[dkey]
            if not pb_tbl.get("caption"):
                pb_tbl["caption"] = txt
                if table_captions is not None:
                    table_captions[pb_tbl["id"]] = txt
            pending_table_caption = None
            continue
        if dkey.startswith("Table "):
            prev_b = blocks[i - 1] if i > 0 else None
            next_b = blocks[i + 1] if i + 1 < len(blocks) else None
            belongs_to_next_table = False
            if (
                prev_b is not None
                and prev_b.get("kind") == "table"
                and not prev_b.get("unnumbered_float_table")
                and prev_b.get("display_key") == f"Table ({prev_b['id']})"
                and next_b is not None
                and next_b.get("kind") == "table"
            ):
                after_next = blocks[i + 2] if i + 2 < len(blocks) else None
                after_cap_m = (
                    DISPLAY_CAPTION_START_RE.match(after_next["text"])
                    if (after_next is not None and not after_next["is_heading"] and after_next.get("kind") != "table")
                    else None
                )
                next_has_bottom_cap = bool(after_cap_m and after_cap_m.group(1).lower().startswith("tab"))
                prev_id_digits = str(prev_b.get("id", ""))[1:]
                next_id_digits = str(next_b.get("id", ""))[1:]
                if (
                    not next_has_bottom_cap
                    and prev_id_digits.isdigit()
                    and next_id_digits.isdigit()
                    and dkey == f"Table {int(next_id_digits)}"
                    and dkey != f"Table {int(prev_id_digits)}"
                ):
                    belongs_to_next_table = True

            if (
                prev_b is not None
                and prev_b.get("kind") == "table"
                and not prev_b.get("unnumbered_float_table")
                and prev_b.get("display_key") == f"Table ({prev_b['id']})"
                and dkey not in claimed_table_keys
                and not belongs_to_next_table
            ):
                prev_b["display_key"] = dkey
                prev_b["caption"] = txt
                claimed_table_keys.add(dkey)
                if table_captions is not None:
                    table_captions[prev_b["id"]] = txt
                pending_table_caption = None
            elif dkey not in claimed_table_keys:
                pending_table_caption = (dkey, txt)
            else:
                pending_table_caption = None
        else:
            pending_table_caption = None

    return sections


def _dedup_nonempty_strs(items: list[Any]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        if raw is None:
            continue
        s = re.sub(r"\s+", " ", str(raw)).strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _as_str_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return _dedup_nonempty_strs([val])
    if isinstance(val, (list, tuple, set)):
        return _dedup_nonempty_strs(list(val))
    return _dedup_nonempty_strs([val])


def _yaml_field_to_text(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, (list, tuple, set)):
        return "; ".join(_dedup_nonempty_strs(list(val)))
    s = re.sub(r"\s+", " ", str(val)).strip()
    if s in {"[]", "{}"}:
        return ""
    return s


def _yaml_field_to_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, (list, tuple, set)):
        return _dedup_nonempty_strs(list(val))
    s = re.sub(r"\s+", " ", str(val)).strip()
    if not s or s in {"[]", "{}"}:
        return []
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        parts = [p.strip().strip("\"'") for p in inner.split(",")]
        return _dedup_nonempty_strs(parts)
    return _dedup_nonempty_strs([s])


_STYLE_PROFILE_INT_KEYS = (
    "max_inline_interval_brackets",
    "max_paragraph_decimals",
    "hyphenated_token_threshold",
    "sentence_opening_words",
    "phrase_words",
    "phrase_min_occurrences",
)


def validate_state_object(st_obj: Any, state_source: Path | str = "<state>") -> dict[str, Any]:
    if not isinstance(st_obj, dict):
        raise ValueError(f"State file must contain a JSON object: {state_source}")
    if "style_profile" in st_obj and st_obj["style_profile"] is not None:
        raw_sp = st_obj["style_profile"]
        if not isinstance(raw_sp, dict):
            raise ValueError(f"State field 'style_profile' must be an object or null: {state_source}")
        for sp_int_k in _STYLE_PROFILE_INT_KEYS:
            val_i = raw_sp.get(sp_int_k)
            if val_i is None:
                continue
            if isinstance(val_i, bool) or not isinstance(val_i, (int, float, str)):
                raise ValueError(f"State style_profile[{sp_int_k!r}] must be an integer, not {type(val_i).__name__}")
            if isinstance(val_i, float):
                if not math.isfinite(val_i) or not val_i.is_integer():
                    raise ValueError(f"State style_profile[{sp_int_k!r}] must be a finite integer")
            elif isinstance(val_i, str):
                try:
                    int(val_i.strip())
                except ValueError as exc:
                    raise ValueError(f"State style_profile[{sp_int_k!r}] must be an integer") from exc
        val_f = raw_sp.get("max_decimals_per_100_words")
        if val_f is not None:
            if isinstance(val_f, bool) or not isinstance(val_f, (int, float, str)):
                raise ValueError(
                    f"State style_profile['max_decimals_per_100_words'] must be numeric, not {type(val_f).__name__}"
                )
            try:
                parsed_f = float(val_f)
            except ValueError as exc:
                raise ValueError("State style_profile['max_decimals_per_100_words'] must be numeric") from exc
            if not math.isfinite(parsed_f):
                raise ValueError("State style_profile['max_decimals_per_100_words'] must be a finite number")
    for k_col in ("semantic_locks", "terminology", "facts", "artifacts"):
        if k_col in st_obj and st_obj[k_col] is not None:
            if not isinstance(st_obj[k_col], list):
                raise ValueError(f"State field {k_col!r} must be a list or null: {state_source}")
            for entry in st_obj[k_col]:
                if not isinstance(entry, dict):
                    raise ValueError(f"State {k_col} entries must be JSON objects")
                if k_col == "artifacts":
                    for art_k in ("id", "role", "status", "path"):
                        if art_k in entry and entry[art_k] is not None and not isinstance(entry[art_k], str):
                            raise ValueError(f"State artifacts[{art_k!r}] must be a string or null")
    return st_obj


def build_architecture_spine(
    blocks: list[dict[str, Any]],
    source_sha256: str,
    stats: dict[str, Any] | None = None,
    companion_paths: list[Path] | None = None,
    state_path: Path | None = None,
    paper_dir: Path | None = None,
) -> dict[str, Any]:
    stats = stats or {}
    title = "Untitled"
    for b in blocks[:4]:
        if b["kind"] != "table":
            title = b["text"].lstrip("# ").strip()
            break

    table_captions: dict[str, str] = {}
    sections = annotate_manuscript_blocks(blocks, table_captions=table_captions)

    abstract_texts: list[str] = []
    highlights_texts: list[str] = []
    rq_locks: list[str] = []
    closing_sentences: list[str] = []   # used only when the Introduction states no question or goal
    gap_sentences: list[str] = []
    methods_subsection_leads: list[str] = []
    methods_locks: list[str] = []
    nonclaims_and_limits: list[str] = []
    acronyms: dict[str, str] = {}
    display_inventory: dict[str, str] = {}
    supplement_anchors: list[str] = []

    intro_paragraphs = [b for b in blocks if not b["is_heading"] and b["kind"] == "paragraph" and b.get("section_role") == "introduction"]
    seen_methods_subheadings: set[str] = set()

    for b in blocks:
        if b["is_heading"]:
            continue
        role = b.get("section_role", "other")
        txt = b["text"]

        if b["kind"] == "table":
            t_label = b.get("display_key") or f"Table ({b['id']})"
            cap_txt = table_captions.get(b["id"], "")
            cap_prefix = f"{cap_txt}\n" if cap_txt else ""
            display_inventory[t_label] = f"[{b['id']}] {cap_prefix}{txt}"
            continue

        cap_m = DISPLAY_CAPTION_START_RE.match(txt)
        if cap_m:
            parts = cap_m.group(1).split(None, 1)
            if len(parts) == 2:
                dkey = _normalize_display_key(parts[0], parts[1])
                existing_disp = display_inventory.get(dkey, "")
                if not re.match(r"^\[T\d+\]", existing_disp):
                    display_inventory[dkey] = f"[{b['id']}] {txt}"
                elif txt not in existing_disp:
                    m_tid = re.match(r"^(\[T\d+\])\s*(.*)$", existing_disp, flags=re.DOTALL)
                    if m_tid:
                        display_inventory[dkey] = f"{m_tid.group(1)} {txt}\n{m_tid.group(2)}"

        # Standalone equation lines like "... (1)" or "... (A1)" or "... (B1)"
        eq_end_m = re.search(r"\(([A-Z]{0,6}\d{1,3}[a-z]?)\)\s*$", txt)
        if eq_end_m and len(txt) <= 220 and any(op in txt for op in ("=", "≤", "≥", "<", ">", "≈", "≠", "≡", "∼", "∝", "∈")):
            eq_num_norm = _normalize_display_id_prefix(eq_end_m.group(1))
            display_inventory[f"Equation ({eq_num_norm})"] = f"[{b['id']}|{b.get('section_heading','')}] {txt}"

        for m in ACRONYM_DEF_RE.finditer(txt):
            acronyms.setdefault(m.group(2), m.group(1).strip())

        if role == "abstract" and len(abstract_texts) < 4:
            abstract_texts.append(f"[{b['id']}] {txt}")
        elif role == "highlights":
            highlights_texts.append(f"[{b['id']}] {txt}")
        elif role == "introduction":
            sents = split_sentences(txt)
            is_closing_intro = bool(intro_paragraphs and b["id"] in {p["id"] for p in intro_paragraphs[-2:]})
            for s in sents:
                # Questions listed after "We ask the following questions" carry no label of their own.
                if RQ_RE.search(s) or rq_locks and s.rstrip("*_ ").endswith(("?", "？")):
                    rq_locks.append(f"[{b['id']}] {s}")
                elif GAP_RE.search(s) and len(gap_sentences) < 5:
                    gap_sentences.append(f"[{b['id']}] {s}")
                elif is_closing_intro and len(closing_sentences) < 2 and len(s.split()) >= 10:
                    closing_sentences.append(f"[{b['id']}] {s}")
                if NONCLAIM_RE.search(s) and len(nonclaims_and_limits) < 12:
                    nonclaims_and_limits.append(f"[{b['id']}|Intro] {s}")
        elif role == "methods":
            sents = split_sentences(txt)
            sub_h = b.get("section_heading", "Methods")
            if sents and sub_h not in seen_methods_subheadings:
                seen_methods_subheadings.add(sub_h)
                methods_subsection_leads.append(f"[{b['id']}|{sub_h}] {sents[0]}")
            for s in sents:
                if METHODS_STRUCTURAL_RE.search(s) and len(methods_locks) < 14:
                    methods_locks.append(f"[{b['id']}|{sub_h}] {s}")
                if NONCLAIM_RE.search(s) and len(nonclaims_and_limits) < 10:
                    nonclaims_and_limits.append(f"[{b['id']}|Methods] {s}")
        elif role in {"limitations", "discussion", "conclusion"}:
            for s in split_sentences(txt):
                if (NONCLAIM_RE.search(s) or role == "limitations") and len(nonclaims_and_limits) < 12:
                    nonclaims_and_limits.append(f"[{b['id']}|{b.get('section_heading','')}] {s}")
        elif role == "supplement":
            # Full block retention (no arbitrary 360-character mid-sentence cut)
            supplement_anchors.append(f"[{b['id']}|{b.get('section_heading','')}] {txt}")

    companion_slices, companion_hashes = _load_companion_displays(companion_paths or [])
    for dkey, slice_txt in companion_slices.items():
        if dkey in display_inventory:
            display_inventory[dkey] = display_inventory[dkey] + "\n" + slice_txt
        else:
            display_inventory[dkey] = slice_txt

    external_memory: dict[str, Any] = {
        "state_locks": [],
        "paper_claims": [],
        "paper_figures": [],
        "paper_claim_records": [],
        "paper_figure_records": [],
    }
    if state_path is not None:
        if not state_path.is_file():
            raise FileNotFoundError(f"State file not found: {state_path}")
        st_obj = validate_state_object(json.loads(state_path.read_text(encoding="utf-8")), state_path)
        for lock in (st_obj.get("semantic_locks") or []):
            lcanon_raw = lock.get("canonical") if isinstance(lock, dict) else None
            if isinstance(lock, dict) and lcanon_raw is not None and str(lcanon_raw).strip():
                lid = re.sub(r"\s+", " ", str(lock.get("id") or lock.get("term") or "LOCK")).strip()
                lkind = re.sub(r"\s+", " ", str(lock.get("kind") or "lock")).strip()
                lcanon = re.sub(r"\s+", " ", str(lcanon_raw)).strip()
                lforb = _as_str_list(lock.get("forbidden_variants"))
                lroles = _as_str_list(lock.get("required_roles"))
                lscope = f" [scope: {', '.join(lroles)}]" if lroles else ""
                lnote = f" (forbid: {', '.join(lforb)})" if lforb else ""
                external_memory["state_locks"].append(f"[{lid}:{lkind}]{lscope} {lcanon}{lnote}")
        for term in (st_obj.get("terminology") or []):
            if not isinstance(term, dict):
                continue
            pref_raw = term.get("preferred")
            preferred = re.sub(r"\s+", " ", str(pref_raw)).strip() if pref_raw is not None else ""
            stat_raw = term.get("status")
            t_status = str(stat_raw).strip().upper() if stat_raw is not None else ""
            if preferred and t_status != "PROPOSED":
                tid = re.sub(r"\s+", " ", str(term.get("id") or term.get("concept") or "term")).strip()
                raw_prohib = (
                    _as_str_list(term.get("prohibited"))
                    + _as_str_list(term.get("avoid"))
                    + _as_str_list(term.get("forbidden"))
                )
                prohib_list = _dedup_nonempty_strs(raw_prohib)
                troles = _as_str_list(term.get("scope_roles"))
                tscope = f" [scope: {', '.join(troles)}]" if troles else ""
                note = f" (prohibit: {', '.join(prohib_list)})" if prohib_list else ""
                external_memory["state_locks"].append(f"[TERM:{tid}]{tscope} {preferred}{note}")
        for fact in (st_obj.get("facts") or []):
            if not isinstance(fact, dict):
                continue
            fid = re.sub(r"\s+", " ", str(fact.get("id") or "fact")).strip()
            f_primary = re.sub(r"\s+", " ", str(fact.get("canonical") or fact.get("statement") or fact.get("value") or "")).strip()
            if not f_primary and fact.get("expected_strings"):
                f_primary = "; ".join(_as_str_list(fact.get("expected_strings")))
            f_forb = _as_str_list(fact.get("forbidden_strings"))
            if f_primary or f_forb:
                f_body = f_primary if f_primary else "registered fact constraint"
                froles = _as_str_list(fact.get("scope_roles"))
                fscope = f" [scope: {', '.join(froles)}]" if froles else ""
                f_note = f" (forbid: {', '.join(f_forb)})" if f_forb else ""
                external_memory["state_locks"].append(f"[FACT:{fid}]{fscope} {f_body}{f_note}")

    if paper_dir is not None:
        if not paper_dir.is_dir():
            raise FileNotFoundError(f"Paper memory directory not found: {paper_dir}")
        for rec in _load_simple_yaml_records(paper_dir / "claims.yml")[:250]:
            cid = re.sub(r"\s+", " ", str(rec.get("id") or "C?")).strip() or "C?"
            stmt = _yaml_field_to_text(rec.get("statement") or rec.get("claim") or rec.get("text"))
            raw_status = rec.get("status")
            status = _yaml_field_to_text(raw_status) if raw_status is not None else ""
            if stmt:
                fmt_claim = f"[{cid}{':' + status if status else ''}] {stmt}"
                external_memory["paper_claims"].append(fmt_claim)
                external_memory["paper_claim_records"].append(
                    {
                        "id": cid,
                        "status": status,
                        "formatted": fmt_claim,
                        "text": stmt,
                        "sentence": _yaml_field_to_text(rec.get("sentence_in_manuscript")),
                        "anchors": _dedup_nonempty_strs(
                            _yaml_field_to_list(rec.get("manuscript_anchors"))
                            + _yaml_field_to_list(rec.get("anchors"))
                            + _yaml_field_to_list(rec.get("anchor"))
                            + _yaml_field_to_list(rec.get("block_ids"))
                            + _yaml_field_to_list(rec.get("block_id"))
                            + _yaml_field_to_list(rec.get("locator"))
                            + _yaml_field_to_list(rec.get("target"))
                        ),
                        "section": _dedup_nonempty_strs(
                            _yaml_field_to_list(rec.get("section"))
                            + _yaml_field_to_list(rec.get("section_role"))
                            + _yaml_field_to_list(rec.get("scope_roles"))
                            + _yaml_field_to_list(rec.get("roles"))
                            + _yaml_field_to_list(rec.get("role"))
                        ),
                        "displays": _dedup_nonempty_strs(
                            _yaml_field_to_list(rec.get("figure_or_table"))
                            + _yaml_field_to_list(rec.get("figures"))
                            + _yaml_field_to_list(rec.get("figure"))
                            + _yaml_field_to_list(rec.get("tables"))
                            + _yaml_field_to_list(rec.get("table"))
                            + _yaml_field_to_list(rec.get("displays"))
                            + _yaml_field_to_list(rec.get("display"))
                        ),
                    }
                )
        for rec in _load_simple_yaml_records(paper_dir / "figures.yml")[:250]:
            fid = re.sub(r"\s+", " ", str(rec.get("id") or "F?")).strip() or "F?"
            desc = (
                _yaml_field_to_text(rec.get("key_numbers"))
                or _yaml_field_to_text(rec.get("caption"))
                or _yaml_field_to_text(rec.get("summary"))
            )
            if desc:
                raw_f_status = rec.get("status")
                f_status = _yaml_field_to_text(raw_f_status) if raw_f_status is not None else ""
                fmt_fig = f"[{fid}{':' + f_status if f_status else ''}] {desc}"
                cap_extra = (
                    _yaml_field_to_text(rec.get("caption"))
                    or _yaml_field_to_text(rec.get("caption_in_manuscript"))
                    or _yaml_field_to_text(rec.get("summary"))
                )
                panels_extra = _yaml_field_to_text(rec.get("panels"))
                aux_caption = "; ".join(p for p in (cap_extra, panels_extra) if p and p != desc)
                external_memory["paper_figures"].append(fmt_fig)
                external_memory["paper_figure_records"].append(
                    {
                        "id": fid,
                        "status": f_status,
                        "formatted": fmt_fig,
                        "text": desc,
                        "caption": aux_caption,
                        "anchors": _dedup_nonempty_strs(
                            _yaml_field_to_list(rec.get("manuscript_anchors"))
                            + _yaml_field_to_list(rec.get("anchors"))
                            + _yaml_field_to_list(rec.get("anchor"))
                            + _yaml_field_to_list(rec.get("block_ids"))
                            + _yaml_field_to_list(rec.get("block_id"))
                            + _yaml_field_to_list(rec.get("locator"))
                        ),
                        "section": _dedup_nonempty_strs(
                            _yaml_field_to_list(rec.get("section"))
                            + _yaml_field_to_list(rec.get("section_role"))
                            + _yaml_field_to_list(rec.get("scope_roles"))
                        ),
                        "displays": _dedup_nonempty_strs(
                            _yaml_field_to_list(rec.get("display"))
                            + _yaml_field_to_list(rec.get("displays"))
                        ),
                        "supports_claims": _dedup_nonempty_strs(
                            _yaml_field_to_list(rec.get("supports_claims"))
                            + _yaml_field_to_list(rec.get("claims"))
                        ),
                    }
                )

    external_memory["state_locks"] = _dedup_nonempty_strs(external_memory["state_locks"])
    external_memory["paper_claim_records"] = _dedup_claim_records(external_memory["paper_claim_records"])
    external_memory["paper_claims"] = [r["formatted"] for r in external_memory["paper_claim_records"]]
    external_memory["paper_figure_records"] = _dedup_figure_records(external_memory["paper_figure_records"])
    external_memory["paper_figures"] = [r["formatted"] for r in external_memory["paper_figure_records"]]

    def dedup(items: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for x in items:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    # Map explicit RQ/SQ/H labels across Results/Discussion sections
    if not intro_paragraphs and not rq_locks:   # a lone section, or a draft without an Introduction heading
        lone = {"other", "front_matter"}
        asking = False
        for b in blocks:
            if b["is_heading"] or b["kind"] != "paragraph" or b.get("section_role", "other") not in lone:
                continue
            for s in split_sentences(b["text"]):
                if RQ_RE.search(s) or asking and s.rstrip("*_ ").endswith(("?", "？")):
                    asking = True
                    rq_locks.append(f"[{b['id']}] {s}")
                elif GAP_RE.search(s) and len(gap_sentences) < 5:
                    gap_sentences.append(f"[{b['id']}] {s}")
    if not rq_locks:
        rq_locks = closing_sentences
    rq_labels = sorted(set(re.findall(r"\b(?:RQ|SQ|H)\d+[a-z]?\b", " ".join(rq_locks), re.IGNORECASE)))
    results_text = " ".join(b["text"] for b in blocks if not b["is_heading"] and b.get("section_role") in {"results", "discussion"})
    unmapped_rqs = [lbl for lbl in rq_labels if not re.search(rf"\b{re.escape(lbl)}\b", results_text, re.IGNORECASE)]

    return {
        "schema": "manuscript_architecture_spine.v2",
        "source_sha256": source_sha256,
        "companion_sha256": companion_hashes,
        "title": title,
        "total_blocks": len(blocks),
        "total_words": sum(len(b["text"].split()) for b in blocks if not b["is_heading"] and b["kind"] != "table"),
        "extraction_stats": {
            "omath_count": stats.get("omath_count", 0),
            "table_count": stats.get("table_count", 0),
            "skipped_reference_blocks": stats.get("skipped_reference_blocks", 0),
        },
        "section_map": sections,
        "summary_claims_digest": {
            "abstract": abstract_texts,
            "highlights": highlights_texts,
        },
        "research_framing_contract": {
            "gap_and_motivation": dedup(gap_sentences),
            "locked_questions_and_goals": dedup(rq_locks),
            "unmapped_rq_labels_in_results": unmapped_rqs,
        },
        "methods_and_identification_locks": dedup(methods_subsection_leads + methods_locks),
        "display_inventory": display_inventory,
        "supplement_evidence_anchors": dedup(supplement_anchors),
        "inference_boundaries_and_nonclaims": dedup(nonclaims_and_limits),
        "defined_acronyms": acronyms,
        "external_memory": external_memory,
    }


def locate_target_blocks(blocks: list[dict[str, Any]], target_locator: str) -> list[int]:
    """Locate a section/subsection by heading substring or block ID range (e.g., P050..P055)."""
    loc = target_locator.strip()
    range_m = re.fullmatch(r"([PT]\d{2,5})(?:\s*\.\.\s*|\s*-\s*)([PT]\d{2,5})", loc, re.IGNORECASE)
    if range_m:
        start_id, end_id = range_m.group(1).upper(), range_m.group(2).upper()
        id_to_pos = {b["id"].upper(): i for i, b in enumerate(blocks)}
        if start_id not in id_to_pos or end_id not in id_to_pos:
            raise ValueError(f"Target block range {target_locator!r} not found in manuscript")
        start_pos, end_pos = id_to_pos[start_id], id_to_pos[end_id]
        if start_pos > end_pos:
            raise ValueError(f"Target block range {target_locator!r} has start after end")
        return list(range(start_pos, end_pos + 1))

    single_id_m = re.fullmatch(r"[PT]\d{2,5}", loc, re.IGNORECASE)
    if single_id_m:
        indices = [i for i, b in enumerate(blocks) if b["id"].upper() == loc.upper()]
        if indices:
            return indices
        raise ValueError(f"Target block ID {target_locator!r} not found in manuscript")

    target_indices: list[int] = []
    in_target = False
    target_level = 1
    for i, b in enumerate(blocks):
        if b["is_heading"]:
            raw_lvl = b.get("heading_level")
            lvl = int(raw_lvl) if raw_lvl is not None else 1
            if not in_target and loc.lower() in b["text"].lower():
                in_target = True
                target_level = lvl
                target_indices.append(i)
            elif in_target:
                if lvl <= target_level:
                    break
                target_indices.append(i)
        elif in_target:
            target_indices.append(i)

    if not target_indices:
        # Fallback: substring search in body paragraphs
        for i, b in enumerate(blocks):
            if loc.lower() in b["text"].lower():
                return [i]
        raise ValueError(f"Target locator {target_locator!r} not found in manuscript")
    return target_indices


def select_relevant_displays(
    blocks: list[dict[str, Any]],
    target_blocks: list[dict[str, Any]],
    spine: dict[str, Any],
) -> list[tuple[str, str]]:
    target_text = " ".join(b["text"] for b in target_blocks)
    cited_keys: list[str] = []
    for m in DISPLAY_REF_RE.finditer(target_text):
        key = _normalize_display_key(m.group(1), m.group(2))
        if key not in cited_keys:
            cited_keys.append(key)

    full_tables_by_key = {
        b.get("display_key"): f"[{b['id']}]\n{b['text']}"
        for b in blocks
        if b.get("kind") == "table" and b.get("display_key")
    }
    selected: list[tuple[str, str]] = []
    seen_selected: set[str] = set()
    inventory: dict[str, str] = spine.get("display_inventory", {})
    for key in cited_keys:
        if key in seen_selected:
            continue
        if key in full_tables_by_key:
            cap = inventory.get(key, "").splitlines()[0] if key in inventory else ""
            val = (cap + "\n" + full_tables_by_key[key]).strip()
            selected.append((key, val))
            seen_selected.add(key)
        elif key in inventory:
            selected.append((key, inventory[key]))
            seen_selected.add(key)
        else:
            base_key = re.sub(r"(\d)[A-Za-z](\)?)$", r"\1\2", key)
            if base_key in seen_selected:
                continue
            if base_key in full_tables_by_key:
                cap = inventory.get(base_key, "").splitlines()[0] if base_key in inventory else ""
                selected.append((base_key, (cap + "\n" + full_tables_by_key[base_key]).strip()))
                seen_selected.add(base_key)
            elif base_key in inventory:
                selected.append((base_key, inventory[base_key]))
                seen_selected.add(base_key)
            elif base_key.startswith("Table ") and base_key.split()[-1].isdigit():
                fallback_tid = f"Table (T{int(base_key.split()[-1]):02d})"
                if fallback_tid in full_tables_by_key and fallback_tid not in seen_selected:
                    selected.append((base_key, full_tables_by_key[fallback_tid]))
                    seen_selected.add(base_key)
                    seen_selected.add(fallback_tid)

    cited_nums = {
        re.sub(r"[A-Za-z]$", "", ref_k.split()[-1]).upper()
        for ref_k in cited_keys
        if ref_k.split()
    }
    for k, v in inventory.items():
        if k in dict(selected):
            continue
        if k.startswith("[Companion") or ":" in k:
            tokens_in_k = {t.upper() for t in re.findall(r"[A-Za-z]{0,3}\d+", k)}
            if cited_nums & tokens_in_k:
                selected.append((k, v))

    # Ensure any table directly embedded inside target_blocks is included once in Section 5
    selected_keys = {k for k, _ in selected}
    for tb in target_blocks:
        if tb.get("kind") == "table":
            tkey = tb.get("display_key") or f"Table ({tb['id']})"
            if tkey not in selected_keys and f"[{tb['id']}]" not in " ".join(v for _, v in selected):
                tb_cap = str(tb.get("caption") or "").strip()
                if not tb_cap and tkey in inventory:
                    inv_first = re.sub(rf"^\[{re.escape(tb['id'])}\]\s*", "", inventory[tkey].splitlines()[0]).strip()
                    if DISPLAY_CAPTION_START_RE.match(inv_first):
                        tb_cap = inv_first
                val = f"[{tb['id']}] {tb_cap}\n[{tb['id']}]\n{tb['text']}" if tb_cap else f"[{tb['id']}]\n{tb['text']}"
                selected.append((tkey, val))
                selected_keys.add(tkey)
    return selected


def _boundary_excerpt(block: dict[str, Any], keep_end: bool, compact: bool) -> str:
    txt = block["text"]
    if not compact or block["is_heading"]:
        return txt
    sents = split_sentences(txt)
    if len(sents) <= 2:
        return txt
    return ("... " + " ".join(sents[-2:])) if keep_end else (" ".join(sents[:2]) + " ...")


def resolve_block_selectors(blocks: list[dict[str, Any]], selectors: list[str]) -> list[int]:
    """Resolve one or more block IDs, ranges, or heading locators into sorted unique block indices."""
    resolved: list[int] = []
    seen: set[int] = set()
    for raw_sel in selectors:
        sel = str(raw_sel).strip()
        if not sel:
            continue
        for idx in locate_target_blocks(blocks, sel):
            if idx not in seen:
                seen.add(idx)
                resolved.append(idx)
    if not resolved:
        raise ValueError(f"No blocks matched selectors: {selectors!r}")
    resolved.sort()
    return resolved


def _discover_ledger_path(manuscript_path: Path, ledger_path: Path | None = None) -> Path | None:
    """Resolve explicit --ledger path or read-only auto-discover .writing/<stem>.ledger.json if present."""
    if ledger_path is not None:
        if not ledger_path.is_file():
            raise FileNotFoundError(f"Ledger file not found: {ledger_path}")
        return ledger_path
    auto_ledger = manuscript_path.parent / ".writing" / f"{manuscript_path.stem}.ledger.json"
    return auto_ledger if auto_ledger.is_file() else None


def _load_ledger_object(ledger_path: Path | None) -> dict[str, Any] | None:
    if ledger_path is None:
        return None
    obj = json.loads(ledger_path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError(f"Ledger file must contain a JSON object: {ledger_path}")
    return obj


_RUNTIME_STYLE_REGISTRY: dict[int, tuple[dict[str, Any] | None, dict[str, Any] | None, Path | None]] = {}


def _register_runtime_style_context(
    spine: dict[str, Any],
    style_profile: dict[str, Any] | None,
    ledger_obj: dict[str, Any] | None,
    ledger_path: Path | None,
) -> None:
    if len(_RUNTIME_STYLE_REGISTRY) >= 64:
        _RUNTIME_STYLE_REGISTRY.clear()
    _RUNTIME_STYLE_REGISTRY[id(spine)] = (style_profile, ledger_obj, ledger_path)


def _extract_active_style_hints(
    style_profile: dict[str, Any] | None,
    ledger_obj: dict[str, Any] | None,
    target_roles: list[str],
) -> list[str]:
    hints: list[str] = []
    sp = style_profile if isinstance(style_profile, dict) else {}
    if sp:
        lv = str(sp.get("language_variant") or "").strip()
        if lv:
            hints.append(f"Language variant: {lv}")
        cap_parts: list[str] = []
        for k in ("max_inline_interval_brackets", "max_paragraph_decimals", "max_decimals_per_100_words"):
            if sp.get(k) is not None:
                cap_parts.append(f"{k}={sp[k]}")
        if cap_parts:
            hints.append("Style profile caps: " + ", ".join(cap_parts))
        disc = _as_str_list(sp.get("discouraged_phrases"))[:6]
        if disc:
            hints.append("Discouraged phrases: " + "; ".join(disc))
        comp = _as_str_list(sp.get("preferred_open_compounds"))[:6]
        if comp:
            hints.append("Preferred open compounds: " + "; ".join(comp))

    lg = ledger_obj if isinstance(ledger_obj, dict) else {}
    if lg:
        caps = lg.get("active_style_caps")
        if isinstance(caps, dict) and caps:
            cap_str = ", ".join(f"{k}={v}" for k, v in sorted(caps.items()) if v is not None)
            if cap_str:
                hints.append(f"Ledger style caps: {cap_str}")
        norm_roles = {r.strip().casefold() for r in target_roles if r and r.strip()}
        for rule in (lg.get("learned_anti_regression_rules") or []):
            if not isinstance(rule, dict):
                continue
            if not rule.get("active", True) or rule.get("superseded_by"):
                continue
            scope_roles = [str(r).strip().casefold() for r in (rule.get("scope_roles") or []) if str(r).strip()]
            if scope_roles and norm_roles and not (set(scope_roles) & norm_roles):
                continue
            rid = str(rule.get("id") or "RULE").strip()
            rkind = str(rule.get("kind") or "anti_regression").strip()
            rsev = str(rule.get("severity") or "advisory").strip()
            rtext = re.sub(r"\s+", " ", str(rule.get("text") or rule.get("rule") or "")).strip()
            if rtext:
                hints.append(f"[{rid}:{rkind}/{rsev}] {rtext}")
    return hints


def _compute_envelope_inputs_sha256(
    spine_inputs_sha256: str,
    style_profile: dict[str, Any] | None,
    ledger_obj: dict[str, Any] | None,
    target_key: str,
    frozen_ids: list[str],
    mode: str,
    readers: str | None = None,
    exemplar_style: str | None = None,
    exemplar_profile_sha256: str | None = None,
    onboarding_reminder: str | None = None,
) -> str:
    active_rules_payload = {
        "style_profile": style_profile or {},
        "active_style_caps": (ledger_obj or {}).get("active_style_caps") or {},
        "active_rules": [
            {
                "id": r.get("id"),
                "text": r.get("text") or r.get("rule"),
                "scope_roles": sorted(str(x) for x in (r.get("scope_roles") or [])),
                "kind": r.get("kind"),
                "severity": r.get("severity"),
            }
            for r in ((ledger_obj or {}).get("learned_anti_regression_rules") or [])
            if isinstance(r, dict) and r.get("active", True) and not r.get("superseded_by")
        ],
    }
    payload = {
        "spine_inputs_sha256": spine_inputs_sha256,
        "canonical_style_ledger": active_rules_payload,
        "target": target_key,
        "frozen_blocks": sorted(frozen_ids),
        "mode": mode,
        "tool_version": TOOL_VERSION,
        **({"readers": readers} if readers else {}),
        **({"exemplar_style": exemplar_style} if exemplar_style else {}),
        **({"exemplar_profile_sha256": exemplar_profile_sha256} if exemplar_profile_sha256 else {}),
        **({"onboarding_reminder": onboarding_reminder} if onboarding_reminder else {}),
    }
    return sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


_EXT_MEMORY_STOPWORDS = frozenset({
    "about", "above", "across", "after", "against", "also", "among", "around",
    "because", "before", "below", "between", "both", "cannot", "could", "does",
    "during", "each", "either", "figure", "figures", "first", "found", "from",
    "further", "given", "have", "having", "however", "into", "more", "most",
    "neither", "only", "other", "others", "over", "paper", "result", "results",
    "same", "section", "sections", "show", "showed", "shown", "shows", "since",
    "some", "study", "such", "table", "tables", "than", "that", "their", "them",
    "then", "there", "these", "they", "this", "those", "through", "under",
    "using", "very", "were", "what", "when", "where", "which", "while", "with",
    "within", "without", "would",
})

_KNOWN_SECTION_ROLES = frozenset({
    "abstract", "highlights", "introduction", "methods", "results",
    "discussion", "limitations", "conclusion", "supplement", "displays",
    "response_letter", "cover_letter",
})

_GENERIC_SECTION_HEADING_PHRASES = _KNOWN_SECTION_ROLES | frozenset({
    "result",
    "finding",
    "findings",
    "method",
    "methodology",
    "background",
    "motivation",
    "literature review",
    "related work",
    "conclusions",
    "concluding remarks",
    "limitation",
    "study limitations",
    "materials and methods",
    "data and methods",
    "results and discussion",
    "discussion and conclusions",
    "supporting information",
    "supplementary material",
    "supplementary materials",
    "supplementary information",
    "appendix",
    "appendices",
    "figures",
    "tables",
    "figure captions",
    "key points",
    "highlight",
})


def _extract_ext_memory_terms(text: str, extra_words: set[str] | None = None) -> set[str]:
    words = {
        w.lower()
        for w in re.findall(r"[A-Za-z]{4,}", text)
        if w.lower() not in _EXT_MEMORY_STOPWORDS
    }
    if extra_words:
        words |= {w.lower() for w in extra_words if w.lower() not in _EXT_MEMORY_STOPWORDS}
    acronyms = {
        w.lower()
        for w in re.findall(r"\b(?:[A-Z][A-Z0-9-]{1,9}|(?:RQ|SQ|H)\d+[a-z]?)\b", text)
        if len(w) >= 2 and w.lower() not in _EXT_MEMORY_STOPWORDS
    }
    cjk_tokens: set[str] = set()
    for run in re.findall(r"[\u3400-\u9fff]{2,}", text):
        if len(run) <= 4:
            cjk_tokens.add(run)
        for k in range(len(run) - 1):
            cjk_tokens.add(run[k : k + 2])
    return words | acronyms | cjk_tokens


def _extract_ext_memory_numbers(text: str) -> set[str]:
    """Extract one canonical key per distinct numeric magnitude (no triple-counting negative percentages)."""
    nums: set[str] = set()
    for sign_raw, mag_raw in re.findall(
        r"(?<![A-Za-z0-9_])([+−-]?)(\d[\d,]*(?:\.\d+)?%?)(?![A-Za-z0-9_])",
        text,
    ):
        mag = mag_raw.replace(",", "")
        sign = "-" if sign_raw in {"-", "−"} else ""
        bare = mag.rstrip("%")
        if "." in bare or len(bare) >= 2:
            nums.add(bare)
        elif mag.endswith("%"):
            nums.add(f"{bare}%")
        elif sign == "-":
            nums.add(f"-{bare}")
    return nums


def _strip_matching_outer_wrappers(raw: str) -> str:
    s = raw.strip()
    while len(s) >= 2 and (
        (s[0] == "[" and s[-1] == "]" and _is_balanced_outer(s, "[", "]"))
        or (s[0] == "(" and s[-1] == ")" and _is_balanced_outer(s, "(", ")"))
    ):
        s = s[1:-1].strip()
    return s


def _norm_ext_display_num(num_part: str) -> set[str]:
    clean = _strip_matching_outer_wrappers(num_part).upper()
    if not clean:
        return set()
    m = re.fullmatch(r"([A-Z]*)0*(\d+)([A-Z]?)", clean)
    if not m:
        return {clean}
    prefix, digits, panel = m.group(1), m.group(2), m.group(3)
    out = {f"{prefix}{digits}{panel}"}
    if panel:
        out.add(f"{prefix}{digits}")
    return out


def _canonical_display_tokens_from_id(raw_id: str) -> set[str]:
    s = _strip_matching_outer_wrappers(raw_id)
    if not s:
        return set()
    m_emb_tbl = re.fullmatch(r"Table\s+\((T0*(\d+))\)", s, re.IGNORECASE)
    if m_emb_tbl:
        return {f"TAB:{m_emb_tbl.group(1).upper()}", f"TAB:{int(m_emb_tbl.group(2))}"}
    m_fig = re.fullmatch(
        r"(?:(?:figures?|figs\.?)[_\s.-]+|(?:figure|fig\.?|f)[_\s.-]*)([A-Za-z]{0,3}\d+[A-Za-z]?)",
        s,
        re.IGNORECASE,
    )
    if m_fig:
        return {f"FIG:{n}" for n in _norm_ext_display_num(m_fig.group(1))}
    m_tab = re.fullmatch(
        r"(?:(?:tables?|tabs\.?)[_\s.-]+|(?:table|tab\.?|t)[_\s.-]*)([A-Za-z]{0,3}\d+[A-Za-z]?)",
        s,
        re.IGNORECASE,
    )
    if m_tab:
        return {f"TAB:{n}" for n in _norm_ext_display_num(m_tab.group(1))}
    m_eq = re.fullmatch(
        r"(?:(?:equations?|eqs\.?)[_\s.-]+|(?:equation|eq\.?)[_\s.-]*)\(?([A-Za-z]{0,3}\d+[A-Za-z]?)\)?",
        s,
        re.IGNORECASE,
    )
    if m_eq:
        return {f"EQ:{n}" for n in _norm_ext_display_num(m_eq.group(1))}
    return set()


def _is_f1_metric_mention(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 20) : start]
    after = text[end : end + 16]
    if re.match(r"^\s*[-–]?\s*scores?\b", after, re.IGNORECASE):
        return True
    if re.search(r"(?:macro|micro|weighted)\s*[-–]?\s*$", before, re.IGNORECASE):
        return True
    return False


def _extract_ext_display_tokens_from_prose(
    text: str,
    relevant_displays: list[tuple[str, str]] | None = None,
) -> set[str]:
    out: set[str] = set()
    for dkey, _ in (relevant_displays or []):
        out |= _canonical_display_tokens_from_id(str(dkey))
    for m in DISPLAY_REF_RE.finditer(text):
        dkey = _normalize_display_key(m.group(1), m.group(2))
        out |= _canonical_display_tokens_from_id(dkey)
    for cm in re.finditer(
        r"\b(Figures?|Figs?\.|Tables?|Tabs?\.|Equations?|Eqs?\.)\s*\(?("
        r"[A-Za-z]{0,3}\d+[A-Za-z]?(?:\s*(?:,\s*(?:and\s+|or\s+)?|\s+(?:and|or|to|through)\s+|[–-])\s*[A-Za-z]{0,3}\d+[A-Za-z]?)+"
        r")\)?",
        text,
        re.IGNORECASE,
    ):
        head = cm.group(1).lower()
        prefix = "FIG" if head.startswith("fig") else ("TAB" if head.startswith("tab") else "EQ")
        tail = cm.group(2)
        range_spans: list[tuple[int, int]] = []
        for rm in re.finditer(r"\b([A-Za-z]{0,3})(\d+)\s*(?:[–-]|to|through)\s*([A-Za-z]{0,3})(\d+)\b", tail, re.IGNORECASE):
            pfx1, lo_s, pfx2, hi_s = rm.group(1), rm.group(2), rm.group(3), rm.group(4)
            if pfx2 and pfx2.upper() != pfx1.upper():
                continue
            lo, hi = int(lo_s), int(hi_s)
            if hi > lo:
                range_spans.append((rm.start(), rm.end()))
                vals = range(lo, hi + 1) if hi - lo <= 12 else (lo, hi)
                for val in vals:
                    for n in _norm_ext_display_num(f"{pfx1}{val}"):
                        out.add(f"{prefix}:{n}")
        if range_spans:
            tail_chars = list(tail)
            for s_idx, e_idx in range_spans:
                tail_chars[s_idx:e_idx] = [" "] * (e_idx - s_idx)
            tail_for_singles = "".join(tail_chars)
        else:
            tail_for_singles = tail
        for tok in re.findall(r"[A-Za-z]{0,3}\d+[A-Za-z]?", tail_for_singles):
            if tok.lower() in {"and", "or", "to"}:
                continue
            for n in _norm_ext_display_num(tok):
                out.add(f"{prefix}:{n}")
    for sm in re.finditer(
        r"\b(Fig(?:ure)?|Tab(?:le)?|Eq(?:uation)?)[_-]?([A-Za-z]{0,2}\d+[A-Za-z]?)\b",
        text,
        re.IGNORECASE,
    ):
        head_s = sm.group(1).lower()
        prefix = "FIG" if head_s.startswith("fig") else ("TAB" if head_s.startswith("tab") else "EQ")
        for n in _norm_ext_display_num(sm.group(2)):
            out.add(f"{prefix}:{n}")
    for bm in re.finditer(
        r"(?<![A-Za-z0-9_-])(F|T)(S?\d+[A-Za-z]?)(?![A-Za-z0-9_])",
        text,
    ):
        if bm.group(1) == "F" and bm.group(2) == "1" and _is_f1_metric_mention(text, bm.start(), bm.end()):
            continue
        prefix = "FIG" if bm.group(1) == "F" else "TAB"
        for n in _norm_ext_display_num(bm.group(2)):
            out.add(f"{prefix}:{n}")
    return out


def _extract_ext_item_id(formatted_line: str, fallback_prefix: str, idx: int) -> str:
    m = re.match(r"^\[([^\]]+)\]", formatted_line.strip())
    if not m:
        return f"{fallback_prefix}{idx + 1}"
    head = m.group(1).strip()
    if head.upper().startswith(("TERM:", "FACT:")):
        return head
    if ":" in head:
        return head.split(":", 1)[0].strip() or head
    return head


def _dedup_claim_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_fmt: dict[str, dict[str, Any]] = {}
    for rec in records:
        fmt = str(rec.get("formatted") or "").strip()
        if not fmt:
            continue
        if fmt not in by_fmt:
            by_fmt[fmt] = {
                "id": str(rec.get("id") or "").strip(),
                "status": str(rec.get("status") or "").strip(),
                "formatted": fmt,
                "text": str(rec.get("text") or fmt).strip(),
                "sentence": str(rec.get("sentence") or "").strip(),
                "anchors": _as_str_list(rec.get("anchors")),
                "section": _as_str_list(rec.get("section")),
                "displays": _as_str_list(rec.get("displays")),
            }
        else:
            existing = by_fmt[fmt]
            if not existing["sentence"] and rec.get("sentence"):
                existing["sentence"] = str(rec.get("sentence")).strip()
            for list_key in ("anchors", "section", "displays"):
                existing[list_key] = _dedup_nonempty_strs(existing[list_key] + _as_str_list(rec.get(list_key)))
    return list(by_fmt.values())


def _dedup_figure_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_fmt: dict[str, dict[str, Any]] = {}
    for rec in records:
        fmt = str(rec.get("formatted") or "").strip()
        if not fmt:
            continue
        if fmt not in by_fmt:
            by_fmt[fmt] = {
                "id": str(rec.get("id") or "").strip(),
                "status": str(rec.get("status") or "").strip(),
                "formatted": fmt,
                "text": str(rec.get("text") or fmt).strip(),
                "caption": str(rec.get("caption") or "").strip(),
                "anchors": _as_str_list(rec.get("anchors")),
                "section": _as_str_list(rec.get("section")),
                "displays": _as_str_list(rec.get("displays")),
                "supports_claims": _as_str_list(rec.get("supports_claims")),
            }
        else:
            existing = by_fmt[fmt]
            extra_cap = str(rec.get("caption") or "").strip()
            if extra_cap and extra_cap not in existing["caption"]:
                existing["caption"] = f"{existing['caption']}; {extra_cap}".strip("; ")
            for list_key in ("anchors", "section", "displays", "supports_claims"):
                existing[list_key] = _dedup_nonempty_strs(existing[list_key] + _as_str_list(rec.get(list_key)))
    return list(by_fmt.values())


def _parse_claim_records_from_ext(ext: dict[str, Any]) -> list[dict[str, Any]]:
    raw_recs = ext.get("paper_claim_records")
    if isinstance(raw_recs, list) and raw_recs:
        out: list[dict[str, Any]] = []
        for idx, rec in enumerate(raw_recs):
            if not isinstance(rec, dict):
                continue
            fmt = str(rec.get("formatted") or "").strip()
            txt = str(rec.get("text") or "").strip()
            cid = str(rec.get("id") or "").strip() or _extract_ext_item_id(fmt, "C", idx)
            status = str(rec.get("status") or "").strip()
            if not fmt and txt:
                fmt = f"[{cid}{':' + status if status else ''}] {txt}"
            if fmt:
                out.append(
                    {
                        "id": cid,
                        "status": status,
                        "formatted": fmt,
                        "text": txt or fmt,
                        "sentence": str(rec.get("sentence") or "").strip(),
                        "anchors": _as_str_list(rec.get("anchors")),
                        "section": _as_str_list(rec.get("section")),
                        "displays": _as_str_list(rec.get("displays")),
                    }
                )
        if out:
            return _dedup_claim_records(out)
    fallback: list[dict[str, Any]] = []
    for idx, raw_line in enumerate(ext.get("paper_claims") or []):
        line = str(raw_line).strip()
        if not line:
            continue
        m = re.match(r"^\[([^:\]]+)(?::([^\]]*))?\]\s*(.*)$", line)
        if m:
            cid, status, txt = m.group(1).strip(), (m.group(2) or "").strip(), m.group(3).strip()
        else:
            cid, status, txt = f"C{idx + 1}", "", line
        fallback.append(
            {
                "id": cid,
                "status": status,
                "formatted": line,
                "text": txt,
                "sentence": "",
                "anchors": [],
                "section": [],
                "displays": [],
            }
        )
    return _dedup_claim_records(fallback)


def _parse_figure_records_from_ext(ext: dict[str, Any]) -> list[dict[str, Any]]:
    raw_recs = ext.get("paper_figure_records")
    if isinstance(raw_recs, list) and raw_recs:
        out: list[dict[str, Any]] = []
        for idx, rec in enumerate(raw_recs):
            if not isinstance(rec, dict):
                continue
            fmt = str(rec.get("formatted") or "").strip()
            txt = str(rec.get("text") or "").strip()
            fid = str(rec.get("id") or "").strip() or _extract_ext_item_id(fmt, "F", idx)
            f_status = str(rec.get("status") or "").strip()
            if not fmt and txt:
                fmt = f"[{fid}{':' + f_status if f_status else ''}] {txt}"
            if fmt:
                out.append(
                    {
                        "id": fid,
                        "status": f_status,
                        "formatted": fmt,
                        "text": txt or fmt,
                        "caption": str(rec.get("caption") or "").strip(),
                        "anchors": _as_str_list(rec.get("anchors")),
                        "section": _as_str_list(rec.get("section")),
                        "displays": _as_str_list(rec.get("displays")),
                        "supports_claims": _as_str_list(rec.get("supports_claims")),
                    }
                )
        if out:
            return _dedup_figure_records(out)
    fallback: list[dict[str, Any]] = []
    for idx, raw_line in enumerate(ext.get("paper_figures") or []):
        line = str(raw_line).strip()
        if not line:
            continue
        m = re.match(r"^\[([^:\]]+)(?::([^\]]*))?\]\s*(.*)$", line)
        if m:
            fid, f_status, txt = m.group(1).strip(), (m.group(2) or "").strip(), m.group(3).strip()
        else:
            fid, f_status, txt = f"F{idx + 1}", "", line
        fallback.append(
            {
                "id": fid,
                "status": f_status,
                "formatted": line,
                "text": txt,
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            }
        )
    return _dedup_figure_records(fallback)


def _extract_roles_from_strings(values: list[str]) -> set[str]:
    roles: set[str] = set()
    for raw in values:
        s = raw.strip()
        if not s:
            continue
        low = s.casefold()
        if low in _KNOWN_SECTION_ROLES:
            roles.add(low)
        for tok in re.split(r"[,;/|]+", low):
            t = tok.strip()
            if t in _KNOWN_SECTION_ROLES:
                roles.add(t)
        classified = classify_section_role(s)
        if classified != "other":
            roles.add(classified)
    return roles


def _extract_dotted_section_nums(values: list[str]) -> set[str]:
    found: set[str] = set()
    for val in values:
        for m in re.finditer(r"(?<![0-9.])([1-9]\d?(?:\.[1-9]\d?)+)(?![0-9.%])", val):
            found.add(m.group(1))
    return found


def _normalize_heading_phrase_for_anchor(raw_heading: str) -> str:
    cleaned_h = re.sub(r"^#{1,6}\s*", "", raw_heading.strip())
    cleaned_h = re.sub(
        r"^(?:(?:section|subsection|chapter|part)\s+(?:\d+(?:\.\d+)*|(?-i:[IVXLCDM]+))\b[\s.:—–-]*"
        r"|\d+(?:\.\d+)*(?:$|\.|[\s:—–-]+)[\s:—–-]*"
        r"|(?-i:[IVXLCDM]+)(?:\.[\s:—–-]*|:\s*|\s+(?:[—–-]\s+)?))",
        "",
        cleaned_h,
        flags=re.IGNORECASE,
    ).strip()
    return re.sub(r"\s+", " ", cleaned_h).strip().rstrip(":.").strip().casefold()


def _select_target_external_memory(
    ext: dict[str, Any],
    *,
    target_block_objs: list[dict[str, Any]],
    target_roles: list[str],
    target_text: str,
    target_words: set[str] | None = None,
    relevant_displays: list[tuple[str, str]] | None = None,
    target_locator: str | None = None,
    ultra_compact: bool = False,
    max_items_override: int | None = None,
    max_item_chars: int | None = None,
) -> tuple[list[str], list[str]]:
    """Rank and allocate quota-protected state locks, .paper claims, and .paper figures for Section 4."""
    state_locks = _dedup_nonempty_strs(ext.get("state_locks") or [])
    claim_records = _parse_claim_records_from_ext(ext)
    figure_records = _parse_figure_records_from_ext(ext)
    if not state_locks and not claim_records and not figure_records:
        return [], []

    target_block_ids = {
        str(b.get("id")).strip().upper()
        for b in target_block_objs
        if b.get("id") and str(b.get("id")).strip()
    }
    target_role_set = {
        r.strip().casefold()
        for r in target_roles
        if r and r.strip() and r.strip().casefold() != "other"
    }
    target_terms = _extract_ext_memory_terms(target_text, extra_words=target_words)
    target_numbers = _extract_ext_memory_numbers(target_text)
    target_display_tokens = _extract_ext_display_tokens_from_prose(target_text, relevant_displays=relevant_displays)
    target_text_norm = re.sub(r"\s+", " ", target_text).strip().casefold()

    target_sec_nums: set[str] = set()
    target_heading_phrases: set[str] = set()
    heading_sources = [str(target_locator or "")]
    for b in target_block_objs:
        if b.get("section_heading"):
            heading_sources.append(str(b["section_heading"]))
        if b.get("is_heading") and b.get("text"):
            heading_sources.append(str(b["text"]))
    for hsrc in heading_sources:
        for sm in re.findall(r"\b([1-9]\d?(?:\.[1-9]\d?)+)\b", hsrc):
            target_sec_nums.add(sm)
        ch_norm = _normalize_heading_phrase_for_anchor(hsrc)
        if (
            len(ch_norm) >= 5
            and ch_norm not in _GENERIC_SECTION_HEADING_PHRASES
            and not re.fullmatch(r"[PT]\d{2,5}(?:\.\.[PT]\d{2,5})?", ch_norm, re.IGNORECASE)
        ):
            target_heading_phrases.add(ch_norm)

    def _has_subsec_conflict(values: list[str]) -> bool:
        if not target_sec_nums:
            return False
        rec_sec_nums = _extract_dotted_section_nums(values)
        if not rec_sec_nums:
            return False
        for rnum in rec_sec_nums:
            if any(
                rnum == tnum or rnum.startswith(tnum + ".") or tnum.startswith(rnum + ".")
                for tnum in target_sec_nums
            ):
                return False
        return True

    def _matches_anchor_or_locator(values: list[str]) -> bool:
        for val in values:
            v_up = val.upper()
            for bid in target_block_ids:
                if re.search(rf"\b{re.escape(bid)}\b", v_up):
                    return True
            for snum in target_sec_nums:
                if re.search(rf"(?<![0-9.]){re.escape(snum)}(?![0-9.])", val):
                    return True
            v_low = val.casefold()
            for hphrase in target_heading_phrases:
                if hphrase in v_low:
                    return True
        return False

    # 1. Rank state_locks
    scored_state: list[tuple[tuple[int, int, int, int, int], str, str, int, int]] = []
    for idx, sl in enumerate(state_locks):
        sl_id = _extract_ext_item_id(sl, "LOCK", idx)
        scope_m = re.search(r"\[scope:\s*([^\]]+)\]", sl, re.IGNORECASE)
        lock_roles = (
            {r.strip().casefold() for r in scope_m.group(1).split(",") if r.strip()}
            if scope_m
            else set()
        )
        has_explicit_role = bool(lock_roles and target_role_set and (lock_roles & target_role_set))
        has_role_mismatch = bool(lock_roles and target_role_set and not (lock_roles & target_role_set))

        body = re.sub(r"^\[[^\]]+\]\s*", "", sl)
        body = re.sub(r"\[scope:\s*[^\]]+\]\s*", "", body, flags=re.IGNORECASE)
        forb_m = re.search(r"\((?:forbid|prohibit):\s*([^)]*)\)\s*$", body, re.IGNORECASE)
        canon_part = body[: forb_m.start()].strip() if forb_m else body.strip()
        forb_variants = [v.strip() for v in forb_m.group(1).split(",") if v.strip()] if forb_m else []

        phrase_hit = 0
        for cand_phrase in [canon_part, *forb_variants]:
            cp_low = cand_phrase.casefold()
            if len(cp_low) >= 4 and cp_low in target_text_norm:
                phrase_hit += 1
        clean_for_terms = f"{canon_part} {' '.join(forb_variants)}"
        term_hits = len(_extract_ext_memory_terms(clean_for_terms) & target_terms)
        num_hits = len(_extract_ext_memory_numbers(canon_part) & target_numbers)
        overlap_score = term_hits + 2 * num_hits
        has_term_match = (phrase_hit > 0) or (overlap_score > 0)

        if has_explicit_role and has_term_match:
            tier = 3
        elif has_explicit_role or (not has_role_mismatch and has_term_match):
            tier = 2
        elif not has_role_mismatch:
            tier = 1
        else:
            tier = 0
        relevance = (10 if has_explicit_role else 0) + 4 * phrase_hit + overlap_score
        if has_role_mismatch and not has_explicit_role:
            relevance = 0
        sort_key = (-tier, -int(has_explicit_role), -phrase_hit, -overlap_score, idx)
        scored_state.append((sort_key, sl, sl_id, relevance, idx))
    scored_state.sort(key=lambda item: item[0])

    # 2. Rank paper_figures (and collect claims backed by cited figures via supports_claims)
    claims_backed_by_cited_figures: set[str] = set()
    scored_figures: list[tuple[tuple[int, int, int, int], str, str, int, int]] = []
    for idx, frec in enumerate(figure_records):
        fid = frec["id"]
        fig_disp_tokens = set(_canonical_display_tokens_from_id(fid))
        for d_raw in frec.get("displays", []):
            fig_disp_tokens |= _canonical_display_tokens_from_id(d_raw)
        if frec.get("caption"):
            cap_m = DISPLAY_CAPTION_START_RE.match(frec["caption"].strip())
            if cap_m:
                cap_parts = cap_m.group(1).split(None, 1)
                if len(cap_parts) == 2:
                    fig_disp_tokens |= _canonical_display_tokens_from_id(
                        _normalize_display_key(cap_parts[0], cap_parts[1])
                    )

        exact_id_in_target = False
        if len(fid) >= 2 and re.match(r"^[A-Za-z]+\d", fid):
            fid_is_f1 = fid.upper() == "F1"
            for id_m in re.finditer(rf"(?<![A-Za-z0-9_-]){re.escape(fid)}(?![A-Za-z0-9_])", target_text):
                if fid_is_f1 and _is_f1_metric_mention(target_text, id_m.start(), id_m.end()):
                    continue
                exact_id_in_target = True
                break
        cited_in_target = bool(fig_disp_tokens & target_display_tokens) or exact_id_in_target
        if cited_in_target:
            for sup_cid in frec.get("supports_claims", []):
                claims_backed_by_cited_figures.add(sup_cid.strip().upper())

        fig_loc_vals = frec.get("anchors", []) + frec.get("section", [])
        fig_subsec_conflict = _has_subsec_conflict(fig_loc_vals)
        anchor_or_role_hit = _matches_anchor_or_locator(fig_loc_vals) or (
            not fig_subsec_conflict
            and bool(_extract_roles_from_strings(fig_loc_vals) & target_role_set)
        )
        display_tier = 2 if cited_in_target else (1 if anchor_or_role_hit else 0)
        fig_blob = f"{frec['text']} {frec.get('caption', '')}".strip()
        num_hits = len(_extract_ext_memory_numbers(fig_blob) & target_numbers)
        word_hits = len(_extract_ext_memory_terms(fig_blob) & target_terms)
        relevance = (20 if cited_in_target else (6 if anchor_or_role_hit else 0)) + 3 * num_hits + word_hits
        sort_key_f = (-display_tier, -num_hits, -word_hits, idx)
        scored_figures.append((sort_key_f, frec["formatted"], fid, relevance, idx))
    scored_figures.sort(key=lambda item: item[0])

    # 3. Rank paper_claims
    scored_claims: list[tuple[tuple[int, int, int, int], str, str, int, int]] = []
    for idx, crec in enumerate(claim_records):
        cid = crec["id"]
        status_low = crec.get("status", "").strip().casefold()
        is_gap = status_low == "gap"
        is_rejected = status_low == "rejected"

        anchors_and_sec = crec.get("anchors", []) + crec.get("section", [])
        exact_unit_match = _matches_anchor_or_locator(anchors_and_sec)
        sent_raw = re.sub(r"^\.+|\.+$", "", crec.get("sentence", "").strip()).strip().casefold()
        if not exact_unit_match and len(sent_raw) >= 20 and sent_raw in target_text_norm:
            exact_unit_match = True

        claim_disp_tokens: set[str] = set()
        for d_raw in crec.get("displays", []):
            claim_disp_tokens |= _canonical_display_tokens_from_id(d_raw)
        claim_disp_tokens |= _extract_ext_display_tokens_from_prose(
            f"{crec['text']} {' '.join(crec.get('anchors', []))}"
        )
        display_match = bool(claim_disp_tokens & target_display_tokens) or (
            cid.strip().upper() in claims_backed_by_cited_figures
        )

        subsec_mismatch = not exact_unit_match and _has_subsec_conflict(anchors_and_sec)
        sec_roles = _extract_roles_from_strings(crec.get("section", []))
        anchor_roles = _extract_roles_from_strings(crec.get("anchors", []))
        all_claim_roles = sec_roles | anchor_roles
        role_match = (
            not subsec_mismatch
            and bool(all_claim_roles and target_role_set and (all_claim_roles & target_role_set))
        )
        role_mismatch = bool(sec_roles and target_role_set and not (sec_roles & target_role_set))

        claim_blob = " ".join(
            part for part in (crec["text"], crec.get("sentence", ""), *crec.get("anchors", [])) if part
        )
        num_hits = len(_extract_ext_memory_numbers(claim_blob) & target_numbers)
        word_hits = len(_extract_ext_memory_terms(claim_blob) & target_terms)

        base_score = 0
        if exact_unit_match:
            base_score += 8
        if display_match:
            base_score += 6
        base_score += 3 * min(num_hits, 3)
        base_score += min(word_hits, 6)
        if role_match:
            base_score += 3
        if role_mismatch and not exact_unit_match and not display_match:
            base_score -= 4

        strong_target_match = (
            exact_unit_match
            or display_match
            or num_hits > 0
            or (role_match and word_hits >= 1)
            or (word_hits >= 2 and not role_mismatch and not subsec_mismatch)
        )
        gap_boost = 0
        if is_gap and base_score > 0:
            gap_boost = 4 if strong_target_match else 1
        rejected_penalty = -2 if is_rejected else 0
        total_score = base_score + gap_boost + rejected_penalty
        positive_rel = max(0, total_score)
        sort_key_c = (-total_score, -int(is_gap and base_score > 0), -base_score, idx)
        scored_claims.append((sort_key_c, crec["formatted"], cid, positive_rel, idx))
    scored_claims.sort(key=lambda item: item[0])

    # 4. Reserve balanced category quotas within ext_cap and filter out oversized whole records without splitting numbers
    if max_items_override is not None:
        ext_cap = max(0, max_items_override)
        if ext_cap >= 10:
            q_state, q_claims, q_figs = (5, 3, 2)
        elif ext_cap >= 4:
            q_state, q_claims, q_figs = (2, 1, 1)
        elif ext_cap == 3:
            q_state, q_claims, q_figs = (1, 1, 1)
        elif ext_cap == 2:
            q_state, q_claims, q_figs = (0, 1, 1)
        elif ext_cap == 1:
            q_state, q_claims, q_figs = (0, 1, 0)
        else:
            q_state, q_claims, q_figs = (0, 0, 0)
    else:
        ext_cap = 4 if ultra_compact else 10
        q_state, q_claims, q_figs = (2, 1, 1) if ultra_compact else (5, 3, 2)

    def _split_oversized(pool_items):
        if max_item_chars is None or max_item_chars <= 0:
            return pool_items, []
        kept = [it for it in pool_items if len(it[1]) <= max_item_chars]
        too_big = [it for it in pool_items if len(it[1]) > max_item_chars]
        return kept, too_big

    elig_state, over_state = _split_oversized(scored_state)
    elig_claims, over_claims = _split_oversized(scored_claims)
    elig_figures, over_figures = _split_oversized(scored_figures)

    n_state = min(len(elig_state), q_state)
    n_claims = min(len(elig_claims), q_claims)
    n_figs = min(len(elig_figures), q_figs)
    remaining = max(0, ext_cap - (n_state + n_claims + n_figs))

    if remaining > 0 and len(elig_claims) > n_claims:
        add = min(remaining, len(elig_claims) - n_claims)
        n_claims += add
        remaining -= add
    if remaining > 0 and len(elig_figures) > n_figs:
        add = min(remaining, len(elig_figures) - n_figs)
        n_figs += add
        remaining -= add
    if remaining > 0 and len(elig_state) > n_state:
        add = min(remaining, len(elig_state) - n_state)
        n_state += add
        remaining -= add

    selected_lines = (
        [item[1] for item in elig_state[:n_state]]
        + [item[1] for item in elig_claims[:n_claims]]
        + [item[1] for item in elig_figures[:n_figs]]
    )
    selected_id_set = {
        item[2]
        for item in (*elig_state[:n_state], *elig_claims[:n_claims], *elig_figures[:n_figs])
    }

    omitted_entries: list[tuple[int, int, int, str]] = []
    for pool_idx, (pool_items, keep_n, over_items) in enumerate(
        (
            (elig_state, n_state, over_state),
            (elig_claims, n_claims, over_claims),
            (elig_figures, n_figs, over_figures),
        )
    ):
        for rank_pos, item in enumerate(pool_items[keep_n:] + over_items):
            _, _, item_id, rel_score, orig_idx = item
            # Surface any omitted items with positive target relevance first, then original order per category
            order_pos = rank_pos if rel_score > 0 else orig_idx
            omitted_entries.append((0 if rel_score > 0 else 1, -rel_score, pool_idx * 10000 + order_pos, item_id))
    omitted_entries.sort(key=lambda x: (x[0], x[1], x[2]))

    seen_omitted_ids: set[str] = set()
    omitted_ids: list[str] = []
    for _, _, _, item_id in omitted_entries:
        if item_id in selected_id_set or item_id in seen_omitted_ids:
            continue
        seen_omitted_ids.add(item_id)
        omitted_ids.append(item_id)
    return selected_lines, omitted_ids


_EXEMPLAR_PROFILE_MAX_BYTES = 256 * 1024
_EXEMPLAR_STYLE_LINE_MAX_CHARS = 480
_ONBOARDING_LINE_MAX_CHARS = 240


def _reject_link_components(path: Path) -> None:
    """Reject symlinks and Windows reparse points on every existing component."""
    for item in (*reversed(path.parents), path):
        try:
            info = item.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        ):
            raise ValueError(f"symlink or reparse point is not allowed: {item}")


def _validate_regular_profile_file(path: Path, label: str) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {path}")
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    ):
        raise ValueError(f"symlink or reparse point is not allowed: {path}")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"{label} must be a regular file: {path}")
    if info.st_size > _EXEMPLAR_PROFILE_MAX_BYTES:
        raise ValueError(f"{label} exceeds {_EXEMPLAR_PROFILE_MAX_BYTES} bytes: {path}")
    return path


def _resolve_exemplar_profile_path(explicit: Path | None, state_path: Path | None) -> Path | None:
    """Resolve --exemplar-profile or state['exemplar_style_profile'] safely without following links."""
    if explicit is not None:
        raw_text = str(explicit)
        if not raw_text.strip() or "\x00" in raw_text:
            raise ValueError("invalid --exemplar-profile path")
        raw_path = Path(explicit).expanduser()
        if ".." in raw_path.parts:
            raise ValueError(f"path traversal is not allowed in --exemplar-profile: {explicit}")
        candidate = raw_path if raw_path.is_absolute() else Path.cwd() / raw_path
        _reject_link_components(candidate)
        resolved = candidate.resolve(strict=False)
        return _validate_regular_profile_file(resolved, "exemplar profile")

    if not (state_path and state_path.is_file()):
        return None
    state_obj = json.loads(state_path.read_text(encoding="utf-8"))
    if not isinstance(state_obj, dict):
        return None
    raw = state_obj.get("exemplar_style_profile")
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError("state.exemplar_style_profile must be a relative string path or null")
    raw_str = raw.strip()
    if not raw_str:
        return None
    if (
        "\x00" in raw_str
        or "\\" in raw_str
        or Path(raw_str).is_absolute()
        or PureWindowsPath(raw_str).drive
        or raw_str.startswith("/")
    ):
        raise ValueError(f"state.exemplar_style_profile must be a relative POSIX path: {raw_str}")
    parts = raw_str.split("/")
    if any(part in {"..", ""} for part in parts):
        raise ValueError(f"unsafe relative path in state.exemplar_style_profile: {raw_str}")
    base_dir = state_path.expanduser().resolve().parent
    candidate = base_dir.joinpath(*[part for part in parts if part != "."])
    _reject_link_components(candidate)
    resolved = candidate.resolve(strict=False)
    if not resolved.is_relative_to(base_dir):
        raise ValueError(f"state.exemplar_style_profile escapes state directory: {raw_str}")
    return _validate_regular_profile_file(resolved, "exemplar_style_profile")


def _can_open_yaml_quote(raw: str, idx: int, in_flow_seq: bool) -> bool:
    prefix = raw[:idx].rstrip(" \t")
    if not prefix or prefix.lstrip(" \t") == "-":
        return True
    return prefix[-1] in (":[," if in_flow_seq else ":[")


def _strip_yaml_comment(raw: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    bracket_depth = 0
    idx = 0
    while idx < len(raw):
        ch = raw[idx]
        if escaped:
            escaped = False
            idx += 1
            continue
        if in_double and ch == "\\":
            escaped = True
            idx += 1
            continue
        if ch == '"' and not in_single:
            if in_double or _can_open_yaml_quote(raw, idx, bracket_depth > 0):
                in_double = not in_double
            idx += 1
            continue
        if ch == "'" and not in_double:
            if in_single and idx + 1 < len(raw) and raw[idx + 1] == "'":
                idx += 2
                continue
            if in_single or _can_open_yaml_quote(raw, idx, bracket_depth > 0):
                in_single = not in_single
            idx += 1
            continue
        if not in_single and not in_double:
            if ch == "[":
                bracket_depth += 1
            elif ch == "]" and bracket_depth > 0:
                bracket_depth -= 1
            elif ch == "#" and (idx == 0 or raw[idx - 1].isspace()):
                return raw[:idx].rstrip()
        idx += 1
    return raw.rstrip()


def _split_inline_yaml_list(raw: str) -> list[Any]:
    stripped = raw.strip()
    if not (stripped.startswith("[") and stripped.endswith("]")):
        raise ValueError(f"malformed inline YAML list: {stripped[:80]}")
    inner = stripped[1:-1].strip()
    if not inner:
        return []
    items: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    idx = 0
    while idx < len(inner):
        ch = inner[idx]
        if escaped:
            buf.append(ch)
            escaped = False
            idx += 1
            continue
        if in_double and ch == "\\":
            buf.append(ch)
            escaped = True
            idx += 1
            continue
        if ch == '"' and not in_single:
            if in_double or not "".join(buf).strip():
                in_double = not in_double
            buf.append(ch)
            idx += 1
            continue
        if ch == "'" and not in_double:
            if in_single and idx + 1 < len(inner) and inner[idx + 1] == "'":
                buf.append("''")
                idx += 2
                continue
            if in_single or not "".join(buf).strip():
                in_single = not in_single
            buf.append(ch)
            idx += 1
            continue
        if ch == "," and not in_single and not in_double:
            items.append("".join(buf).strip())
            buf = []
            idx += 1
            continue
        buf.append(ch)
        idx += 1
    if in_single or in_double or escaped:
        raise ValueError(f"unterminated quote in inline YAML list: {stripped[:80]}")
    items.append("".join(buf).strip())
    return [_parse_yaml_scalar(tok) for tok in items if tok]


def _parse_yaml_scalar(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return None
    if val == "[]":
        return []
    if val == "{}":
        return {}
    if val.startswith("["):
        if not val.endswith("]"):
            raise ValueError(f"unclosed inline YAML list: {val[:80]}")
        return _split_inline_yaml_list(val)
    if val.startswith("{"):
        raise ValueError(f"malformed or unsupported inline YAML mapping: {val[:80]}")
    if val.startswith('"'):
        out: list[str] = []
        escaped = False
        closed = False
        for idx, ch in enumerate(val[1:], start=1):
            if escaped:
                if ch == '"':
                    out.append('"')
                elif ch == "\\":
                    out.append("\\")
                else:
                    out.append("\\" + ch)
                escaped = False
                continue
            if ch == "\\":
                escaped = True
                continue
            if ch == '"':
                if idx != len(val) - 1:
                    raise ValueError(f"unexpected trailing text after quoted YAML scalar: {val[:80]}")
                closed = True
                break
            out.append(ch)
        if not closed:
            raise ValueError(f"unclosed double-quoted YAML scalar: {val[:80]}")
        return "".join(out)
    if val.startswith("'"):
        out = []
        idx = 1
        closed = False
        while idx < len(val):
            ch = val[idx]
            if ch == "'":
                if idx + 1 < len(val) and val[idx + 1] == "'":
                    out.append("'")
                    idx += 2
                    continue
                if idx != len(val) - 1:
                    raise ValueError(f"unexpected trailing text after quoted YAML scalar: {val[:80]}")
                closed = True
                break
            out.append(ch)
            idx += 1
        if not closed:
            raise ValueError(f"unclosed single-quoted YAML scalar: {val[:80]}")
        return "".join(out)
    lower = val.lower()
    if lower in {"null", "~"}:
        return None
    if lower == "true":
        return True
    if lower == "false":
        return False
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def _parse_exemplar_yaml_stdlib(text: str) -> dict[str, Any]:
    """Parse the bounded exemplar_style_profile.yml subset without PyYAML."""
    entries: list[tuple[int, str]] = []
    for raw_line in text.splitlines():
        cleaned = _strip_yaml_comment(raw_line)
        stripped = cleaned.lstrip(" ")
        if not stripped:
            continue
        if "\t" in cleaned[: len(cleaned) - len(stripped)]:
            raise ValueError("tabs are not supported for indentation in exemplar profile YAML")
        entries.append((len(cleaned) - len(stripped), stripped))

    result: dict[str, Any] = {}
    i = 0
    while i < len(entries):
        indent, content = entries[i]
        if indent != 0 or ":" not in content:
            raise ValueError(f"invalid top-level YAML entry: {content[:80]}")
        key, rest = content.split(":", 1)
        key = key.strip()
        rest = rest.strip()
        if not key:
            raise ValueError("empty YAML key in exemplar profile")
        if rest:
            result[key] = _parse_yaml_scalar(rest)
            i += 1
            continue
        # Empty value: collect indented children or indentless block sequence items.
        if i + 1 >= len(entries):
            result[key] = None
            i += 1
            continue
        next_indent, next_text = entries[i + 1]
        if next_text.startswith("- ") and next_indent >= 0:
            list_indent = next_indent
            items: list[Any] = []
            i += 1
            while i < len(entries) and entries[i][0] >= list_indent:
                cur_indent, cur_text = entries[i]
                if cur_indent == list_indent and cur_text.startswith("- "):
                    after = cur_text[2:].strip()
                    if ":" in after and not (after.startswith('"') or after.startswith("'")):
                        ik, iv = after.split(":", 1)
                        item_dict: dict[str, Any] = {ik.strip(): _parse_yaml_scalar(iv)}
                        i += 1
                        while i < len(entries) and entries[i][0] > list_indent:
                            sub_text = entries[i][1]
                            if ":" in sub_text:
                                sk, sv = sub_text.split(":", 1)
                                item_dict[sk.strip()] = _parse_yaml_scalar(sv)
                            i += 1
                        items.append(item_dict)
                    else:
                        items.append(_parse_yaml_scalar(after))
                        i += 1
                elif list_indent == 0 and cur_indent == 0 and not cur_text.startswith("- "):
                    break
                else:
                    raise ValueError(f"unexpected list indentation in exemplar profile YAML: {cur_text[:80]}")
            result[key] = items
        elif next_indent > 0:
            child_indent = next_indent
            mapping: dict[str, Any] = {}
            i += 1
            while i < len(entries) and entries[i][0] >= child_indent:
                cur_indent, cur_text = entries[i]
                if cur_indent != child_indent or ":" not in cur_text:
                    raise ValueError(f"invalid nested YAML entry: {cur_text[:80]}")
                mk, mv = cur_text.split(":", 1)
                mk = mk.strip()
                mv = mv.strip()
                if mv:
                    mapping[mk] = _parse_yaml_scalar(mv)
                    i += 1
                    continue
                if i + 1 < len(entries) and entries[i + 1][1].startswith("- ") and entries[i + 1][0] >= child_indent:
                    sub_indent = entries[i + 1][0]
                    sub_list: list[Any] = []
                    i += 1
                    while i < len(entries) and entries[i][0] >= sub_indent:
                        s_indent, s_text = entries[i]
                        if s_indent == sub_indent and s_text.startswith("- "):
                            sub_list.append(_parse_yaml_scalar(s_text[2:].strip()))
                            i += 1
                        elif sub_indent == child_indent and s_indent == child_indent and not s_text.startswith("- "):
                            break
                        else:
                            raise ValueError(f"unexpected nested list item: {s_text[:80]}")
                    mapping[mk] = sub_list
                elif i + 1 < len(entries) and entries[i + 1][0] > child_indent:
                    raise ValueError(f"unsupported nesting depth under {key}.{mk}")
                else:
                    mapping[mk] = None
                    i += 1
            result[key] = mapping
        else:
            result[key] = None
            i += 1
    return result


def _load_exemplar_profile_yaml(path: Path) -> tuple[dict[str, Any], str]:
    with path.open("rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise ValueError(f"exemplar profile must be a regular file: {path}")
        raw = fh.read(_EXEMPLAR_PROFILE_MAX_BYTES + 1)
    if len(raw) > _EXEMPLAR_PROFILE_MAX_BYTES:
        raise ValueError(f"exemplar profile exceeds {_EXEMPLAR_PROFILE_MAX_BYTES} bytes: {path}")
    file_sha = sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"exemplar profile must be valid UTF-8: {exc}") from exc

    try:
        import yaml  # type: ignore
    except ImportError:
        loaded = _parse_exemplar_yaml_stdlib(text)
    else:
        try:
            loaded = yaml.safe_load(text)
        except Exception as exc:
            raise ValueError(f"invalid exemplar profile YAML: {exc}") from exc

    if not isinstance(loaded, dict):
        raise ValueError("exemplar profile YAML root must be a mapping")
    return loaded, file_sha


def _clean_short_value(val: Any, max_len: int) -> str:
    if val is None or isinstance(val, bool):
        return ""
    if isinstance(val, list):
        items = [_clean_short_value(x, 24) for x in val]
        items = [x for x in items if x]
        text = ",".join(items)
    else:
        text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(val))
        text = " ".join(text.replace("|", "/").replace(";", ",").split())
    return (text[: max_len - 3].rstrip() + "...") if len(text) > max_len else text


def exemplar_style_line(explicit: Path | None, state_path: Path | None) -> tuple[str | None, str | None]:
    """Summarize metadata and structural bands from exemplar_style_profile.yml (no raw prose)."""
    resolved = _resolve_exemplar_profile_path(explicit, state_path)
    if resolved is None:
        return None, None
    data, file_sha = _load_exemplar_profile_yaml(resolved)
    parts: list[str] = []
    venue = _clean_short_value(data.get("target_venue"), 48)
    if venue:
        parts.append(f"venue={venue}")
    article_type = _clean_short_value(data.get("article_type"), 32)
    if article_type:
        parts.append(f"type={article_type}")
    status = _clean_short_value(data.get("status"), 24) or "inferred_unconfirmed"
    parts.append(f"status={status}")
    mode = _clean_short_value(data.get("discovery_mode"), 24)
    if mode:
        parts.append(f"mode={mode}")

    guide = data.get("venue_guide_checked")
    if isinstance(guide, dict):
        checked_date = _clean_short_value(guide.get("checked_date"), 16)
        overrides = guide.get("overrides_exemplars")
        guide_bits = []
        if checked_date:
            guide_bits.append(checked_date)
        if isinstance(overrides, bool):
            guide_bits.append(f"overrides={str(overrides).lower()}")
        if guide_bits:
            parts.append("guide=" + "/".join(guide_bits))

    exemplars = data.get("exemplars")
    if isinstance(exemplars, list):
        access_counts: dict[str, int] = {}
        adjacent_count = 0
        for ex in exemplars:
            if not isinstance(ex, dict):
                continue
            acc = _clean_short_value(ex.get("access"), 20) or "unknown"
            access_counts[acc] = access_counts.get(acc, 0) + 1
            if str(ex.get("venue_match") or "").strip().lower() == "adjacent":
                adjacent_count += 1
        ex_summary = f"exemplars={len(exemplars)}"
        if access_counts:
            ex_summary += "(" + ",".join(f"{k}={v}" for k, v in sorted(access_counts.items())) + ")"
        if adjacent_count:
            ex_summary += f"[adjacent={adjacent_count}]"
        parts.append(ex_summary)

    bands = data.get("style_bands")
    if isinstance(bands, dict):
        band_bits: list[str] = []
        moves = _clean_short_value(bands.get("intro_move_count"), 16)
        if moves:
            band_bits.append(f"moves={moves}")
        pw = bands.get("paragraph_words_range")
        if isinstance(pw, list) and len(pw) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in pw):
            band_bits.append(f"para_w={pw[0]}-{pw[1]}")
        else:
            pw_s = _clean_short_value(pw, 16)
            if pw_s:
                band_bits.append(f"para_w={pw_s}")
        rhythm = _clean_short_value(bands.get("sentence_rhythm"), 36)
        if rhythm:
            band_bits.append(f"rhythm={rhythm}")
        heading = _clean_short_value(bands.get("heading_style"), 28)
        if heading:
            band_bits.append(f"headings={heading}")
        voice = _clean_short_value(bands.get("voice_and_stance"), 36)
        if voice:
            band_bits.append(f"voice={voice}")
        assumed = bands.get("assumed_terms")
        if isinstance(assumed, list):
            band_bits.append(f"assumed={len(assumed)}")
        onboarded = bands.get("onboarded_terms")
        if isinstance(onboarded, list):
            band_bits.append(f"onboarded={len(onboarded)}")
        if band_bits:
            parts.append("bands={" + ", ".join(band_bits) + "}")

    forbidden = data.get("forbidden_copy_terms")
    if isinstance(forbidden, list):
        parts.append(f"forbidden={len(forbidden)}")

    guard = " (official venue guide > exemplars; never copy prose/facts)"
    body = "; ".join(parts)
    max_body = _EXEMPLAR_STYLE_LINE_MAX_CHARS - len(guard)
    if len(body) > max_body:
        body = body[: max_body - 3].rstrip(" ;,") + "..."
    return body + guard, file_sha


def onboarding_reminder_line(explicit_readers: str | None, state_path: Path | None) -> str | None:
    """Remind downstream passes which state audience.does_not_know terms need first-use onboarding."""
    if (explicit_readers or "").strip():
        return None
    if not (state_path and state_path.is_file()):
        return None
    state_obj = json.loads(state_path.read_text(encoding="utf-8"))
    if not isinstance(state_obj, dict):
        return None
    record = state_obj.get("audience")
    if not isinstance(record, dict):
        return None
    raw = record.get("does_not_know")
    if isinstance(raw, list):
        terms = [t for t in (_clean_short_value(x, 40) for x in raw) if t]
    else:
        single = _clean_short_value(raw, 120)
        terms = [single] if single else []
    if not terms:
        return None
    prefix = "explain at/before first use and standalone Abstract/caption/SM boundaries: "
    joined = ", ".join(terms)
    text = prefix + joined
    return (text[: _ONBOARDING_LINE_MAX_CHARS - 3].rstrip(" ,") + "...") if len(text) > _ONBOARDING_LINE_MAX_CHARS else text


def readers_line(explicit: str | None, state_path: Path | None) -> str | None:
    """Who the text is written for: the --readers value, else the `audience` record in the project state."""
    value: Any = explicit
    if not (explicit or "").strip():
        if not (state_path and state_path.is_file()):
            return None
        state_obj = json.loads(state_path.read_text(encoding="utf-8"))
        if not isinstance(state_obj, dict):
            return None
        record = state_obj.get("audience")
        if isinstance(record, dict):
            labels = (("primary", ""), ("secondary", "also "), ("knows", "know: "), ("does_not_know", "do not know: "),
                      ("decision", "decide: "), ("likely_misreading", "may misread: "))
            parts = []
            for key, label in labels:
                item = record.get(key)
                text = ", ".join(str(x) for x in item) if isinstance(item, list) else str(item or "")
                if text.strip():
                    parts.append(label + text.strip())
            if parts and record.get("source") == "inferred":
                parts.insert(0, "inferred, not confirmed by the author")
            value = "; ".join(parts)
        else:
            value = record
    text = " ".join(str(value or "").split())
    return (text[:397] + "...") if len(text) > 400 else text or None


def build_scoped_context_envelope(
    blocks: list[dict[str, Any]],
    spine: dict[str, Any],
    target_locator: str | None = None,
    task_instruction: str = "Revise or check ONLY the authorized target unit in alignment with the spine and evidence-salience contract.",
    mode: str = "revise",
    max_tokens: int = 4500,
    target_blocks: list[str] | None = None,
    frozen_blocks: list[str] | None = None,
    ledger_obj: dict[str, Any] | None = None,
    style_profile: dict[str, Any] | None = None,
    readers: str | None = None,
    exemplar_style: str | None = None,
    exemplar_profile_sha256: str | None = None,
    onboarding_reminder: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build a bounded <= max_tokens context envelope for Agent A -> Agent B handoff."""
    if max_tokens <= 0:
        raise ValueError("max_tokens must be > 0")
    if target_locator is None and not target_blocks:
        raise ValueError("Either target_locator or target_blocks is required")

    reg_style, reg_ledger, reg_ledger_path = _RUNTIME_STYLE_REGISTRY.get(id(spine), (None, None, None))
    eff_style_profile = style_profile if style_profile is not None else reg_style
    eff_ledger_obj = ledger_obj if ledger_obj is not None else reg_ledger

    is_explicit_multiblock = bool(target_blocks)
    if target_blocks:
        target_indices = resolve_block_selectors(blocks, target_blocks)
    else:
        target_indices = locate_target_blocks(blocks, str(target_locator))

    frozen_indices_list = resolve_block_selectors(blocks, frozen_blocks) if frozen_blocks else []
    frozen_index_set = set(frozen_indices_list)

    combined_indices = sorted(set(target_indices) | frozen_index_set)
    target_index_set = set(combined_indices)

    is_contiguous = combined_indices == list(range(combined_indices[0], combined_indices[-1] + 1))
    if is_contiguous:
        first_idx, last_idx = combined_indices[0], combined_indices[-1]
        prev_neighbors = [blocks[j] for j in range(max(0, first_idx - 2), first_idx) if blocks[j]["kind"] != "table"]
        next_neighbors = [blocks[j] for j in range(last_idx + 1, min(len(blocks), last_idx + 3)) if blocks[j]["kind"] != "table"]
    else:
        prev_idx_list: list[int] = []
        next_idx_list: list[int] = []
        for idx_t in combined_indices:
            if idx_t - 1 >= 0 and (idx_t - 1) not in target_index_set and blocks[idx_t - 1]["kind"] != "table":
                if (idx_t - 1) not in prev_idx_list:
                    prev_idx_list.append(idx_t - 1)
            if idx_t + 1 < len(blocks) and (idx_t + 1) not in target_index_set and blocks[idx_t + 1]["kind"] != "table":
                if (idx_t + 1) not in next_idx_list:
                    next_idx_list.append(idx_t + 1)
        prev_neighbors = [blocks[j] for j in prev_idx_list[:4]]
        next_neighbors = [blocks[j] for j in next_idx_list[:4]]

    target_block_objs = [blocks[j] for j in combined_indices]

    sec_role_by_id = {
        str(s.get("id")): str(s.get("role"))
        for s in spine.get("section_map", [])
        if isinstance(s, dict) and s.get("id") and s.get("role")
    }
    non_heading_roles = [
        str(b.get("section_role"))
        for b in target_block_objs
        if not b.get("is_heading") and isinstance(b.get("section_role"), str) and b.get("section_role")
    ]
    heading_roles = [
        sec_role_by_id[str(b["id"])]
        for b in target_block_objs
        if b.get("is_heading") and str(b.get("id")) in sec_role_by_id
    ]
    target_role = next(
        (r for r in non_heading_roles if r != "other"),
        next(
            (r for r in heading_roles if r != "other"),
            (non_heading_roles[0] if non_heading_roles else (heading_roles[0] if heading_roles else "other")),
        ),
    )
    target_roles = sorted(
        {r for r in non_heading_roles if r != "other"}
        or ({target_role} if target_role != "other" else set())
    )
    has_unresolved_section_role = ("other" in non_heading_roles) or (
        not non_heading_roles and "other" in heading_roles
    )

    downstream_deps = compute_downstream_dependencies(blocks, combined_indices)
    relevant_displays = select_relevant_displays(blocks, target_block_objs, spine)

    target_text = " ".join(b["text"] for b in target_block_objs)
    cited_supp_ids = {
        m.group(2).upper()
        for m in DISPLAY_REF_RE.finditer(target_text)
        if re.match(r"^[A-Z]+\d", m.group(2).upper())
    }
    supp_all: list[str] = list(spine.get("supplement_evidence_anchors", []))
    supp_cited = [s for s in supp_all if any(re.search(rf"\b{re.escape(cid)}\b", s.upper()) for cid in cited_supp_ids)]
    supp_other = [s for s in supp_all if s not in supp_cited]

    target_words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", target_text)}
    raw_methods = list(spine.get("methods_and_identification_locks", []))
    methods_locks = sorted(
        raw_methods,
        key=lambda item: -len(target_words & {w.lower() for w in re.findall(r"[A-Za-z]{4,}", item)}),
    )
    nonclaims = list(spine.get("inference_boundaries_and_nonclaims", []))
    acronyms = dict(spine.get("defined_acronyms", {}))
    active_style_hints = _extract_active_style_hints(eff_style_profile, eff_ledger_obj, target_roles)

    has_target_prose = any(not b["is_heading"] and b.get("kind") != "table" for b in target_block_objs)

    prose_indices = [
        j for j in combined_indices
        if not blocks[j]["is_heading"] and blocks[j].get("kind") != "table"
    ]
    manifest_indices = (
        combined_indices
        if is_explicit_multiblock
        else (prose_indices if prose_indices else [j for j in combined_indices if not blocks[j]["is_heading"]])
    )
    for fj in frozen_indices_list:
        if fj not in manifest_indices:
            manifest_indices.append(fj)
    manifest_indices = sorted(dict.fromkeys(manifest_indices))
    block_manifest = [
        {
            "block_id": blocks[j]["id"],
            "mode": "frozen" if j in frozen_index_set else "mutable",
            "before_sha256": compute_block_sha256(blocks[j]["text"]),
            "content_anchor": compute_content_anchor(blocks[j]["text"]),
        }
        for j in manifest_indices
    ]

    ext_mem_obj = spine.get("external_memory", {})
    has_ext_memory = bool(
        isinstance(ext_mem_obj, dict)
        and (
            ext_mem_obj.get("state_locks")
            or ext_mem_obj.get("paper_claims")
            or ext_mem_obj.get("paper_figures")
            or ext_mem_obj.get("paper_claim_records")
            or ext_mem_obj.get("paper_figure_records")
        )
    )
    ext_selection_cache: dict[tuple[bool, int | None, int | None], tuple[list[str], list[str]]] = {}

    def _get_selected_ext_memory(
        is_ultra: bool,
        ext_lim: int | None = None,
        ext_max_chars: int | None = None,
    ) -> tuple[list[str], list[str]]:
        key = (bool(is_ultra), ext_lim, ext_max_chars)
        if key not in ext_selection_cache:
            ext_selection_cache[key] = _select_target_external_memory(
                ext_mem_obj,
                target_block_objs=target_block_objs,
                target_roles=target_roles,
                target_text=target_text,
                target_words=target_words,
                relevant_displays=relevant_displays,
                target_locator=target_locator,
                ultra_compact=bool(is_ultra),
                max_items_override=ext_lim,
                max_item_chars=ext_max_chars,
            )
        return ext_selection_cache[key]

    def render(
        m_limit: int,
        nc_limit: int,
        supp_other_limit: int,
        acr_limit: int,
        sec_map_limit: int,
        compact_neighbors: bool,
        dep_limit: int,
        compact_abstract: bool,
        compact_contract: bool,
        ultra_compact: bool = False,
        display_row_cap: int | None = None,
        supp_char_cap: int | None = None,
        display_char_cap: int | None = None,
        include_style_hints: bool = True,
        ext_item_limit: int | None = None,
        ext_char_cap: int | None = None,
        omit_note_mode: str = "ids",
    ) -> str:
        lines: list[str] = [
            "=== SCOPED MANUSCRIPT CONTEXT ENVELOPE (manuscript_architecture_spine.v2) ===",
            f"Source SHA-256: {spine['source_sha256']} | Mode: {mode}",
            f"Title: {spine['title']}",
            *([f"Readers: {readers} (Choose order, explanation, and terms for them. Never change facts, numbers, or limits.)"] if readers else []),
            *([f"Onboarding reminder: {onboarding_reminder}"] if onboarding_reminder else []),
            *([f"EXEMPLAR STYLE: {exemplar_style}"] if exemplar_style else []),
            "",
            "1. GLOBAL SECTION ARCHITECTURE (READ-ONLY):",
        ]
        for s in spine["section_map"][:sec_map_limit]:
            indent = "  " * max(1, int(s.get("level", 1)))
            lines.append(f"{indent}- [{s['id']}] {s['heading']} ({s['role']}, {s['word_count']}w)")

        lines.append("\n2. LOCKED RESEARCH FRAMING & EXACT QUESTIONS:")
        gap_cap = 1 if ultra_compact else 3
        rq_list = spine["research_framing_contract"]["locked_questions_and_goals"]
        rq_use = rq_list[:3] if ultra_compact else rq_list
        for item in spine["research_framing_contract"]["gap_and_motivation"][:gap_cap]:
            lines.append(f"  - Gap: {item}")
        for item in rq_use:
            lines.append(f"  - Locked RQ/Goal: {item}")

        lines.append("\n3. UPSTREAM METHODS, FORMULAS, SIGN & UNCERTAINTY LOCKS (ANTI-ECHO: DO NOT COPY INTO RESULTS):")
        for item in methods_locks[:m_limit]:
            lines.append(f"  - {item}")

        if has_ext_memory:
            selected_ext, omitted_ext_ids = _get_selected_ext_memory(ultra_compact, ext_item_limit, ext_char_cap)
            emit_omit_note = bool(omitted_ext_ids and omit_note_mode != "none")
            if selected_ext or emit_omit_note:
                lines.append("\n4. PROJECT STATE & .PAPER MEMORY LOCKS (READ-ONLY):")
                for item in selected_ext:
                    lines.append(f"  - {item}")
                if emit_omit_note:
                    if omit_note_mode == "count":
                        lines.append(
                            f"  - [Note] +{len(omitted_ext_ids)} lower-relevance locks/claims/figures omitted for budget"
                        )
                    else:
                        preview_ids = ", ".join(omitted_ext_ids[:8])
                        ellipsis = ", ..." if len(omitted_ext_ids) > 8 else ""
                        lines.append(
                            f"  - [Note] +{len(omitted_ext_ids)} lower-relevance locks/claims/figures omitted for budget ({preview_ids}{ellipsis})"
                        )

        if relevant_displays or supp_cited or supp_other[:supp_other_limit]:
            lines.append("\n5. VERIFIED DISPLAY & SUPPLEMENTARY EVIDENCE SLICE:")
            for dkey, dval in relevant_displays:
                rendered_dval = dval
                if display_row_cap is not None:
                    d_lines = dval.splitlines()
                    if len(d_lines) > display_row_cap:
                        omitted_n = len(d_lines) - display_row_cap
                        rendered_dval = (
                            "\n".join(d_lines[:display_row_cap])
                            + f"\n... ({omitted_n} more rows omitted for packet budget; full slice retained in spine metadata)"
                        )
                if display_char_cap is not None and len(rendered_dval) > display_char_cap:
                    rendered_dval = (
                        rendered_dval[:display_char_cap]
                        + "\n... (display slice truncated for packet budget; full slice retained in spine metadata)"
                    )
                lines.append(f"  - {dkey}: {rendered_dval}")
            supp_use = supp_cited + supp_other[:supp_other_limit]
            if display_row_cap is not None:
                supp_use = supp_cited[: max(1, min(len(supp_cited), display_row_cap // 3 or 1))]
            for item in supp_use:
                rendered_supp = (
                    (item[:supp_char_cap] + " ...")
                    if (supp_char_cap is not None and len(item) > supp_char_cap)
                    else item
                )
                lines.append(f"  - Supplement: {rendered_supp}")

        lines.append("\n6. INFERENCE BOUNDARIES, LIMITATIONS & TERMINOLOGY:")
        for item in nonclaims[:nc_limit]:
            lines.append(f"  - {item}")
        if acronyms and acr_limit > 0:
            acr_items = sorted(acronyms.items())[:acr_limit]
            lines.append("  - Acronyms: " + "; ".join(f"{k}={v}" for k, v in acr_items))

        lines.append("\n7. ABSTRACT, HIGHLIGHTS & DOWNSTREAM DEPENDENCY LOCKS (SYNC ANCHORS — DO NOT EDIT):")
        hl_list = spine["summary_claims_digest"]["highlights"]
        for item in (hl_list[:2] if ultra_compact else hl_list):
            lines.append(f"  - Highlight/KeyPoint: {item}")
        if not compact_abstract:
            for item in spine["summary_claims_digest"]["abstract"]:
                lines.append(f"  - Abstract: {item}")
        elif spine["summary_claims_digest"]["abstract"]:
            ab_sents = split_sentences(spine["summary_claims_digest"]["abstract"][0])
            lines.append("  - Abstract (core): " + " ".join(ab_sents[: (2 if ultra_compact else 3)]))
        if downstream_deps and dep_limit > 0:
            lines.append("  - Downstream Dependencies (pruning any item below is CLASS B; flag in `cross_section_sync_alerts`):")
            for dep in downstream_deps[:dep_limit]:
                locs = ", ".join(f"{loc['block_id']}({loc['section_role']})" for loc in dep["downstream_locations"])
                lines.append(f"    * {dep['kind']} `{dep['item']}` -> {locs}")

        lines.append("\n8. IMMEDIATE NEIGHBORING CONTEXT (READ-ONLY BOUNDARY):")
        prev_use = ([] if ultra_compact else prev_neighbors[-1:]) if compact_neighbors else prev_neighbors
        next_use = ([] if ultra_compact else next_neighbors[:1]) if compact_neighbors else next_neighbors
        for b in prev_use:
            lines.append(f"  [PRECEDING {b['id']}] {_boundary_excerpt(b, keep_end=True, compact=compact_neighbors)}")
        for b in next_use:
            lines.append(f"  [FOLLOWING {b['id']}] {_boundary_excerpt(b, keep_end=False, compact=compact_neighbors)}")

        lines.append("\n9. AUTHORIZED TARGET UNIT (ONLY REVISE / AUDIT THIS UNIT):")
        for idx_pos, b in zip(combined_indices, target_block_objs):
            if idx_pos in frozen_index_set:
                lines.append(f"  [{b['id']}] [FROZEN — DO NOT MODIFY] {b['text']}")
            elif has_target_prose and b.get("kind") == "table":
                t_ref = b.get("display_key") or b["id"]
                lines.append(
                    f"  [{b['id']}] (Embedded {t_ref} — authoritative table rows provided in Section 5 above; keep table cells in display and revise prose only)"
                )
            elif is_explicit_multiblock or frozen_index_set:
                lines.append(f"  [{b['id']}] [MUTABLE] {b['text']}")
            else:
                lines.append(f"  [{b['id']}] {b['text']}")

        if compact_contract:
            lines.append(
                "\n10. SCOPED CONTRACT: Edit ONLY Sec 9 using Secs 1-8. Never copy Methods recipes into Results; never guess sign order or leak questions into prose (`unverified_context_locks`). "
                "Apply Two-Stage Salience (plain relational prose by default; report exact numbers/CIs only for magnitude calibration, verdict-shifting CIs, or subgroup exceptions; log omissions in `declared_omitted_to_display` and Sec 7 hits in `cross_section_sync_alerts`)."
            )
        else:
            lines.append(
                "\n10. SCOPED EXECUTION, TWO-STAGE EVIDENCE SALIENCE & ANTI-BIAS CONTRACT:\n"
                "  - Edit Scope != Context Anchor Scope: keep edits strictly inside Section 9 while honoring locks in Sections 1-8.\n"
                "  - Anti-Methods-Echo Rule: use Section 3 only to calibrate sign direction, denominators, and bundled-condition caveats; NEVER copy multi-sentence Methods formulas or bootstrap procedures into Results openings.\n"
                "  - Missing-Context Fail-Safe: never guess subtraction order, never invent mechanisms/thresholds, never confuse bootstrap resamples with generative/simulation runs, and NEVER place editorial verification questions inside `revised_target_prose` (isolate them in `unverified_context_locks`).\n"
                "  - Two-Stage Evidence Salience (`plan`/`draft`/substantive `revise`; `proofread` preserves all verified numbers): "
                "(A) foreground primary RQ contrasts, capability limits/nulls, cross-level dissociations, and subgroup reversals; leave conforming subscales to displays/SM; "
                "(B) default to plain relational prose and quote exact numbers/CIs ONLY when calibrating headline magnitude, shifting interval verdicts (e.g., CIs crossing zero), or anchoring subgroup exceptions. "
                "Record omitted draft numbers in `declared_omitted_to_display` and Section 7 hits in `cross_section_sync_alerts`."
            )
        if include_style_hints and active_style_hints:
            lines.append("  - Active Style & Anti-Regression Hints (lowest-priority advisory):")
            for hint in active_style_hints[:8]:
                lines.append(f"    * {hint}")
        lines.append("\n11. TASK INSTRUCTION:\n" + task_instruction.strip())
        return "\n".join(lines) + "\n"

    trim_schedule = [
        (16, 10, 3, 22, 36, False, 14, False, False, False),
        (12, 7, 1, 12, 28, True, 10, False, False, False),
        (8, 5, 0, 6, 24, True, 8, True, False, False),
        (5, 3, 0, 3, 18, True, 6, True, True, False),
        (3, 2, 0, 0, 12, True, 4, True, True, False),
        (1, 1, 0, 0, 6, True, 2, True, True, True),
    ]
    envelope_text = ""
    include_hints_final = bool(active_style_hints)
    tier0 = trim_schedule[0]
    if active_style_hints:
        envelope_text = render(*tier0, include_style_hints=True)
        if estimate_tokens(envelope_text) <= max_tokens:
            include_hints_final = True
        else:
            include_hints_final = False
            envelope_text = render(*tier0, include_style_hints=False)
    else:
        include_hints_final = False
        envelope_text = render(*tier0, include_style_hints=False)

    final_ext_key = (False, None, None)
    if estimate_tokens(envelope_text) > max_tokens:
        include_hints_final = False
        for params in trim_schedule[1:]:
            envelope_text = render(*params, include_style_hints=False)
            final_ext_key = (bool(params[-1]), None, None)
            if estimate_tokens(envelope_text) <= max_tokens:
                break
    if estimate_tokens(envelope_text) > max_tokens:
        include_hints_final = False
        final_ext_key = (True, None, None)
        for row_cap, char_cap in ((25, 4500), (15, 2700), (10, 1800), (6, 1080), (3, 540), (2, 260)):
            envelope_text = render(
                1, 1, 0, 0, 6, True, 2, True, True, True,
                display_row_cap=row_cap,
                supp_char_cap=row_cap * 120,
                display_char_cap=char_cap,
                include_style_hints=False,
            )
            if estimate_tokens(envelope_text) <= max_tokens:
                break
    if estimate_tokens(envelope_text) > max_tokens:
        include_hints_final = False
        base_no_ext = render(
            1, 1, 0, 0, 6, True, 2, True, True, True,
            display_row_cap=2,
            supp_char_cap=240,
            display_char_cap=260,
            include_style_hints=False,
            ext_item_limit=0,
            omit_note_mode="none",
        )
        rem_tokens = max(0, max_tokens - estimate_tokens(base_no_ext))
        # Reserve ~30 tokens for Section 4 heading + omit note; derive per-item char allowance (~3 chars/token).
        usable_tokens = max(0, rem_tokens - 30)
        dyn_ccap_1 = max(120, usable_tokens * 3) if usable_tokens > 25 else None
        dyn_ccap_2 = max(120, (usable_tokens * 3) // 2) if usable_tokens > 40 else None
        fallback_schedule: list[tuple[int, int | None, str]] = [
            (4, None, "ids"),
            (2, None, "ids"),
            (1, None, "ids"),
        ]
        if dyn_ccap_2 is not None:
            fallback_schedule.append((2, dyn_ccap_2, "ids"))
        if dyn_ccap_1 is not None:
            fallback_schedule.append((1, dyn_ccap_1, "ids"))
            fallback_schedule.append((1, dyn_ccap_1, "count"))
        fallback_schedule.extend([(0, None, "count"), (0, None, "none")])
        for ext_lim, ext_ccap, note_mode in fallback_schedule:
            final_ext_key = (True, ext_lim, ext_ccap)
            envelope_text = render(
                1, 1, 0, 0, 6, True, 2, True, True, True,
                display_row_cap=2,
                supp_char_cap=240,
                display_char_cap=260,
                include_style_hints=False,
                ext_item_limit=ext_lim,
                ext_char_cap=ext_ccap,
                omit_note_mode=note_mode,
            )
            if estimate_tokens(envelope_text) <= max_tokens:
                break

    eff_target_key = target_locator if target_locator is not None else ",".join(target_blocks or [])
    spine_inputs_sha = str(spine.get("spine_inputs_sha256") or spine.get("inputs_sha256") or spine.get("source_sha256") or "")
    frozen_ids = [entry["block_id"] for entry in block_manifest if entry["mode"] == "frozen"]
    envelope_inputs_sha = _compute_envelope_inputs_sha256(
        spine_inputs_sha256=spine_inputs_sha,
        style_profile=eff_style_profile,
        ledger_obj=eff_ledger_obj,
        target_key=eff_target_key,
        frozen_ids=frozen_ids,
        mode=mode,
        readers=readers,
        exemplar_style=exemplar_style,
        exemplar_profile_sha256=exemplar_profile_sha256,
        onboarding_reminder=onboarding_reminder,
    )

    final_omitted_ids: list[str] = []
    if has_ext_memory:
        _, final_omitted_ids = _get_selected_ext_memory(*final_ext_key)

    meta = {
        "source_sha256": spine["source_sha256"],
        "spine_inputs_sha256": spine_inputs_sha,
        "envelope_inputs_sha256": envelope_inputs_sha,
        "tool_version": TOOL_VERSION,
        "target_locator": eff_target_key,
        "readers": readers,
        "onboarding_reminder": onboarding_reminder,
        "exemplar_style": exemplar_style,
        "exemplar_profile_sha256": exemplar_profile_sha256,
        "target_block_ids": [b["id"] for b in target_block_objs],
        "mutable_block_ids": [entry["block_id"] for entry in block_manifest if entry["mode"] == "mutable"],
        "frozen_block_ids": frozen_ids,
        "block_manifest": block_manifest,
        "ledger_path": str(reg_ledger_path) if reg_ledger_path is not None else None,
        "active_style_hints_included": include_hints_final,
        "active_style_hints": active_style_hints,
        "target_role": target_role,
        "target_roles": target_roles,
        "has_unresolved_section_role": has_unresolved_section_role,
        "envelope_utf8_bytes": len(envelope_text.encode("utf-8")),
        "est_tokens": estimate_tokens(envelope_text),
        "max_tokens": max_tokens,
        "within_budget": estimate_tokens(envelope_text) <= max_tokens,
        "omitted_external_memory_ids": final_omitted_ids,
        "downstream_dependencies": downstream_deps,
        "relevant_displays": [k for k, _ in relevant_displays],
        "relevant_display_slices": dict(relevant_displays),
    }
    return envelope_text, meta


def _compute_inputs_sha256(
    manuscript_digest: str,
    companion_paths: list[Path] | None,
    state_path: Path | None,
    paper_dir: Path | None,
) -> str:
    """Compute structural spine_inputs_sha256 (ignores mutable pass_history and style-only updates)."""
    hasher = sha256()
    hasher.update(f"manuscript:{manuscript_digest}\n".encode("utf-8"))
    for cpath in sorted((companion_paths or []), key=lambda p: str(p)):
        if cpath.is_file():
            c_sha = load_manuscript_blocks(cpath)[1] if cpath.suffix.lower() == ".tex" else sha256(cpath.read_bytes()).hexdigest()
            hasher.update(f"companion:{cpath.name}:{c_sha}\n".encode("utf-8"))
    if state_path and state_path.is_file():
        st_obj = json.loads(state_path.read_text(encoding="utf-8"))
        structural_state = {
            "semantic_locks": st_obj.get("semantic_locks") or [],
            "terminology": st_obj.get("terminology") or [],
            "facts": st_obj.get("facts") or [],
        }
        st_sha = sha256(json.dumps(structural_state, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        hasher.update(f"state_structural:{st_sha}\n".encode("utf-8"))
    if paper_dir and paper_dir.is_dir():
        for fname in ("claims.yml", "figures.yml"):
            fpath = paper_dir / fname
            if fpath.is_file():
                hasher.update(f"paper:{fname}:{sha256(fpath.read_bytes()).hexdigest()}\n".encode("utf-8"))
    return hasher.hexdigest()


def load_or_build_spine(
    manuscript_path: Path,
    companion_paths: list[Path] | None = None,
    state_path: Path | None = None,
    paper_dir: Path | None = None,
    cache_file: Path | None = None,
    ledger_path: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if companion_paths:
        for cpath in companion_paths:
            if not cpath.is_file():
                raise FileNotFoundError(f"Companion file not found: {cpath}")
    state_obj: dict[str, Any] | None = None
    if state_path is not None:
        if not state_path.is_file():
            raise FileNotFoundError(f"State file not found: {state_path}")
        state_obj = validate_state_object(json.loads(state_path.read_text(encoding="utf-8")), state_path)
    eff_ledger_path = _discover_ledger_path(manuscript_path, ledger_path)
    ledger_obj = _load_ledger_object(eff_ledger_path)
    style_profile = state_obj.get("style_profile") if isinstance(state_obj, dict) else None

    if paper_dir is not None:
        if not paper_dir.is_dir():
            raise FileNotFoundError(f"Paper memory directory not found: {paper_dir}")
        eff_paper_dir: Path | None = paper_dir
    else:
        auto_paper = manuscript_path.parent / ".paper"
        eff_paper_dir = auto_paper if auto_paper.is_dir() else None

    blocks, digest, stats = load_manuscript_blocks(manuscript_path)
    inputs_digest = _compute_inputs_sha256(digest, companion_paths, state_path, eff_paper_dir)
    if cache_file and cache_file.is_file():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            cached_digest = cached.get("spine_inputs_sha256") or cached.get("inputs_sha256")
            if (
                isinstance(cached, dict)
                and cached.get("source_sha256") == digest
                and cached_digest == inputs_digest
                and cached.get("schema") == "manuscript_architecture_spine.v2"
                and isinstance(cached.get("external_memory"), dict)
                and "paper_claim_records" in cached["external_memory"]
                and "paper_figure_records" in cached["external_memory"]
            ):
                annotate_manuscript_blocks(blocks)
                _register_runtime_style_context(cached, style_profile, ledger_obj, eff_ledger_path)
                return blocks, cached
        except (OSError, json.JSONDecodeError):
            pass

    spine = build_architecture_spine(
        blocks,
        digest,
        stats=stats,
        companion_paths=companion_paths,
        state_path=state_path,
        paper_dir=eff_paper_dir,
    )
    spine["inputs_sha256"] = inputs_digest
    spine["spine_inputs_sha256"] = inputs_digest
    if cache_file:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(spine, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _register_runtime_style_context(spine, style_profile, ledger_obj, eff_ledger_path)
    return blocks, spine


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path, help="Path to .docx, .tex, or .md manuscript")
    parser.add_argument("--target", default=None, help="Target section heading substring or block ID/range (e.g., '4.2' or 'P050..P055')")
    parser.add_argument("--target-blocks", default=None, help="Comma-separated block IDs or selectors (e.g., 'P002,P004')")
    parser.add_argument("--frozen-blocks", default=None, help="Comma-separated frozen block IDs or selectors (read-only)")
    parser.add_argument("--task", default="Revise or check ONLY the authorized target unit in alignment with the spine and evidence-salience contract.")
    parser.add_argument("--mode", choices=("plan", "draft", "revise", "proofread", "review"), default="revise")
    parser.add_argument("--readers", default=None, help="Who the text is for, what they know and do not know (default: `audience` in --state)")
    parser.add_argument("--exemplar-profile", type=Path, default=None, help="Optional exemplar_style_profile.yml (default: `exemplar_style_profile` in --state)")
    parser.add_argument("--companion", type=Path, nargs="*", default=[], help="Optional companion CSV/TSV/SM/Highlights files")
    parser.add_argument("--state", type=Path, default=None, help="Optional manuscript_state.json")
    parser.add_argument("--ledger", type=Path, default=None, help="Optional .writing/<stem>.ledger.json (read-only)")
    parser.add_argument("--paper-dir", type=Path, default=None, help="Optional .paper/ directory (read-only)")
    parser.add_argument("--cache-file", type=Path, default=None, help="Optional spine cache JSON path")
    parser.add_argument("--max-tokens", type=int, default=4500, help="Hard token ceiling (default: 4500)")
    parser.add_argument("--output", type=Path, default=None, help="Write envelope text or spine JSON to file")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    args = parser.parse_args(argv)

    try:
        if isinstance(args.max_tokens, bool) or args.max_tokens <= 0:
            raise ValueError("max_tokens must be > 0")
        target_block_list = [s.strip() for s in args.target_blocks.split(",") if s.strip()] if args.target_blocks else None
        frozen_block_list = [s.strip() for s in args.frozen_blocks.split(",") if s.strip()] if args.frozen_blocks else None
        blocks, spine = load_or_build_spine(
            args.manuscript,
            companion_paths=args.companion,
            state_path=args.state,
            paper_dir=args.paper_dir,
            cache_file=args.cache_file,
            ledger_path=args.ledger,
        )
        if args.target is None and not target_block_list:
            core_spine = {k: v for k, v in spine.items() if k != "display_inventory"}
            core_bytes = len(json.dumps(core_spine, ensure_ascii=False).encode("utf-8"))
            full_bytes = len(json.dumps(spine, ensure_ascii=False).encode("utf-8"))
            summary = {
                "status": "PASS",
                "file": args.manuscript.name,
                "sha256": spine["source_sha256"],
                "spine_inputs_sha256": spine.get("spine_inputs_sha256", spine.get("inputs_sha256")),
                "title": spine["title"],
                "total_blocks": spine["total_blocks"],
                "total_words": spine["total_words"],
                "omath_count": spine["extraction_stats"]["omath_count"],
                "table_count": spine["extraction_stats"]["table_count"],
                "skipped_reference_blocks": spine["extraction_stats"]["skipped_reference_blocks"],
                "sections_found": len(spine["section_map"]),
                "rq_locks_found": len(spine["research_framing_contract"]["locked_questions_and_goals"]),
                "methods_locks_found": len(spine["methods_and_identification_locks"]),
                "displays_indexed": len(spine["display_inventory"]),
                "nonclaims_found": len(spine["inference_boundaries_and_nonclaims"]),
                "core_spine_utf8_bytes": core_bytes,
                "est_core_spine_tokens": math.ceil(core_bytes / 3.0),
                "full_spine_with_displays_bytes": full_bytes,
            }
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(spine, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            payload = {"summary": summary, "spine": spine} if args.as_json else summary
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0

        ex_style, ex_sha = exemplar_style_line(args.exemplar_profile, args.state)
        onboard_line = onboarding_reminder_line(args.readers, args.state)
        envelope_text, meta = build_scoped_context_envelope(
            blocks,
            spine,
            target_locator=args.target,
            task_instruction=args.task,
            mode=args.mode,
            max_tokens=args.max_tokens,
            target_blocks=target_block_list,
            frozen_blocks=frozen_block_list,
            readers=readers_line(args.readers, args.state),
            exemplar_style=ex_style,
            exemplar_profile_sha256=ex_sha,
            onboarding_reminder=onboard_line,
        )
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(envelope_text, encoding="utf-8")
        if args.as_json:
            status_str = "PASS" if meta["within_budget"] else "PACKET_BUDGET_EXCEEDED"
            print(json.dumps({"status": status_str, "meta": meta, "spine": spine, "envelope": envelope_text}, ensure_ascii=False, indent=2))
        else:
            print(envelope_text, end="")
        return 0 if meta["within_budget"] else 1
    except (OSError, ValueError, TypeError, BadZipFile, ET.ParseError, KeyError) as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
