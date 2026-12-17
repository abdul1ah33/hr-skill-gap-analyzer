import csv
from pathlib import Path

import pytest

from app.soft_skills.constructs import LEVEL_ELEMENT_IDS
from app.soft_skills.required_levels import (
    build_onet_levels,
    load_onet_levels,
    match_occupation,
    required_levels_for_occupation,
    shortlist_occupations,
    tier_for,
)

pytestmark = pytest.mark.unit

CUTS = [2.0, 3.0]


def table_with(levels: dict[str, float], title="Human Resources Specialists", soc="13-1071.00") -> dict:
    return {
        "attribution": "test",
        "cut_points": {eid: CUTS for eid in LEVEL_ELEMENT_IDS},
        "occupations": {
            soc: {"title": title, "levels": levels},
            "53-7021.00": {"title": "Crane and Tower Operators", "levels": {}},
            "15-1252.00": {"title": "Software Developers", "levels": {}},
        },
    }


def all_at(value: float) -> dict[str, float]:
    return {eid: value for eid in LEVEL_ELEMENT_IDS}


def test_mid_rank_cut_points_place_tied_blocks_by_their_middle():
    from app.soft_skills.required_levels import tertile_cut_points
    # 1.0 x2, 2.0 x5, 3.0 x2: the 2.0 block spans ranks 2/9-7/9, its middle (4.5/9) is the middle third
    assert tertile_cut_points([1.0] * 2 + [2.0] * 5 + [3.0] * 2) == [1.0, 2.0]


def test_tier_cut_points_ties_go_lower():
    assert tier_for(2.0, CUTS) == "Beginner"
    assert tier_for(2.01, CUTS) == "Intermediate"
    assert tier_for(3.0, CUTS) == "Intermediate"
    assert tier_for(3.01, CUTS) == "Advanced"


def test_single_anchor_construct():
    levels = required_levels_for_occupation("13-1071.00", table_with(all_at(3.5)))
    assert levels["collaboration"].level == "Advanced"
    assert levels["collaboration"].source == "onet"
    assert levels["collaboration"].element_levels == {"1.D.2.d": 3.5, "2.B.1.b": 3.5}


def test_multi_anchor_mean_rounds_half_up():
    lv = all_at(2.5)
    lv["2.A.1.b"], lv["2.B.1.a"] = 1.0, 3.5          # Beginner + Advanced -> Intermediate
    lv["2.B.1.d"], lv["2.B.1.c"] = 2.5, 3.5          # Intermediate + Advanced -> Advanced (2.5 rounds up)
    levels = required_levels_for_occupation("13-1071.00", table_with(lv))
    assert levels["listening_perceptiveness"].level == "Intermediate"
    assert levels["conflict_negotiation"].level == "Advanced"


def test_work_styles_give_integrity_and_composure_their_own_level():
    lv = all_at(1.0)
    lv["1.D.3.d"] = 3.5                                   # Integrity WI high -> Advanced
    lv["1.D.4.a"], lv["1.D.4.b"], lv["1.D.1.f"] = 3.5, 3.5, 1.0  # 2 Advanced + 1 Beginner -> mean 2.33 -> Intermediate
    levels = required_levels_for_occupation("13-1071.00", table_with(lv))
    assert levels["integrity"].source == "onet"
    assert levels["integrity"].level == "Advanced"
    assert levels["composure_adaptability"].level == "Intermediate"
    assert "1.D.3.d WI 3.5" in levels["integrity"].rule


def test_proxy_when_occupation_has_no_work_styles_ratings():
    lv = {eid: v for eid, v in all_at(1.0).items() if not eid.startswith("1.D.")}
    lv["2.B.1.b"] = lv["2.B.5.a"] = 3.5                   # collaboration, dependability Advanced
    lv["2.B.2.i"] = lv["2.B.4.e"] = lv["2.A.2.a"] = 3.5   # problem solving Advanced; LSP, CNG Beginner
    levels = required_levels_for_occupation("13-1071.00", table_with(lv))
    for proxy in ("integrity", "composure_adaptability", "initiative_leadership"):
        assert levels[proxy].source == "onet_proxy"
        assert levels[proxy].level == "Advanced"          # median of 3 Advanced + 2 Beginner
    assert len(levels) == 8


def test_junior_shifts_down_with_floor():
    table = table_with(all_at(3.5))
    junior = required_levels_for_occupation("13-1071.00", table, seniority="Junior")
    assert junior["collaboration"].level == "Intermediate"
    assert "junior" in junior["collaboration"].rule.lower()
    low = required_levels_for_occupation("13-1071.00", table_with(all_at(1.0)), seniority="Entry level trainee")
    assert low["collaboration"].level == "Beginner"
    senior = required_levels_for_occupation("13-1071.00", table, seniority="Senior")
    assert senior["collaboration"].level == "Advanced"


def test_suppressed_element_is_ignored():
    lv = all_at(3.5)
    del lv["2.B.4.e"]
    levels = required_levels_for_occupation("13-1071.00", table_with(lv))
    assert "2.B.4.e" not in levels["problem_solving_judgment"].element_levels
    assert levels["problem_solving_judgment"].level == "Advanced"


def test_shortlist_and_fuzzy_match():
    table = table_with(all_at(3.0))
    assert shortlist_occupations("Human Resources Specialist", table)[0][0] == "13-1071.00"
    match = match_occupation("Software Developer", table)
    assert match.soc_code == "15-1252.00" and match.method == "fuzzy"
    assert match_occupation("Crane Operator", table) is None  # partial overlap is not enough without the picker


def test_override_wins_over_picker():
    table = table_with(all_at(3.0))
    match = match_occupation(
        "STS Crane Operator", table,
        picker=lambda title, description, candidates: "15-1252.00",
        overrides={"sts crane operator": "53-7021.00"},
    )
    assert (match.soc_code, match.method) == ("53-7021.00", "override")


def test_picker_choice_used_when_valid_and_ignored_when_not():
    table = table_with(all_at(3.0))
    seen = {}

    def picker(title, description, candidates):
        seen["n"], seen["description"] = len(candidates), description
        return "53-7021.00"

    picked = match_occupation("RTG Operator", table, picker=picker, description="Operates yard cranes")
    assert (picked.soc_code, picked.method) == ("53-7021.00", "llm")
    assert seen == {"n": 3, "description": "Operates yard cranes"}  # the picker sees every occupation
    invalid = match_occupation("Software Developer", table, picker=lambda t, d, c: "99-9999.99")
    assert (invalid.soc_code, invalid.method) == ("15-1252.00", "fuzzy")


def test_no_match_returns_none():
    table = table_with(all_at(3.0))
    assert match_occupation("Xyzzy Qwerty", table) is None
    assert match_occupation("Software Developer", table, picker=lambda t, d, c: None) is None


def test_build_from_csv(tmp_path: Path):
    header = ["O*NET-SOC Code", "Title", "Element ID", "Element Name", "Scale ID", "Scale Name", "Data Value",
              "N", "Standard Error", "Lower CI Bound", "Upper CI Bound", "Recommend Suppress", "Not Relevant",
              "Date", "Domain Source"]
    rows = []
    for i, soc in enumerate(["11-1011.00", "13-1071.00", "53-7021.00"]):
        for eid in LEVEL_ELEMENT_IDS:
            if eid.startswith("1.D."):
                continue
            rows.append([soc, f"Occ {i}", eid, "x", "LV", "Level", str(1.0 + i), "8", "0", "0", "0", "N", "N", "", ""])
            rows.append([soc, f"Occ {i}", eid, "x", "IM", "Importance", "3", "8", "0", "0", "0", "N", "", "", ""])
    rows.append(["53-7021.00", "Occ 2", "2.B.1.b", "x", "LV", "Level", "9", "8", "0", "0", "0", "Y", "N", "", ""])
    for name in ("essential_skills.csv", "transferable_skills.csv"):
        with open(tmp_path / name, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows if name == "transferable_skills.csv" else [])
    styles_header = ["O*NET-SOC Code", "Title", "Element ID", "Element Name", "Scale ID", "Scale Name",
                     "Data Value", "Date", "Domain Source"]
    with open(tmp_path / "work_styles.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(styles_header)
        for i, soc in enumerate(["11-1011.00", "13-1071.00", "53-7021.00"]):
            for eid in LEVEL_ELEMENT_IDS:
                if eid.startswith("1.D."):
                    writer.writerow([soc, f"Occ {i}", eid, "x", "WI", "Work Styles Impact", str(i - 1.0), "", ""])
                    writer.writerow([soc, f"Occ {i}", eid, "x", "DR", "Distinctiveness Rank", "5", "", ""])
    built = build_onet_levels(tmp_path)
    assert set(built["occupations"]) == {"11-1011.00", "13-1071.00", "53-7021.00"}
    assert built["occupations"]["53-7021.00"]["levels"]["2.B.1.b"] == 3.0  # suppressed row ignored
    assert built["occupations"]["11-1011.00"]["levels"]["1.D.3.d"] == -1.0  # WI read, DR ignored
    assert set(built["cut_points"]) == set(LEVEL_ELEMENT_IDS)
    assert "O*NET" in built["attribution"]


def test_committed_table_is_complete():
    table = load_onet_levels()
    assert len(table["occupations"]) == 923  # 910 with Skills ratings + 13 rated only for Work Styles
    assert set(table["cut_points"]) == set(LEVEL_ELEMENT_IDS)
    for eid, cuts in table["cut_points"].items():  # mid-rank tertiles keep every third reasonably sized
        tiers = [tier_for(o["levels"][eid], cuts) for o in table["occupations"].values() if eid in o["levels"]]
        for level in ("Beginner", "Intermediate", "Advanced"):
            assert tiers.count(level) / len(tiers) >= 0.2, (eid, level)
    ceo = required_levels_for_occupation("11-1011.00", table)
    assert ceo["conflict_negotiation"].level == "Advanced"
    crane = required_levels_for_occupation("53-7021.00", table)
    assert crane["conflict_negotiation"].level == "Beginner"
