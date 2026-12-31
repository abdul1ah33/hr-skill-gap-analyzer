"""The gap analysis as a PDF, from the last saved report."""
import copy
import unicodedata
from datetime import date

import pypdfium2 as pdfium
import pytest

from app.models.gap_report import GapReport
from app.models.employee_skill import SkillLevel
from app.schemas.course_recommendation import SoftSkillCourse
from app.services import report_pdf_service as pdf_service
from app.services.gap_analysis_service import SkillGapService
from app.services.readiness import calculate_readiness
from app.services.translation_service import import_translations

pytestmark = pytest.mark.integration


@pytest.fixture
def employee(db, factory):
    """Has one required skill and misses another."""
    position = factory.position("Electrician")
    has, misses = factory.skill("electricity"), factory.skill("safety procedures")
    for skill in (has, misses):
        factory.position_skill(position, skill)
    employee = factory.employee(position)
    factory.employee_skill(employee, has, SkillLevel.INTERMEDIATE)
    return employee


def _save_report(db, employee, language="en", **changes) -> GapReport:
    """A saved report as the gap analysis writes it, without calling the AI."""
    service = SkillGapService()
    diff = service.comparison_service.compare_employee_to_position(db=db, employee_id=employee.id)
    readiness = calculate_readiness(diff["matched"] + diff["needs_improvement"] + diff["unmatched"])
    gap_analysis = {
        "managerial_summary": "Solid basics 🙂 in electricity.",
        "core_strengths": ["Reads wiring plans."],
        "upskill_pathways": [{
            "skill": "safety procedures", "gap_type": "Unmatched", "priority": "Essential",
            "tactical_steps": ["Join a safety round.", "Write a checklist."],
            "estimated_timeline": "4 weeks", "suggested_resources": ["Safety manual"],
        }],
        "bonus_skills_analysis": [],
        "reconciled_skills": [],
        "score_limit": readiness.limit._asdict() if readiness.limit else None,
    }
    report = GapReport(
        employee_id=employee.id, job_title=employee.position.title, language=language,
        input_hash=service._input_hash(employee.position.title, diff, None),
        readiness_score=readiness.score, readiness_status=readiness.status,
        skill_diff=diff, gap_analysis={**gap_analysis, **changes},
    )
    db.add(report)
    db.commit()
    return report


def _get(client, employee, headers, language="en", **params):
    return client.get(
        f"/employees/{employee.id}/skill-gap/pdf", params=params, headers={**headers, "Accept-Language": language},
    )


def _pages(content: bytes) -> list[str]:
    with pdfium.PdfDocument(content) as document:
        return [page.get_textpage().get_text_bounded() for page in document]


def _text(content: bytes) -> str:
    text = " ".join(_pages(content))
    return " ".join(unicodedata.normalize("NFKC", text).split())


def test_the_pdf_has_the_saved_report(client, db, employee, hr_headers):
    report = _save_report(db, employee)
    report.courses = {
        "summary": "", "unaddressed_gaps": [],
        "recommended_courses": [{
            "course_id": 1, "title": "Safety at work", "start_date": "2020-01-05", "end_date": "2020-01-09",
            "addressed_gaps": ["safety procedures"], "priority": "Essential", "justification": "",
        }],
    }
    db.commit()

    response = _get(client, employee, hr_headers)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    text = _text(response.content)
    for expected in (
        "Skill Gap Analysis Report", f"Test {employee.last_name}", "Electrician", "50 out of 100", "Needs Upskilling",
        "Solid basics in electricity.", "Reads wiring plans.", "Join a safety round.", "Expected time: 4 weeks",
        "Safety at work", "ended 9 January 2020", "has not been taken yet", "HR representative", "Direct manager",
    ):
        assert expected in text
    assert "out of date" not in text


def test_no_saved_report(client, db, employee, hr_headers):
    _save_report(db, employee, language="en")

    response = _get(client, employee, hr_headers, language="ar")

    assert (response.status_code, response.json()["code"]) == (409, "NO_SAVED_REPORT")


def test_an_outdated_report_is_only_given_on_request_and_says_so(client, db, factory, employee, hr_headers):
    _save_report(db, employee)
    factory.position_skill(employee.position, factory.skill())
    db.commit()

    response = _get(client, employee, hr_headers)
    assert (response.status_code, response.json()["code"]) == (409, "REPORT_OUTDATED")

    response = _get(client, employee, hr_headers, allow_outdated=True)
    assert response.status_code == 200
    assert "may be out of date" in _text(response.content)


def test_the_score_limit_is_explained(client, db, employee, hr_headers):
    _save_report(db, employee, score_limit={"score_without_limit": 81, "missing_skills": ["safety procedures"]})

    text = _text(_get(client, employee, hr_headers).content)

    assert "No course suggestions were saved" in text
    assert "these essential skills are missing: safety procedures. Without this limit it would be 81" in text


def test_critical_skills_give_an_alert(client, db, employee, hr_headers):
    _save_report(db, employee)
    assert "Critical skills" not in _text(_get(client, employee, hr_headers).content)

    for row in employee.position.position_skills:
        row.is_critical = True
    db.commit()

    response = _get(client, employee, hr_headers)
    # Marking skills doesn't make the saved report out of date
    assert response.status_code == 200
    text = _text(response.content)
    assert "Critical skills alert" in text and "safety procedures: missing (required: Intermediate)" in text
    assert "electricity: missing" not in text
    assert "without supervision" in text


def test_arabic(client, db, employee, hr_headers):
    import_translations(db, {"Electrician": "فني كهرباء", "electricity": "الكهرباء", "safety procedures": "إجراءات السلامة"})
    _save_report(db, employee, language="ar", managerial_summary="أساس جيد في الكهرباء.")

    response = _get(client, employee, hr_headers, language="ar")

    assert response.status_code == 200
    # Extracted Arabic comes back in drawing order, so only its letters are compared
    letters = sorted(set(_text(response.content)))
    assert {"ك", "ه", "ر", "ب"} <= set(letters)
    assert "Skill Gap Analysis Report" not in _text(response.content)


def test_every_text_has_an_arabic_translation():
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(pdf_service))
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) == "t" and node.args:
            used |= {n.value for n in ast.walk(node.args[0]) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    # Keys inside subscripts, such as pathway["priority"], are not texts
    used -= {"severity", "priority", "required_level", "employee_level"}
    assert used and used <= pdf_service.ARABIC.keys()
    assert set(pdf_service.ALERTS.values()) <= pdf_service.ARABIC.keys()
    assert {"Critical skills alert", "Critical skills to check"} <= pdf_service.ARABIC.keys()
    assert set(pdf_service.SOFT_STATUS.values()) <= pdf_service.ARABIC.keys()


def test_long_reports_with_soft_skills_fill_several_pages(client, db, factory, employee, hr_headers, monkeypatch):
    from app.soft_skills.schemas import SoftSkillEntry, SoftSkillSection

    skill = dict(construct_id="teamwork", definition="", habits=["Ask for feedback every week."] * 3)
    course = SoftSkillCourse(course_id=1, title="Teamwork basics", estimated_hours=None,
                             start_date=date(2020, 1, 1), end_date=date(2020, 1, 5), justification="")
    monkeypatch.setattr(pdf_service, "saved_soft_courses", lambda *_: {"teamwork": [course]})
    monkeypatch.setattr(pdf_service, "employee_section", lambda *_: SoftSkillSection.model_construct(
        score=80, status="some_gaps", tested=2, total=8, note="Based on O*NET.", skills=[
            SoftSkillEntry.model_construct(**skill, name="Teamwork", status="needs_improvement",
                                           assessed_level="Beginner", required_level="Advanced"),
            SoftSkillEntry.model_construct(**skill, name="Integrity", status="needs_improvement",
                                           assessed_level=None, required_level="Beginner"),
        ],
    ))
    report = _save_report(db, employee)
    pathways = copy.deepcopy(report.gap_analysis["upskill_pathways"])
    pathways[0]["tactical_steps"] = ["A long step that describes what to do. " * 6] * 25
    report.gap_analysis = {**report.gap_analysis, "upskill_pathways": pathways}
    db.commit()

    content = _get(client, employee, hr_headers).content

    text = _text(content)
    assert "Soft Skills Score: Some gaps for this job" in text and "Not shown" in text
    assert "Course: Teamwork basics" in text and "ended 5 January 2020" in text
    assert "How to improve: Teamwork" in text and "Based on 2 of 8 soft skills." in text
    pages = _pages(content)
    assert len(pages) >= 4
    assert f"{len(pages)} / {len(pages)}" in pages[-1]


def test_only_hr(client, db, factory, employee):
    _save_report(db, employee)
    headers = factory.auth_headers(factory.user("Employee", employee))
    assert _get(client, employee, headers).status_code == 403
