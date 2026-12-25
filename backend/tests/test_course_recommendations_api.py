"""GET /employees/{id}/course-recommendations"""
from datetime import date, timedelta

import pytest

from app.api.endpoints import employees as employees_endpoint
from app.models.course import Course
from app.services import course_recommendation_service


@pytest.fixture
def ai(monkeypatch):
    """Replaces the AI call; records what it was given and returns ai.report."""
    class Fake:
        report = None
        received = None

        def __call__(self, **kwargs):
            self.received = kwargs
            return self.report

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
    assert (body["job_title"], body["summary"]) == ("Data Specialist", "1 of 1 skill gaps covered.")
    [item] = body["recommended_courses"]
    assert (item["course_id"], item["code"], item["title"]) == (course.id, "C28", "SQL Server")
    assert (item["estimated_hours"], item["end_date"]) == (25, ends.isoformat())
    assert [gap["skill"] for gap in ai.received["analysis_result"]["skill_diff"]["unmatched"]] == ["sql"]


def test_ended_courses_are_not_offered(client, db, employee, hr_headers, ai):
    today = date.today()
    _add_course(db, "Ended", end_date=today - timedelta(days=1))
    _add_course(db, "Ends today", end_date=today)
    _add_course(db, "Not scheduled")

    client.get(_url(employee.id), headers=hr_headers)

    assert [c["course_name"] for c in ai.received["courses_catalog"]] == ["Ends today", "Not scheduled"]


def test_ai_failure_returns_503(client, employee, hr_headers, ai):
    assert client.get(_url(employee.id), headers=hr_headers).status_code == 503


def test_unknown_employee_returns_404(client, hr_headers, ai):
    assert client.get(_url(999999), headers=hr_headers).status_code == 404


def test_hr_only(client, factory, employee, ai):
    headers = factory.auth_headers(factory.user("Employee", employee))

    assert client.get(_url(employee.id)).status_code == 401
    assert client.get(_url(employee.id), headers=headers).status_code == 403
