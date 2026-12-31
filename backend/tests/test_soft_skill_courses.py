"""GET /soft-skill-courses: the company's own courses for soft skills"""
import json
from datetime import date, timedelta

import pytest
from google.genai.errors import ServerError

from app.ai import gemini, soft_course_matcher
from app.api.endpoints import soft_skill_courses
from app.models.course import Course
from app.services.soft_course_service import saved_soft_courses
from app.soft_skills.constructs import CONSTRUCTS

URL = "/soft-skill-courses"
YESTERDAY = date.today() - timedelta(days=1)


@pytest.fixture
def ai(monkeypatch):
    """A fake Gemini: returns one answer per call and records the prompts."""
    class Models:
        def __init__(self):
            self.answers, self.prompts = [], []

        def generate_content(self, model, contents, config):
            self.prompts.append(contents)
            if not self.answers:
                raise ServerError(503, {"error": {"code": 503, "message": "busy", "status": "UNAVAILABLE"}})
            return type("Response", (), {"text": json.dumps({"matches": self.answers.pop(0)})})()

    models = Models()
    monkeypatch.setattr(soft_skill_courses, "GEMINI_API_KEY", "test")
    monkeypatch.setattr(soft_course_matcher.genai, "Client", lambda api_key: type("Client", (), {"models": models})())
    monkeypatch.setattr(gemini.time, "sleep", lambda seconds: None)
    return models


def _course(db, title, **fields):
    course = Course(title=title, **fields)
    db.add(course)
    db.flush()
    return course


def _match(skill, course_id, fit="Direct Match"):
    return {
        "soft_skill_id": skill, "catalog_id": str(course_id), "fit_strength": fit,
        "reason_en": "Practises it.", "reason_ar": "تدرّب عليها.",
    }


def test_one_answer_serves_both_languages_until_the_catalog_changes(client, db, hr_headers, ai):
    course = _course(db, "مهارات الاتصال", start_date=date.today())
    ai.answers = [[_match("collaboration", course.id)]]

    english = client.get(URL, headers=hr_headers)
    arabic = client.get(URL, headers={**hr_headers, "Accept-Language": "ar"})

    assert english.status_code == 200, english.text
    [item] = english.json()["collaboration"]
    assert (item["course_id"], item["title"], item["justification"]) == (course.id, "مهارات الاتصال", "Practises it.")
    assert arabic.json()["collaboration"][0]["justification"] == "تدرّب عليها."
    assert list(english.json()) == ["collaboration"]
    assert len(ai.prompts) == 1

    _course(db, "Leadership")
    ai.answers = [[]]
    assert saved_soft_courses(db) is None
    assert client.get(URL, headers=hr_headers).json() == {}
    assert len(ai.prompts) == 2


def test_ended_courses_are_only_asked_about_for_the_remaining_skills(client, db, hr_headers, ai):
    current = _course(db, "Current course")
    ended = _course(db, "Ended course", end_date=YESTERDAY)
    ai.answers = [[_match("collaboration", current.id)], [_match("integrity", ended.id)]]

    body = client.get(URL, headers=hr_headers).json()

    assert {skill: [c["title"] for c in courses] for skill, courses in body.items()} == {
        "collaboration": ["Current course"], "integrity": ["Ended course"],
    }
    first, second = ai.prompts
    assert "Ended course" not in first and all(f'"{c}"' in first for c in CONSTRUCTS)
    assert "Current course" not in second and '"collaboration"' not in second


def test_invented_answers_are_dropped_and_the_best_two_kept(client, db, hr_headers, ai):
    a, b, c = (_course(db, title) for title in "ABC")
    ai.answers = [[
        _match("collaboration", 999999), _match("juggling", a.id),
        _match("collaboration", a.id, "Strong Partial Match"), _match("collaboration", b.id, "Strong Partial Match"),
        _match("collaboration", c.id), _match("collaboration", c.id),
    ]]

    body = client.get(URL, headers=hr_headers).json()

    assert {skill: [course["title"] for course in courses] for skill, courses in body.items()} == {"collaboration": ["C", "A"]}


def test_a_failed_call_saves_nothing(client, db, hr_headers, ai):
    _course(db, "Current course")

    assert client.get(URL, headers=hr_headers).status_code == 503
    assert saved_soft_courses(db) is None


def test_a_company_without_courses_needs_no_ai(client, hr_headers, ai):
    assert client.get(URL, headers=hr_headers).json() == {}
    assert ai.prompts == []


def test_only_hr(client, factory):
    headers = factory.auth_headers(factory.user("Employee", factory.employee(factory.position("Clerk"))))

    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=headers).status_code == 403
