"""Gap analysis endpoint and Gemini retries."""

import pytest
from google.genai.errors import ServerError

from app.ai import gap_analysis_ai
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

    def run(employee, reconciled=(), query=""):
        def fake_report(**kwargs):
            run.calls += 1
            return {"managerial_summary": f"Report {run.calls}", "reconciled_skills": list(reconciled)}

        monkeypatch.setattr(gap_analysis_service, "generate_gap_report", fake_report)
        return client.get(f"/employees/{employee.id}/skill-gap{query}", headers=hr_headers)

    run.calls = 0
    return run


def _same_skill(target, own, status="Matched"):
    return {"target_skill": target, "employee_skill": own, "match_status": status, "justification": "Same skill."}


@pytest.mark.parametrize("level, ai_status, still_a_gap, score", [
    (SkillLevel.BEGINNER, "Needs Improvement", True, 50),
    (SkillLevel.INTERMEDIATE, "Matched", False, 100),
    # The AI compared the levels wrongly: the code decides
    (SkillLevel.BEGINNER, "Matched", True, 50),
    (SkillLevel.INTERMEDIATE, "Needs Improvement", False, 100),
])
def test_reconciled_skill_stays_a_gap_only_when_the_level_is_too_low(
    factory, analyse, level, ai_status, still_a_gap, score,
):
    position = factory.position()
    factory.position_skill(position, factory.skill("procurement"))
    employee = factory.employee(position)
    factory.employee_skill(employee, factory.skill("strategic procurement"), level)

    body = analyse(employee, [_same_skill("Procurement", "Strategic Procurement", ai_status)]).json()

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


def test_position_without_required_skills_is_a_clear_error(factory, analyse):
    response = analyse(factory.employee())

    assert response.status_code == 409
    assert "no required skills" in response.json()["detail"]
    assert analyse.calls == 0
