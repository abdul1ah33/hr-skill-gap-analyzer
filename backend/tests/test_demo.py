"""The demo website (docs/demo.md): what visitors can and can't do."""
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.genai import models

from app.core.exception_handlers import register_exception_handlers
from app.demo import ai_limits, router as demo
from app.demo.guard import DemoGuard, is_allowed
from app.demo.reset import next_reset, reset_database
from app.dependencies import get_db
from app.main import app as normal_app
from app.models.employee import Employee
from app.models.user import User

ELECTRICIAN = demo.CV_FOLDER / "electrician.pdf"


@pytest.fixture
def demo_client(db, factory):
    """Put together like app/main.py does when DEMO_MODE is on."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(demo.router)
    app.include_router(normal_app.router)
    app.add_middleware(DemoGuard)
    app.dependency_overrides[get_db] = lambda: db
    demo._recent_guests.clear()
    factory.role("Employee")
    db.commit()
    ai_limits.reset_counts()
    return TestClient(app)


@pytest.fixture
def hr(demo_client, hr_headers):
    return {"Authorization": f"Bearer {demo_client.post('/demo/hr').json()['access_token']}"}


@pytest.fixture
def gemini(monkeypatch):
    """Counts the calls that reach Gemini."""
    calls = []
    monkeypatch.setattr(models.Models, "generate_content", lambda self, **request: calls.append(request))
    ai_limits.install()
    yield calls


def become_employee(client, position):
    return client.post("/demo/employee", json={"position_id": position.id})


def test_the_normal_app_has_no_demo(client):
    assert client.get("/demo").status_code == 404
    assert client.post("/demo/hr").status_code == 404


def test_one_click_opens_the_hr_side(demo_client, hr):
    assert demo_client.get("/employees/", headers=hr).status_code == 200


@pytest.mark.parametrize("method, path", [
    ("POST", "/employees/"), ("PUT", "/employees/1"), ("DELETE", "/employees/1"),
    ("POST", "/employees/1/account-link"), ("POST", "/positions/"), ("PUT", "/positions/1"),
    ("DELETE", "/positions/1"), ("PUT", "/positions/1/occupation"), ("POST", "/departments/"),
    ("DELETE", "/departments/1"), ("POST", "/skills/"), ("PUT", "/skills/1"), ("DELETE", "/skills/1"),
    ("POST", "/skill-aliases/"), ("PUT", "/organization"), ("POST", "/auth/login"),
    ("POST", "/auth/change-password"), ("POST", "/auth/account-link/accept"),
    ("POST", "/positionSkills/1/generate-skills"), ("DELETE", "/positionSkills/1/skills/1"),
    ("POST", "/question-bank/skills/1/approve"), ("DELETE", "/question-bank/new-questions/1"),
    ("PATCH", "/anything"),
])
def test_risky_actions_are_off(demo_client, hr, method, path):
    response = demo_client.request(method, path, headers=hr, json={})
    assert (response.status_code, response.json()["code"]) == (403, "DEMO_OFF")


def test_every_change_the_demo_allows_was_considered():
    """A new route that changes something stays off until it is added to ALLOWED."""
    allowed = {
        path for path, operations in normal_app.openapi()["paths"].items() for method in operations
        if method != "get" and is_allowed(method.upper(), re.sub(r"{\w+}", "1", path))
    }
    assert {path.split("/")[1] for path in allowed} == {"auth", "assessments", "employees", "positionSkills", "resume"}
    assert {path for path in allowed if path.startswith(("/auth", "/positionSkills"))} == {
        "/auth/refresh", "/positionSkills/{position_id}/skills/{ps_id}",
    }
    assert {path for path in allowed if path.startswith("/employees")} == {
        "/employees/{employee_id}/skills", "/employees/{employee_id}/skills/{skill_id}",
        "/employees/{employee_id}/assessments", "/employees/{employee_id}/assessments/{assessment_id}",
        "/employees/{employee_id}/assessments/{assessment_id}/start",
    }


def test_every_visitor_gets_an_employee_of_their_own(demo_client, factory, db, hr_headers):
    position = factory.position()
    colleague = factory.employee(position=position)
    first, second = become_employee(demo_client, position).json(), become_employee(demo_client, position).json()
    assert first["employee_id"] != second["employee_id"]

    guest = db.get(Employee, first["employee_id"])
    assert {s.skill_id for s in guest.employee_skills} == {s.skill_id for s in colleague.employee_skills}
    profile = demo_client.get("/me/profile", headers={"Authorization": f"Bearer {first['access_token']}"})
    assert profile.json()["id"] == guest.id
    # An employee can't open the HR side with that token
    assert demo_client.get("/employees/", headers={"Authorization": f"Bearer {first['access_token']}"}).status_code == 403


def test_old_visitors_are_removed_but_not_the_company(demo_client, factory, db):
    position = factory.position()
    colleague = factory.employee(position=position)
    colleague.created_at = datetime.now(UTC) - timedelta(days=30)
    old = db.get(Employee, become_employee(demo_client, position).json()["employee_id"])
    old_id = old.id
    old.created_at = datetime.now(UTC) - timedelta(hours=demo.VISITOR_HOURS + 1)
    db.commit()

    become_employee(demo_client, position)
    db.expire_all()
    assert db.get(Employee, old_id) is None
    assert db.query(User).filter(User.employee_id == old_id).count() == 0
    assert db.get(Employee, colleague.id) is not None


def test_a_token_from_before_the_reset_does_not_open_someone_elses_test(demo_client, factory, db):
    position = factory.position()
    guest = become_employee(demo_client, position).json()
    user = db.query(User).filter(User.employee_id == guest["employee_id"]).one()
    user.password_changed_at = datetime.now(UTC) + timedelta(minutes=5)  # a later visitor with the same id
    db.commit()
    response = demo_client.get("/me/profile", headers={"Authorization": f"Bearer {guest['access_token']}"})
    assert response.status_code == 401


def test_one_network_cannot_create_endless_employees(demo_client, factory, monkeypatch):
    monkeypatch.setattr(demo, "GUESTS_PER_HOUR", 2)
    position = factory.position()
    assert [become_employee(demo_client, position).status_code for _ in range(3)] == [200, 200, 429]


def test_only_sample_cvs_are_accepted(demo_client, hr):
    for path in ("details", "preview", "extract"):
        response = demo_client.post(f"/resume/{path}", headers=hr, files={"file": ("cv.pdf", b"%PDF someone's real CV")})
        assert response.status_code == 403, path
    response = demo_client.post("/resume/details", headers=hr, files={"file": ("cv.pdf", ELECTRICIAN.read_bytes())})
    assert response.json()["first_name"] == "Tarek"


def test_cv_import_needs_the_hr_side(demo_client):
    response = demo_client.post("/resume/details", files={"file": ("cv.pdf", ELECTRICIAN.read_bytes())})
    assert response.status_code == 401


def test_the_same_cv_can_be_imported_twice_without_the_visitors_texts(demo_client, hr, factory, db, monkeypatch):
    position = factory.position("Electrician")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr("app.services.resume_service.parse_resume", lambda **_: {
        "position": "Electrician", "skills": [], "education": [], "certifications": [], "years_experience": 11,
    })
    ids = []
    for _ in range(2):
        response = demo_client.post(
            "/resume/extract", headers=hr, files={"file": ("cv.pdf", ELECTRICIAN.read_bytes())},
            data={"first_name": "Rude", "last_name": "Text", "email": "x@example.com"},
        )
        assert response.status_code == 200, response.text
        ids.append(response.json()["employee_id"])
    employees = [db.get(Employee, i) for i in ids]
    assert {(e.first_name, e.position_id, e.notes) for e in employees} == {("Tarek", position.id, demo.VISITOR_NOTE)}


def test_critical_skills_can_be_changed_but_not_the_free_text(demo_client, hr, factory, db):
    ps = factory.position_skill(factory.position(), factory.skill("welding"))
    response = demo_client.put(
        f"/positionSkills/{ps.position_id}/skills/{ps.id}", headers=hr,
        json={"is_critical": True, "short_description": "rude text"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["is_critical"] is True
    assert response.json()["short_description"] != "rude text"


class TestAiLimits:
    def call(self, visit=None):
        token = ai_limits.current_visit.set(visit)
        try:
            models.Models.generate_content(None, model="m")
        finally:
            ai_limits.current_visit.reset(token)

    def test_per_visitor(self, gemini, monkeypatch):
        monkeypatch.setattr(ai_limits, "DEMO_AI_REQUESTS_PER_VISITOR", 1)
        ai_limits.reset_counts()
        first = ai_limits.Visit("a")
        self.call(first)
        self.call(first)  # the same request may need several calls
        blocked = ai_limits.Visit("a")
        with pytest.raises(ai_limits.DemoLimitError):
            self.call(blocked)
        assert blocked.limit == ai_limits.VISITOR_LIMIT
        self.call(ai_limits.Visit("b"))
        assert len(gemini) == 3

    def test_for_everyone(self, gemini, monkeypatch):
        monkeypatch.setattr(ai_limits, "DEMO_AI_CALLS_PER_DAY", 2)
        ai_limits.reset_counts()
        self.call(ai_limits.Visit("a"))
        self.call(ai_limits.Visit("b"))
        with pytest.raises(ai_limits.DemoLimitError):
            self.call(ai_limits.Visit("c"))
        assert len(gemini) == 2

    def test_the_visitor_sees_why(self, demo_client, hr, factory, gemini, monkeypatch):
        monkeypatch.setattr(ai_limits, "DEMO_AI_REQUESTS_PER_VISITOR", 0)
        monkeypatch.setattr("app.api.endpoints.employees.GEMINI_API_KEY", "test")
        ai_limits.reset_counts()
        position = factory.position()
        factory.position_skill(position, factory.skill("welding"))
        employee = factory.employee(position=position)
        response = demo_client.get(f"/employees/{employee.id}/skill-gap", headers=hr)
        assert (response.status_code, response.json()["code"]) == (429, "DEMO_LIMIT")
        assert gemini == []


def test_only_a_demo_database_is_ever_reset():
    with pytest.raises(RuntimeError):
        reset_database("postgresql+psycopg://user:pw@localhost/ai_hr_port")


@pytest.mark.parametrize("now, expected", [
    (datetime(2027, 1, 5, 0, 30, tzinfo=UTC), datetime(2027, 1, 5, 1, tzinfo=UTC)),
    (datetime(2027, 1, 5, 1, 0, tzinfo=UTC), datetime(2027, 1, 6, 1, tzinfo=UTC)),
])
def test_next_reset(now, expected):
    assert next_reset(now) == expected
