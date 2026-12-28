"""Creating an employee from a resume (the AI extraction is replaced)."""
import inspect

import pytest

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
