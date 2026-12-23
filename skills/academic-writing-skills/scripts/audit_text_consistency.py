#!/usr/bin/env python3
"""Scan accepted manuscript text for registered semantic and factual conflicts."""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".tsv", ".json", ".yaml", ".yml", ".tex", ".bib"}


def _accepted_paragraph_text(paragraph: ET.Element) -> str:
    """Return accepted-view text, excluding tracked deletions and comment bodies."""
    parts: list[str] = []

    def visit(node: ET.Element, deleted: bool = False) -> None:
        is_deleted = deleted or node.tag in {f"{{{WORD_NS}}}del", f"{{{WORD_NS}}}moveFrom"}
        if not is_deleted and node.tag == f"{{{WORD_NS}}}t":
            parts.append(node.text or "")
        for child in node:
            visit(child, is_deleted)

    visit(paragraph)
    return "".join(parts)


def docx_text(path: Path) -> str:
    parts: list[str] = []
    with zipfile.ZipFile(path) as archive:
        names = [
            name for name in archive.namelist()
            if re.fullmatch(r"word/(document|footnotes|endnotes|header\d+|footer\d+)\.xml", name)
        ]
        if names.count("word/document.xml") != 1:
            raise ValueError("expected exactly one word/document.xml main document part")
        for name in sorted(names):
            data = archive.read(name)
            try:
                root = ET.fromstring(data)
            except LookupError as exc:
                raise ValueError(f"unsupported XML encoding in {name}: {exc}") from exc
            if name == "word/document.xml":
                bodies = root.findall(f"{{{WORD_NS}}}body")
                if root.tag != f"{{{WORD_NS}}}document" or len(bodies) != 1:
                    raise ValueError("word/document.xml must contain exactly one supported document body")
                root = bodies[0]
            for paragraph in root.iter(f"{{{WORD_NS}}}p"):
                text = _accepted_paragraph_text(paragraph)
                if text:
                    parts.append(text)
    return "\n".join(parts)


_MACRO_HEAD = re.compile(
    r"\\(?P<kind>newcommand|renewcommand|providecommand|DeclareRobustCommand)\*?\s*\{?\\(?P<name>[A-Za-z]+)\}?\s*(?P<args>(?:\[[^\]]*\]\s*)*)(?=\{)"
    r"|\\(?P<def>def)\s*\\(?P<dname>[A-Za-z]+)\s*(?P<dargs>(?:#\d[^{#]*)*)(?=\{)")


def text_macro_definitions(text: str) -> list[tuple[int, int, str, str, str]]:
    """Start, end, kind, name and value of every macro definition."""
    found: list[tuple[int, int, str, str, str]] = []
    for match in _MACRO_HEAD.finditer(text):
        if found and match.start() < found[-1][1]:
            continue
        depth, end = 0, match.end()
        for token in re.finditer(r"\\.|[{}]", text[match.end():], re.S):   # "\\\\" and "\\}" are read as pairs
            depth += (token[0] == "{") - (token[0] == "}")
            if depth == 0:
                end = match.end() + token.end()
                break
        if depth or end == match.end():   # never closed: leave the text alone
            continue
        found.append((match.start(), end, match["kind"] or "def", match["name"] or match["dname"],
                      ("#" if match["args"] or match["dargs"] else "") + text[match.end() + 1:end - 1]))   # "#": takes arguments
    return found


def expand_text_macros(text: str) -> str:
    """Put the value of argument-free macros such as \\newcommand{\\method}{FlowNet} where they are used.

    Definitions apply from where they stand to the end of their { } group or environment, as in LaTeX.
    """
    definitions = {start: (end, kind, name, value) for start, end, kind, name, value in text_macro_definitions(text)}
    if not definitions:
        return text
    names: dict[str, str] = {}
    outer: list[dict[str, str]] = []
    out: list[str] = []
    at = 0
    token = re.compile(r"\\(?:(?P<name>[A-Za-z]+)(?P<tail>\{\}|\\(?= ))?|.)|[{}]", re.S)

    def value_of(name: str, depth: int = 0) -> str:
        return token.sub(lambda m: value_of(m["name"], depth + 1) if m["name"] in names and depth < 3 else m[0], names[name])

    while match := token.search(text, at):
        out.append(text[at:match.start()])
        at = match.end()
        if match.start() in definitions:
            at, kind, name, value = definitions[match.start()]
            names = dict(names)
            if name.startswith("the") or "#" in value or "\\begin" in value or len(value) > 200:
                names.pop(name, None)   # a definition this function does not follow
                out.append(text[match.start():at])
            elif kind != "providecommand" or name not in names:
                value = re.sub(r"\\xspace(?![A-Za-z])", "", value)
                names[name] = re.sub(r"^\{\\(?:sc|bf|it|tt|em)\s+([^{}]*)\}$|^\\text(?:sc|bf|it|tt|sf)\{([^{}]*)\}$",
                                     lambda m: m[1] or m[2], value)
            continue
        if match[0] == "{" or match["name"] == "begin":
            outer.append(names)
        elif (match[0] == "}" or match["name"] == "end") and outer:
            names = outer.pop()
        out.append(value_of(match["name"]) if match["name"] in names else match[0])
    out.append(text[at:])
    return "".join(out)


def tex_project_files(main: Path) -> tuple[list[Path], list[str]]:
    """Main file plus every readable \\input, \\include or \\subfile, and the names that could not be read."""
    files, missing, queue = [], [], [main.resolve()]
    while queue:
        path = queue.pop(0)
        if path in files:
            continue
        files.append(path)
        text = re.sub(r"(?<!\\)%.*", "", path.read_text(encoding="utf-8-sig"))
        for name in re.findall(r"\\(?:input|include|subfile)\s*\{([^}]+)\}", text):
            target = main.parent / name.strip()
            if not target.is_file():
                target = target.with_name(target.name + ".tex")
            if target.is_file():
                queue.append(target.resolve())
            elif "\\" not in name and "#" not in name:
                missing.append(name.strip())
    return files, missing


def extract_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return docx_text(path)
    if path.suffix.lower() in TEXT_SUFFIXES:
        # Replacement characters can hide the very text a scan must verify.
        raw = path.read_text(encoding="utf-8-sig")
        if path.suffix.lower() == ".tex":
            files, _missing = tex_project_files(path)
            raw = "\n".join(re.sub(r"(?<!\\)%.*", "", f.read_text(encoding="utf-8-sig")) for f in files)
        return raw
    raise ValueError(f"unsupported file type: {path.suffix}")


def active_scan_inputs(state: dict[str, Any], root: Path):
    """Yield an artifact and its text or a concrete source-read error."""
    for item in state.get("artifacts", []):
        if item.get("status", "ACTIVE") != "ACTIVE":
            continue
        path = item.get("path")
        try:
            if not isinstance(path, str) or not path.strip():
                raise ValueError("active artifact has no usable path")
            text = extract_text((root / path).resolve())
            if not text.strip():
                raise ValueError("active artifact contains no scannable text")
        except (OSError, ValueError, zipfile.BadZipFile, ET.ParseError) as exc:
            yield item, None, str(exc)
        else:
            yield item, text, None


def contains(text: str, needle: str, case_sensitive: bool = False) -> bool:
    if not case_sensitive:
        text, needle = text.casefold(), needle.casefold()
    return needle in text


def contains_variant(text: str, needle: str, case_sensitive: bool = False) -> bool:
    """Match a registered word or phrase without finding it inside a longer token."""
    if not needle:
        return False
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", text, flags) is not None


def prohibited_variants(term: dict[str, Any]) -> list[str]:
    """Support the canonical `prohibited` key and the legacy `avoid` alias."""
    values = list(term.get("prohibited", [])) + list(term.get("avoid", []))
    return [str(value) for value in values if str(value).strip()]


def artifact_role(state: dict[str, Any], artifact: str) -> str | None:
    """Resolve an active artifact ID without guessing from filenames or labels."""
    roles = {
        item.get("role") for item in state.get("artifacts", [])
        if item.get("id") == artifact and item.get("status", "ACTIVE") == "ACTIVE"
    }
    return next(iter(roles)) if len(roles) == 1 and None not in roles else None


def applies_to_role(entry: dict[str, Any], role: str | None, key: str) -> bool:
    """Unknown scope preserves conservative diagnostics, not a scope certificate."""
    return role is None or not entry.get(key) or role in entry[key]


def audit_fragment(text: str, artifact: str, state: dict[str, Any]) -> list[dict[str, Any]]:
    """Audit a candidate fragment without requiring whole-manuscript locks or facts."""
    findings: list[dict[str, Any]] = []
    role = artifact_role(state, artifact)
    for lock in state.get("semantic_locks", []):
        if not applies_to_role(lock, role, "required_roles"):
            continue
        for variant in lock.get("forbidden_variants", []):
            if contains_variant(text, str(variant)):
                findings.append({
                    "code": "LOCK002", "lock": lock.get("id", lock.get("term")),
                    "artifact": artifact, "match": variant,
                    "message": "forbidden semantic variant found in candidate text",
                })
    for term in state.get("terminology", []):
        if not applies_to_role(term, role, "scope_roles"):
            continue
        for variant in prohibited_variants(term):
            if contains_variant(text, variant):
                findings.append({
                    "code": "TERM001", "term": term.get("id", term.get("concept")),
                    "artifact": artifact, "match": variant,
                    "message": "prohibited term variant found in candidate text",
                })
    for fact in state.get("facts", []):
        if not applies_to_role(fact, role, "scope_roles"):
            continue
        for variant in fact.get("forbidden_strings", []):
            if contains_variant(text, str(variant), True):
                findings.append({
                    "code": "FACT101", "fact": fact.get("id"), "artifact": artifact,
                    "match": variant, "message": "conflicting fact string found in candidate text",
                })
    return findings


def audit(state: dict[str, Any], project_root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    artifacts: dict[str, dict[str, Any]] = {}
    unread_roles = set()
    for item, text, error in active_scan_inputs(state, project_root):
        if error is not None:
            unread_roles.add(item.get("role"))
            findings.append({"code": "TEXT000", "artifact": item.get("id"), "message": error})
        else:
            artifacts[item.get("id", item["path"])] = {**item, "text": text}
    if not artifacts:
        return findings or [{"code": "TEXT000", "artifact": "project",
                             "message": "no active artifact text was scanned"}]

    def selected(required_roles: list[str] | None) -> list[dict[str, Any]]:
        if not required_roles:
            return list(artifacts.values())
        return [item for item in artifacts.values() if item.get("role") in required_roles]

    for lock in state.get("semantic_locks", []):
        canonical = str(lock.get("canonical", ""))
        roles = lock.get("required_roles")
        target_items = selected(roles)
        scope_unread = bool(unread_roles) and (not roles or None in unread_roles or unread_roles.intersection(roles))
        if (lock.get("kind") == "EXACT" and canonical and not scope_unread
                and not any(contains(item["text"], canonical, True) for item in target_items)):
            findings.append({"code": "LOCK001", "lock": lock.get("id"), "message": "required exact lock not found"})
        for variant in lock.get("forbidden_variants", []):
            for item in target_items:
                if contains_variant(item["text"], str(variant)):
                    findings.append({"code": "LOCK002", "lock": lock.get("id"), "artifact": item.get("id"), "match": variant, "message": "forbidden semantic variant found"})

    for term in state.get("terminology", []):
        for variant in prohibited_variants(term):
            for item in selected(term.get("scope_roles")):
                if contains_variant(item["text"], str(variant)):
                    findings.append({"code": "TERM001", "term": term.get("id"), "artifact": item.get("id"), "match": variant, "message": "prohibited term variant found"})

    for fact in state.get("facts", []):
        for variant in fact.get("forbidden_strings", []):
            for item in selected(fact.get("scope_roles")):
                if contains_variant(item["text"], str(variant), True):
                    findings.append({"code": "FACT101", "fact": fact.get("id"), "artifact": item.get("id"), "match": variant, "message": "conflicting fact string found"})
        expected = fact.get("expected_strings", [])
        if expected:
            for item in selected(fact.get("scope_roles")):
                if not any(contains(item["text"], str(value), True) for value in expected):
                    findings.append({"code": "FACT102", "fact": fact.get("id"), "artifact": item.get("id"), "message": "expected fact string not found"})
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
        findings = [{"code": "TEXT000", "message": str(exc)}]
    result = {"status": "FINDINGS" if findings else "PASS", "findings": findings}
    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['status']}: {len(findings)} finding(s)")
        for item in findings:
            print(f"{item['code']}: {item['message']} ({item.get('artifact', 'project')})")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
