"""Part 2 of an assessment: the soft skills test, its results and the gap report section."""
from datetime import timedelta

import pytest

from app.models.assessment import Assessment
from app.models.employee_skill import EmployeeSkill, SkillLevel
from app.models.soft_skill import AssessmentSoftQuestion, SoftSkillResult
from app.services import occupation_service
from app.services.assessment_generation_service import utc_now
from app.services.soft_assessment_service import employee_section
from app.soft_skills.required_levels import required_levels_for_occupation, load_onet_levels
from app.soft_skills.service import item_bank

pytestmark = pytest.mark.integration

SESSION = "X-Assessment-Session"
ACCOUNTANT = "13-2011.00"


@pytest.fixture(autouse=True)
def no_gemini(monkeypatch):
    monkeypatch.setattr(occupation_service, "GEMINI_API_KEY", None)


@pytest.fixture
def world(factory, db):
    position = factory.position("Accountant")
    position.onet_code, position.onet_source = ACCOUNTANT, "template"
    sql = factory.skill("bookkeeping")
    factory.position_skill(position, sql)
    factory.bank_questions(sql, beginner=2, intermediate=4, advanced=4)
    employee = factory.employee(position)
    return {
        "employee": employee,
        "position": position,
        "headers": factory.auth_headers(factory.user(employee=employee)),
        "hr": factory.auth_headers(factory.user("HR")),
    }


def finish_part_1(client, headers) -> int:
    started = client.post("/assessments", headers=headers).json()
    assessment_id = started["assessment"]["id"]
    response = client.post(f"/assessments/{assessment_id}/submit", headers={**headers, SESSION: started["session_token"]})
    assert response.status_code == 200, response.text
    return assessment_id


def open_part_2(client, headers, assessment_id):
    response = client.post(f"/assessments/{assessment_id}/soft/session", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    return body["test"], {**headers, SESSION: body["session_token"]}


def rank(db, question_id, best_first=True) -> list[int]:
    q = db.get(AssessmentSoftQuestion, question_id)
    key = item_bank()[q.item_id].key
    return sorted(range(1, 5), key=lambda p: key[q.option_order[p - 1]] * (1 if best_first else -1))


def answer_all(client, db, headers, test, best_first=True):
    for q in test["questions"]:
        r = client.put(
            f"/assessments/{test['assessment_id']}/soft/questions/{q['question_id']}/answer",
            headers=headers, json={"ranking": rank(db, q["question_id"], best_first)},
        )
        assert r.status_code == 200, r.text


def take(client, db, headers, best_first=True) -> int:
    assessment_id = finish_part_1(client, headers)
    test, session = open_part_2(client, headers, assessment_id)
    answer_all(client, db, session, test, best_first)
    assert client.post(f"/assessments/{assessment_id}/soft/submit", headers=session).status_code == 204
    return assessment_id


def test_one_assignment_covers_both_parts(client, db, world):
    employee_id = world["employee"].id
    assigned = client.post(f"/employees/{employee_id}/assessments", headers=world["hr"], json={}).json()
    preview = client.get("/assessments/preview", headers=world["headers"]).json()
    assert (preview["soft_situations"], preview["soft_minutes"]) == (8, 20)

    assessment_id = finish_part_1(client, world["headers"])
    assert assessment_id == assigned["id"]
    [summary] = client.get("/assessments", headers=world["headers"]).json()
    assert (summary["status"], summary["soft_status"]) == ("submitted", "pending")

    test, session = open_part_2(client, world["headers"], assessment_id)
    assert len(test["questions"]) == 8
    answer_all(client, db, session, test)
    assert client.post(f"/assessments/{assessment_id}/soft/submit", headers=session).status_code == 204

    result = client.get(f"/assessments/{assessment_id}/result", headers=world["headers"]).json()
    assert result["soft_status"] == "submitted"
    soft = result["soft_skills"]
    assert (soft["score"], soft["status"], soft["tested"]) == (100, "meets_needs", 4)
    assert {s["assessed_level"] for s in soft["skills"]} == {"Advanced"} and len(soft["skills"]) == 4


def test_the_test_never_reveals_the_skill_or_the_order(client, world):
    assessment_id = finish_part_1(client, world["headers"])
    test, _ = open_part_2(client, world["headers"], assessment_id)
    assert set(test["questions"][0]) == {"question_id", "scenario", "options", "ranking"}
    assert set(test["questions"][0]["options"][0]) == {"id", "text"}


def test_worst_answers_show_no_skill(client, db, world):
    take(client, db, world["headers"], best_first=False)
    section = employee_section(db, world["employee"])
    assert (section.score, section.status) == (0, "large_gaps")
    assert all(s.habits for s in section.skills if s.status == "needs_improvement")


def test_soft_results_do_not_touch_the_profile(client, db, world):
    take(client, db, world["headers"])
    assert db.query(EmployeeSkill).filter_by(employee_id=world["employee"].id).count() == 0


def test_the_second_test_covers_the_other_four_skills(client, db, world):
    take(client, db, world["headers"])
    assert employee_section(db, world["employee"]).tested == 4
    take(client, db, world["headers"])
    section = employee_section(db, world["employee"])
    assert (section.tested, section.score) == (8, 100)


def test_a_newer_result_replaces_an_older_one(client, db, world):
    for best_first in (False, False, True, True):
        take(client, db, world["headers"], best_first)
    assert employee_section(db, world["employee"]).score == 100
    assert db.query(SoftSkillResult).filter_by(employee_id=world["employee"].id).count() == 16


def test_refresh_continues_with_the_same_questions_and_answers(client, db, world):
    assessment_id = finish_part_1(client, world["headers"])
    test, session = open_part_2(client, world["headers"], assessment_id)
    first = test["questions"][0]["question_id"]
    client.put(f"/assessments/{assessment_id}/soft/questions/{first}/answer", headers=session, json={"ranking": [3, 1, 4, 2]})
    again, _ = open_part_2(client, session, assessment_id)
    assert [q["question_id"] for q in again["questions"]] == [q["question_id"] for q in test["questions"]]
    assert again["questions"][0]["ranking"] == [3, 1, 4, 2]


def test_only_one_open_session_and_only_the_owner(client, factory, world):
    assessment_id = finish_part_1(client, world["headers"])
    test, session = open_part_2(client, world["headers"], assessment_id)
    assert client.post(f"/assessments/{assessment_id}/soft/session", headers=world["hr"]).status_code == 409
    question = test["questions"][0]["question_id"]
    no_token = client.put(
        f"/assessments/{assessment_id}/soft/questions/{question}/answer", headers=world["headers"], json={"ranking": [1, 2, 3, 4]}
    )
    assert no_token.status_code == 409
    stranger = factory.auth_headers(factory.user(employee=factory.employee()))
    assert client.post(f"/assessments/{assessment_id}/soft/session", headers=stranger).status_code == 404


@pytest.mark.parametrize("ranking", [[1, 2, 3], [1, 1, 2, 3], [0, 1, 2, 3], [1, 2, 3, 5]])
def test_a_ranking_needs_all_four_actions(client, world, ranking):
    assessment_id = finish_part_1(client, world["headers"])
    test, session = open_part_2(client, world["headers"], assessment_id)
    url = f"/assessments/{assessment_id}/soft/questions/{test['questions'][0]['question_id']}/answer"
    assert client.put(url, headers=session, json={"ranking": ranking}).status_code == 422


def test_part_2_is_not_open_before_part_1_is_finished(client, world):
    started = client.post("/assessments", headers=world["headers"]).json()
    url = f"/assessments/{started['assessment']['id']}/soft/session"
    assert client.post(url, headers=world["headers"]).status_code == 409


def test_time_over_scores_only_the_skills_that_were_answered(client, db, world):
    assessment_id = finish_part_1(client, world["headers"])
    test, session = open_part_2(client, world["headers"], assessment_id)
    rows = db.query(AssessmentSoftQuestion).filter_by(assessment_id=assessment_id).all()
    skill = rows[0].construct_id
    answer_all(client, db, session, {**test, "questions": [
        {"question_id": q.id} for q in rows if q.construct_id == skill
    ]})
    db.get(Assessment, assessment_id).soft_expires_at = utc_now() - timedelta(seconds=1)
    db.flush()

    late = client.post(f"/assessments/{assessment_id}/soft/heartbeat", headers=session)
    assert (late.status_code, late.json()["code"]) == (409, "ASSESSMENT_EXPIRED")
    result = client.get(f"/assessments/{assessment_id}/result", headers=world["headers"]).json()
    assert result["soft_status"] == "expired"
    assert [s["construct_id"] for s in result["soft_skills"]["skills"]] == [skill]


def test_too_many_violations_end_part_2_but_keep_part_1(client, world):
    assessment_id = finish_part_1(client, world["headers"])
    _, session = open_part_2(client, world["headers"], assessment_id)
    for _ in range(3):
        last = client.post(f"/assessments/{assessment_id}/soft/violations", headers=session, json={"reason": "tab_hidden"})
    assert last.json()["terminated"] is True
    result = client.get(f"/assessments/{assessment_id}/result", headers=world["headers"]).json()
    assert (result["status"], result["applied_to_profile"]) == ("submitted", True)
    assert (result["soft_status"], result["soft_skills"]) == ("terminated", None)


def test_ending_part_1_for_violations_skips_part_2(client, world):
    started = client.post("/assessments", headers=world["headers"]).json()
    assessment_id = started["assessment"]["id"]
    session = {**world["headers"], SESSION: started["session_token"]}
    for _ in range(3):
        client.post(f"/assessments/{assessment_id}/violations", headers=session, json={"reason": "tab_hidden"})
    assert client.get(f"/assessments/{assessment_id}/result", headers=session).json()["soft_status"] == "skipped"
    assert client.post(f"/assessments/{assessment_id}/soft/session", headers=session).status_code == 409


def test_a_new_test_closes_an_unfinished_part_2(client, world):
    first = finish_part_1(client, world["headers"])
    client.post("/assessments", headers=world["headers"])
    summaries = {a["id"]: a["soft_status"] for a in client.get("/assessments", headers=world["headers"]).json()}
    assert summaries[first] == "skipped"


def test_works_without_an_occupation(client, db, world):
    world["position"].title, world["position"].onet_code = "Xyzzy", None
    db.flush()
    take(client, db, world["headers"])
    section = employee_section(db, world["employee"])
    assert (section.tested, section.score, section.occupation) == (4, None, None)


# ==========================================
# Occupation of a position
# ==========================================
def test_hr_sees_and_changes_the_occupation(client, world):
    url = f"/positions/{world['position'].id}"
    body = client.get(f"{url}/soft-skills", headers=world["hr"]).json()
    assert body["occupation"] == {"code": ACCOUNTANT, "title": "Accountants and Auditors"}
    assert body["skills"][0]["name"] == "Integrity & Ethical Judgment" and len(body["skills"]) == 8

    changed = client.put(f"{url}/occupation", headers=world["hr"], json={"onet_code": "15-1252.00"}).json()
    assert (changed["occupation"]["title"], changed["source"]) == ("Software Developers", "manual")
    assert client.put(f"{url}/occupation", headers=world["hr"], json={"onet_code": "nope"}).status_code == 422
    assert client.put(f"{url}/occupation", headers=world["headers"], json={"onet_code": ACCOUNTANT}).status_code == 403
    assert len(client.get("/positions/occupations", headers=world["hr"]).json()) > 900


def test_a_new_title_is_matched_again_unless_hr_chose_the_occupation(client, db, world, monkeypatch):
    monkeypatch.setattr("app.api.endpoints.positions._generate_skills_background", lambda **kwargs: None)
    url = f"/positions/{world['position'].id}"
    client.put(url, headers=world["hr"], json={"title": "Software Developer"})
    assert client.get(f"{url}/soft-skills", headers=world["hr"]).json()["occupation"]["title"] == "Software Developers"

    client.put(f"{url}/occupation", headers=world["hr"], json={"onet_code": ACCOUNTANT})
    client.put(url, headers=world["hr"], json={"title": "Electrician"})
    assert client.get(f"{url}/soft-skills", headers=world["hr"]).json()["occupation"]["code"] == ACCOUNTANT


def test_only_the_title_makes_a_job_a_trainee_post(db, world):
    from app.services.occupation_service import required_soft_levels
    full = required_levels_for_occupation(ACCOUNTANT, load_onet_levels())
    world["position"].level = "Junior"
    assert required_soft_levels(world["position"])["integrity"].level == full["integrity"].level == "Advanced"
    world["position"].title = "Trainee Accountant"
    assert required_soft_levels(world["position"])["integrity"].level == "Intermediate"
