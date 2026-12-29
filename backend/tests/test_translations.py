"""Arabic: names, test questions, soft skills texts and reports."""

import json
from pathlib import Path

import pytest

from app.ai import gap_analysis_ai
from app.api.endpoints import employees as employees_endpoint
from app.models.employee_skill import SkillLevel
from app.services import gap_analysis_service
from app.services.translation_service import (
    TRANSLATIONS_DIR,
    find_translations,
    import_translation_files,
    import_translations,
)
from app.soft_skills import insights
from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.insights import NOTE, _pattern_texts, load_insights_library

ARABIC = {"Accept-Language": "ar"}


def test_translations_ignore_capitals_and_are_replaced_on_a_new_import(db):
    import_translations(db, {"Electrician": "كهربائي"})
    import_translations(db, {"electrician": "فني كهرباء"})
    assert find_translations(db, ["ELECTRICIAN ", "Plumber"]) == {"ELECTRICIAN ": "فني كهرباء"}


def test_names_for_the_website(client, db, factory, hr_headers):
    factory.position("Electrician")
    factory.skill("first aid")
    import_translations(db, {"Electrician": "فني كهرباء", "first aid": "الإسعافات الأولية", "unused": "غير مستخدم"})

    names = client.get("/translations/names", headers=hr_headers).json()

    assert names == {"Electrician": "فني كهرباء", "first aid": "الإسعافات الأولية"}
    assert client.get("/translations/names").status_code == 401


# ─── Tests ───────────────────────────────────────────────────────────────────

def _questions(client, headers):
    session = client.post("/assessments", headers=headers).json()
    headers["X-Assessment-Session"] = session["session_token"]
    return [q for skill in session["assessment"]["skills"] for q in skill["questions"]]


def test_a_question_is_arabic_only_when_all_its_answers_are(client, db, factory):
    skill = factory.skill("first aid")
    factory.bank_questions(skill)
    position = factory.position()
    factory.position_skill(position, skill)
    headers = factory.auth_headers(factory.user(employee=factory.employee(position)))
    first, second, *rest = _questions(client, headers)
    texts = [q["question_text"] for q in (first, second)]
    options = [option["text"] for q in (first, second) for option in q["options"]]
    # The last answer of the second question has no translation
    import_translations(db, {text: f"ع {text}" for text in texts + options[:-1]})

    shown = _questions(client, {**headers, **ARABIC})
    headers = {**headers, "Accept-Language": "en"}

    assert shown[0]["question_text"] == f"ع {texts[0]}"
    assert [o["text"] for o in shown[0]["options"]] == [f"ع {o['text']}" for o in first["options"]]
    assert shown[1:] == [second, *rest]
    assert _questions(client, headers)[0] == first


# ─── Reports ─────────────────────────────────────────────────────────────────

@pytest.fixture
def analyse(client, hr_headers, monkeypatch):
    monkeypatch.setattr(employees_endpoint, "GEMINI_API_KEY", "test")

    def report(**kwargs):
        analyse.reports.append(kwargs)
        return {"managerial_summary": kwargs["language"], "upskill_pathways": [
            {"skill": gap["skill"]} for gap in kwargs["skill_diff"]["unmatched"]
        ]}

    def match(**kwargs):
        analyse.matches += 1
        return [{"target_skill": "procurement", "employee_skill": "buying", "justification": "Same."}]

    def analyse(employee, headers=None, query=""):
        response = client.get(f"/employees/{employee.id}/skill-gap{query}", headers={**hr_headers, **(headers or {})})
        assert response.status_code == 200
        return response.json()["gap_analysis"]

    analyse.reports, analyse.matches = [], 0
    monkeypatch.setattr(gap_analysis_service, "generate_gap_report", report)
    monkeypatch.setattr(gap_analysis_service, "match_same_skills", match)
    return analyse


def test_both_languages_have_the_same_score_and_their_own_saved_text(db, factory, analyse):
    position = factory.position("Buyer")
    for name in ("procurement", "negotiation"):
        factory.position_skill(position, factory.skill(name))
    employee = factory.employee(position)
    factory.employee_skill(employee, factory.skill("buying"), SkillLevel.INTERMEDIATE)
    import_translations(db, {"Buyer": "مشترٍ", "negotiation": "التفاوض"})

    english, arabic = analyse(employee), analyse(employee, ARABIC)
    again = [analyse(employee), analyse(employee, ARABIC)]

    assert [english["managerial_summary"], arabic["managerial_summary"]] == ["en", "ar"]
    assert again == [english, arabic]
    assert {**arabic, "managerial_summary": "en"} == english
    # The skills were matched once; each language was written once
    assert (analyse.matches, len(analyse.reports)) == (1, 2)
    assert analyse.reports[1]["arabic_names"] == {"Buyer": "مشترٍ", "negotiation": "التفاوض"}
    assert analyse.reports[0]["skill_diff"] == analyse.reports[1]["skill_diff"]


def test_the_language_reaches_the_prompt(monkeypatch):
    calls = []

    class Client:
        def __init__(self, api_key):
            self.models = self

        def generate_content(self, **kwargs):
            calls.append(kwargs)
            return type("Response", (), {"text": '{"managerial_summary": "Fine."}'})()

    monkeypatch.setattr(gap_analysis_ai.genai, "Client", Client)
    gap_analysis_ai.generate_gap_report("Buyer", {}, api_key="test")
    gap_analysis_ai.generate_gap_report("Buyer", {}, api_key="test", language="ar", arabic_names={"Buyer": "مشترٍ"})

    english, arabic = calls
    assert "Arabic" not in english["config"].system_instruction + english["contents"]
    assert "Modern Standard Arabic" in arabic["config"].system_instruction and "مشترٍ" in arabic["contents"]


# ─── The files ───────────────────────────────────────────────────────────────

def test_every_situation_of_the_soft_skills_test_is_translated(db):
    import_translation_files(db, TRANSLATIONS_DIR)
    lines = (Path(insights.__file__).parent / "data" / "sjt_bank.jsonl").read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines if line.strip()]
    texts = [text for item in items for text in (item["scenario"], *(o["text"] for o in item["options"]))]
    assert set(texts) - set(find_translations(db, texts)) == set()


def test_every_soft_skills_text_is_translated(db):
    import_translation_files(db, TRANSLATIONS_DIR)
    library = load_insights_library()
    texts = [NOTE]
    for construct_id, construct in CONSTRUCTS.items():
        advice = library["constructs"][construct_id]
        texts += [construct.name, construct.definition, *construct.behavioral_anchors.values()]
        texts += [advice["why_it_matters"], *advice["habits"]]
    for tag, pattern in library["patterns"].items():
        texts += [*_pattern_texts([tag], library), pattern["habit"]]
    assert set(texts) - set(find_translations(db, texts)) == set()
