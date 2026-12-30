"""Creating an employee from a resume (the AI extraction is replaced)."""
import inspect
import json
from types import SimpleNamespace

import pytest

from app.ai import resume_matcher
from app.ai.resume_parser import CandidateProfile
from app.api.endpoints import resume as resume_endpoint
from app.models.employee import Employee
from app.models.position import Position
from app.services.position_skill_service import PositionSkillService
from app.services import resume_service
from app.services.pdf_extractor import PDFService

pytestmark = pytest.mark.integration

CANDIDATE = {
    "position": "Nurse", "years_experience": 3, "education": [], "certifications": [], "skills": [],
}
CONTACT = {"first_name": "Sam", "last_name": "Lee", "email": "sam@example.com", "phone": "0100 123 4567"}
TEXT = "Sam Lee\nsam@example.com | 0100 123 4567\nNurse at Delta Clinic\nSam knows Excel"


@pytest.fixture
def upload(client, db, hr_headers, monkeypatch):
    db.commit()  # a refused import rolls back; keep the HR user
    monkeypatch.setattr(PositionSkillService, "generate_position_skills", lambda *a, **k: [])

    def send(form=None, text=TEXT, step="extract", **changes):
        def parse(raw_text, api_key):
            send.sent.append(raw_text)
            return {**CANDIDATE, **changes}

        monkeypatch.setenv("GEMINI_API_KEY", "test")
        monkeypatch.setattr(resume_service, "parse_resume", parse)
        monkeypatch.setattr(PDFService, "extract_text", lambda self, path: text)
        data = None if step == "details" else {**CONTACT, **(form or {})}
        return client.post(f"/resume/{step}", headers=hr_headers, data=data, files={"file": ("cv.pdf", b"x")})

    send.sent = []

    return send


def test_hr_confirms_the_details_and_the_ai_never_gets_them(upload, db):
    response = upload(step="details")
    assert response.status_code == 200, response.text
    assert response.json() == CONTACT
    assert upload.sent == [] and db.query(Employee).count() == 0

    preview = upload(step="preview").json()["text"]
    assert preview == "[NAME]\n[EMAIL] | [PHONE]\nNurse at Delta Clinic\n[NAME] knows Excel"
    assert upload.sent == []

    assert upload().status_code == 200
    assert upload.sent == [preview]
    employee = db.query(Employee).one()
    assert {key: getattr(employee, key) for key in CONTACT} == CONTACT


def test_a_corrected_name_hides_both_forms(upload, db):
    upload(form={"first_name": "Samuel", "also_hide": "delta clinic, other"})
    assert "Sam Lee" not in upload.sent[0] and "Delta" not in upload.sent[0]
    assert db.query(Employee).one().first_name == "Samuel"


@pytest.mark.parametrize("form", [{"email": ""}, {"email": "not an email"}, {"first_name": " "}, {"last_name": ""}])
def test_the_name_and_a_real_email_are_required(upload, db, form):
    assert upload(form=form).status_code == 422
    assert upload.sent == [] and db.query(Employee).count() == 0


@pytest.mark.parametrize("step", ["details", "preview", "extract"])
def test_arabic_resumes_are_refused_before_any_ai_call(upload, db, step):
    response = upload(step=step, text="سام لي\nممرض في عيادة الدلتا")
    assert response.status_code == 422
    assert response.json()["code"] == "ARABIC_RESUME"
    assert upload.sent == [] and db.query(Employee).count() == 0


def test_placeholders_are_not_saved(upload, db):
    upload(
        position="Nurse [HIDDEN]", education=["Nursing, [NAME]", "[HIDDEN]"],
        skills=[{"name": "[NAME] skill", "proficiency": "Beginner"}, {"name": "Excel", "proficiency": "Beginner"}],
    )
    employee = db.query(Employee).one()
    assert employee.position.title == "Nurse"
    assert [e.description for e in employee.education] == ["Nursing"]
    assert [s.skill.name for s in employee.employee_skills] == ["excel"]


def test_the_ai_schema_has_no_personal_fields():
    assert not {"first_name", "last_name", "email", "phone"} & set(CandidateProfile.model_fields)


def test_text_is_read_from_a_real_pdf(tmp_path):
    from fpdf import FPDF

    pdf = FPDF()
    for page in ("Noha Saad, Technician", "Second page"):
        pdf.add_page()
        pdf.set_font("Helvetica")
        pdf.cell(text=page)
    pdf.output(str(tmp_path / "cv.pdf"))
    assert PDFService().extract_text(tmp_path / "cv.pdf") == "Noha Saad, Technician\nSecond page"

    (tmp_path / "bad.pdf").write_bytes(b"not a pdf")
    with pytest.raises(ValueError):
        PDFService().extract_text(tmp_path / "bad.pdf")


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
    response = upload(form={"email": "SAM@example.com", "phone": ""})

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]
    assert db.query(Employee).count() == 1


def test_values_too_long_for_the_database_do_not_fail(upload, db):
    response = upload(form={"phone": ""}, education=["x" * 400, " "], skills=[{"name": "y" * 101, "proficiency": "Beginner"}])

    assert response.status_code == 200, response.text
    employee = db.query(Employee).one()
    assert employee.phone is None
    assert [len(e.description) for e in employee.education] == [255]


def test_import_runs_in_a_worker_thread():
    """An `async def` here would freeze every other request during the AI call."""
    for endpoint in (resume_endpoint.find_details, resume_endpoint.preview, resume_endpoint.extract_resume):
        assert not inspect.iscoroutinefunction(endpoint)


def test_large_files_are_refused(upload, monkeypatch):
    monkeypatch.setattr(resume_endpoint, "MAX_FILE_BYTES", 0)

    assert upload().status_code == 413


# ─── Comparing the resume with the position's required skills ────────────────

RESUME = "Sam Lee\nBuilt web sites\nwith Django. Prepared purchase orders"


@pytest.fixture
def gemini(monkeypatch):
    """The matcher's AI answer; the checks on it are the real ones."""
    def install(*skills):
        class Client:
            def __init__(self, api_key):
                self.models = self

            def generate_content(self, **kwargs):
                assert "Sam" not in kwargs["contents"]
                if skills == ("fail",):
                    raise RuntimeError("no connection")
                return SimpleNamespace(text=json.dumps({"skills": list(skills)}))

        monkeypatch.setattr(resume_matcher.genai, "Client", Client)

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
        _shown("issue purchase orders", "purchase orders"),
        _shown("teaching", "taught 30 students"),                  # not in the resume
        _shown("welding", "Django"),                               # not required
        _shown("first aid", "", level=None),                       # the AI says it isn't shown
    )

    response = upload(
        text=RESUME,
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


@pytest.mark.parametrize("title, existing, found", [
    ("nurse", "Nurse", True),
    ("Senior Nurse", "Nurse", True),
    ("Sr. Nurse", "Nurse", True),
    ("Senior Nurse", "Head Nurse", False),
    ("Nurse_", "NurseX", False),  # "_" is not a wildcard
])
def test_the_companys_own_position_is_found_by_the_resumes_job_title(upload, db, factory, title, existing, found):
    own = factory.position(existing)
    assert upload(position=title).status_code == 200
    assert (db.query(Employee).one().position_id == own.id) is found


def test_a_senior_position_of_the_company_goes_first(upload, db, factory):
    factory.position("Nurse")
    senior = factory.position("Senior Nurse")
    upload(position="Senior Nurse")
    assert db.query(Employee).one().position_id == senior.id


def test_an_unknown_position_is_refused(upload, db):
    assert upload(form={"position_id": "999999"}).status_code == 404
    assert db.query(Employee).count() == 0


def test_the_import_succeeds_when_the_comparison_fails(upload, db, web_position, gemini):
    gemini("fail")
    response = upload(form={"position_id": str(web_position.id)}, skills=[{"name": "Django", "proficiency": "Beginner"}])

    assert response.status_code == 200
    assert response.json()["skills_checked"] is False
    assert _levels(db) == {"django": "Beginner"}


def test_both_resume_calls_get_todays_date(monkeypatch):
    # "2016 - Present" can only be counted with it
    from datetime import date
    from types import SimpleNamespace

    from app.ai import resume_matcher, resume_parser

    sent = []

    def answer(*args, **kwargs):
        sent.append(kwargs["contents"])
        return SimpleNamespace(text='{"skills": []}')

    for module in (resume_matcher, resume_parser):
        monkeypatch.setattr(module, "generate_with_retry", answer)
        monkeypatch.setattr(module.genai, "Client", lambda **kwargs: None)

    resume_matcher.match_resume_to_skills("Cleaner, 2016 - Present", "Cleaner", ["cleaning"], "key")
    with pytest.raises(Exception):  # the fake answer has no profile; only what was sent matters
        resume_parser.parse_resume("Cleaner, 2016 - Present", "key")

    assert len(sent) == 2
    assert all(date.today().isoformat() in text for text in sent)
