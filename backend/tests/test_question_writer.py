"""Questions and Arabic names that AI writes for new skills (Gemini is replaced by fakes)."""
import pytest
from google.genai.errors import ServerError

from app.ai.question_checks import translation_problem
from app.ai.question_generator import QuotaExhaustedError
from app.crud.question_bank import count_active_questions
from app.models.employee_skill import SkillLevel
from app.models.question_job import QuestionJob
from app.models.skill_question import SkillQuestion
from app.services import question_writer_service as writer
from app.services.translation_service import find_translations, import_translations

pytestmark = pytest.mark.integration

TYPES = ["correct", "near_miss", "misconception", "plausible_wrong_1", "plausible_wrong_2", "plausible_wrong_3"]


class FakeGemini:
    """Writes numbered questions; the option texts say which one is right."""

    def __init__(self):
        self.count = 0
        self.wrong_key = set()      # numbers Gemini answers differently without the key
        self.wrong_arabic = set()   # numbers whose translation has another number
        self.fail = None

    def generate(self, client, skill_name, level, count, avoid_texts, **_):
        if self.fail:
            raise self.fail
        questions = []
        for _ in range(count):
            self.count += 1
            questions.append({
                "question_text": f"Question {self.count} about {skill_name}?",
                "proficiency_level": level,
                "options": [
                    {"text": f"{kind} answer {self.count}", "type": kind, "explanation": "Because."} for kind in TYPES
                ],
            })
        return questions, []

    def answer(self, client, skill_name, questions):
        result = []
        for text, options in questions:
            number = int("".join(c for c in text if c.isdigit()))
            key = next(n for n, o in enumerate(options) if o.startswith(("correct", "صحيح")))
            result.append(None if number in self.wrong_key else key)
        return result

    def translate(self, client, skill_name, questions):
        result = []
        for text, options in questions:
            number = int("".join(c for c in text if c.isdigit()))
            shown = number + 1000 if number in self.wrong_arabic else number
            result.append((
                f"السؤال {shown}؟",
                [f"صحيح {number}" if o.startswith("correct") else f"خطأ {TYPES.index(o.split()[0]) * 'ب'} {number}" for o in options],
            ))
        return result


@pytest.fixture
def gemini(monkeypatch):
    fake = FakeGemini()
    monkeypatch.setattr(writer, "SECONDS_BETWEEN_CALLS", 0)
    monkeypatch.setattr(writer, "generate_level_questions", fake.generate)
    monkeypatch.setattr(writer, "answer_questions", fake.answer)
    monkeypatch.setattr(writer, "translate_questions", fake.translate)
    return fake


@pytest.fixture
def skill(db, factory):
    skill = factory.skill("forklift operation")
    factory.position_skill(factory.position(), skill)
    db.commit()
    return skill


def _run(db):
    writer.queue_missing_skills(db)
    return writer.run_next_job(db, client=None)


def test_only_required_skills_without_enough_questions_are_queued(db, factory, skill):
    covered, broad, unused = factory.skill(), factory.skill("troubleshooting"), factory.skill()
    factory.bank_questions(covered)
    for s in (covered, broad):
        factory.position_skill(factory.position(), s)

    writer.queue_missing_skills(db)

    jobs = {job.skill_id: job for job in db.query(QuestionJob)}
    assert jobs.keys() == {skill.id, broad.id}
    assert jobs[skill.id].status == "waiting"
    assert (jobs[broad.id].status, jobs[broad.id].reason) == ("skipped", "too_broad")


def test_questions_are_unused_until_hr_approves_them(client, db, factory, hr_headers, gemini, skill):
    assert _run(db)

    [missing] = client.get("/question-bank/missing", headers=hr_headers).json()
    assert (missing["status"], missing["new_questions"], missing["positions"]) == ("ready", 15, 1)
    assert not count_active_questions(db, [skill.id]).get(skill.id)

    questions = client.get(f"/question-bank/skills/{skill.id}/new-questions", headers=hr_headers).json()
    assert [q["level"] for q in questions] == ["Beginner"] * 5 + ["Intermediate"] * 5 + ["Advanced"] * 5
    assert all(q["arabic"] and all(o["arabic"] for o in q["options"]) for q in questions)
    assert all(sum(o["is_correct"] for o in q["options"]) == 1 for q in questions)

    response = client.post(f"/question-bank/skills/{skill.id}/approve", headers=hr_headers)
    assert response.json() == {"approved": 15}
    assert count_active_questions(db, [skill.id])[skill.id][SkillLevel.ADVANCED] == 5
    assert client.get("/question-bank/missing", headers=hr_headers).json() == []
    assert not _run(db)


def test_faulty_questions_are_dropped_and_replaced(db, gemini, skill):
    gemini.wrong_key, gemini.wrong_arabic = {1, 2}, {3}
    _run(db)

    texts = [q.question_text for q in writer.new_questions(db, skill.id)]
    assert len(texts) == 15
    assert not [t for t in texts if t in {f"Question {n} about forklift operation?" for n in (1, 2, 3)}]


def test_gemini_limit_keeps_finished_questions_and_continues_later(db, gemini, skill):
    original = gemini.generate

    def limited(client, skill_name, level, count, avoid_texts, **_):
        if level == "Intermediate":
            raise QuotaExhaustedError("limit")
        return original(client, skill_name, level, count, avoid_texts)

    writer.generate_level_questions = limited  # the gemini fixture restores it
    _run(db)
    job = db.get(QuestionJob, skill.id)
    assert (job.status, job.reason) == ("waiting", "quota")
    assert len(writer.new_questions(db, skill.id)) == 5
    assert not writer.run_next_job(db, client=None)  # not before the waiting time is over

    writer.generate_level_questions = original
    job.next_attempt_at = None
    writer.run_next_job(db, client=None)
    assert db.get(QuestionJob, skill.id).status == "ready"
    assert len(writer.new_questions(db, skill.id)) == 15


def test_a_failing_skill_stops_after_three_attempts(db, gemini, skill):
    gemini.fail = RuntimeError("broken")
    for attempt in range(3):
        _run(db)
        db.get(QuestionJob, skill.id).next_attempt_at = None
    job = db.get(QuestionJob, skill.id)
    assert (job.status, job.reason, job.attempts) == ("failed", "error", 3)
    assert not _run(db)

    gemini.fail = None
    writer.request_questions(db, skill.id)
    _run(db)
    assert db.get(QuestionJob, skill.id).status == "ready"


def test_an_overloaded_gemini_is_not_a_failed_attempt(db, gemini, skill):
    gemini.fail = ServerError(503, {"error": {"message": "overloaded"}})
    _run(db)
    job = db.get(QuestionJob, skill.id)
    assert (job.status, job.reason, job.attempts) == ("waiting", "busy", 0)


def test_too_few_good_questions_is_a_failure(db, gemini, skill):
    gemini.wrong_key = set(range(1, 100))
    _run(db)
    job = db.get(QuestionJob, skill.id)
    assert (job.status, job.reason) == ("failed", "too_few")


def test_hr_can_delete_questions_but_not_approve_too_few(client, db, hr_headers, gemini, skill):
    _run(db)
    advanced = [q for q in writer.new_questions(db, skill.id) if q.proficiency_level == SkillLevel.ADVANCED]
    for question in advanced[:4]:
        assert client.delete(f"/question-bank/new-questions/{question.id}", headers=hr_headers).status_code == 204
    assert client.post(f"/question-bank/skills/{skill.id}/approve", headers=hr_headers).status_code == 409

    # Asking for more tops the level up again
    assert client.post(f"/question-bank/skills/{skill.id}/write", json={}, headers=hr_headers).status_code == 202
    _run(db)
    assert len(writer.new_questions(db, skill.id)) == 15
    assert client.post(f"/question-bank/skills/{skill.id}/approve", headers=hr_headers).status_code == 200


def test_replace_writes_all_questions_again(client, db, hr_headers, gemini, skill):
    _run(db)
    before = {q.id for q in writer.new_questions(db, skill.id)}
    client.post(f"/question-bank/skills/{skill.id}/write", json={"replace": True}, headers=hr_headers)
    assert writer.new_questions(db, skill.id) == []
    _run(db)
    assert not before & {q.id for q in writer.new_questions(db, skill.id)}


def test_bank_questions_cannot_be_deleted_as_new_ones(client, factory, hr_headers, skill):
    [question, *_] = factory.bank_questions(skill)
    assert client.delete(f"/question-bank/new-questions/{question.id}", headers=hr_headers).status_code == 404


def test_only_hr_may_see_the_answers(client, factory, skill):
    headers = factory.auth_headers(factory.user("Employee", factory.employee()))
    for path in ("/question-bank/missing", f"/question-bank/skills/{skill.id}/new-questions"):
        assert client.get(path, headers=headers).status_code == 403


def test_english_skills_are_not_translated(db, factory, gemini):
    skill = factory.skill("business english")
    factory.position_skill(factory.position(), skill)
    _run(db)
    question = writer.new_questions(db, skill.id)[0]
    assert find_translations(db, [question.question_text]) == {}


def test_new_names_are_translated_and_existing_ones_kept(db, factory, monkeypatch, skill):
    factory.position("Forklift Driver")
    factory.position("سائق")
    import_translations(db, {skill.name: "تشغيل الرافعة الشوكية"})
    asked = []

    def fake(client, names):
        asked.extend(names)
        return {name: "اسم" for name in names}

    monkeypatch.setattr(writer, "translate_names", fake)
    writer.translate_missing_names(db, client=None)

    assert "Forklift Driver" in asked and skill.name not in asked and "سائق" not in asked
    assert find_translations(db, ["forklift driver", skill.name]) == {
        "forklift driver": "اسم", skill.name: "تشغيل الرافعة الشوكية",
    }
    assert writer.names_without_arabic(db) == []


def test_translation_checks():
    english = ("How long is 2.5 hours?", ["150 minutes", "25 minutes"])
    assert translation_problem(english, ("كم تساوي ٢٫٥ ساعة؟", ["150 دقيقة", "25 دقيقة"]), 0) is None
    assert "number" in translation_problem(english, ("كم تساوي 3.5 ساعة؟", ["150 دقيقة", "25 دقيقة"]), 0)
    assert "same" in translation_problem(english, ("كم تساوي 2.5 ساعة؟", ["دقيقة", "دقيقة"]), 0)
    assert "longer" in translation_problem(english, ("كم تساوي 2.5 ساعة؟", ["150 دقيقة بالضبط تقريباً", "25 دقيقة"]), 0)
    assert "Persian" in translation_problem(english, ("كم تساوي 2.5 ساعة صنعت\u06cc\u0629؟", ["150 دقيقة", "25 دقيقة"]), 0)
    assert "Arabic" in translation_problem(english, ("How long is 2.5?", ["150", "25"]), 0)
