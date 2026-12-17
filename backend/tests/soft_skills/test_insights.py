import pytest

from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.insights import (
    CAVEAT,
    build_diagnostic_report,
    build_gap_section,
    load_insights_library,
    to_employee_skill_rows,
)
from app.soft_skills.schemas import (
    ItemResponse,
    RequiredLevel,
    SoftSkillSubmission,
)
from app.soft_skills.scoring import score_submission

from .helpers import make_item

pytestmark = pytest.mark.unit

NON_CONSTRUCTIVE_TAGS = {
    "tactical", "avoidant", "compliant", "over_controlling",
    "escalating_early", "deflecting", "aggressive", "rule_bending",
}


def required(level: str, construct_id: str = "collaboration") -> dict:
    return {
        construct_id: RequiredLevel(
            construct_id=construct_id, level=level, source="onet", soc_code="13-1071.00",
            occupation_title="Human Resources Specialists", element_levels={"2.B.1.b": 3.4}, rule="tertile",
        )
    }


def result_for(*rankings):
    items = [
        make_item(item_id=f"COL-{code}-001", tier=tier)
        for code, tier in (("F", "Foundational"), ("C", "CrossFunctional"), ("S", "Strategic"))
    ]
    submission = SoftSkillSubmission(
        employee_id=3,
        form_id="f",
        responses=[ItemResponse(item_id=i.item_id, ranking=r) for i, r in zip(items, rankings)],
    )
    return score_submission(submission, {i.item_id: i for i in items})


PERFECT = ["A", "B", "C", "D"]
AVOIDANT_FIRST = ["C", "A", "B", "D"]  # d=2, avoidant overrated
AVOIDANT_SECOND = ["A", "C", "B", "D"]  # d=1, avoidant overrated


def test_library_covers_every_construct_and_tag():
    library = load_insights_library()
    assert set(library["constructs"]) == set(CONSTRUCTS)
    for entry in library["constructs"].values():
        assert len(entry["habits"]) == 3
        assert entry["why_it_matters"] and len(entry["reflection"]) >= 2
    assert set(library["patterns"]) == NON_CONSTRUCTIVE_TAGS


def test_below_required_level_gives_three_habits():
    result = result_for(["B", "C", "A", "D"], ["B", "C", "A", "D"], ["B", "C", "A", "D"])  # d=2 each -> Intermediate
    report = build_diagnostic_report(result, required("Advanced"))
    [area] = report.improvement_areas
    assert area.assessed_level == "Intermediate"
    assert area.required_level == "Advanced"
    assert len(area.how_to_improve) == 3
    assert report.strengths == []


def test_pattern_replaces_third_habit_and_is_named():
    library = load_insights_library()
    result = result_for(AVOIDANT_FIRST, AVOIDANT_SECOND, PERFECT)
    report = build_diagnostic_report(result, required("Beginner"))
    [area] = report.improvement_areas
    assert area.pattern_codes == ["avoidant"]
    assert library["patterns"]["avoidant"]["description"] in area.what_to_improve
    assert area.how_to_improve[2] == library["patterns"]["avoidant"]["habit"]
    assert area.how_to_improve[:2] == library["constructs"]["collaboration"]["habits"][:2]
    assert area.evidence_item_ids == ["COL-F-001", "COL-C-001"]


def test_strength_when_meeting_requirement_without_flags():
    result = result_for(PERFECT, PERFECT, PERFECT)
    report = build_diagnostic_report(result, required("Advanced"))
    assert report.strengths == ["collaboration"]
    assert report.improvement_areas == []
    assert report.caveats == CAVEAT
    assert "development" in CAVEAT.lower()


def test_without_requirements_beginner_is_an_improvement_area():
    result = result_for(["D", "C", "B", "A"], ["D", "C", "B", "A"], ["D", "C", "B", "A"])
    report = build_diagnostic_report(result)
    [area] = report.improvement_areas
    assert area.assessed_level == "Beginner"
    assert area.required_level is None


def test_gap_section_status_and_no_readiness_fields():
    result = result_for(["B", "C", "A", "D"], ["B", "C", "A", "D"], ["B", "C", "A", "D"])
    section = build_gap_section(result, required("Advanced"), occupation="Human Resources Specialists")
    [gap] = section.constructs
    assert gap.status == "needs_improvement"
    assert gap.required_level_provenance.soc_code == "13-1071.00"
    dumped = section.model_dump()
    assert "readiness_score" not in dumped and "readiness_status" not in dumped

    matched = build_gap_section(result, required("Intermediate"))
    assert matched.constructs[0].status == "matched"
    unrequired = build_gap_section(result, {})
    assert unrequired.constructs[0].status == "no_requirement"


def test_employee_skill_rows():
    result = result_for(PERFECT, PERFECT, PERFECT)
    assert to_employee_skill_rows(result) == [
        {"skill": "Collaboration & Coordination", "level": "Advanced", "verified": True}
    ]
