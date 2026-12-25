"""Course matching module: prompt contents, output checks and Gemini retries."""
import json

import pytest
from google.genai.errors import ServerError

from app.ai import course_recommender
from app.ai.course_recommender import extract_gaps_from_analysis, recommend_courses

CATALOG = [
    {"catalog_id": "1", "course_code": "C1", "course_name": "قواعد البيانات SQL", "category": "IT", "hours": 25},
    {"catalog_id": "2", "course_code": None, "course_name": "Python Basics", "category": None, "hours": None},
]

ANALYSIS = {
    "employee_name": "Private Person",
    "job_title": "Data Specialist",
    "skill_diff": {
        "matched": [{"skill": "excel", "employee_level": "Advanced", "required_level": "Beginner"}],
        "needs_improvement": [
            {"skill": "sql", "employee_level": "Beginner", "required_level": "Advanced", "priority": "Essential"},
        ],
        "unmatched": [
            {"skill": "python", "employee_level": "None", "required_level": "Beginner", "priority": "Optional"},
        ],
        "additional_skills": [{"skill": "ms word", "employee_level": "Intermediate"}],
    },
}


def _course(catalog_id="1", code="C1", name="قواعد البيانات SQL", gaps=("sql",)):
    return {
        "catalog_id": catalog_id, "course_code": code, "course_name": name,
        "addressed_gaps": list(gaps), "priority": "Optional",
        "fit_strength": "Direct Match", "justification": "Teaches it.",
    }


@pytest.fixture
def fake_gemini(monkeypatch):
    class Models:
        answer = {"recommended_courses": [], "unaddressed_gaps": []}
        failures = 0
        calls = 0
        prompt = ""

        def generate_content(self, model, contents, config):
            self.calls += 1
            self.prompt = contents
            if self.calls <= self.failures:
                raise ServerError(503, {"error": {"code": 503, "message": "busy", "status": "UNAVAILABLE"}})
            return type("Response", (), {"text": json.dumps(self.answer)})()

    models = Models()
    monkeypatch.setattr(
        course_recommender.genai, "Client", lambda api_key: type("Client", (), {"models": models})(),
    )
    monkeypatch.setattr(course_recommender.time, "sleep", lambda seconds: None)
    return models


def _run():
    return recommend_courses(ANALYSIS, CATALOG, api_key="test")


def test_additional_skills_count_as_existing_skills():
    context = extract_gaps_from_analysis(ANALYSIS)

    assert [gap["skill"] for gap in context["skill_gaps"]] == ["sql", "python"]
    assert {s["skill"]: s["employee_level"] for s in context["existing_skills"]} == {
        "excel": "Advanced", "ms word": "Intermediate",
    }


def test_employee_name_is_never_sent(fake_gemini, caplog):
    caplog.set_level("INFO")
    _run()

    assert "ms word" in fake_gemini.prompt
    assert "Private Person" not in fake_gemini.prompt
    assert "Private Person" not in caplog.text


def test_valid_course_is_returned_with_every_gap_accounted_for(fake_gemini):
    fake_gemini.answer = {"recommended_courses": [_course()], "unaddressed_gaps": []}

    report = _run()

    [course] = report["recommended_courses"]
    assert (course["catalog_id"], course["addressed_gaps"], course["priority"]) == ("1", ["sql"], "Essential")
    assert [gap["skill"] for gap in report["unaddressed_gaps"]] == ["python"]
    assert report["recommendation_summary"].startswith("1 of 2 skill gaps covered")


@pytest.mark.parametrize("bad", [
    _course(catalog_id="99"),
    _course(name="Invented Course"),
    _course(code="C2"),
    _course(gaps=["cooking"]),
])
def test_invented_answers_are_dropped(fake_gemini, bad):
    fake_gemini.answer = {"recommended_courses": [bad], "unaddressed_gaps": []}

    report = _run()

    assert report["recommended_courses"] == []
    assert {gap["skill"] for gap in report["unaddressed_gaps"]} == {"sql", "python"}
    assert report["recommendation_summary"].startswith("0 of 2")


def test_temporary_server_errors_are_retried(fake_gemini):
    fake_gemini.failures = 2

    assert _run() is not None
    assert fake_gemini.calls == 3


def test_gives_up_after_max_attempts(fake_gemini):
    fake_gemini.failures = 10

    assert _run() is None
    assert fake_gemini.calls == course_recommender.MAX_ATTEMPTS


def test_no_gaps_or_no_catalog_needs_no_ai_call(fake_gemini):
    no_gaps = recommend_courses({"skill_diff": {}}, CATALOG, api_key="test")
    no_catalog = recommend_courses(ANALYSIS, [], api_key="test")

    assert no_gaps["unaddressed_gaps"] == []
    assert len(no_catalog["unaddressed_gaps"]) == 2
    assert fake_gemini.calls == 0
