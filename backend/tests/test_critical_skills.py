"""Critical skills: who gets an alert, and that it never touches the score."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.models.employee_skill import SkillLevel
from app.models.gap_report import GapReport
from app.models.skill_alias import SkillAlias
from app.services.critical_skill_service import get_critical_alerts
from app.services.gap_analysis_service import SkillGapService
from app.services.readiness import calculate_readiness
from app.services.skill_comparison_service import SkillComparisonService

pytestmark = pytest.mark.integration

B, I, A = SkillLevel.BEGINNER, SkillLevel.INTERMEDIATE, SkillLevel.ADVANCED


@pytest.fixture
def setup(db, factory):
    position = factory.position("Electrician")
    safety = factory.skill("safety procedures")
    factory.position_skill(position, safety, I, is_critical=True)
    factory.position_skill(position, factory.skill("electricity"), I)  # essential, not critical
    return position, safety, factory.employee(position)


def _alerts(db, employee):
    found = get_critical_alerts(db, employee.id)
    return [(a.reason, a.severity) for a in found[0].alerts] if found else []


def _same_skill(db, employee, target, own):
    """What the AI decided in the last gap analysis."""
    db.add(GapReport(
        employee_id=employee.id, job_title="Electrician", language="en", input_hash="x", readiness_score=50,
        readiness_status="Needs Upskilling", skill_diff={},
        gap_analysis={"reconciled_skills": [{"target_skill": target, "employee_skill": own}] if own else []},
    ))
    db.flush()


def test_a_missing_skill_is_red_and_other_missing_skills_give_no_alert(db, setup):
    assert _alerts(db, setup[2]) == [("missing", "red")]


@pytest.mark.parametrize("level, expected", [(B, [("below_level", "red")]), (I, []), (A, [])])
def test_the_level_counts(db, factory, setup, level, expected):
    _, safety, employee = setup
    factory.employee_skill(employee, safety, level)
    assert _alerts(db, employee) == expected


@pytest.mark.parametrize("level, expected", [(I, [("not_confirmed", "amber")]), (B, [("below_level", "red")])])
def test_a_skill_the_test_did_not_confirm(db, factory, setup, level, expected):
    from datetime import datetime, timezone

    _, safety, employee = setup
    row = factory.employee_skill(employee, safety, level)
    row.last_assessed_at, row.verified = datetime.now(timezone.utc), False
    db.flush()
    assert _alerts(db, employee) == expected
    row.verified = True
    db.flush()
    assert ("not_confirmed", "amber") not in _alerts(db, employee)


def test_a_known_alias_counts_as_the_skill(db, factory, setup):
    _, safety, employee = setup
    other = factory.skill("safety rules")
    db.add(SkillAlias(skill_id=safety.id, alias=other.name))
    factory.employee_skill(employee, other, I)
    assert _alerts(db, employee) == []


def test_a_name_only_the_ai_matched_stays_an_amber_alert(db, factory, setup):
    _, _, employee = setup
    own = factory.skill("workplace safety")
    row = factory.employee_skill(employee, own, I)
    _same_skill(db, employee, "Safety procedures", "workplace safety")
    assert _alerts(db, employee) == [("other_name", "amber")]

    row.level = B
    db.flush()
    assert _alerts(db, employee) == [("below_level", "red")]

    # A newer analysis that no longer sees them as the same skill
    row.level = I
    _same_skill(db, employee, "", None)
    assert _alerts(db, employee) == [("missing", "red")]


def test_the_list_has_only_employees_with_an_alert(client, db, factory, setup, hr_headers):
    position, safety, missing = setup
    fine = factory.employee(position)
    factory.employee_skill(fine, safety, I)
    elsewhere = factory.employee(factory.position("Clerk"))

    response = client.get("/employees/critical-alerts", headers=hr_headers)

    assert response.status_code == 200
    ids = [row["employee_id"] for row in response.json()]
    assert missing.id in ids and fine.id not in ids and elsewhere.id not in ids


def test_marking_a_skill_critical_changes_neither_the_score_nor_the_saved_report(client, db, factory, hr_headers):
    position, skill = factory.position(), factory.skill()
    row = factory.position_skill(position, skill, I)
    employee = factory.employee(position)
    url = f"/positionSkills/{position.id}/skills/{row.id}"

    def state():
        diff = SkillComparisonService().compare_employee_to_position(db, employee.id)
        return (
            calculate_readiness(diff["matched"] + diff["needs_improvement"] + diff["unmatched"]),
            SkillGapService._input_hash("x", diff, None),
        )

    before = state()
    assert _alerts(db, employee) == []

    response = client.put(url, json={"is_critical": True}, headers=hr_headers)
    assert response.status_code == 200 and response.json()["is_critical"] is True
    assert _alerts(db, employee) == [("missing", "red")]
    assert state() == before

    client.put(url, json={"is_critical": False}, headers=hr_headers)
    assert _alerts(db, employee) == []


def test_only_an_essential_skill_can_be_critical(client, db, factory, hr_headers):
    position = factory.position()
    optional = factory.position_skill(position, factory.skill(), is_essential=False)
    critical = factory.position_skill(position, factory.skill(), is_critical=True)
    new = factory.skill()
    db.commit()
    url = f"/positionSkills/{position.id}/skills"

    for response in (
        client.put(f"{url}/{optional.id}", json={"is_critical": True}, headers=hr_headers),
        client.put(f"{url}/{critical.id}", json={"is_essential": False}, headers=hr_headers),
        client.post(url, headers=hr_headers, json={
            "skill_id": new.id, "required_skill_level": "Beginner", "is_essential": False, "is_critical": True,
        }),
    ):
        assert response.status_code == 400
        assert response.json()["detail"] == "Only an essential skill can be critical."

    db.refresh(critical)
    assert critical.is_essential and critical.is_critical
    with pytest.raises(IntegrityError):
        factory.position_skill(position, new, is_essential=False, is_critical=True)
    db.rollback()


def test_a_template_can_mark_critical_skills():
    from pydantic import ValidationError

    from app.schemas.template import TemplatePositionSkill

    data = {"skill": "first aid", "required_level": "Beginner"}
    assert TemplatePositionSkill(**data).is_critical is False
    assert TemplatePositionSkill(**data, is_critical=True).is_critical is True
    with pytest.raises(ValidationError):
        TemplatePositionSkill(**data, is_critical=True, is_essential=False)


def test_only_hr_sees_the_alerts(client, factory, setup):
    headers = factory.auth_headers(factory.user("Employee", setup[2]))
    assert client.get("/employees/critical-alerts", headers=headers).status_code == 403


def test_the_common_gaps_count_who_lacks_an_essential_skill(client, db, factory, setup, hr_headers):
    position, safety, _ = setup  # its employee has no skills
    optional = factory.skill("poetry")
    factory.position_skill(position, optional, is_essential=False)
    low, fine = factory.employee(position), factory.employee(position)
    factory.employee_skill(low, safety, B)
    factory.employee_skill(fine, safety, I)

    response = client.get("/employees/common-gaps?limit=50", headers=hr_headers)

    assert response.status_code == 200
    gaps = {gap["skill"]: gap for gap in response.json()}
    assert optional.name not in gaps
    assert gaps[safety.name]["needed_by"] == 3
    assert {(e["employee_id"], e["employee_level"], e["required_level"]) for e in gaps[safety.name]["employees"]} == {
        (setup[2].id, None, "Intermediate"),
        (low.id, "Beginner", "Intermediate"),
    }
    assert len(gaps["electricity"]["employees"]) == 3
    sizes = [len(gap["employees"]) for gap in response.json()]
    assert sizes == sorted(sizes, reverse=True)


def test_only_hr_sees_the_common_gaps(client, factory, setup):
    headers = factory.auth_headers(factory.user("Employee", setup[2]))
    assert client.get("/employees/common-gaps", headers=headers).status_code == 403
