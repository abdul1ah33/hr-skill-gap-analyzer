"""
Writes test questions, in English and Arabic, for skills that have none.

A background thread of the API (start_worker) looks every few seconds for
skills that a position requires but the question bank doesn't cover, and for
names without an Arabic translation. Every new question is checked: the
strict bank format, one right answer (Gemini answers it without the key, in
both languages) and a complete translation. New questions are inactive, so no
test uses them, until HR approves them on the Skills page.
"""
from __future__ import annotations

import logging
import os
import random
import re
import threading
import time
from datetime import datetime, timedelta, timezone

import httpx
from google import genai
from google.genai.errors import ServerError
from google.genai.types import HttpOptions
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session

from app.ai.question_checks import (
    answer_questions,
    translate_names,
    translate_questions,
    translation_problem,
)
from app.ai.question_generator import QuotaExhaustedError, generate_level_questions
from app.core.exceptions import ConflictError, NotFoundError
from app.crud.question_bank import count_active_questions
from app.db.database import SessionLocal, engine
from app.models.assessment_enums import QuestionOptionType
from app.models.department import Department
from app.models.employee_skill import EmployeeSkill, SkillLevel
from app.models.position import Position
from app.models.position_skill import PositionSkill
from app.models.question_job import QuestionJob
from app.models.skill import Skill
from app.models.skill_question import SkillQuestion, SkillQuestionOption
from app.schemas.assessment import MissingQuestions, NewQuestion, NewQuestionOption
from app.schemas.question_bank import BankQuestion
from app.services.assessment_scoring_service import QUESTIONS_PER_LEVEL
from app.services.question_bank_import_service import compute_content_hash
from app.services.translation_service import find_translations, import_translations

logger = logging.getLogger(__name__)

# Not "generated:...", because the bank importer switches off questions of
# its own sources that are not in the files
SOURCE_NEW = "ai:new"
SOURCE_APPROVED = "ai:approved"

QUESTIONS_WANTED = 5   # per level
ROUNDS_PER_LEVEL = 2
MAX_ATTEMPTS = 3
QUOTA_WAIT = timedelta(hours=1)
ERROR_WAIT = timedelta(minutes=10)
POLL_SECONDS = 15
# Gemini's free plan allows 15 calls a minute; leaves room for people using the app
SECONDS_BETWEEN_CALLS = 6
NAMES_PER_CALL = 40
GEMINI_TIMEOUT_MS = 180_000  # a call that hangs would stop the writer
WORKER_LOCK = 724_501

# Too broad (or duplicates of a more specific skill) for meaningful questions.
# HR can still ask for them.
SKIPPED_SKILLS = {
    "computer programming",
    "troubleshooting",
    "debugging",                # covered by "software debugging"
    "engineering principles",
    "team leadership",
    "production processes",
    "process optimization",
    "technical reporting",
    "prototyping",              # covered by "software prototyping"
    "configuration management", # covered by "software configuration management"
    "product testing",
    "quality assurance",
}

# A test of English is not translated
ENGLISH_SKILL = re.compile(r"(business |technical |maritime )?english( language)?( skills)?")
ARABIC = re.compile("[\u0600-\u06ff]")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _pause() -> None:
    time.sleep(SECONDS_BETWEEN_CALLS)


# ==========================================
# Which skills need questions
# ==========================================
def _enough(counts: dict[SkillLevel, int]) -> bool:
    return all(counts.get(level, 0) >= minimum for level, minimum in QUESTIONS_PER_LEVEL.items())


def new_questions(db: Session, skill_id: int) -> list[SkillQuestion]:
    """The questions of a skill that wait for HR's approval, easiest first."""
    order = list(SkillLevel)
    questions = db.query(SkillQuestion).filter_by(skill_id=skill_id, source=SOURCE_NEW).order_by(SkillQuestion.id)
    return sorted(questions, key=lambda q: order.index(q.proficiency_level))


def queue_missing_skills(db: Session) -> None:
    """Adds required skills without enough questions, and drops jobs that aren't needed any more."""
    jobs = {job.skill_id: job for job in db.query(QuestionJob)}
    required = dict(
        db.query(Skill.id, Skill.name).join(PositionSkill, PositionSkill.skill_id == Skill.id).distinct().all()
    )
    counts = count_active_questions(db, list(required.keys() | jobs.keys()))
    for skill_id, job in jobs.items():
        if job.status != "ready" and _enough(counts.get(skill_id, {})):
            db.delete(job)
    for skill_id, name in required.items():
        if skill_id not in jobs and not _enough(counts.get(skill_id, {})):
            broad = name in SKIPPED_SKILLS
            db.add(QuestionJob(
                skill_id=skill_id,
                status="skipped" if broad else "waiting",
                reason="too_broad" if broad else None,
            ))
    db.commit()


def list_missing(db: Session) -> list[MissingQuestions]:
    """Every skill HR should know about: required without enough questions, or with a job."""
    jobs = {job.skill_id: job for job in db.query(QuestionJob)}
    positions = dict(
        db.query(PositionSkill.skill_id, func.count(PositionSkill.position_id.distinct()))
        .group_by(PositionSkill.skill_id).all()
    )
    counts = count_active_questions(db, list(positions.keys() | jobs.keys()))
    ids = {i for i in positions if not _enough(counts.get(i, {}))} | jobs.keys()
    waiting_for_hr = dict(
        db.query(SkillQuestion.skill_id, func.count(SkillQuestion.id))
        .filter(SkillQuestion.source == SOURCE_NEW).group_by(SkillQuestion.skill_id).all()
    )
    result = []
    for skill in db.query(Skill).filter(Skill.id.in_(ids)).order_by(Skill.name):
        # The writer adds the job of a new skill between two skills it works on
        job = jobs.get(skill.id)
        broad = job is None and skill.name in SKIPPED_SKILLS
        result.append(MissingQuestions(
            skill_id=skill.id,
            skill_name=skill.name,
            status=job.status if job else "skipped" if broad else "waiting",
            reason=job.reason if job else "too_broad" if broad else None,
            new_questions=waiting_for_hr.get(skill.id, 0),
            positions=positions.get(skill.id, 0),
        ))
    return result


def review_questions(db: Session, skill_id: int) -> list[NewQuestion]:
    """The new questions in both languages, with the right answers, for HR to check."""
    questions = new_questions(db, skill_id)
    arabic = find_translations(db, [t for q in questions for t in (q.question_text, *(o.text for o in q.options))])
    return [
        NewQuestion(
            id=q.id,
            level=q.proficiency_level,
            text=q.question_text,
            arabic=arabic.get(q.question_text),
            options=[
                NewQuestionOption(
                    text=o.text, arabic=arabic.get(o.text), is_correct=o.option_type == QuestionOptionType.CORRECT,
                )
                for o in q.options
            ],
        )
        for q in questions
    ]


# ==========================================
# HR's actions
# ==========================================
def request_questions(db: Session, skill_id: int, replace: bool = False) -> QuestionJob:
    """Write questions for this skill (again); replace removes the ones waiting for approval."""
    if db.get(Skill, skill_id) is None:
        raise NotFoundError("Skill not found")
    job = db.get(QuestionJob, skill_id)
    if job is None:
        job = QuestionJob(skill_id=skill_id)
        db.add(job)
    elif job.status == "writing":
        raise ConflictError("The questions are being written now.")
    if replace:
        delete_new_questions(db, skill_id)
    job.status, job.reason, job.attempts, job.next_attempt_at = "waiting", None, 0, None
    db.commit()
    return job


def delete_new_questions(db: Session, skill_id: int) -> None:
    """The caller commits."""
    for question in new_questions(db, skill_id):
        db.delete(question)
    db.flush()


def delete_new_question(db: Session, question_id: int) -> None:
    question = db.get(SkillQuestion, question_id)
    if question is None or question.source != SOURCE_NEW:
        raise NotFoundError("Question not found")
    db.delete(question)
    db.commit()


def approve_questions(db: Session, skill_id: int) -> int:
    """Tests may use the new questions from now on. Returns how many."""
    job = db.get(QuestionJob, skill_id)
    if job is not None and job.status == "writing":
        raise ConflictError("The questions are being written now.")
    questions = new_questions(db, skill_id)
    if not questions:
        raise NotFoundError("This skill has no new questions.")
    counts = dict(count_active_questions(db, [skill_id]).get(skill_id, {}))
    for question in questions:
        counts[question.proficiency_level] = counts.get(question.proficiency_level, 0) + 1
    if not _enough(counts):
        raise ConflictError("Too few questions for a test. Ask for more questions first.")
    for question in questions:
        question.is_active, question.source = True, SOURCE_APPROVED
    if job is not None:
        db.delete(job)
    db.commit()
    return len(questions)


# ==========================================
# Writing
# ==========================================
def _checked(
    client: genai.Client, db: Session, skill_name: str, questions: list[BankQuestion], arabic: bool,
) -> list[tuple[BankQuestion, dict[str, str]]]:
    """The questions that pass every check, each with its translations."""
    # Shuffled, so the position doesn't give the key away
    for question in questions:
        random.shuffle(question.options)
    plain = [(q.question_text, [o.text for o in q.options]) for q in questions]
    keys = [next(n for n, o in enumerate(q.options) if o.type == "correct") for q in questions]

    _pause()
    answers = answer_questions(client, skill_name, plain)
    kept = [n for n in range(len(questions)) if answers[n] == keys[n]]
    if not arabic or not kept:
        return [(questions[n], {}) for n in kept]

    _pause()
    translated = dict(zip(kept, translate_questions(client, skill_name, [plain[n] for n in kept])))
    # A text that is already translated keeps its translation everywhere
    known = find_translations(db, [t for n in kept for t in (plain[n][0], *plain[n][1])])
    db.commit()  # gives the connection back while Gemini works
    usable: dict[int, tuple[str, list[str]]] = {}
    for n, version in translated.items():
        if version is None:
            continue
        version = (
            known.get(plain[n][0], version[0]),
            [known.get(english, text_) for english, text_ in zip(plain[n][1], version[1])],
        )
        problem = translation_problem(plain[n], version, keys[n])
        if problem:
            logger.info("Dropped a question about %r: %s", skill_name, problem)
        else:
            usable[n] = version

    _pause()
    order = list(usable)
    answers = answer_questions(client, skill_name, [usable[n] for n in order])
    return [
        (questions[n], dict(zip([plain[n][0], *plain[n][1]], [usable[n][0], *usable[n][1]])))
        for n, answer in zip(order, answers) if answer == keys[n]
    ]


def _save(db: Session, skill: Skill, items: list[tuple[BankQuestion, dict[str, str]]]) -> None:
    for question, translations in items:
        content_hash = compute_content_hash(skill.name, question)
        if db.query(SkillQuestion.id).filter_by(content_hash=content_hash).first():
            continue
        db.add(SkillQuestion(
            skill_id=skill.id,
            question_text=question.question_text,
            proficiency_level=SkillLevel(question.proficiency_level),
            content_hash=content_hash,
            source=SOURCE_NEW,
            is_active=False,
            options=[
                SkillQuestionOption(text=o.text, option_type=QuestionOptionType(o.type), explanation=o.explanation)
                for o in question.options
            ],
        ))
        import_translations(db, translations, replace=False)
    db.commit()


def write_questions(db: Session, client: genai.Client, skill_id: int) -> bool:
    """
    Tops the skill up to QUESTIONS_WANTED new questions per level. Finished
    questions are saved at once, so a stopped run continues where it was.
    Returns whether there are enough for a test.
    """
    skill = db.get(Skill, skill_id)
    name, arabic = skill.name, not ENGLISH_SKILL.fullmatch(skill.name)
    for level in SkillLevel:
        for _ in range(ROUNDS_PER_LEVEL):
            texts = [q.question_text for q in db.query(SkillQuestion).filter_by(skill_id=skill_id)]
            have = sum(q.proficiency_level == level for q in new_questions(db, skill_id))
            db.commit()
            if have >= QUESTIONS_WANTED:
                break
            _pause()
            raw, _ = generate_level_questions(client, name, level.value, QUESTIONS_WANTED - have, avoid_texts=texts)
            _save(db, skill, _checked(client, db, name, [BankQuestion(**q) for q in raw], arabic))

    counts = dict(count_active_questions(db, [skill_id]).get(skill_id, {}))
    for question in new_questions(db, skill_id):
        counts[question.proficiency_level] = counts.get(question.proficiency_level, 0) + 1
    return _enough(counts)


def run_next_job(db: Session, client: genai.Client) -> bool:
    """Handles one waiting skill. False when there is nothing to do now."""
    job = (
        db.query(QuestionJob)
        .filter(
            QuestionJob.status == "waiting",
            or_(QuestionJob.next_attempt_at.is_(None), QuestionJob.next_attempt_at <= _now()),
        )
        .order_by(QuestionJob.created_at, QuestionJob.skill_id)
        .first()
    )
    if job is None:
        return False
    skill_id = job.skill_id
    job.status, job.reason = "writing", None
    db.commit()

    attempts, next_attempt = job.attempts, None
    try:
        enough = write_questions(db, client, skill_id)
        status, reason = ("ready", None) if enough else ("failed", "too_few")
    except QuotaExhaustedError:
        logger.warning("Gemini's limit was reached; skill %s is tried again later", skill_id)
        db.rollback()
        status, reason, next_attempt = "waiting", "quota", _now() + QUOTA_WAIT
    except (ServerError, httpx.TransportError) as error:
        # Overloaded or no internet: it recovers by itself, so this is no failed attempt
        logger.warning("Gemini is not available; skill %s is tried again later: %s", skill_id, error)
        db.rollback()
        status, reason, next_attempt = "waiting", "busy", _now() + ERROR_WAIT
    except Exception:
        logger.exception("Writing questions failed for skill %s", skill_id)
        db.rollback()
        attempts += 1
        status, reason = ("failed" if attempts >= MAX_ATTEMPTS else "waiting"), "error"
        next_attempt = _now() + ERROR_WAIT

    job = db.get(QuestionJob, skill_id)
    if job is not None:  # HR may have deleted the skill meanwhile
        job.status, job.reason, job.attempts, job.next_attempt_at = status, reason, attempts, next_attempt
        db.commit()
    return True


# ==========================================
# Arabic names
# ==========================================
def names_without_arabic(db: Session) -> list[str]:
    """Titles, departments and skills in use that are only shown in English."""
    in_use = db.query(Skill.name).filter(or_(
        Skill.id.in_(db.query(PositionSkill.skill_id)),
        Skill.id.in_(db.query(EmployeeSkill.skill_id)),
        Skill.id.in_(db.query(QuestionJob.skill_id)),
    ))
    names = {name for (name,) in in_use.union(db.query(Position.title), db.query(Department.name))}
    known = find_translations(db, names)
    return sorted(name for name in names if name not in known and not ARABIC.search(name))


def translate_missing_names(db: Session, client: genai.Client) -> int:
    names = names_without_arabic(db)[:NAMES_PER_CALL]
    db.commit()
    if not names:
        return 0
    added = import_translations(db, translate_names(client, names), replace=False)
    db.commit()
    return added


# ==========================================
# The background thread
# ==========================================
_names_again_at = datetime.min.replace(tzinfo=timezone.utc)


def _run_cycle(db: Session) -> None:
    global _names_again_at

    # This process holds the lock, so nothing else is writing: a job still
    # marked "writing" was cut off by a restart
    db.query(QuestionJob).filter_by(status="writing").update({"status": "waiting"})
    queue_missing_skills(db)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        db.query(QuestionJob).filter_by(status="waiting").update({"reason": "no_key"})
        db.commit()
        return
    db.query(QuestionJob).filter_by(status="waiting", reason="no_key").update({"reason": None})
    db.commit()

    client = genai.Client(api_key=api_key, http_options=HttpOptions(timeout=GEMINI_TIMEOUT_MS))
    if _now() >= _names_again_at:
        try:
            if names_without_arabic(db) and not translate_missing_names(db, client):
                _names_again_at = _now() + ERROR_WAIT
        except Exception as error:
            logger.warning("Translating names failed, tried again later: %s", error)
            db.rollback()
            _names_again_at = _now() + ERROR_WAIT
    run_next_job(db, client)


def _work(stop: threading.Event) -> None:
    while not stop.wait(POLL_SECONDS):
        try:
            # Only one process of the API writes questions
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
                if not connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": WORKER_LOCK}):
                    continue
                try:
                    with SessionLocal() as db:
                        _run_cycle(db)
                finally:
                    connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": WORKER_LOCK})
        except Exception:
            logger.exception("The question writer failed; it tries again")


def start_worker() -> threading.Event:
    """Set the returned event to stop the thread."""
    stop = threading.Event()
    threading.Thread(target=_work, args=(stop,), name="question-writer", daemon=True).start()
    return stop
