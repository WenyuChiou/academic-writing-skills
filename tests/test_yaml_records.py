"""Regression tests for multi-list YAML loading in build_context_envelope.py."""

import builtins
import importlib.util
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "skills" / "academic-writing-skills" / "scripts" / "build_context_envelope.py"

SPEC = importlib.util.spec_from_file_location("build_context_envelope_test_mod", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
bce = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bce)


def _block_yaml_import(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force _load_simple_yaml_records onto its stdlib fallback parser."""
    monkeypatch.setitem(sys.modules, "yaml", None)
    real_import = builtins.__import__

    def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "yaml" or name.startswith("yaml."):
            raise ImportError("blocked for fallback parity test")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", guarded_import)


def _configure_yaml_mode(monkeypatch: pytest.MonkeyPatch, block_yaml: bool) -> None:
    """Either block yaml import for fallback parity or require PyYAML to be installed."""
    if block_yaml:
        _block_yaml_import(monkeypatch)
    else:
        pytest.importorskip("yaml")


@pytest.mark.parametrize("block_yaml", [False, True], ids=["pyyaml", "stdlib_fallback"])
def test_load_simple_yaml_records_empty_figures_populated_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, block_yaml: bool
) -> None:
    _configure_yaml_mode(monkeypatch, block_yaml)
    yml = tmp_path / "figures.yml"
    yml.write_text(
        "figures: []\n"
        "tables:\n"
        "  - id: T1\n"
        '    caption: "Subgroup sensitivity summary"\n'
        '    key_numbers: "Elevations -4.2%, Insurance +8.1%"\n',
        encoding="utf-8",
    )
    records = bce._load_simple_yaml_records(yml)
    assert records == [
        {
            "id": "T1",
            "caption": "Subgroup sensitivity summary",
            "key_numbers": "Elevations -4.2%, Insurance +8.1%",
        }
    ]


@pytest.mark.parametrize("block_yaml", [False, True], ids=["pyyaml", "stdlib_fallback"])
def test_load_simple_yaml_records_populated_figures_and_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, block_yaml: bool
) -> None:
    _configure_yaml_mode(monkeypatch, block_yaml)
    yml = tmp_path / "figures.yml"
    yml.write_text(
        "figures:\n"
        "  - id: F1\n"
        '    caption: "Main adoption trajectory"\n'
        '    key_numbers: "peak 18.4%"\n'
        "tables:\n"
        "  - id: T1\n"
        '    caption: "Regression coefficients"\n'
        '    key_numbers: "beta = -0.42"\n',
        encoding="utf-8",
    )
    records = bce._load_simple_yaml_records(yml)
    assert records == [
        {
            "id": "F1",
            "caption": "Main adoption trajectory",
            "key_numbers": "peak 18.4%",
        },
        {
            "id": "T1",
            "caption": "Regression coefficients",
            "key_numbers": "beta = -0.42",
        },
    ]


@pytest.mark.parametrize("block_yaml", [False, True], ids=["pyyaml", "stdlib_fallback"])
def test_load_simple_yaml_records_all_empty_lists_returns_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, block_yaml: bool
) -> None:
    _configure_yaml_mode(monkeypatch, block_yaml)
    yml = tmp_path / "figures.yml"
    yml.write_text("figures: []\ntables: []\n", encoding="utf-8")
    assert bce._load_simple_yaml_records(yml) == []


def test_load_simple_yaml_records_single_flat_dict_without_lists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    yml = tmp_path / "single.yml"
    yml.write_text('id: F9\ncaption: "Standalone figure"\n', encoding="utf-8")
    pytest.importorskip("yaml")
    assert bce._load_simple_yaml_records(yml) == [{"id": "F9", "caption": "Standalone figure"}]

    # The stdlib fallback only parses `- key: value` list items, so flat dicts return [].
    _block_yaml_import(monkeypatch)
    assert bce._load_simple_yaml_records(yml) == []


@pytest.mark.parametrize("block_yaml", [False, True], ids=["pyyaml", "stdlib_fallback"])
@pytest.mark.parametrize(
    ("yaml_text", "expected_entries"),
    [
        (
            "figures: []\ntables:\n  - id: T1\n    key_numbers: \"Elevations -4.2%\"\n",
            ["[T1] Elevations -4.2%"],
        ),
        (
            "figures:\n  - id: F1\n    caption: \"Main trend\"\ntables:\n  - id: T1\n    key_numbers: \"beta = -0.42\"\n",
            ["[F1] Main trend", "[T1] beta = -0.42"],
        ),
        (
            "figures: []\ntables: []\n",
            [],
        ),
    ],
)
def test_build_context_envelope_fuses_figures_and_tables_yaml(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    block_yaml: bool,
    yaml_text: str,
    expected_entries: list[str],
) -> None:
    _configure_yaml_mode(monkeypatch, block_yaml)
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text(
        "# Study Title\n\n"
        "## Abstract\n\nSummary text.\n\n"
        "## 1. Introduction\n\nPrior work leaves open subgroup contrasts. RQ1: How do rates shift?\n\n"
        "## 2. Methods\n\nBootstrap uses 2,000 resamples.\n\n"
        "## 3. Results\n\n### 3.1 Subgroup Results\n\nTable 1 reports -4.2% shift.\n",
        encoding="utf-8",
    )
    paper_dir = tmp_path / ".paper"
    paper_dir.mkdir()
    (paper_dir / "figures.yml").write_text(yaml_text, encoding="utf-8")

    blocks, spine = bce.load_or_build_spine(manuscript, paper_dir=paper_dir)
    assert spine["external_memory"]["paper_figures"] == expected_entries

    envelope, meta = bce.build_scoped_context_envelope(blocks, spine, target_locator="3.1")
    assert meta["within_budget"] is True
    for entry in expected_entries:
        assert entry in envelope
