import pytest

from app.services.readiness import calculate_readiness

pytestmark = pytest.mark.unit


def skill(employee, required="Advanced", priority="Essential", name="x"):
    return {"skill": name, "employee_level": employee, "required_level": required, "priority": priority}


@pytest.mark.parametrize("skills, expected", [
    ([skill("Advanced")], (100, "Ready")),
    # More than required earns nothing extra
    ([skill("Advanced", "Beginner"), skill("Beginner", "Intermediate")], (75, "Nearly Ready")),
    ([skill("Beginner")], (33, "Not a Fit")),
    ([skill("None")], (0, "Not a Fit")),
    # Optional gaps count a third of essential ones
    ([skill("Advanced"), skill("None", priority="Optional")], (75, "Nearly Ready")),
    ([skill("None"), skill("Advanced", priority="Optional")], (25, "Not a Fit")),
    # 90% earned, but an essential skill is missing
    ([skill("Advanced")] * 9 + [skill("None")], (74, "Needs Upskilling")),
    ([skill("Advanced")] * 9 + [skill("Intermediate")], (97, "Ready")),
    ([skill("Advanced"), skill("Beginner"), skill("None")], (44, "Major Gaps")),
    ([skill("Advanced"), skill("None")], (50, "Needs Upskilling")),
    ([skill("Intermediate")] * 8 + [skill("Advanced")] * 3, (76, "Nearly Ready")),
])
def test_score_and_status(skills, expected):
    assert calculate_readiness(skills)[:2] == expected


def test_the_limit_names_the_missing_essential_skills():
    result = calculate_readiness(
        [skill("Advanced")] * 9 + [skill("None", name="wiring"), skill("None", priority="Optional", name="driving")]
    )
    assert result == (74, "Needs Upskilling", (87, ["wiring"]))


@pytest.mark.parametrize("skills", [
    [skill("Advanced"), skill("None")],                       # 50 anyway, so the limit changes nothing
    [skill("Advanced")] * 9 + [skill("None", priority="Optional")],  # only an optional skill is missing
])
def test_no_limit_is_reported_when_it_did_not_lower_the_score(skills):
    assert calculate_readiness(skills).limit is None
