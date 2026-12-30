"""Fictional controls for nonblocking, localized reader checks."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/academic-writing-skills/scripts"
sys.path.insert(0, str(SCRIPTS))
from audit_reader_flow import reader_review  # noqa: E402


def cues(*paragraphs):
    return [(s["code"], s["paragraphs"])
            for s in reader_review("\n\n".join(paragraphs))["signals"]
            if s["code"] in {"FLOW008", "FLOW009", "FLOW010"}]


@pytest.mark.parametrize("paragraphs", [
    ["To map paths, we counted signs.", "To locate bends, we used a compass.",
     "To find bridges, we followed the river."],
    ["為了記錄路線，我們標出路標。", "為了辨認彎道，我們使用羅盤。", "為了找橋，我們沿河走。"],
    ["为了记录路线，我们标出路标。", "为了辨认弯道，我们使用罗盘。", "为了找桥，我们沿河走。"],
])
def test_purpose_family_collapses_one_run(paragraphs):
    assert cues(*paragraphs) == [("FLOW008", [1, 3])]
    assert not cues(*paragraphs[:2])


def test_openings_keep_locations_and_real_boundaries():
    first = "To compare rent, we sampled apartments."
    last = "To compare deposits, we interviewed tenants."
    assert cues(first, "Fig. 2. Costs", "Bars show monthly rent.", "3.2 Deposits", last) == [
        ("FLOW008", [1, 5])]
    for boundary in ("# Discussion", "4. Discussion", "RQ1. What changed?",
                     "Tenants reported their costs.", "~~~\ntext\n~~~"):
        assert not cues(first, boundary, last)
    assert not cues("To the east, we found gravel.", "To the west, we found sand.")
    assert not cues("We measured rent.", "We measured deposits.", "We measured costs.")


@pytest.mark.parametrize("paragraphs", [
    ["We therefore measured rain.", "Variable rates therefore required hourly readings."],
    ["Rain fell. We therefore waited. We therefore missed the bus."],
    ["因此我們記下時間。", "因此我們決定延後。"],
    ["因此我们记下时间。", "因此我们决定延后。"],
])
def test_local_inference_repetition(paragraphs):
    assert cues(*paragraphs) == [("FLOW009", [1, len(paragraphs)])]
    assert not cues(paragraphs[0].split(" We therefore missed")[0], "# Discussion",
                    "We therefore stayed.")


@pytest.mark.parametrize("text", [
    "The dots show only median rent. The dots show that mean rent rose.",
    "The bars show only the median wait. The bars indicate that the average wait fell.",
    "圓點只標示租金中位數。從圓點可見平均租金上升。",
    "圆点只标示租金中位数。从圆点可见平均租金上升。",
])
def test_statistic_switch_in_text(text):
    assert cues(text) == [("FLOW010", [1, 1])]


@pytest.mark.parametrize("followup", [
    "The dots do not show the mean.", "The bars show mean rent.",
    "A separate table reports mean rent.", "The dots show a higher median.",
    "The dots show the median, not the mean.", "The dots show a meaningful change.",
])
def test_statistic_switch_controls(followup):
    assert not cues("The dots show only median rent. " + followup)
    assert not cues("The dots show the median and the mean. The dots show mean rent.")
    assert not cues("圓點只標示租金中位數。另一張表列出平均租金上升。")


def test_reader_findings_never_block_or_claim_review(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_text("To check speed, we timed each cart.\n\nTo check safety, we inspected the brakes.",
                    encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPTS / "manuscript_check.py"), str(file), "--json"],
                            text=True, capture_output=True, encoding="utf-8", timeout=25, check=True)
    report = json.loads(result.stdout)
    review = report["reader_review"]
    assert report["blocking_count"] == 0
    assert review["status"] == "CHECK_LOCATIONS"
    assert review["signals"][0]["code"] == "FLOW008"
    assert set(review["coverage"].values()) == {"not_recorded"}


def test_prose_window_ignores_equations_but_resets_at_sections():
    one = "We therefore timed a run. To measure fatigue, we used a survey."
    two = "To record errors, we filmed the trials."
    three = "It took an hour. To describe timing, we computed the range."
    four = "We therefore collected more data. To estimate speed, we recorded distance."
    assert cues(one, "x = 2y", two, three, four) == [
        ("FLOW008", [1, 4]), ("FLOW009", [1, 5])]
    assert not cues(one, two, "# New study", three, four)
    assert not cues(one, "It rained.", "We waited.", "Hours passed.", four)


def test_temporal_lead_and_distinct_panels_are_not_the_same_comparison():
    assert not cues("To date, we have counted ten birds.", "To date, we have seen four nests.")
    assert not cues("The dots show only median rent in panel A. The dots show mean rent in panel B.")
    assert not cues("圓點只標示租金中位數（圖 A）。從圓點可見平均租金上升（圖 B）。")
    assert cues("The dots show only median rent in panel A. The dots show mean rent in panel A.")
    assert cues("To date the pottery, we sampled clay.", "To date the kiln, we sampled ash.")


@pytest.mark.parametrize("first, second", [
    ("Figure 1(a)", "Figure 1(b)"),
    ("the left panel", "the right panel"),
    ("the upper panel", "the lower panel"),
    ("the left panel (a)", "the left panel (b)"),
])
def test_distinct_subfigures_and_directional_panels(first, second):
    start = f"The dots show only median rent in {first}. The dots show mean rent in "
    assert not cues(start + second + ".")
    assert cues(start + first + ".") == [("FLOW010", [1, 1])]


def test_localized_panel_labels_and_equivalent_subfigure_labels():
    assert not cues("圓點只標示租金中位數（左圖）。從圓點可見平均租金上升（右圖）。")
    assert not cues("圆点只标示租金中位数（图 2（a））。从圆点可见平均租金上升（图 2（b））。")
    assert cues("The dots show only median rent in Figure 1(a). The dots show mean rent in Figure 1a.")


@pytest.mark.parametrize("first, caption, last", [
    ("為了記錄路線，我們繪製地圖。", "圖 1：路線示意", "為了記錄路標，我們拍攝照片。"),
    ("为了记录路线，我们绘制地图。", "图 1：路线示意", "为了记录路标，我们拍摄照片。"),
    ("为了记录路线，我们绘制地图。", "表 S1. 线路", "为了记录路标，我们拍摄照片。"),
])
def test_numbered_chinese_caption_preserves_opening_comparison(first, caption, last):
    for label in (caption, "Figure 1：路線示意", "圖 1.2：路線示意", "图 1.2. 路线示意"):
        assert cues(first, label, last) == [("FLOW008", [1, 3])]
    assert not cues(first, "圖 1 顯示海拔變化。", last)
    assert not cues(first, "圖 1、圖 2 顯示海拔變化。", last)
    assert not cues(first, "图 1.2 显示海拔变化。", last)


@pytest.mark.parametrize("first, last", [
    ("We measured rents. The dots show only median rent.", "The dots show mean rent. Rents fell."),
    ("圓點只標示租金中位數。", "從圓點可見平均租金上升。"),
    ("圆点只标示租金中位数。", "从圆点可见平均租金上升。"),
])
def test_statistic_switch_across_adjacent_paragraphs(first, last):
    assert cues(first, last) == [("FLOW010", [1, 2])]
    for interruption in ("# Results", "2.1 Results", "Figure 1. Rents", "圖 1：租金",
                         "x = 2y", "Rents rose.", "| City | Rent |", "RQ1. How much?"):
        assert not cues(first, interruption, last)
