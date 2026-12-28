import pytest

from app.services.readiness import calculate_readiness

pytestmark = pytest.mark.unit


def skill(employee, required="Advanced", priority="Essential"):
    return {"employee_level": employee, "required_level": required, "priority": priority}


@pytest.mark.parametrize("skills, expected", [
    ([skill("Advanced")], (100, "Ready")),
    # More than required earns nothing extra
    ([skill("Advanced", "Beginner"), skill("Beginner", "Intermediate")], (75, "Needs Upskilling")),
    ([skill("Beginner")], (33, "Not a Fit")),
    ([skill("None")], (0, "Not a Fit")),
    # Optional gaps count a third of essential ones
    ([skill("Advanced"), skill("None", priority="Optional")], (75, "Needs Upskilling")),
    ([skill("None"), skill("Advanced", priority="Optional")], (25, "Not a Fit")),
    # 90% earned, but an essential skill is missing
    ([skill("Advanced")] * 9 + [skill("None")], (74, "Needs Upskilling")),
    ([skill("Advanced")] * 9 + [skill("Intermediate")], (97, "Ready")),
])
def test_score_and_status(skills, expected):
    assert calculate_readiness(skills) == expected
