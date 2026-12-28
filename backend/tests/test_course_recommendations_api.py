"""GET /employees/{id}/course-recommendations"""
from datetime import date, timedelta

import pytest

from app.api.endpoints import employees as employees_endpoint
from app.models.course import Course
from app.models.employee_skill import SkillLevel
from app.services import course_recommendation_service, gap_analysis_service


@pytest.fixture
def ai(monkeypatch):
    """Replaces the AI call; records what it was given and returns ai.report."""
    class Fake:
        report = None       # the same answer for every call...
        reports = None      # ...or one per call

        def __init__(self):
            self.calls = []

        @property
        def received(self):
            return self.calls[0]

        def offered(self):
            return [[c["course_name"] for c in call["courses_catalog"]] for call in self.calls]

        def __call__(self, **kwargs):
            self.calls.append(kwargs)
            return self.reports[len(self.calls) - 1] if self.reports else self.report

    fake = Fake()
    monkeypatch.setattr(employees_endpoint, "GEMINI_API_KEY", "test")
    monkeypatch.setattr(course_recommendation_service, "recommend_courses", fake)
    return fake


@pytest.fixture
def employee(factory):
    position = factory.position("Data Specialist")
    factory.position_skill(position, factory.skill("sql"))
    return factory.employee(position)


def _add_course(db, title, **fields):
    course = Course(title=title, **fields)
    db.add(course)
    db.flush()
    return course


def _url(employee_id):
    return f"/employees/{employee_id}/course-recommendations"


def test_returns_the_stored_course_details(client, db, employee, hr_headers, ai):
    ends = date.today() + timedelta(days=30)
    course = _add_course(db, "SQL Server", code="C28", category="IT", estimated_hours=25, end_date=ends)
    ai.report = {
        "recommendation_summary": "1 of 1 skill gaps covered.",
        "recommended_courses": [{
            "catalog_id": str(course.id), "addressed_gaps": ["sql"], "priority": "Essential",
            "fit_strength": "Direct Match", "justification": "Teaches SQL.",
        }],
        "unaddressed_gaps": [],
    }

    response = client.get(_url(employee.id), headers=hr_headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["job_title"], body["summary"]) == ("Data Specialist", "1 of 1 skill gaps covered by the company's own courses.")
    [item] = body["recommended_courses"]
    assert (item["course_id"], item["code"], item["title"]) == (course.id, "C28", "SQL Server")
    assert (item["estimated_hours"], item["end_date"]) == (25, ends.isoformat())
    assert [gap["skill"] for gap in ai.received["analysis_result"]["skill_diff"]["unmatched"]] == ["sql"]


def _report(*courses, unaddressed=()):
    return {
        "recommendation_summary": "",
        "recommended_courses": [
            {"catalog_id": str(course.id), "addressed_gaps": ["sql"], "priority": "Essential",
             "fit_strength": "Direct Match", "justification": "Teaches SQL."}
            for course in courses
        ],
        "unaddressed_gaps": [
            {"skill": skill, "priority": "Essential", "required_level": None, "reason": "None fits."}
            for skill in unaddressed
        ],
    }


YESTERDAY = date.today() - timedelta(days=1)


def test_ended_courses_are_used_only_when_no_current_course_fits(client, db, employee, hr_headers, ai):
    ended = _add_course(db, "Ended", end_date=YESTERDAY)
    _add_course(db, "Ends today", end_date=date.today())
    _add_course(db, "Not scheduled")
    ai.reports = [_report(unaddressed=["sql"]), _report(ended)]

    body = client.get(_url(employee.id), headers=hr_headers).json()

    assert ai.offered() == [["Ends today", "Not scheduled"], ["Ended"]]
    assert [c["title"] for c in body["recommended_courses"]] == ["Ended"]
    assert body["unaddressed_gaps"] == []
    assert body["summary"].startswith("1 of 1")


def test_ended_courses_are_not_tried_when_every_gap_is_covered(client, db, employee, hr_headers, ai):
    _add_course(db, "Ended", end_date=YESTERDAY)
    ai.report = _report(_add_course(db, "Current"))

    client.get(_url(employee.id), headers=hr_headers)

    assert ai.offered() == [["Current"]]


def test_second_call_only_asks_about_the_remaining_gaps(client, db, factory, employee, hr_headers, ai):
    factory.position_skill(employee.position, factory.skill("python"))
    _add_course(db, "Ended", end_date=YESTERDAY)
    current = _add_course(db, "Current")
    ai.reports = [_report(current, unaddressed=["python"]), _report(unaddressed=["python"])]

    body = client.get(_url(employee.id), headers=hr_headers).json()

    assert [g["skill"] for g in ai.calls[1]["analysis_result"]["skill_diff"]["unmatched"]] == ["python"]
    assert body["summary"].startswith("1 of 2")


@pytest.mark.parametrize("level, expected", [
    (None, "SQL (مستوى أول)"),
    (SkillLevel.BEGINNER, "SQL (مستوى ثاني)"),
])
def test_course_level_follows_the_employee_level(client, db, factory, hr_headers, ai, level, expected):
    position, skill = factory.position(), factory.skill("sql")
    factory.position_skill(position, skill, SkillLevel.ADVANCED)
    employee = factory.employee(position)
    if level:
        factory.employee_skill(employee, skill, level)
    # Both levels picked by the AI: only the fitting one remains
    ai.report = _report(_add_course(db, "SQL (مستوى أول)"), _add_course(db, "SQL (مستوى ثاني)"))

    body = client.get(_url(employee.id), headers=hr_headers).json()

    [course] = body["recommended_courses"]
    assert (course["title"], course["addressed_gaps"]) == (expected, ["sql"])


def test_ai_failure_returns_503(client, employee, hr_headers, ai):
    assert client.get(_url(employee.id), headers=hr_headers).status_code == 503


def test_unknown_employee_returns_404(client, hr_headers, ai):
    assert client.get(_url(999999), headers=hr_headers).status_code == 404


def test_hr_only(client, factory, employee, ai):
    headers = factory.auth_headers(factory.user("Employee", employee))

    assert client.get(_url(employee.id)).status_code == 401
    assert client.get(_url(employee.id), headers=headers).status_code == 403


@pytest.fixture
def gap_report(client, employee, hr_headers, monkeypatch):
    """Run the gap analysis; the AI says "database queries" is the required "sql"."""
    monkeypatch.setattr(gap_analysis_service, "match_same_skills", lambda **kwargs: [
        {"target_skill": "sql", "employee_skill": "database queries", "justification": "Same skill."},
    ])
    monkeypatch.setattr(gap_analysis_service, "generate_gap_report", lambda **kwargs: {"managerial_summary": "Fine."})
    return lambda: client.get(f"/employees/{employee.id}/skill-gap", headers=hr_headers)


def test_no_course_for_a_skill_the_gap_report_recognised(
    client, db, factory, employee, hr_headers, ai, gap_report,
):
    factory.position_skill(employee.position, factory.skill("python"))
    factory.employee_skill(employee, factory.skill("database queries"), SkillLevel.ADVANCED)
    _add_course(db, "Current")
    ai.report = _report(unaddressed=["python"])
    assert gap_report().status_code == 200

    body = client.get(_url(employee.id), headers=hr_headers).json()

    assert [g["skill"] for g in ai.received["analysis_result"]["skill_diff"]["unmatched"]] == ["python"]
    assert body["summary"].startswith("0 of 1")


def test_courses_are_saved_until_the_catalog_or_skills_change(
    client, db, factory, employee, hr_headers, ai, gap_report,
):
    course = _add_course(db, "Current", end_date=date.today())
    ai.report = _report(course)
    gap_report()

    first = client.get(_url(employee.id), headers=hr_headers).json()
    assert client.get(_url(employee.id), headers=hr_headers).json() == first
    assert len(ai.calls) == 1

    course.title = "Renamed"
    db.flush()
    assert client.get(_url(employee.id), headers=hr_headers).json()["recommended_courses"][0]["title"] == "Renamed"
    assert len(ai.calls) == 2

    # The report is out of date now, so its courses are too
    factory.employee_skill(employee, employee.position.position_skills[0].skill, SkillLevel.BEGINNER)
    client.get(_url(employee.id), headers=hr_headers)
    assert len(ai.calls) == 3
