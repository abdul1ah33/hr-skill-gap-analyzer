"""Gap analysis endpoint and Gemini retries."""

import json
from types import SimpleNamespace

import pytest
from google.genai.errors import ServerError

from app.ai import gap_analysis_ai, skill_matcher
from app.api.endpoints import employees as employees_endpoint
from app.models.employee_skill import SkillLevel
from app.services import gap_analysis_service


def test_skill_gap_returns_503_when_the_ai_call_fails(client, factory, hr_headers, monkeypatch):
    position = factory.position()
    factory.position_skill(position, factory.skill())
    employee = factory.employee(position)
    monkeypatch.setattr(employees_endpoint, "GEMINI_API_KEY", "test")
    monkeypatch.setattr(gap_analysis_service, "generate_gap_report", lambda **kwargs: None)

    response = client.get(f"/employees/{employee.id}/skill-gap", headers=hr_headers)

    assert response.status_code == 503
    assert "try again" in response.json()["detail"]


class _FakeModels:
    def __init__(self, failures: int):
        self.failures = failures
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.calls <= self.failures:
            raise ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})

        class Response:
            text = '{"managerial_summary": "Fine."}'

        return Response()


@pytest.fixture
def fake_gemini(monkeypatch):
    def install(failures: int) -> _FakeModels:
        models = _FakeModels(failures)

        class Client:
            def __init__(self, api_key):
                self.models = models

        monkeypatch.setattr(gap_analysis_ai.genai, "Client", Client)
        monkeypatch.setattr(gap_analysis_ai.time, "sleep", lambda seconds: None)
        return models

    return install


def test_gap_report_retries_temporary_server_errors(fake_gemini):
    models = fake_gemini(failures=2)

    report = gap_analysis_ai.generate_gap_report("Engineer", {}, api_key="test")

    assert models.calls == 3
    assert report["managerial_summary"] == "Fine."


def test_gap_report_gives_up_after_max_attempts(fake_gemini):
    models = fake_gemini(failures=10)

    report = gap_analysis_ai.generate_gap_report("Engineer", {}, api_key="test")

    assert models.calls == gap_analysis_ai.MAX_ATTEMPTS
    assert report is None


# ─── Reconciled skills, score and saved reports ──────────────────────────────

@pytest.fixture
def analyse(client, hr_headers, monkeypatch):
    """Call the endpoint with a fake AI report; analyse.calls counts AI calls."""
    monkeypatch.setattr(employees_endpoint, "GEMINI_API_KEY", "test")

    def run(employee, reconciled=(), query="", skip_steps=()):
        """skip_steps: for each AI call, whether the report has no steps."""
        def fake_report(**kwargs):
            run.calls += 1
            run.diffs.append(kwargs["skill_diff"])
            gaps = kwargs["skill_diff"]["needs_improvement"] + kwargs["skill_diff"]["unmatched"]
            no_steps = len(skip_steps) >= run.calls and skip_steps[run.calls - 1]
            return {
                "managerial_summary": f"Report {run.calls}",
                "upskill_pathways": [] if no_steps else [{"skill": gap["skill"]} for gap in gaps],
            }

        monkeypatch.setattr(gap_analysis_service, "generate_gap_report", fake_report)
        monkeypatch.setattr(gap_analysis_service, "match_same_skills", lambda **kwargs: reconciled)
        return client.get(f"/employees/{employee.id}/skill-gap{query}", headers=hr_headers)

    run.calls = 0
    run.diffs = []
    return run


def _same_skill(target, own):
    return {"target_skill": target, "employee_skill": own, "justification": "Same skill."}


@pytest.mark.parametrize("level, still_a_gap, score", [
    (SkillLevel.BEGINNER, True, 50),
    (SkillLevel.INTERMEDIATE, False, 100),
])
def test_reconciled_skill_stays_a_gap_only_when_the_level_is_too_low(
    factory, analyse, level, still_a_gap, score,
):
    position = factory.position()
    factory.position_skill(position, factory.skill("procurement"))
    employee = factory.employee(position)
    factory.employee_skill(employee, factory.skill("strategic procurement"), level)

    body = analyse(employee, [_same_skill("Procurement", "Strategic Procurement")]).json()

    diff = body["skill_diff"]
    assert diff["unmatched"] == []
    assert diff["additional_skills"] == []
    gaps = [(g["skill"], g["employee_level"], g["matched_via"]) for g in diff["needs_improvement"]]
    assert gaps == ([("procurement", "Beginner", "strategic procurement")] if still_a_gap else [])
    assert body["gap_analysis"]["readiness_score"] == score
    assert body["gap_analysis"]["reconciled_skills"][0]["match_status"] == (
        "Needs Improvement" if still_a_gap else "Matched"
    )


def test_a_match_with_an_invented_skill_is_dropped(factory, analyse):
    position = factory.position()
    factory.position_skill(position, factory.skill("procurement"))

    body = analyse(factory.employee(position), [_same_skill("Procurement", "Buying")]).json()

    assert [g["skill"] for g in body["skill_diff"]["unmatched"]] == ["procurement"]
    assert body["gap_analysis"]["reconciled_skills"] == []
    assert body["gap_analysis"]["readiness_score"] == 0


def test_the_report_is_saved_until_the_skills_change(factory, analyse):
    position = factory.position()
    skill = factory.skill()
    factory.position_skill(position, skill)
    employee = factory.employee(position)

    first = analyse(employee).json()
    assert first["generated_at"]
    assert analyse(employee).json() == first
    assert analyse.calls == 1

    assert analyse(employee, query="?refresh=true").json()["gap_analysis"]["managerial_summary"] == "Report 2"

    factory.employee_skill(employee, skill, SkillLevel.INTERMEDIATE)
    changed = analyse(employee).json()
    assert analyse.calls == 3
    assert changed["gap_analysis"]["readiness_score"] == 100


def test_the_report_says_when_a_missing_skill_limits_the_score(factory, analyse):
    position = factory.position()
    employee = factory.employee(position)
    for _ in range(9):
        known = factory.skill()
        factory.position_skill(position, known)
        factory.employee_skill(employee, known, SkillLevel.ADVANCED)
    factory.position_skill(position, factory.skill("fire safety"))

    report = analyse(employee).json()["gap_analysis"]

    assert (report["readiness_score"], report["readiness_status"]) == (74, "Needs Upskilling")
    assert report["score_limit"] == {"score_without_limit": 90, "missing_skills": ["fire safety"]}


def test_position_without_required_skills_is_a_clear_error(factory, analyse):
    response = analyse(factory.employee())

    assert response.status_code == 409
    assert "no required skills" in response.json()["detail"]
    assert analyse.calls == 0


def _steps(body):
    return [pathway["skill"] for pathway in body["gap_analysis"]["upskill_pathways"]]


def test_a_report_without_steps_is_written_again(factory, analyse):
    position = factory.position()
    factory.position_skill(position, factory.skill("welding"))

    body = analyse(factory.employee(position), skip_steps=[True, False]).json()

    assert analyse.calls == 2
    assert _steps(body) == ["welding"]


def test_the_report_is_written_from_the_corrected_comparison(factory, analyse):
    position = factory.position()
    factory.position_skill(position, factory.skill("procurement"))
    factory.position_skill(position, factory.skill("welding"))
    employee = factory.employee(position)
    factory.employee_skill(employee, factory.skill("strategic procurement"), SkillLevel.ADVANCED)

    body = analyse(employee, [_same_skill("procurement", "strategic procurement")]).json()

    assert analyse.calls == 1
    assert [entry["skill"] for entry in analyse.diffs[0]["matched"]] == ["procurement"]
    assert analyse.diffs[0]["additional_skills"] == []
    assert _steps(body) == ["welding"]
    assert len(body["gap_analysis"]["reconciled_skills"]) == 1


def test_no_report_when_the_skill_matching_fails(factory, analyse):
    """The score would be too low, so it's better to show an error."""
    position = factory.position()
    factory.position_skill(position, factory.skill("welding"))

    assert analyse(factory.employee(position), reconciled=None).status_code == 503
    assert analyse.calls == 0


def test_skill_matching_drops_answers_without_a_match(monkeypatch):
    pairs = [
        {"required_skill": "nlp", "employee_skill": "natural language processing", "reason": "Abbreviation."},
        {"required_skill": "welding", "employee_skill": None, "reason": ""},
    ]
    monkeypatch.setattr(skill_matcher.genai, "Client", lambda api_key: None)
    monkeypatch.setattr(
        skill_matcher, "generate_with_retry", lambda *a, **k: SimpleNamespace(text=json.dumps({"pairs": pairs})),
    )

    assert skill_matcher.match_same_skills("Engineer", ["nlp", "welding"], ["natural language processing"], "key") == [
        {"target_skill": "nlp", "employee_skill": "natural language processing", "justification": "Abbreviation."},
    ]
    # Nothing to compare: no AI call
    monkeypatch.setattr(skill_matcher, "generate_with_retry", None)
    assert skill_matcher.match_same_skills("Engineer", ["nlp"], [], "key") == []
