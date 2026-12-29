import pytest

from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.insights import AssessedSkill, build_section, load_insights_library
from app.soft_skills.schemas import RequiredLevel

pytestmark = pytest.mark.unit

NON_CONSTRUCTIVE_TAGS = {
    "tactical", "avoidant", "compliant", "over_controlling",
    "escalating_early", "deflecting", "aggressive", "rule_bending",
}


def required(**levels) -> dict:
    return {
        c: RequiredLevel(construct_id=c, level=level, source="onet", soc_code="13-1071.00",
                         occupation_title="Human Resources Specialists", rule="tertile")
        for c, level in levels.items()
    }


def section(assessed, needs, demand=None):
    return build_section({c: AssessedSkill(*v) if isinstance(v, tuple) else AssessedSkill(v)
                          for c, v in assessed.items()}, needs, demand or {})


def by_id(result):
    return {s.construct_id: s for s in result.skills}


def test_library_covers_every_construct_and_tag():
    library = load_insights_library()
    assert set(library["constructs"]) == set(CONSTRUCTS)
    for entry in library["constructs"].values():
        assert len(entry["habits"]) == 3 and entry["why_it_matters"]
    assert set(library["patterns"]) == NON_CONSTRUCTIVE_TAGS
    # insights._pattern_text rewrites this phrase
    assert all(p["description"].startswith("tends to ") for p in library["patterns"].values())


def test_score_uses_only_tested_skills_and_caps_each_at_one():
    needs = required(collaboration="Intermediate", integrity="Beginner", dependability="Advanced")
    result = section({"collaboration": "Beginner", "integrity": "Advanced"}, needs)
    assert (result.score, result.status, result.tested, result.total) == (75, "some_gaps", 2, 8)
    skills = by_id(result)
    assert skills["collaboration"].status == "needs_improvement"
    assert skills["integrity"].status == "matched"
    assert skills["dependability"].status == "not_tested"


def test_nothing_tested_gives_no_score():
    result = section({}, required(collaboration="Advanced"))
    assert (result.score, result.status, result.tested) == (None, None, 0)


def test_not_shown_is_a_gap_even_when_the_job_needs_beginner():
    result = section({"integrity": None}, required(integrity="Beginner"))
    entry = by_id(result)["integrity"]
    assert (result.score, result.status, entry.status, entry.assessed_level) == (0, "large_gaps", "needs_improvement", None)
    assert len(entry.habits) == 3


def test_an_observed_pattern_comes_first_in_the_advice():
    library = load_insights_library()
    entry = by_id(section({"collaboration": ("Beginner", ["avoidant"])}, required(collaboration="Advanced")))["collaboration"]
    assert entry.patterns == [
        "The answers tend to rate waiting or staying silent as effective when a problem needs to be raised."
    ]
    assert entry.habits[0] == library["patterns"]["avoidant"]["habit"] and len(entry.habits) == 3


def test_matched_skills_get_no_advice():
    entry = by_id(section({"collaboration": "Advanced"}, required(collaboration="Advanced")))["collaboration"]
    assert entry.habits == [] and entry.why_it_matters is None


def test_without_an_occupation_levels_are_shown_but_not_scored():
    result = section({"collaboration": "Advanced"}, {})
    assert result.score is None and by_id(result)["collaboration"].status == "no_requirement"


def test_gaps_come_first_then_what_the_job_needs_most():
    needs = required(collaboration="Advanced", integrity="Advanced", dependability="Beginner")
    result = section(
        {"collaboration": "Beginner", "integrity": "Beginner", "dependability": "Advanced"},
        needs, {"integrity": 0.9, "collaboration": 0.4, "dependability": 1.0},
    )
    assert [s.construct_id for s in result.skills[:3]] == ["integrity", "collaboration", "dependability"]


def test_one_skill_far_below_the_job_is_never_meets_needs():
    """A good average must not hide it, e.g. an auditor whose answers showed no integrity."""
    needs = required(**{c: "Advanced" for c in CONSTRUCTS})
    levels = dict.fromkeys(CONSTRUCTS, "Advanced")
    small = section({**levels, "integrity": "Intermediate"}, needs)
    far = section({**levels, "integrity": None}, needs)
    assert (small.score, small.status) == (96, "meets_needs")
    assert (far.score, far.status) == (88, "some_gaps")
