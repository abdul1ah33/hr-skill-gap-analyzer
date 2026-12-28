"""Creating an employee from a resume (the AI extraction is replaced)."""
import inspect
import json
from types import SimpleNamespace

import pytest

from app.ai import resume_matcher
from app.api.endpoints import resume as resume_endpoint
from app.models.employee import Employee
from app.models.position import Position
from app.services.position_skill_service import PositionSkillService
from app.services.resume_service import ResumeService

pytestmark = pytest.mark.integration

CANDIDATE = {
    "first_name": "Sam", "last_name": "Lee", "email": "sam@example.com", "phone": "555-1", "position": "Nurse",
    "years_experience": 3, "education": [], "certifications": [], "skills": [],
}


@pytest.fixture
def upload(client, db, hr_headers, monkeypatch):
    db.commit()  # a refused import rolls back; keep the HR user
    monkeypatch.setattr(PositionSkillService, "generate_position_skills", lambda *a, **k: [])

    def send(form=None, **changes):
        monkeypatch.setattr(ResumeService, "extract_candidate", lambda self, path: {**CANDIDATE, **changes})
        return client.post("/resume/extract", headers=hr_headers, data=form, files={"file": ("cv.pdf", b"x")})

    return send


@pytest.mark.parametrize("email", [None, "", "not an email"])
def test_a_resume_without_an_email_asks_for_one(upload, db, email):
    response = upload(email=email)

    assert response.status_code == 422
    assert response.json()["code"] == "RESUME_EMAIL_REQUIRED"
    assert db.query(Employee).count() == 0
    assert db.query(Position).count() == 0

    response = upload(form={"email": "typed@example.com"}, email=email)
    assert response.status_code == 200, response.text
    assert db.query(Employee).one().email == "typed@example.com"


def test_a_repeated_skill_keeps_its_highest_level(upload, db):
    response = upload(skills=[
        {"name": "Excel", "proficiency": "Beginner"},
        {"name": " excel ", "proficiency": "Advanced"},
        {"name": "EXCEL", "proficiency": "Intermediate"},
    ])

    assert response.status_code == 200, response.text
    skills = db.query(Employee).one().employee_skills
    assert [(s.skill.name, s.level.value) for s in skills] == [("excel", "Advanced")]


def test_an_employee_who_already_exists_is_a_conflict(upload, db):
    assert upload().status_code == 200
    response = upload(email="SAM@example.com", phone=None)

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]
    assert db.query(Employee).count() == 1


def test_values_too_long_for_the_database_do_not_fail(upload, db):
    response = upload(phone="1" * 30, education=["x" * 400, " "], skills=[{"name": "y" * 101, "proficiency": "Beginner"}])

    assert response.status_code == 200, response.text
    employee = db.query(Employee).one()
    assert employee.phone is None
    assert [len(e.description) for e in employee.education] == [255]


def test_import_runs_in_a_worker_thread():
    """An `async def` here would freeze every other request during the AI call."""
    assert not inspect.iscoroutinefunction(resume_endpoint.extract_resume)


def test_large_files_are_refused(upload, monkeypatch):
    monkeypatch.setattr(resume_endpoint, "MAX_FILE_BYTES", 0)

    assert upload().status_code == 413


# ─── Comparing the resume with the position's required skills ────────────────

RESUME = "Built web sites\nwith Django. أوامر الشراء"


@pytest.fixture
def gemini(monkeypatch):
    """The matcher's AI answer; the checks on it are the real ones."""
    def install(*skills):
        class Client:
            def __init__(self, api_key):
                self.models = self

            def generate_content(self, **kwargs):
                if skills == ("fail",):
                    raise RuntimeError("no connection")
                return SimpleNamespace(text=json.dumps({"skills": list(skills)}))

        monkeypatch.setattr(resume_matcher.genai, "Client", Client)
        monkeypatch.setattr(ResumeService, "resume_text", RESUME, raising=False)
        monkeypatch.setattr(ResumeService, "__init__", lambda self: setattr(self, "skills_checked", True))

    return install


def _shown(skill, evidence, level="Intermediate"):
    return {"skill": skill, "evidence": evidence, "shown": level is not None, "level": level}


@pytest.fixture
def web_position(factory):
    position = factory.position("Web Officer")
    for name in ("web development", "issue purchase orders", "teaching", "first aid"):
        factory.position_skill(position, factory.skill(name))
    return position


def _levels(db):
    return {row.skill.name: row.level.value for row in db.query(Employee).one().employee_skills}


def test_required_skills_shown_in_the_resume_are_added(upload, db, web_position, gemini):
    gemini(
        _shown("Web Development", "web sites with Django"),      # across a line break
        _shown("issue purchase orders", "أوامر الشراء"),
        _shown("teaching", "taught 30 students"),                  # not in the resume
        _shown("welding", "Django"),                               # not required
        _shown("first aid", "", level=None),                       # the AI says it isn't shown
    )

    response = upload(
        form={"position_id": str(web_position.id)},
        skills=[{"name": "Django", "proficiency": "Intermediate"}, {"name": "web development", "proficiency": "Beginner"}],
    )

    assert response.status_code == 200, response.text
    assert response.json()["skills_checked"] is True
    assert _levels(db) == {
        "django": "Intermediate", "web development": "Intermediate", "issue purchase orders": "Intermediate",
    }


def test_the_chosen_position_is_used_instead_of_the_resumes(upload, db, web_position, gemini):
    gemini()
    assert upload(form={"position_id": str(web_position.id)}, position=None).status_code == 200

    assert db.query(Employee).one().position_id == web_position.id
    assert db.query(Position).count() == 1


def test_an_unknown_position_is_refused(upload, db):
    assert upload(form={"position_id": "999999"}).status_code == 404
    assert db.query(Employee).count() == 0


def test_the_import_succeeds_when_the_comparison_fails(upload, db, web_position, gemini):
    gemini("fail")
    response = upload(form={"position_id": str(web_position.id)}, skills=[{"name": "Django", "proficiency": "Beginner"}])

    assert response.status_code == 200
    assert response.json()["skills_checked"] is False
    assert _levels(db) == {"django": "Beginner"}
