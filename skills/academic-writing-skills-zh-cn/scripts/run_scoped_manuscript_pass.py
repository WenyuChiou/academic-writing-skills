#!/usr/bin/env python3
"""Host- and model-agnostic Agent A -> Agent B scoped manuscript pass runner & verifier.

Builds a deterministic <= 4,500-token context envelope (`build_context_envelope.py`),
dispatches to a pluggable Agent B backend (`agy`, `codex`, `claude`, `command`, or
`envelope-only` for host-native subagents), enforces a strict four-field dual-channel
JSON return schema, blocks silent CLI timeouts (`print_timeout` with exit 0), runs
partitioned numeric & downstream Class B orphan verification (`verify_delegate_numbers.py`)
plus candidate prose checks (`audit_candidate_text.py` / `audit_prose_patterns.py`),
writes disk `evidence_refs` with SHA-256 hashes, and emits a <= 200-word compliance receipt.
"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_candidate_text import audit_candidate  # noqa: E402
from audit_epistemic_diff import compare_epistemic_stance  # noqa: E402
from audit_reader_flow import reader_review  # noqa: E402
try:
    from audit_candidate_text import compute_prose_diff  # noqa: E402
except ImportError:
    compute_prose_diff = None  # type: ignore[assignment]
from audit_prose_patterns import audit_text as audit_prose_text  # noqa: E402
from audit_text_consistency import audit_fragment  # noqa: E402
from build_context_envelope import (  # noqa: E402
    _as_str_list,
    build_scoped_context_envelope,
    exemplar_style_line,
    onboarding_reminder_line,
    readers_line,
    compute_block_sha256,
    compute_content_anchor,
    load_or_build_spine,
    locate_target_blocks,
    resolve_block_selectors,
    validate_state_object,
)
from verify_delegate_numbers import (  # noqa: E402
    build_available_displays,
    extract_authoritative_spine_texts,
    read_source_file_text,
    verify_curated_salience,
    verify_strict_preservation,
)

DELEGATE_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "revised_target_prose",
        "declared_omitted_to_display",
        "cross_section_sync_alerts",
        "unverified_context_locks",
    ],
    "properties": {
        "revised_target_prose": {
            "type": "string",
            "description": "Complete revised prose for ONLY the authorized target unit (zero editorial meta-questions).",
        },
        "declared_omitted_to_display": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["value_or_entity", "display_ref", "rationale_tier"],
                "properties": {
                    "value_or_entity": {"type": "string"},
                    "display_ref": {"type": "string"},
                    "rationale_tier": {
                        "type": "string",
                        "enum": [
                            "routine_conforming_subscale",
                            "non_shifting_interval",
                            "secondary_wave_or_cell",
                            "other_display_archived",
                        ],
                    },
                },
            },
        },
        "cross_section_sync_alerts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["affected_section", "severity_class", "issue"],
                "properties": {
                    "affected_section": {"type": "string"},
                    "severity_class": {
                        "type": "string",
                        "enum": ["Class A", "Class B", "Class C", "Class D"],
                    },
                    "issue": {"type": "string"},
                },
            },
        },
        "unverified_context_locks": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
}

MULTI_BLOCK_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "revised_blocks",
        "declared_omitted_to_display",
        "cross_section_sync_alerts",
        "unverified_context_locks",
    ],
    "properties": {
        "revised_blocks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["block_id", "revised_prose"],
                "properties": {
                    "block_id": {"type": "string"},
                    "revised_prose": {"type": "string"},
                },
            },
        },
        "declared_omitted_to_display": DELEGATE_RESPONSE_SCHEMA["properties"]["declared_omitted_to_display"],
        "cross_section_sync_alerts": DELEGATE_RESPONSE_SCHEMA["properties"]["cross_section_sync_alerts"],
        "unverified_context_locks": DELEGATE_RESPONSE_SCHEMA["properties"]["unverified_context_locks"],
    },
}

_OUTBOUND_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("USER_HOME_PATH", re.compile(r"(?:[A-Za-z]:\\Users\\[^\\\s\"']+|/Users/[^/\s\"']+|/home/[^/\s\"']+)")),
    ("API_TOKEN", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,})\b")),
    ("PHONE_OR_SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b|\+\d{1,3}[-.\s]\(?\d{2,4}\)?[-.\s]\d{3,4}[-.\s]\d{4}\b")),
)


def scan_outbound_pii(text: str) -> list[dict[str, str]]:
    """Scan outbound packet text for email/PII/user-path leaks without echoing raw values."""
    hits: list[dict[str, str]] = []
    for category, pattern in _OUTBOUND_PII_PATTERNS:
        for m in pattern.finditer(text):
            val = m.group(0)
            redacted = (val[:3] + "***" + val[-2:]) if len(val) > 6 else "***"
            hits.append({"category": category, "redacted": redacted})
    return hits

BAD_FINISH_REASONS = {
    "print_timeout",
    "timeout",
    "timed_out",
    "max_tokens",
    "length",
    "error",
    "cancelled",
    "canceled",
    "aborted",
}

MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,127}$")
RESUME_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
WINDOWS_BATCH_METACHAR_RE = re.compile(r"[&|<>^%!\r\n]")
WINDOWS_FLAG_QUOTED_RE = re.compile(r'^(-+[A-Za-z0-9_-]+=)(["\'])(.*)\2$')


class BackendExecutionError(RuntimeError):
    """Raised when an Agent B CLI backend times out silently, truncates, or fails."""

    def __init__(self, code: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


def _sha256_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text.strip()))


def validate_delegate_reply_schema(payload: Any, expected_schema: str = "auto") -> list[str]:
    """Deterministic stdlib validation of single-block or multi-block Dual-Channel JSON contract."""
    if not isinstance(payload, dict):
        return ["reply root must be a JSON object"]
    is_multiblock = (
        expected_schema == "multi_block"
        or (expected_schema == "auto" and "revised_blocks" in payload)
    )
    active_schema = MULTI_BLOCK_RESPONSE_SCHEMA if is_multiblock else DELEGATE_RESPONSE_SCHEMA
    required = set(active_schema["required"])
    errors: list[str] = []
    missing = sorted(required - set(payload.keys()))
    extra = sorted(set(payload.keys()) - required)
    if missing:
        errors.append(f"missing required keys: {missing}")
    if extra:
        errors.append(f"unexpected keys not allowed: {extra}")
    if is_multiblock:
        if "revised_blocks" in payload:
            rblocks = payload["revised_blocks"]
            if not isinstance(rblocks, list):
                errors.append("revised_blocks must be an array")
            else:
                for idx, item in enumerate(rblocks):
                    if not isinstance(item, dict) or set(item.keys()) != {"block_id", "revised_prose"}:
                        errors.append(f"revised_blocks[{idx}] must have exact keys block_id, revised_prose")
                        continue
                    if not isinstance(item["block_id"], str) or not item["block_id"].strip():
                        errors.append(f"revised_blocks[{idx}].block_id must be a non-empty string")
                    if not isinstance(item["revised_prose"], str) or not item["revised_prose"].strip():
                        errors.append(f"revised_blocks[{idx}].revised_prose must be a non-empty string")
    else:
        if "revised_target_prose" in payload and not isinstance(payload["revised_target_prose"], str):
            errors.append("revised_target_prose must be a string")
        if "revised_target_prose" in payload and isinstance(payload["revised_target_prose"], str):
            if not payload["revised_target_prose"].strip():
                errors.append("revised_target_prose must not be empty")

    if "declared_omitted_to_display" in payload:
        arr = payload["declared_omitted_to_display"]
        if not isinstance(arr, list):
            errors.append("declared_omitted_to_display must be an array")
        else:
            allowed_tiers = {
                "routine_conforming_subscale",
                "non_shifting_interval",
                "secondary_wave_or_cell",
                "other_display_archived",
            }
            for idx, item in enumerate(arr):
                if not isinstance(item, dict) or set(item.keys()) != {"value_or_entity", "display_ref", "rationale_tier"}:
                    errors.append(f"declared_omitted_to_display[{idx}] must have exact keys value_or_entity, display_ref, rationale_tier")
                    continue
                if not all(isinstance(item[k], str) and item[k].strip() for k in ("value_or_entity", "display_ref", "rationale_tier")):
                    errors.append(f"declared_omitted_to_display[{idx}] fields must be non-empty strings")
                elif item["rationale_tier"] not in allowed_tiers:
                    errors.append(f"declared_omitted_to_display[{idx}] invalid rationale_tier: {item['rationale_tier']}")

    if "cross_section_sync_alerts" in payload:
        arr = payload["cross_section_sync_alerts"]
        if not isinstance(arr, list):
            errors.append("cross_section_sync_alerts must be an array")
        else:
            for idx, item in enumerate(arr):
                if not isinstance(item, dict) or set(item.keys()) != {"affected_section", "severity_class", "issue"}:
                    errors.append(f"cross_section_sync_alerts[{idx}] must have exact keys affected_section, severity_class, issue")
                    continue
                if not all(isinstance(item[k], str) and item[k].strip() for k in ("affected_section", "severity_class", "issue")):
                    errors.append(f"cross_section_sync_alerts[{idx}] fields must be non-empty strings")
                elif item["severity_class"] not in {"Class A", "Class B", "Class C", "Class D"}:
                    errors.append(f"cross_section_sync_alerts[{idx}] invalid severity_class: {item['severity_class']}")

    if "unverified_context_locks" in payload:
        arr = payload["unverified_context_locks"]
        if not isinstance(arr, list) or not all(isinstance(x, str) for x in arr):
            errors.append("unverified_context_locks must be an array of strings")

    return errors


def _validate_cli_identifiers(
    model: str | None = None,
    resume_id: str | None = None,
    timeout_seconds: int = 180,
    max_tokens: int | None = None,
) -> None:
    if isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be > 0")
    if max_tokens is not None and (isinstance(max_tokens, bool) or max_tokens <= 0):
        raise ValueError("max_tokens must be > 0")
    if model is not None:
        if not isinstance(model, str) or not MODEL_ID_RE.fullmatch(model):
            raise ValueError(f"Invalid model identifier: {model!r}")
    if resume_id is not None:
        if not isinstance(resume_id, str) or not RESUME_ID_RE.fullmatch(resume_id):
            raise ValueError(f"Invalid resume_id: {resume_id!r}")


def _split_command_template(cmd_template: str, use_posix: bool | None = None) -> list[str]:
    eff_posix = (os.name != "nt") if use_posix is None else use_posix
    raw_tokens = shlex.split(cmd_template, posix=eff_posix)
    if not eff_posix:
        cleaned: list[str] = []
        for tok in raw_tokens:
            if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in {'"', "'"}:
                tok = tok[1:-1]
            else:
                tok = WINDOWS_FLAG_QUOTED_RE.sub(r"\1\3", tok)
            cleaned.append(tok)
        return cleaned
    return raw_tokens


def _prepare_windows_safe_exec_cmd(
    cmd: list[str],
    resolved_exe: str | None = None,
    is_windows: bool | None = None,
) -> list[str]:
    eff_windows = (os.name == "nt") if is_windows is None else is_windows
    if resolved_exe is None:
        resolved_exe = shutil.which(cmd[0])
        if resolved_exe is None and Path(cmd[0]).is_file():
            resolved_exe = str(Path(cmd[0]).resolve())
    if resolved_exe is None and not Path(cmd[0]).is_file():
        raise BackendExecutionError(
            "BACKEND_NOT_FOUND",
            f"Backend executable {cmd[0]!r} was not found on PATH",
            exit_code=2,
        )
    if resolved_exe and ("/" in resolved_exe or "\\" in resolved_exe) and Path(resolved_exe).exists():
        resolved_exe = str(Path(resolved_exe).resolve())
    exec_cmd = [resolved_exe, *cmd[1:]] if resolved_exe else list(cmd)
    if eff_windows and exec_cmd[0].lower().endswith((".cmd", ".bat")):
        shim_path = Path(exec_cmd[0])
        npm_js_targets = {
            "codex": ("@openai", "codex", "bin", "codex.js"),
            "claude": ("@anthropic-ai", "claude-code", "cli.js"),
        }
        stem_low = shim_path.stem.lower()
        if stem_low in npm_js_targets:
            shim_dir = shim_path.parent
            entry_js = shim_dir.joinpath("node_modules", *npm_js_targets[stem_low])
            if entry_js.is_file():
                local_node = shim_dir / "node.exe"
                node_exe = str(local_node) if local_node.is_file() else shutil.which("node")
                if node_exe:
                    return [node_exe, str(entry_js), *cmd[1:]]
        for arg in exec_cmd[1:]:
            if WINDOWS_BATCH_METACHAR_RE.search(arg):
                raise BackendExecutionError(
                    "UNSAFE_WINDOWS_BATCH_ARG",
                    f"Refusing to pass argument containing Windows batch metacharacters to {shim_path.name}: {arg!r}",
                    exit_code=2,
                )
    return exec_cmd


def assemble_backend_command(
    backend: str,
    prompt_file: Path,
    schema_file: Path,
    raw_output_file: Path,
    spine_file: Path,
    model: str | None = None,
    resume_id: str | None = None,
    agy_format: str = "stream-json",
    timeout_seconds: int = 180,
    sandbox: bool = True,
    cmd_template: str | None = None,
    use_posix: bool | None = None,
) -> tuple[list[str], bool]:
    """Assemble subprocess argv and whether prompt_text should be piped via stdin."""
    _validate_cli_identifiers(model=model, resume_id=resume_id, timeout_seconds=timeout_seconds)
    if backend == "agy":
        cmd = [
            "agy",
            "--print",
            "--mode",
            "plan",
            "--disable-slash-commands",
            "--output-format",
            agy_format,
            "--json-schema",
            str(schema_file),
            "--print-timeout",
            f"{timeout_seconds}s",
        ]
        if sandbox:
            cmd.append("--sandbox")
        if model:
            cmd.extend(["--model", model])
        if resume_id:
            cmd.extend(["--resume", resume_id])
        return cmd, True

    if backend == "codex":
        if resume_id:
            cmd = ["codex", "exec", "resume", "--skip-git-repo-check"]
            if sandbox:
                cmd.extend(["-c", 'sandbox_mode="read-only"'])
            if model:
                cmd.extend(["-m", model])
            cmd.extend(["--output-schema", str(schema_file), "-o", str(raw_output_file), resume_id, "-"])
        else:
            cmd = ["codex", "exec", "--skip-git-repo-check"]
            if sandbox:
                cmd.extend(["--sandbox", "read-only"])
            if model:
                cmd.extend(["-m", model])
            cmd.extend(["--output-schema", str(schema_file), "-o", str(raw_output_file), "-"])
        return cmd, True

    if backend == "claude":
        schema_obj = DELEGATE_RESPONSE_SCHEMA
        if schema_file.is_file():
            try:
                loaded_schema = json.loads(schema_file.read_text(encoding="utf-8"))
                if isinstance(loaded_schema, dict):
                    schema_obj = loaded_schema
            except (OSError, json.JSONDecodeError):
                pass
        inline_schema = json.dumps(schema_obj, separators=(",", ":"))
        cmd = [
            "claude",
            "-p",
            "--output-format",
            "json",
            "--json-schema",
            inline_schema,
        ]
        if model:
            cmd.extend(["--model", model])
        if resume_id:
            cmd.extend(["--resume", resume_id])
        cmd.extend(["--tools", ""])
        return cmd, True

    if backend == "command":
        if not cmd_template or not cmd_template.strip():
            raise ValueError("--cmd-template is required when --backend command is selected")
        raw_tokens = _split_command_template(cmd_template, use_posix=use_posix)
        if not raw_tokens or not raw_tokens[0].strip():
            raise ValueError("--cmd-template must begin with a non-empty executable token")
        substitutions = {
            "{prompt_file}": str(prompt_file),
            "{schema_file}": str(schema_file),
            "{output_file}": str(raw_output_file),
            "{spine_file}": str(spine_file),
        }
        uses_prompt_placeholder = "{prompt_file}" in cmd_template
        argv: list[str] = []
        for tok in raw_tokens:
            replaced = tok
            for k, v in substitutions.items():
                replaced = replaced.replace(k, v)
            argv.append(replaced)
        return argv, (not uses_prompt_placeholder)

    raise ValueError(f"Unsupported subprocess backend: {backend}")


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    stripped = raw_text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*\n?", "", stripped)
        stripped = re.sub(r"\n?```\s*$", "", stripped).strip()
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    # Fallback: locate outermost {...}
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(stripped[start:end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    raise BackendExecutionError("INVALID_BACKEND_JSON", "Backend did not return a valid JSON object", exit_code=2)


def parse_backend_output(
    backend: str,
    returncode: int,
    stdout_text: str,
    stderr_text: str,
    raw_output_file: Path | None = None,
) -> Any:
    """Parse backend output and fail closed on silent timeouts, truncations, or empty responses."""
    if backend == "agy":
        finished_reasons: list[str] = []
        candidate_payload: Any = None
        has_structured_output = False
        streamed_chunks: list[str] = []

        def _inspect_agy_obj(obj: dict[str, Any]) -> None:
            nonlocal candidate_payload, has_structured_output
            fr = obj.get("finished_reason") or obj.get("stop_reason")
            if isinstance(fr, str) and fr.strip():
                finished_reasons.append(fr.strip().lower())
            res_sub = obj.get("result")
            if isinstance(res_sub, dict):
                sub_fr = res_sub.get("finished_reason") or res_sub.get("stop_reason")
                if isinstance(sub_fr, str) and sub_fr.strip():
                    finished_reasons.append(sub_fr.strip().lower())
                if "structured_output" in res_sub and res_sub["structured_output"] is not None:
                    candidate_payload = res_sub["structured_output"]
                    has_structured_output = True
                elif not has_structured_output and ("revised_target_prose" in res_sub or "revised_blocks" in res_sub):
                    candidate_payload = res_sub
                elif not has_structured_output and not isinstance(candidate_payload, dict) and isinstance(res_sub.get("response"), str) and res_sub["response"].strip():
                    candidate_payload = res_sub["response"]
            if "structured_output" in obj and obj["structured_output"] is not None:
                candidate_payload = obj["structured_output"]
                has_structured_output = True
            elif not has_structured_output and ("revised_target_prose" in obj or "revised_blocks" in obj):
                candidate_payload = obj
            elif not has_structured_output and not isinstance(candidate_payload, dict) and isinstance(obj.get("response"), str) and obj["response"].strip():
                candidate_payload = obj["response"]
            if isinstance(obj.get("delta"), str):
                streamed_chunks.append(obj["delta"])

        parsed_any = False
        stripped_out = stdout_text.strip()
        if stripped_out:
            try:
                whole_obj = json.loads(stripped_out)
                if isinstance(whole_obj, dict):
                    _inspect_agy_obj(whole_obj)
                    parsed_any = True
            except json.JSONDecodeError:
                pass
        if not parsed_any:
            for ln in stdout_text.splitlines():
                ln_s = ln.strip()
                if not ln_s:
                    continue
                try:
                    obj = json.loads(ln_s)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    _inspect_agy_obj(obj)
                    parsed_any = True

        bad_hits = [r for r in finished_reasons if r in BAD_FINISH_REASONS]
        if bad_hits:
            code_num = 124 if any("timeout" in r for r in bad_hits) else 2
            raise BackendExecutionError(
                "SILENT_TIMEOUT_OR_TRUNCATION",
                f"agy finished_reason={bad_hits[0]!r} (exit={returncode}); rejecting partial/empty output",
                exit_code=code_num,
            )
        if returncode != 0:
            raise BackendExecutionError(
                "NONZERO_BACKEND_EXIT",
                f"agy exited with code {returncode}: {stderr_text.strip()[:240]}",
                exit_code=2,
            )
        if isinstance(candidate_payload, dict) or (has_structured_output and not isinstance(candidate_payload, str)):
            return candidate_payload
        if has_structured_output and isinstance(candidate_payload, str):
            s_cand = candidate_payload.strip()
            return _extract_json_object(s_cand) if s_cand.startswith(("{", "```")) else candidate_payload
        joined_deltas = "".join(streamed_chunks)
        text_out = (
            candidate_payload
            if (isinstance(candidate_payload, str) and candidate_payload.strip())
            else (joined_deltas or ("" if parsed_any else stdout_text))
        )
        if not text_out or not text_out.strip():
            raise BackendExecutionError(
                "EMPTY_BACKEND_RESPONSE",
                "agy returned exit 0 with empty response payload",
                exit_code=124,
            )
        try:
            return _extract_json_object(text_out)
        except BackendExecutionError:
            if joined_deltas.strip() and text_out != joined_deltas:
                return _extract_json_object(joined_deltas)
            raise

    if backend == "claude":
        if returncode != 0:
            raise BackendExecutionError(
                "NONZERO_BACKEND_EXIT",
                f"claude exited with code {returncode}: {stderr_text.strip()[:240]}",
                exit_code=2,
            )
        if not stdout_text.strip():
            raise BackendExecutionError("EMPTY_BACKEND_RESPONSE", "claude returned empty stdout", exit_code=124)
        wrapper = _extract_json_object(stdout_text)
        subtype = str(wrapper.get("subtype", "")).lower()
        stop_reason = str(wrapper.get("stop_reason", "")).lower()
        if wrapper.get("is_error") is True or subtype in {"error_max_turns", "timeout", "max_tokens"} or stop_reason in BAD_FINISH_REASONS:
            raise BackendExecutionError(
                "SILENT_TIMEOUT_OR_TRUNCATION",
                f"claude reported error/truncation (is_error={wrapper.get('is_error')}, subtype={subtype!r}, stop_reason={stop_reason!r})",
                exit_code=124 if "timeout" in subtype or "timeout" in stop_reason else 2,
            )
        if "structured_output" in wrapper and wrapper["structured_output"] is not None:
            so = wrapper["structured_output"]
            return _extract_json_object(so) if isinstance(so, str) else so
        if "revised_target_prose" in wrapper or "revised_blocks" in wrapper:
            return wrapper
        res = wrapper.get("result", "")
        if isinstance(res, dict):
            return res
        if not isinstance(res, str) or not res.strip():
            raise BackendExecutionError("EMPTY_BACKEND_RESPONSE", "claude wrapper contained empty result", exit_code=124)
        return _extract_json_object(res)

    if backend in {"codex", "command"}:
        if returncode != 0:
            raise BackendExecutionError(
                "NONZERO_BACKEND_EXIT",
                f"{backend} exited with code {returncode}: {stderr_text.strip()[:240]}",
                exit_code=2,
            )
        raw_content = ""
        if raw_output_file and raw_output_file.is_file():
            raw_content = raw_output_file.read_text(encoding="utf-8", errors="replace")
        if not raw_content.strip():
            raw_content = stdout_text
        if not raw_content.strip():
            raise BackendExecutionError(
                "EMPTY_BACKEND_RESPONSE",
                f"{backend} returned exit 0 with empty output",
                exit_code=124,
            )
        return _extract_json_object(raw_content)

    raise ValueError(f"Unsupported backend for output parsing: {backend}")


def extract_observed_model(stdout_text: str) -> str:
    """Parse observed model from stream-json `init['model']` when present, else 'unobservable'."""
    if not stdout_text or not stdout_text.strip():
        return "unobservable"
    for ln in stdout_text.splitlines():
        ln_s = ln.strip()
        if not ln_s:
            continue
        try:
            obj = json.loads(ln_s)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        if str(obj.get("type") or "").strip().lower() == "init":
            m = obj.get("model")
            if isinstance(m, str) and m.strip():
                return m.strip()
        init_sub = obj.get("init")
        if isinstance(init_sub, dict):
            m = init_sub.get("model")
            if isinstance(m, str) and m.strip():
                return m.strip()
    return "unobservable"


def build_compact_receipt_summary(
    status: str,
    target_locator: str,
    backend: str,
    packet_tokens: int,
    prose_words: int,
    omitted_count: int,
    sync_alert_count: int,
    finding_codes: list[str],
    workdir: Path,
) -> str:
    """Construct a host-budget-safe summary strictly <= 200 words."""
    findings_part = ", ".join(finding_codes[:8]) if finding_codes else "none"
    summary = (
        f"[{status}] Scoped pass on '{target_locator}' via backend={backend} "
        f"(packet={packet_tokens} est_tokens; revised_words={prose_words}; "
        f"omitted_to_display={omitted_count}; sync_alerts={sync_alert_count}; "
        f"findings={findings_part}). Full verified artifacts saved under {workdir.name}/."
    )
    words = summary.split()
    if len(words) > 195:
        summary = " ".join(words[:195]) + " ..."
    return summary


MAIN_MANUSCRIPT_SECTION_ROLES = {
    "abstract",
    "highlights",
    "introduction",
    "methods",
    "results",
    "discussion",
    "limitations",
    "conclusion",
    "displays",
}
NON_MAIN_ARTIFACT_ROLES = {
    "supplement",
    "supporting_information",
    "appendix",
    "response_letter",
    "reviewer_response",
    "rebuttal",
    "cover_letter",
    "title_page",
}


def _resolve_target_applicable_roles(
    state_obj: dict[str, Any],
    state_path: Path | None,
    envelope_meta: dict[str, Any] | None,
    manuscript_path: Path | None,
    target_role: str | None,
    artifact_id: str | None,
) -> set[str]:
    active_arts = [
        item
        for item in (state_obj.get("artifacts") or [])
        if isinstance(item, dict) and str(item.get("status", "ACTIVE")).strip().upper() == "ACTIVE"
    ]
    matched_art_role: str | None = None
    if artifact_id is not None and str(artifact_id).strip():
        aid = str(artifact_id).strip()
        aid_matches = [item for item in active_arts if item.get("id") == aid]
        if aid_matches:
            if any(not (isinstance(item.get("role"), str) and str(item["role"]).strip()) for item in aid_matches):
                return set()
            id_roles = {str(item["role"]).strip().lower() for item in aid_matches}
            if len(id_roles) == 1:
                matched_art_role = next(iter(id_roles))
            else:
                return set()
    if matched_art_role is None and manuscript_path is not None:
        ms_resolved = manuscript_path.expanduser().resolve()
        path_matches: list[dict[str, Any]] = []
        if state_path is not None:
            state_dir = state_path.expanduser().resolve().parent
            for item in active_arts:
                raw_p = item.get("path")
                if isinstance(raw_p, str) and raw_p.strip():
                    cand_p = Path(raw_p.strip())
                    resolved_cand = cand_p.resolve() if cand_p.is_absolute() else (state_dir / cand_p).resolve()
                    if resolved_cand == ms_resolved:
                        path_matches.append(item)
        else:
            for item in active_arts:
                raw_p = item.get("path")
                if isinstance(raw_p, str) and raw_p.strip():
                    cand_p = Path(raw_p.strip())
                    if cand_p.is_absolute() and cand_p.resolve() == ms_resolved:
                        path_matches.append(item)
        if not path_matches:
            bname_matches = [
                item
                for item in active_arts
                if isinstance(item.get("path"), str)
                and item["path"].strip()
                and Path(item["path"].strip()).name == ms_resolved.name
            ]
            if len(bname_matches) == 1:
                path_matches = bname_matches
        if path_matches:
            if any(not (isinstance(item.get("role"), str) and str(item["role"]).strip()) for item in path_matches):
                return set()
            matched_roles = {str(item["role"]).strip().lower() for item in path_matches}
            if len(matched_roles) == 1:
                matched_art_role = next(iter(matched_roles))
            else:
                return set()
    elif matched_art_role is None and artifact_id is None:
        default_matches = [item for item in active_arts if item.get("id") == "revised_target_prose"]
        if default_matches:
            if any(not (isinstance(item.get("role"), str) and str(item["role"]).strip()) for item in default_matches):
                return set()
            default_id_roles = {str(item["role"]).strip().lower() for item in default_matches}
            if len(default_id_roles) == 1:
                matched_art_role = next(iter(default_id_roles))
            else:
                return set()

    if active_arts and matched_art_role is None:
        return set()

    if target_role is not None and str(target_role).strip():
        raw_roles = {str(target_role).strip().lower()}
    else:
        raw_roles = set()
        if isinstance(envelope_meta, dict):
            meta_tr = envelope_meta.get("target_role")
            if isinstance(meta_tr, str) and meta_tr.strip():
                raw_roles.add(meta_tr.strip().lower())
            meta_trs = envelope_meta.get("target_roles")
            if isinstance(meta_trs, list):
                for r in meta_trs:
                    if isinstance(r, str) and r.strip():
                        raw_roles.add(r.strip().lower())
    specific_roles = {r for r in raw_roles if r not in {"other", "front_matter"}}

    if matched_art_role in {"supporting_information", "appendix", "supplement"}:
        return {matched_art_role, "supplement"}
    if matched_art_role in {"response_letter", "reviewer_response", "rebuttal"}:
        return {matched_art_role, "response_letter"}
    if matched_art_role == "cover_letter":
        return {"cover_letter"}
    if matched_art_role is not None and matched_art_role != "main_manuscript":
        return {matched_art_role}

    if specific_roles and specific_roles <= {"supplement", "supporting_information", "appendix"}:
        return set(specific_roles) | {"supplement"}
    if specific_roles and specific_roles <= {"response_letter", "reviewer_response", "rebuttal", "cover_letter"}:
        out_roles = set(specific_roles)
        if out_roles & {"response_letter", "reviewer_response", "rebuttal"}:
            out_roles.add("response_letter")
        return out_roles

    applicable: set[str] = set()
    if matched_art_role == "main_manuscript":
        applicable.add("main_manuscript")

    for r in specific_roles:
        if r in {"supplement", "supporting_information", "appendix"}:
            applicable.add(r)
            applicable.add("supplement")
        elif r in {"response_letter", "reviewer_response", "rebuttal"}:
            applicable.add(r)
            applicable.add("response_letter")
        elif r == "cover_letter":
            applicable.add("cover_letter")
        else:
            applicable.add(r)
            if r in MAIN_MANUSCRIPT_SECTION_ROLES:
                applicable.add("main_manuscript")
    return applicable


def _normalize_state_for_eval(state_path: Path | None) -> dict[str, Any] | None:
    if state_path is None:
        return None
    if not state_path.is_file():
        raise FileNotFoundError(f"State file not found: {state_path}")
    loaded_state = validate_state_object(json.loads(state_path.read_text(encoding="utf-8")), state_path)
    norm_state = dict(loaded_state)
    if norm_state.get("style_profile") is None and "style_profile" in norm_state:
        norm_state["style_profile"] = {}
    if isinstance(norm_state.get("style_profile"), dict):
        raw_sp = norm_state["style_profile"]
        sp_copy = {k: v for k, v in raw_sp.items() if v is not None}
        for sp_list_k in ("protected_terms", "allowed_repetitions", "discouraged_phrases", "preferred_open_compounds"):
            if sp_list_k in sp_copy:
                sp_copy[sp_list_k] = _as_str_list(sp_copy.get(sp_list_k))
        norm_state["style_profile"] = sp_copy
    for k_col in ("semantic_locks", "terminology", "facts", "artifacts"):
        if norm_state.get(k_col) is None and k_col in norm_state:
            norm_state[k_col] = []
    if isinstance(norm_state.get("semantic_locks"), list):
        norm_locks: list[dict[str, Any]] = []
        for l_entry in norm_state["semantic_locks"]:
            l_copy = dict(l_entry)
            for str_k in ("id", "kind", "canonical"):
                if str_k in l_copy and l_copy[str_k] is None:
                    l_copy[str_k] = ""
            l_copy["forbidden_variants"] = _as_str_list(l_copy.get("forbidden_variants"))
            if "required_roles" in l_copy:
                l_copy["required_roles"] = _as_str_list(l_copy.get("required_roles"))
            norm_locks.append(l_copy)
        norm_state["semantic_locks"] = norm_locks
    if isinstance(norm_state.get("terminology"), list):
        norm_terms: list[dict[str, Any]] = []
        for t_entry in norm_state["terminology"]:
            t_copy = dict(t_entry)
            for str_k in ("id", "concept", "preferred", "status"):
                if str_k in t_copy and t_copy[str_k] is None:
                    t_copy[str_k] = ""
            merged_p = (
                _as_str_list(t_copy.get("prohibited"))
                + _as_str_list(t_copy.get("avoid"))
                + _as_str_list(t_copy.get("forbidden"))
            )
            t_copy["prohibited"] = list(dict.fromkeys(merged_p))
            t_copy.pop("avoid", None)
            t_copy.pop("forbidden", None)
            if "scope_roles" in t_copy:
                t_copy["scope_roles"] = _as_str_list(t_copy.get("scope_roles"))
            norm_terms.append(t_copy)
        norm_state["terminology"] = norm_terms
    if isinstance(norm_state.get("facts"), list):
        norm_facts: list[dict[str, Any]] = []
        for f_entry in norm_state["facts"]:
            f_copy = dict(f_entry)
            f_copy["forbidden_strings"] = _as_str_list(f_copy.get("forbidden_strings"))
            f_copy["expected_strings"] = _as_str_list(f_copy.get("expected_strings"))
            if "scope_roles" in f_copy:
                f_copy["scope_roles"] = _as_str_list(f_copy.get("scope_roles"))
            norm_facts.append(f_copy)
        norm_state["facts"] = norm_facts
    if isinstance(norm_state.get("artifacts"), list):
        norm_state["artifacts"] = [
            {k: v for k, v in a_entry.items() if v is not None}
            for a_entry in norm_state["artifacts"]
        ]
    return norm_state


def _evaluate_prose_for_unit(
    revised_prose: str,
    before_text: str | None,
    eff_label: str,
    block_id: str | None,
    state_obj: dict[str, Any] | None,
    state_path: Path | None,
    envelope_meta: dict[str, Any],
    manuscript_path: Path | None,
    target_role: str | None,
    artifact_id: str | None,
    verification_mode: str,
    mode: str,
) -> tuple[list[dict[str, Any]], list[str], list[str], dict[str, Any]]:
    diff_state: dict[str, Any] = {}
    if state_obj is not None:
        applicable_roles = _resolve_target_applicable_roles(
            state_obj=state_obj,
            state_path=state_path,
            envelope_meta=envelope_meta,
            manuscript_path=manuscript_path,
            target_role=target_role,
            artifact_id=artifact_id,
        )
        if applicable_roles:
            sentinel_id = "__scoped_target__"
            sentinel_role = "__scoped_target_role__"

            def _adapt_state_for_roles(roles: set[str]) -> dict[str, Any]:
                st = dict(state_obj)
                s_arts = [
                    a for a in (state_obj.get("artifacts") or [])
                    if a.get("id") != sentinel_id
                ]
                s_arts.append({"id": sentinel_id, "role": sentinel_role, "status": "ACTIVE"})
                st["artifacts"] = s_arts
                for col_name, role_key in (
                    ("semantic_locks", "required_roles"),
                    ("terminology", "scope_roles"),
                    ("facts", "scope_roles"),
                ):
                    adapted_entries: list[dict[str, Any]] = []
                    for entry in (state_obj.get(col_name) or []):
                        ecopy = dict(entry)
                        r_list = ecopy.get(role_key)
                        if r_list:
                            r_norm = {str(r).strip().lower() for r in r_list if str(r).strip()}
                            if r_norm & roles:
                                if sentinel_role not in r_list:
                                    ecopy[role_key] = [*r_list, sentinel_role]
                            else:
                                ecopy[role_key] = [r for r in r_list if r != sentinel_role]
                        adapted_entries.append(ecopy)
                    st[col_name] = adapted_entries
                return st

            scoped_state = _adapt_state_for_roles(applicable_roles)
            diff_state = scoped_state
            has_unres_sec = bool(
                target_role is None
                and isinstance(envelope_meta, dict)
                and envelope_meta.get("has_unresolved_section_role")
            )
            if "main_manuscript" in applicable_roles and (
                not (applicable_roles & MAIN_MANUSCRIPT_SECTION_ROLES) or has_unres_sec
            ):
                broad_state = _adapt_state_for_roles(applicable_roles | MAIN_MANUSCRIPT_SECTION_ROLES)
                diff_state = broad_state
                prose_findings = audit_candidate(revised_prose, sentinel_id, broad_state)
                blocking_frag = audit_fragment(revised_prose, sentinel_id, scoped_state)
                blocking_counts = Counter(
                    (f.get("code"), f.get("term"), f.get("lock"), f.get("fact"), f.get("match"))
                    for f in blocking_frag
                )
                for f in prose_findings:
                    if f.get("artifact") == sentinel_id:
                        f["artifact"] = eff_label
                    if f["code"].startswith(("TERM", "LOCK", "FACT")):
                        fkey = (f.get("code"), f.get("term"), f.get("lock"), f.get("fact"), f.get("match"))
                        if blocking_counts[fkey] > 0:
                            blocking_counts[fkey] -= 1
                        else:
                            f["scope_unresolved"] = True
            else:
                prose_findings = audit_candidate(revised_prose, sentinel_id, scoped_state)
                for f in prose_findings:
                    if f.get("artifact") == sentinel_id:
                        f["artifact"] = eff_label
        else:
            unresolved_state = dict(state_obj)
            unresolved_state["artifacts"] = [
                a for a in (state_obj.get("artifacts") or [])
                if a.get("id") != eff_label
            ]
            diff_state = unresolved_state
            prose_findings = audit_candidate(revised_prose, eff_label, unresolved_state)
            unscoped_only_state = dict(unresolved_state)
            unscoped_only_state["semantic_locks"] = [
                e for e in (state_obj.get("semantic_locks") or []) if not e.get("required_roles")
            ]
            unscoped_only_state["terminology"] = [
                e for e in (state_obj.get("terminology") or []) if not e.get("scope_roles")
            ]
            unscoped_only_state["facts"] = [
                e for e in (state_obj.get("facts") or []) if not e.get("scope_roles")
            ]
            unscoped_frag = audit_fragment(revised_prose, eff_label, unscoped_only_state)
            unscoped_counts = Counter(
                (f.get("code"), f.get("term"), f.get("lock"), f.get("fact"), f.get("match"))
                for f in unscoped_frag
            )
            for f in prose_findings:
                if f["code"].startswith(("TERM", "LOCK", "FACT")):
                    fkey = (f.get("code"), f.get("term"), f.get("lock"), f.get("fact"), f.get("match"))
                    if unscoped_counts[fkey] > 0:
                        unscoped_counts[fkey] -= 1
                    else:
                        f["scope_unresolved"] = True
    else:
        prose_findings = audit_prose_text(revised_prose, eff_label, {})

    # Preserve 100% of existing blocking_set logic except PROSE017 is now diagnostic
    # (prevents forcing hollow stock "so what" endings on paragraphs).
    enforce_numeric_salience = verification_mode != "strict_preservation" and mode not in {"proofread", "review"}
    blocking_set = {"PROSE016", "PROSE018"} if enforce_numeric_salience else {"PROSE016"}
    blocking_prose_codes = [
        f["code"]
        for f in prose_findings
        if not f.get("scope_unresolved")
        and (
            f["code"] in blocking_set
            or f["code"].startswith(("TERM", "LOCK", "FACT", "TEXT", "STATE", "STYLE"))
            or (f["code"].startswith("CAND") and f["code"] != "CAND001")
        )
    ]
    diagnostic_prose_codes = [
        f["code"]
        for f in prose_findings
        if f["code"] not in blocking_prose_codes
        and (
            f.get("severity") == "diagnostic"
            or f["code"] in {"PROSE017", "PROSE019", "PROSE020", "PROSE023", "PROSE024", "PROSE025", "PROSE026", "PROSE027"}
        )
    ]
    if compute_prose_diff is not None:
        prose_diff = compute_prose_diff(before_text, revised_prose, eff_label, diff_state, block_id=block_id)
    else:
        after_f = audit_prose_text(revised_prose, eff_label, diff_state)
        if before_text is None:
            prose_diff = {
                "label": eff_label,
                "block_id": block_id,
                "has_baseline": False,
                "introduced": [],
                "resolved": [],
                "persisting": [],
                "no_baseline": after_f,
                "summary": {"introduced_count": 0, "resolved_count": 0, "persisting_count": 0, "no_baseline_count": len(after_f)},
            }
        else:
            before_f = audit_prose_text(before_text, eff_label, diff_state)
            b_keys = {(x.get("code"), x.get("match")) for x in before_f}
            a_keys = {(x.get("code"), x.get("match")) for x in after_f}
            intro = [x for x in after_f if (x.get("code"), x.get("match")) not in b_keys]
            resv = [x for x in before_f if (x.get("code"), x.get("match")) not in a_keys]
            pers = [x for x in after_f if (x.get("code"), x.get("match")) in b_keys]
            prose_diff = {
                "label": eff_label,
                "block_id": block_id,
                "has_baseline": True,
                "introduced": intro,
                "resolved": resv,
                "persisting": pers,
                "no_baseline": [],
                "summary": {"introduced_count": len(intro), "resolved_count": len(resv), "persisting_count": len(pers), "no_baseline_count": 0},
            }
    return prose_findings, blocking_prose_codes, diagnostic_prose_codes, prose_diff


def _claim_strength_changes(pairs: list[tuple[str | None, str]]) -> list[dict[str, Any]]:
    """Cause or certainty wording that a revision changed. A revision may do this on purpose, so it warns."""
    found = []
    for before, after in pairs:
        if before:
            found += [f for f in compare_epistemic_stance(before, after)["findings"]
                      if f["code"] in {"EPIST001", "EPIST002"} and (
                          "escalated" in f["message"]
                          or f["code"] == "EPIST002" and f["after"][1] + f["after"][2] < f["before"][1] + f["before"][2])]
    return found


def evaluate_delegate_reply(
    reply_obj: Any,
    before_text: str | None,
    spine: dict[str, Any],
    envelope_meta: dict[str, Any],
    envelope_text: str,
    companion_paths: list[Path],
    state_path: Path | None,
    verification_mode: str,
    mode: str = "revise",
    extra_source_texts: list[str] | None = None,
    available_displays: dict[str, str] | None = None,
    manuscript_path: Path | None = None,
    target_role: str | None = None,
    artifact_id: str | None = None,
    expected_schema: str = "auto",
    blocks_by_id: dict[str, dict[str, Any]] | None = None,
    manifest_obj: dict[str, Any] | None = None,
    stale_hash_ids: list[str] | None = None,
    source_sha_mismatch: bool = False,
    manifest_scope_mismatch: bool = False,
    manifest_invalid: bool = False,
) -> dict[str, Any]:
    for p in companion_paths:
        if not p.is_file():
            raise FileNotFoundError(f"Companion file not found: {p}")
    state_obj = _normalize_state_for_eval(state_path)

    is_multiblock = (
        expected_schema == "multi_block"
        or (isinstance(reply_obj, dict) and "revised_blocks" in reply_obj)
    )
    schema_errors = validate_delegate_reply_schema(
        reply_obj,
        expected_schema="multi_block" if is_multiblock else "single_block",
    )
    if schema_errors:
        return {
            "status": "FAIL",
            "schema_errors": schema_errors,
            "numeric_verification": None,
            "prose_audit": None,
            "prose_findings": [],
            "blocking_prose_codes": [],
            "diagnostic_prose_codes": [],
        }

    omitted_list = reply_obj["declared_omitted_to_display"]
    sync_alerts = reply_obj["cross_section_sync_alerts"]

    source_texts: list[str] = []
    eff_displays: dict[str, str] = {}
    if verification_mode != "strict_preservation":
        source_texts = extract_authoritative_spine_texts(spine)
        rel_slices = envelope_meta.get("relevant_display_slices")
        if isinstance(rel_slices, dict):
            source_texts.extend(str(v) for v in rel_slices.values())
        if extra_source_texts:
            source_texts.extend(extra_source_texts)
        for p in companion_paths:
            source_texts.append(read_source_file_text(p))
        if not source_texts and envelope_text:
            cut_m = re.search(r"\n8\.\s+IMMEDIATE NEIGHBORING CONTEXT", envelope_text)
            source_texts.append(envelope_text[:cut_m.start()] if cut_m else envelope_text)
        eff_displays = (
            available_displays
            if available_displays is not None
            else build_available_displays(
                spine=spine,
                envelope_meta=envelope_meta,
                source_paths=companion_paths,
                extra_source_texts=extra_source_texts,
                envelope_text=envelope_text,
            )
        )

    eff_label = (
        str(artifact_id).strip()
        if artifact_id is not None and str(artifact_id).strip()
        else "revised_target_prose"
    )

    if is_multiblock:
        current_manifest_blocks = list(envelope_meta.get("block_manifest") or [])
        prior_manifest_blocks = (
            list(manifest_obj.get("blocks") or [])
            if isinstance(manifest_obj, dict) and isinstance(manifest_obj.get("blocks"), list)
            else current_manifest_blocks
        )
        manifest_blocks = current_manifest_blocks if manifest_scope_mismatch else prior_manifest_blocks
        mutable_ids = [m["block_id"] for m in manifest_blocks if m.get("mode") == "mutable"]
        mutable_set = set(mutable_ids)
        frozen_set = {
            m["block_id"]
            for m in (*prior_manifest_blocks, *current_manifest_blocks)
            if m.get("mode") == "frozen"
        }
        manifest_by_id = {m["block_id"]: m for m in manifest_blocks if m.get("block_id")}

        returned_items = reply_obj["revised_blocks"]
        returned_counts = Counter(item["block_id"] for item in returned_items)
        duplicate_ids = sorted(bid for bid, cnt in returned_counts.items() if cnt > 1)
        returned_set = set(returned_counts.keys())
        missing_ids = sorted(mutable_set - returned_set)
        frozen_block_touched = sorted(returned_set & frozen_set)
        extra_ids = sorted(returned_set - (mutable_set | frozen_set))
        eff_stale_ids = sorted(set(stale_hash_ids or []))

        manifest_errors: list[str] = []
        if manifest_invalid:
            manifest_errors.append("MANIFEST_INVALID")
        if manifest_scope_mismatch:
            manifest_errors.append("MANIFEST_SCOPE_MISMATCH")
        if source_sha_mismatch:
            manifest_errors.append("MANIFEST_SOURCE_SHA_MISMATCH")
        if missing_ids:
            manifest_errors.append("MISSING_BLOCK_IDS")
        if duplicate_ids:
            manifest_errors.append("DUPLICATE_BLOCK_IDS")
        if eff_stale_ids:
            manifest_errors.append("STALE_BLOCK_HASH")
        if extra_ids:
            manifest_errors.append("EXTRA_BLOCK_IDS")
        if frozen_block_touched:
            manifest_errors.append("FROZEN_BLOCK_TOUCHED")

        block_results: list[dict[str, Any]] = []
        all_prose_findings: list[dict[str, Any]] = []
        all_blocking_codes: list[str] = []
        all_diag_codes: list[str] = []
        all_num_findings: list[dict[str, Any]] = []
        seen_eval_ids: set[str] = set()

        for item in returned_items:
            bid = item["block_id"]
            if bid in seen_eval_ids or bid not in mutable_set:
                continue
            seen_eval_ids.add(bid)
            b_after = item["revised_prose"]
            b_obj = (blocks_by_id or {}).get(bid)
            b_before: str | None = None
            if mode in {"revise", "proofread", "review"}:
                if b_obj is not None:
                    b_before = b_obj.get("text")
                elif len(mutable_set) == 1:
                    b_before = before_text

            if verification_mode == "strict_preservation":
                if b_before is None:
                    raise ValueError(f"strict_preservation requires existing text for block {bid}")
                b_num = verify_strict_preservation(b_before, b_after)
            else:
                b_num = verify_curated_salience(
                    after_text=b_after,
                    source_texts=source_texts,
                    before_text=b_before,
                    declared_omitted_to_display=omitted_list,
                    downstream_dependencies=envelope_meta.get("downstream_dependencies", []),
                    cross_section_sync_alerts=sync_alerts,
                    available_displays=eff_displays,
                )

            b_role = target_role or (b_obj.get("section_role") if b_obj is not None else None)
            b_findings, b_blocking, b_diag, b_diff = _evaluate_prose_for_unit(
                revised_prose=b_after,
                before_text=b_before,
                eff_label=f"{eff_label}:{bid}" if artifact_id else bid,
                block_id=bid,
                state_obj=state_obj,
                state_path=state_path,
                envelope_meta=envelope_meta,
                manuscript_path=manuscript_path,
                target_role=b_role,
                artifact_id=artifact_id,
                verification_mode=verification_mode,
                mode=mode,
            )
            for f in b_findings:
                f.setdefault("block_id", bid)
            for nf in b_num.get("findings", []):
                nf_copy = dict(nf)
                nf_copy.setdefault("block_id", bid)
                all_num_findings.append(nf_copy)

            b_ok = b_num["status"].startswith("PASS") and not b_blocking
            m_entry = manifest_by_id.get(bid, {})
            block_results.append(
                {
                    "block_id": bid,
                    "status": b_num["status"] if b_ok else "FAIL",
                    "before_sha256": m_entry.get("before_sha256"),
                    "content_anchor": m_entry.get("content_anchor"),
                    "numeric_verification": b_num,
                    "prose_findings": b_findings,
                    "blocking_prose_codes": b_blocking,
                    "diagnostic_prose_codes": b_diag,
                    "prose_diff": b_diff,
                }
            )
            all_prose_findings.extend(b_findings)
            all_blocking_codes.extend(b_blocking)
            all_diag_codes.extend(b_diag)

        # Replies can arrive out of order. Preserve manuscript order, and
        # break continuity across omitted, frozen or ambiguous passages.
        revisions = {r["block_id"]: r["revised_prose"] for r in returned_items}
        # blocks_by_id preserves all source blocks, including unselected
        # headings and tables which are absent from the scope manifest.
        positions = {bid: n for n, bid in enumerate(blocks_by_id or {})}
        ordered = []
        previous = None
        for entry in manifest_blocks:
            bid = entry["block_id"]
            position = positions.get(bid)
            if previous is not None and position != previous + 1:
                ordered.append("#")
            if entry.get("mode") == "mutable" and returned_counts[bid] == 1:
                ordered.append(revisions[bid])
            else:
                ordered.append("#")
            previous = position
        agg_num_findings = [
            *({"code": mcode} for mcode in manifest_errors),
            *all_num_findings,
        ]
        blocks_ok = bool(block_results) and all(br["status"].startswith("PASS") for br in block_results)
        overall_ok = (not manifest_errors) and blocks_ok and (not all_blocking_codes)
        if overall_ok and any(br["status"] == "PASS_WITH_WARNINGS" for br in block_results):
            overall_status = "PASS_WITH_WARNINGS"
        elif overall_ok:
            overall_status = "PASS"
        else:
            overall_status = "FAIL"

        return {
            "status": overall_status,
            "response_mode": "multi_block",
            "schema_errors": [],
            "manifest_errors": manifest_errors,
            "manifest_check": {
                "manifest_invalid": manifest_invalid,
                "source_sha_mismatch": source_sha_mismatch,
                "scope_mismatch": manifest_scope_mismatch,
                "missing_ids": missing_ids,
                "duplicate_ids": duplicate_ids,
                "stale_hash_ids": eff_stale_ids,
                "extra_ids": extra_ids,
                "frozen_block_touched": frozen_block_touched,
            },
            "block_results": block_results,
            "numeric_verification": {
                "status": "PASS" if (not manifest_errors and not all_num_findings) else (
                    "PASS_WITH_WARNINGS" if (not manifest_errors and all(br["numeric_verification"]["status"].startswith("PASS") for br in block_results)) else "FAIL"
                ),
                "mode": verification_mode,
                "findings": agg_num_findings,
            },
            "prose_findings": all_prose_findings,
            "blocking_prose_codes": all_blocking_codes,
            "diagnostic_prose_codes": all_diag_codes,
            "prose_diff": [br["prose_diff"] for br in block_results],
            "reader_review": reader_review("\n\n".join(ordered), unit="returned blocks in document order"),
        }

    # Single-block path (100% backward-compatible)
    revised_prose = reply_obj["revised_target_prose"]
    if verification_mode == "strict_preservation":
        if before_text is None:
            raise ValueError("strict_preservation requires existing target text")
        num_report = verify_strict_preservation(before_text, revised_prose)
    else:
        num_report = verify_curated_salience(
            after_text=revised_prose,
            source_texts=source_texts,
            before_text=before_text,
            declared_omitted_to_display=omitted_list,
            downstream_dependencies=envelope_meta.get("downstream_dependencies", []),
            cross_section_sync_alerts=sync_alerts,
            available_displays=eff_displays,
        )

    prose_findings, blocking_prose_codes, diagnostic_prose_codes, prose_diff = _evaluate_prose_for_unit(
        revised_prose=revised_prose,
        before_text=before_text,
        eff_label=eff_label,
        block_id=(envelope_meta.get("mutable_block_ids") or [None])[0] if len(envelope_meta.get("mutable_block_ids") or []) == 1 else None,
        state_obj=state_obj,
        state_path=state_path,
        envelope_meta=envelope_meta,
        manuscript_path=manuscript_path,
        target_role=target_role,
        artifact_id=artifact_id,
        verification_mode=verification_mode,
        mode=mode,
    )

    manifest_errors_single: list[str] = []
    if manifest_invalid:
        manifest_errors_single.append("MANIFEST_INVALID")
    if manifest_scope_mismatch:
        manifest_errors_single.append("MANIFEST_SCOPE_MISMATCH")
    if source_sha_mismatch:
        manifest_errors_single.append("MANIFEST_SOURCE_SHA_MISMATCH")
    if stale_hash_ids:
        manifest_errors_single.append("STALE_BLOCK_HASH")

    overall_ok = num_report["status"].startswith("PASS") and not blocking_prose_codes and not manifest_errors_single
    overall_status = num_report["status"] if overall_ok else "FAIL"

    out: dict[str, Any] = {
        "status": overall_status,
        "schema_errors": [],
        "numeric_verification": num_report,
        "prose_findings": prose_findings,
        "blocking_prose_codes": blocking_prose_codes,
        "diagnostic_prose_codes": diagnostic_prose_codes,
        "prose_diff": prose_diff,
        "reader_review": reader_review(revised_prose, unit="revised passage"),
    }
    if manifest_errors_single:
        out["manifest_errors"] = manifest_errors_single
        out["manifest_check"] = {
            "manifest_invalid": manifest_invalid,
            "source_sha_mismatch": source_sha_mismatch,
            "scope_mismatch": manifest_scope_mismatch,
            "stale_hash_ids": sorted(set(stale_hash_ids or [])),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manuscript", type=Path, required=True, help="Path to .docx, .tex, or .md manuscript")
    parser.add_argument("--target", default=None, help="Target section heading substring or block ID/range")
    parser.add_argument("--target-blocks", default=None, help="Comma-separated block IDs or selectors (e.g., 'P002,P004')")
    parser.add_argument("--frozen-blocks", default=None, help="Comma-separated frozen block IDs or selectors (read-only)")
    parser.add_argument(
        "--backend",
        choices=("agy", "codex", "claude", "command", "envelope-only"),
        default="envelope-only",
        help="Agent B execution backend",
    )
    parser.add_argument(
        "--preset",
        choices=("proofread", "revise", "multiblock"),
        default=None,
        help="Optional workflow preset setting default --mode and --verification-mode",
    )
    parser.add_argument("--mode", choices=("plan", "draft", "revise", "proofread", "review"), default=None)
    parser.add_argument(
        "--verification-mode",
        choices=("auto", "strict_preservation", "curated_salience"),
        default=None,
    )
    parser.add_argument("--task", default="Revise ONLY the authorized target unit using the architecture spine and two-stage evidence-salience contract.")
    parser.add_argument("--workdir", type=Path, required=True, help="Directory to store envelope, schema, and evidence_refs")
    parser.add_argument("--readers", default=None, help="Who the text is for, what they know and do not know (default: `audience` in --state)")
    parser.add_argument("--exemplar-profile", type=Path, default=None, help="Optional exemplar_style_profile.yml (default: `exemplar_style_profile` in --state)")
    parser.add_argument("--companion", type=Path, nargs="*", default=[], help="Optional companion CSV/TSV/SM files")
    parser.add_argument("--state", type=Path, default=None, help="Optional manuscript_state.json")
    parser.add_argument("--ledger", type=Path, default=None, help="Optional .writing/<stem>.ledger.json (read-only)")
    parser.add_argument("--artifact-id", default=None, help="Optional artifact ID in manuscript_state.json")
    parser.add_argument("--paper-dir", type=Path, default=None, help="Optional .paper/ directory (read-only)")
    parser.add_argument("--max-tokens", type=int, default=4500, help="Hard packet token ceiling (default: 4500)")
    parser.add_argument("--max-repairs", type=int, default=0, help="Optional max repair iterations (default: 0; zero unrequested auto-rewrites)")
    parser.add_argument("--outbound-guard", action="store_true", help="Scan full outbound envelope packet for email/PII/path leaks before dispatch")
    parser.add_argument("--model", default=None, help="Optional model name forwarded to agy/codex/claude")
    parser.add_argument("--resume", default=None, help="Optional session/conversation ID to resume")
    parser.add_argument("--agy-format", choices=("json", "stream-json"), default="stream-json")
    parser.add_argument("--timeout", type=int, default=180, help="Backend timeout in seconds")
    parser.add_argument("--no-sandbox", action="store_true", help="Disable read-only/sandbox flag on backend CLI")
    parser.add_argument("--cmd-template", default=None, help="Command template for --backend command")
    parser.add_argument("--verify-reply", type=Path, default=None, help="Verify an existing Agent B JSON reply (for envelope-only / native subagents)")
    parser.add_argument("--dry-run-command", action="store_true", help="Emit assembled envelope + CLI command without executing backend")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON receipt")
    args = parser.parse_args(argv)

    preset_defaults = {
        "proofread": ("proofread", "strict_preservation"),
        "revise": ("revise", "curated_salience"),
        "multiblock": ("revise", "curated_salience"),
    }
    if args.preset is not None:
        preset_mode, preset_vmode = preset_defaults[args.preset]
        if args.mode is None:
            args.mode = preset_mode
        if args.verification_mode is None:
            args.verification_mode = preset_vmode
    if args.mode is None:
        args.mode = "revise"
    if args.verification_mode is None:
        args.verification_mode = "auto"

    try:
        _validate_cli_identifiers(
            model=args.model,
            resume_id=args.resume,
            timeout_seconds=args.timeout,
            max_tokens=args.max_tokens,
        )
        if isinstance(args.max_repairs, bool) or args.max_repairs < 0:
            raise ValueError("--max-repairs must be >= 0")
        target_block_list = [s.strip() for s in args.target_blocks.split(",") if s.strip()] if args.target_blocks else None
        frozen_block_list = [s.strip() for s in args.frozen_blocks.split(",") if s.strip()] if args.frozen_blocks else None
        if args.target is None and not target_block_list:
            raise ValueError("Either --target or --target-blocks is required")
        if args.verify_reply is not None and not args.verify_reply.is_file():
            raise FileNotFoundError(f"--verify-reply file not found: {args.verify_reply}")
        workdir = args.workdir.resolve()
        workdir.mkdir(parents=True, exist_ok=True)

        blocks, spine = load_or_build_spine(
            args.manuscript,
            companion_paths=args.companion,
            state_path=args.state,
            paper_dir=args.paper_dir,
            cache_file=workdir / "spine_cache.json",
            ledger_path=args.ledger,
        )
        blocks_by_id = {b["id"]: b for b in blocks}
        is_multiblock_request = bool(target_block_list)
        eff_target_label = args.target if args.target is not None else ",".join(target_block_list or [])

        if target_block_list:
            target_indices = resolve_block_selectors(blocks, target_block_list)
        else:
            target_indices = locate_target_blocks(blocks, str(args.target))
        frozen_indices_set = set(resolve_block_selectors(blocks, frozen_block_list)) if frozen_block_list else set()
        mutable_indices = [i for i in target_indices if i not in frozen_indices_set]

        non_heading_blocks = [blocks[i] for i in mutable_indices if not blocks[i]["is_heading"]]
        prose_blocks = [b for b in non_heading_blocks if b.get("kind") != "table"]
        embedded_table_texts = [
            (f"{b['caption']}\n{b['text']}" if b.get("caption") else b["text"])
            for b in [blocks[i] for i in target_indices if not blocks[i]["is_heading"]]
            if b.get("kind") == "table"
        ]
        eff_target_blocks = (
            [blocks[i] for i in mutable_indices]
            if is_multiblock_request
            else (prose_blocks if prose_blocks else non_heading_blocks)
        )
        before_text = "\n\n".join(b["text"] for b in eff_target_blocks) if args.mode in {"revise", "proofread", "review"} else None

        active_schema = MULTI_BLOCK_RESPONSE_SCHEMA if is_multiblock_request else DELEGATE_RESPONSE_SCHEMA
        if is_multiblock_request:
            schema_instruction = (
                args.task.strip()
                + "\nReturn ONLY valid JSON matching the attached 4-key Multi-Block Dual-Channel Schema: "
                "{revised_blocks: [{block_id, revised_prose}], declared_omitted_to_display, cross_section_sync_alerts, unverified_context_locks}. "
                "Include ONLY [MUTABLE] block_ids; do NOT include or modify [FROZEN — DO NOT MODIFY] blocks."
            )
        else:
            schema_instruction = (
                args.task.strip()
                + "\nReturn ONLY valid JSON matching the attached 4-key Dual-Channel Schema: "
                "{revised_target_prose, declared_omitted_to_display, cross_section_sync_alerts, unverified_context_locks}."
            )
        readers = readers_line(args.readers, args.state)
        onboard_line = onboarding_reminder_line(args.readers, args.state)
        eff_exemplar_profile = args.exemplar_profile
        saved_ex_path = (
            str(args.exemplar_profile.expanduser().absolute())
            if args.exemplar_profile is not None
            else None
        )
        if args.verify_reply is not None:
            try:
                recorded = json.loads((workdir / "pass_manifest.json").read_text(encoding="utf-8"))
                if isinstance(recorded, dict):
                    if not (args.readers or "").strip():
                        # A reply is checked against the readers it was written for.
                        readers = recorded.get("readers")
                        onboard_line = recorded.get("onboarding_reminder")
                    if eff_exemplar_profile is None:
                        recorded_ex = recorded.get("exemplar_profile_path")
                        if isinstance(recorded_ex, str) and recorded_ex.strip():
                            eff_exemplar_profile = Path(recorded_ex)
            except (OSError, json.JSONDecodeError):
                pass
        ex_style, ex_sha = exemplar_style_line(eff_exemplar_profile, args.state)
        envelope_text, env_meta = build_scoped_context_envelope(
            blocks,
            spine,
            target_locator=args.target,
            task_instruction=schema_instruction,
            mode=args.mode,
            max_tokens=args.max_tokens,
            target_blocks=target_block_list,
            frozen_blocks=frozen_block_list,
            readers=readers,
            exemplar_style=ex_style,
            exemplar_profile_sha256=ex_sha,
            onboarding_reminder=onboard_line,
        )
        if not env_meta["within_budget"]:
            print(
                json.dumps(
                    {
                        "status": "PACKET_BUDGET_EXCEEDED",
                        "task_packet_tokens": env_meta["est_tokens"],
                        "max_tokens": args.max_tokens,
                    },
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 2

        if args.outbound_guard and args.verify_reply is None:
            pii_hits = scan_outbound_pii(envelope_text)
            if pii_hits:
                cats = sorted({h["category"] for h in pii_hits})
                raise BackendExecutionError(
                    "OUTBOUND_PII_DETECTED",
                    f"Outbound guard blocked dispatch: detected {len(pii_hits)} PII/path hit(s) across categories {cats}",
                    exit_code=2,
                )

        spine_file = workdir / "spine.json"
        envelope_file = workdir / "context_envelope.txt"
        schema_file = workdir / "delegate_response_schema.json"
        manifest_file = workdir / "pass_manifest.json"
        raw_reply_file = workdir / "backend_raw_reply.json"

        prior_manifest: dict[str, Any] | None = None
        stale_hash_ids: list[str] = []
        source_sha_mismatch = False
        manifest_scope_mismatch = False
        manifest_invalid = False
        expected_response_mode = "multi_block" if is_multiblock_request else "single_block"
        current_block_pairs = [
            (m.get("block_id"), m.get("mode"))
            for m in (env_meta.get("block_manifest") or [])
            if isinstance(m, dict)
        ]
        if args.verify_reply is not None and manifest_file.is_file():
            try:
                loaded_m = json.loads(manifest_file.read_text(encoding="utf-8"))
                if isinstance(loaded_m, dict) and isinstance(loaded_m.get("blocks"), list):
                    prior_manifest = loaded_m
                    source_sha_mismatch = prior_manifest.get("source_sha256") != spine["source_sha256"]
                    prior_pairs = [
                        (m.get("block_id"), m.get("mode"))
                        for m in prior_manifest["blocks"]
                        if isinstance(m, dict)
                    ]
                    manifest_scope_mismatch = (
                        prior_manifest.get("target_locator") != eff_target_label
                        or prior_manifest.get("response_mode") != expected_response_mode
                        or prior_pairs != current_block_pairs
                    )
                    for m_entry in prior_manifest["blocks"]:
                        if not isinstance(m_entry, dict):
                            continue
                        bid = m_entry.get("block_id")
                        if not isinstance(bid, str):
                            continue
                        cur_b = blocks_by_id.get(bid)
                        if cur_b is None or compute_block_sha256(cur_b["text"]) != m_entry.get("before_sha256"):
                            stale_hash_ids.append(bid)
                    if (
                        not source_sha_mismatch
                        and not stale_hash_ids
                        and prior_manifest.get("envelope_inputs_sha256") != env_meta.get("envelope_inputs_sha256")
                    ):
                        manifest_scope_mismatch = True
                else:
                    manifest_invalid = True
            except (OSError, json.JSONDecodeError):
                prior_manifest = None
                manifest_invalid = True

        spine_file.write_text(json.dumps({"meta": env_meta, "spine": spine}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        envelope_file.write_text(envelope_text, encoding="utf-8")
        schema_file.write_text(json.dumps(active_schema, indent=2) + "\n", encoding="utf-8")

        if prior_manifest is not None:
            active_manifest = prior_manifest
        elif manifest_invalid:
            active_manifest = None
        else:
            active_manifest = {
                "schema": "pass_manifest.v1",
                "source_sha256": spine["source_sha256"],
                "envelope_sha256": _sha256_file(envelope_file),
                "envelope_inputs_sha256": env_meta.get("envelope_inputs_sha256"),
                "target_locator": eff_target_label,
                "response_mode": expected_response_mode,
                "readers": env_meta.get("readers"),
                "onboarding_reminder": env_meta.get("onboarding_reminder"),
                "exemplar_style": env_meta.get("exemplar_style"),
                "exemplar_profile_path": saved_ex_path,
                "exemplar_profile_sha256": env_meta.get("exemplar_profile_sha256"),
                "blocks": env_meta.get("block_manifest", []),
            }
            manifest_file.write_text(json.dumps(active_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        evidence_refs: dict[str, dict[str, str]] = {
            "spine": {"path": str(spine_file), "sha256": _sha256_file(spine_file)},
            "envelope": {"path": str(envelope_file), "sha256": _sha256_file(envelope_file)},
            "schema": {"path": str(schema_file), "sha256": _sha256_file(schema_file)},
            "pass_manifest": {"path": str(manifest_file), "sha256": _sha256_file(manifest_file)},
        }

        eff_vmode = (
            ("strict_preservation" if args.mode == "proofread" else "curated_salience")
            if args.verification_mode == "auto"
            else args.verification_mode
        )
        requested_model: str | None = args.model
        observed_model = "unobservable"

        # Envelope-only preparation step (for native host subagents)
        if args.backend == "envelope-only" and args.verify_reply is None:
            summary = build_compact_receipt_summary(
                status="ENVELOPE_READY",
                target_locator=eff_target_label,
                backend="envelope-only",
                packet_tokens=env_meta["est_tokens"],
                prose_words=0,
                omitted_count=0,
                sync_alert_count=0,
                finding_codes=[],
                workdir=workdir,
            )
            receipt = {
                "status": "ENVELOPE_READY",
                "backend": "envelope-only",
                "verification_mode": eff_vmode,
                "requested_model": requested_model,
                "observed_model": observed_model,
                "max_repairs": args.max_repairs,
                "repairs_attempted": 0,
                "task_packet_tokens": env_meta["est_tokens"],
                "summary_words": _word_count(summary),
                "summary": summary,
                "evidence_refs": evidence_refs,
            }
            (workdir / "pass_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(receipt, ensure_ascii=False, indent=2) if args.as_json else summary)
            return 0

        if args.verify_reply is not None:
            reply_obj = json.loads(args.verify_reply.read_text(encoding="utf-8"))
            evidence_refs["verified_reply_input"] = {
                "path": str(args.verify_reply.resolve()),
                "sha256": _sha256_file(args.verify_reply.resolve()),
            }
        else:
            cmd, pipe_stdin = assemble_backend_command(
                backend=args.backend,
                prompt_file=envelope_file,
                schema_file=schema_file,
                raw_output_file=raw_reply_file,
                spine_file=spine_file,
                model=args.model,
                resume_id=args.resume,
                agy_format=args.agy_format,
                timeout_seconds=args.timeout,
                sandbox=not args.no_sandbox,
                cmd_template=args.cmd_template,
            )
            if args.dry_run_command:
                dry = {
                    "status": "DRY_RUN",
                    "backend": args.backend,
                    "requested_model": requested_model,
                    "observed_model": observed_model,
                    "command": cmd,
                    "pipe_stdin": pipe_stdin,
                    "task_packet_tokens": env_meta["est_tokens"],
                    "evidence_refs": evidence_refs,
                }
                print(json.dumps(dry, ensure_ascii=False, indent=2))
                return 0

            raw_reply_file.unlink(missing_ok=True)
            exec_cmd = _prepare_windows_safe_exec_cmd(cmd)
            isolated_cwd = workdir / "empty_delegate_cwd"
            isolated_cwd.mkdir(parents=True, exist_ok=True)
            try:
                proc = subprocess.run(
                    exec_cmd,
                    input=envelope_text if pipe_stdin else None,
                    cwd=isolated_cwd,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    capture_output=True,
                    timeout=args.timeout + 15,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise BackendExecutionError(
                    "SUBPROCESS_WALL_TIMEOUT",
                    f"{args.backend} exceeded wall timeout of {args.timeout + 15}s",
                    exit_code=124,
                ) from exc

            (workdir / "backend_stdout.log").write_text(proc.stdout or "", encoding="utf-8")
            (workdir / "backend_stderr.log").write_text(proc.stderr or "", encoding="utf-8")
            observed_model = extract_observed_model(proc.stdout or "")
            reply_obj = parse_backend_output(
                backend=args.backend,
                returncode=proc.returncode,
                stdout_text=proc.stdout or "",
                stderr_text=proc.stderr or "",
                raw_output_file=raw_reply_file,
            )
            parsed_reply_path = workdir / "parsed_delegate_reply.json"
            parsed_reply_path.write_text(json.dumps(reply_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            evidence_refs["parsed_reply"] = {
                "path": str(parsed_reply_path),
                "sha256": _sha256_file(parsed_reply_path),
            }

        eval_report = evaluate_delegate_reply(
            reply_obj=reply_obj,
            before_text=before_text,
            spine=spine,
            envelope_meta=env_meta,
            envelope_text=envelope_text,
            companion_paths=args.companion,
            state_path=args.state,
            verification_mode=eff_vmode,
            mode=args.mode,
            extra_source_texts=embedded_table_texts,
            manuscript_path=args.manuscript,
            artifact_id=args.artifact_id,
            expected_schema="multi_block" if is_multiblock_request else "auto",
            blocks_by_id=blocks_by_id,
            manifest_obj=active_manifest,
            stale_hash_ids=stale_hash_ids,
            source_sha_mismatch=source_sha_mismatch,
            manifest_scope_mismatch=manifest_scope_mismatch,
            manifest_invalid=manifest_invalid,
        )
        returned = [(before_text, reply_obj.get("revised_target_prose"))] if isinstance(reply_obj, dict) else []
        if isinstance(reply_obj, dict) and isinstance(reply_obj.get("revised_blocks"), list):
            returned = [((blocks_by_id or {}).get(rb.get("block_id"), {}).get("text"), rb.get("revised_prose"))
                        for rb in reply_obj["revised_blocks"] if isinstance(rb, dict)]
        strength = _claim_strength_changes([(b, a) for b, a in returned if isinstance(a, str)])
        if strength:
            eval_report["claim_strength_changes"] = strength
            if eval_report["status"] == "PASS":
                eval_report["status"] = "PASS_WITH_WARNINGS"

        verification_file = workdir / "verification_report.json"
        verification_file.write_text(json.dumps(eval_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        evidence_refs["verification_report"] = {
            "path": str(verification_file),
            "sha256": _sha256_file(verification_file),
        }

        raw_prose = reply_obj.get("revised_target_prose") if isinstance(reply_obj, dict) else None
        raw_rblocks = reply_obj.get("revised_blocks") if isinstance(reply_obj, dict) else None
        raw_om = reply_obj.get("declared_omitted_to_display") if isinstance(reply_obj, dict) else None
        raw_sync = reply_obj.get("cross_section_sync_alerts") if isinstance(reply_obj, dict) else None

        if isinstance(raw_prose, str):
            prose_text = raw_prose
        elif isinstance(raw_rblocks, list):
            prose_parts = [
                f"### [{rb.get('block_id', '?')}]\n{str(rb.get('revised_prose', '')).strip()}"
                for rb in raw_rblocks
                if isinstance(rb, dict) and isinstance(rb.get("revised_prose"), str) and rb["revised_prose"].strip()
            ]
            prose_text = "\n\n".join(prose_parts)
        else:
            prose_text = ""
        omitted_items = raw_om if isinstance(raw_om, list) else []
        sync_items = raw_sync if isinstance(raw_sync, list) else []

        def _build_preview_lines(header_prefix: list[str] | None = None) -> list[str]:
            lines_out: list[str] = list(header_prefix or [])
            if prose_text:
                lines_out.extend([prose_text.strip(), ""])
            if omitted_items:
                unverified_pairs = {
                    (str(f.get("value_or_entity", "")), str(f.get("display_ref", "")))
                    for f in ((eval_report.get("numeric_verification") or {}).get("findings") or [])
                    if f.get("code") == "UNVERIFIED_OMISSION_DESTINATION"
                }
                lines_out.append("## Display-Omission Reconciliation Ledger")
                for om in omitted_items:
                    if isinstance(om, dict):
                        pair = (str(om.get("value_or_entity", "")).strip(), str(om.get("display_ref", "")).strip())
                        tag = " [UNVERIFIED_OMISSION_DESTINATION]" if pair in unverified_pairs else ""
                        lines_out.append(f"- `{om.get('value_or_entity')}` -> {om.get('display_ref')} ({om.get('rationale_tier')}){tag}")
                lines_out.append("")
            if sync_items or (eval_report.get("numeric_verification") or {}).get("class_b_downstream_sync_checklist"):
                lines_out.append("## Downstream Section Sync Checklist (Class A/B)")
                for sa in sync_items:
                    if isinstance(sa, dict):
                        lines_out.append(f"- **[{sa.get('severity_class')}] {sa.get('affected_section')}**: {sa.get('issue')}")
                for cb in (eval_report.get("numeric_verification") or {}).get("class_b_downstream_sync_checklist", []):
                    locs = ", ".join(
                        f"{loc.get('block_id')} ({loc.get('section_heading')})"
                        for loc in cb.get("downstream_locations", [])
                    )
                    lines_out.append(f"- **[CLASS_B_SYNC_REQUIRED] `{cb.get('pruned_item')}`**: referenced in {locs}")
                lines_out.append("")
            return lines_out

        finding_codes: list[str] = []
        if eval_report["schema_errors"]:
            finding_codes.append("SCHEMA_INVALID")
        num_ver = eval_report.get("numeric_verification") or {}
        finding_codes.extend(f["code"] for f in num_ver.get("findings", []))
        finding_codes.extend(eval_report.get("blocking_prose_codes", []))
        finding_codes.extend(f["code"] for f in eval_report.get("claim_strength_changes", []))

        preview_md = workdir / "revised_target_preview.md"
        rejected_md = workdir / "rejected_candidate_preview.md"
        if eval_report["status"].startswith("PASS") and not eval_report["schema_errors"] and prose_text:
            preview_md.write_text("\n".join(_build_preview_lines()), encoding="utf-8")
            rejected_md.unlink(missing_ok=True)
            evidence_refs["revised_preview_md"] = {
                "path": str(preview_md),
                "sha256": _sha256_file(preview_md),
            }
        else:
            preview_md.unlink(missing_ok=True)
            rej_header = [
                f"# Rejected Candidate Preview ({eval_report['status']})",
                f"- Finding codes: {', '.join(finding_codes) if finding_codes else 'none'}",
                "",
            ]
            if eval_report["schema_errors"]:
                rej_header.append("## Schema Errors")
                rej_header.extend(f"- {err}" for err in eval_report["schema_errors"])
                rej_header.append("")
            rejected_md.write_text("\n".join(_build_preview_lines(rej_header)), encoding="utf-8")
            evidence_refs["rejected_preview_md"] = {
                "path": str(rejected_md),
                "sha256": _sha256_file(rejected_md),
            }

        summary = build_compact_receipt_summary(
            status=eval_report["status"],
            target_locator=eff_target_label,
            backend=args.backend,
            packet_tokens=env_meta["est_tokens"],
            prose_words=_word_count(prose_text),
            omitted_count=len(omitted_items),
            sync_alert_count=len(sync_items),
            finding_codes=finding_codes,
            workdir=workdir,
        )
        receipt = {
            "status": eval_report["status"],
            "reader_review": eval_report.get("reader_review"),
            "backend": args.backend,
            "verification_mode": eff_vmode,
            "requested_model": requested_model,
            "observed_model": observed_model,
            "max_repairs": args.max_repairs,
            "repairs_attempted": 0,
            "task_packet_tokens": env_meta["est_tokens"],
            "summary_words": _word_count(summary),
            "summary": summary,
            "evidence_refs": evidence_refs,
        }
        receipt_file = workdir / "pass_receipt.json"
        receipt_file.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        print(json.dumps(receipt, ensure_ascii=False, indent=2) if args.as_json else summary)
        return 0 if eval_report["status"].startswith("PASS") else 1

    except BackendExecutionError as exc:
        err_payload = {"status": exc.code, "error": str(exc)}
        print(json.dumps(err_payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return exc.exit_code
    except (OSError, ValueError, TypeError, BadZipFile, ET.ParseError, KeyError) as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
