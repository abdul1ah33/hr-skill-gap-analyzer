"""
Part 2 of an assessment: a short soft skills test (app/soft_skills).

It belongs to the same assignment as the skill test and becomes available when
that is submitted or runs out of time. soft_status:

    pending -> in_progress -> submitted | expired | terminated
    skipped: part 1 was ended for violations, or a newer test replaced it

It follows the same rules as part 1: one open session, a server deadline that
never moves, and too many violations end it without a result. Part 1 is already
graded and saved, so nothing here can change it.
"""
import random
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import (
    ASSESSMENT_GRACE_SECONDS,
    ASSESSMENT_MAX_VIOLATIONS,
    ASSESSMENT_SOFT_SECONDS_PER_SITUATION,
)
from app.core.exceptions import (
    AssessmentExpiredError,
    AssessmentNotInProgressError,
    AssessmentQuestionNotFoundError,
)
from app.crud.assessment import get_assessment
from app.models.assessment import Assessment
from app.models.employee import Employee
from app.models.position import Position
from app.models.soft_skill import AssessmentSoftQuestion, SoftSkillResult
from app.models.user import User
from app.schemas.assessment import (
    AssessmentOptionPublic,
    HeartbeatResponse,
    SoftAnswerSaved,
    SoftDetail,
    SoftQuestionPublic,
    SoftSession,
    ViolationRecorded,
)
from app.services.assessment_generation_service import utc_now
from app.services.assessment_service import AssessmentService, _hash_token
from app.services.occupation_service import (
    ensure_occupation,
    occupation_title,
    required_soft_levels,
    soft_skill_demand,
)
from app.soft_skills.insights import AssessedSkill, build_section
from app.soft_skills.schemas import ItemResponse, SoftSkillSection, SoftSkillSubmission
from app.soft_skills.scoring import SCORING_VERSION, score_submission
from app.soft_skills.service import choose_items, choose_skills, item_bank


def _questions(db: Session, assessment_id: int) -> list[AssessmentSoftQuestion]:
    return (
        db.query(AssessmentSoftQuestion)
        .filter(AssessmentSoftQuestion.assessment_id == assessment_id)
        .order_by(AssessmentSoftQuestion.display_order)
        .all()
    )


def finalize_soft(db: Session, assessment: Assessment, status: str, now: datetime) -> None:
    """Score the answers and close part 2. The caller holds the lock and commits."""
    if status != "terminated":
        bank = item_bank()
        # A skill without a single answer was not tested, rather than failed
        questions = [q for q in _questions(db, assessment.id) if q.item_id in bank]
        answered = {q.construct_id for q in questions if q.ranking}
        responses = [
            ItemResponse(item_id=q.item_id, ranking=q.ranking) for q in questions if q.construct_id in answered
        ]
        if responses:
            result = score_submission(
                SoftSkillSubmission(
                    employee_id=assessment.employee_id,
                    assessment_id=assessment.id,
                    form_id=str(assessment.id),
                    responses=responses,
                ),
                bank,
            )
            db.add_all(
                SoftSkillResult(
                    employee_id=assessment.employee_id,
                    assessment_id=assessment.id,
                    construct_id=c.construct_id,
                    level=c.proficiency,
                    mean_score=c.mean_score,
                    patterns=c.patterns,
                    scoring_version=SCORING_VERSION,
                    assessed_at=now,
                )
                for c in result.constructs
            )

    assessment.soft_status = status
    assessment.soft_submitted_at = now
    assessment.session_token_hash = None
    assessment.session_user_id = None
    db.flush()


def expire_soft_if_due(db: Session, assessment: Assessment, now: datetime) -> bool:
    """Close part 2 when its time is over. The caller commits."""
    if assessment.soft_status != "in_progress" or now <= assessment.soft_expires_at:
        return False
    finalize_soft(db, assessment, "expired", now)
    return True


def _section(results: list[SoftSkillResult], position: Position | None) -> SoftSkillSection:
    return build_section(
        # Oldest first, so the newest result of a skill wins
        {r.construct_id: AssessedSkill(r.level, r.patterns, r.assessed_at) for r in results},
        required_soft_levels(position),
        soft_skill_demand(position),
        occupation=occupation_title(position),
    )


def employee_section(db: Session, employee: Employee, now: datetime | None = None) -> SoftSkillSection:
    """The soft skills part of the gap report: the newest result of every skill."""
    now = now or utc_now()
    ensure_occupation(db, employee.position)

    running = (
        db.query(Assessment)
        .filter(Assessment.employee_id == employee.id, Assessment.soft_status == "in_progress")
        .with_for_update()
        .all()
    )
    for assessment in running:
        expire_soft_if_due(db, assessment, now)
    db.commit()

    results = (
        db.query(SoftSkillResult)
        .filter(SoftSkillResult.employee_id == employee.id)
        .order_by(SoftSkillResult.assessed_at, SoftSkillResult.id)
        .all()
    )
    return _section(results, employee.position)


def assessment_section(db: Session, assessment: Assessment) -> SoftSkillSection | None:
    """The soft skills result of one assessment, without the skills it didn't test."""
    results = db.query(SoftSkillResult).filter(SoftSkillResult.assessment_id == assessment.id).all()
    if not results:
        return None
    section = _section(results, assessment.position)
    section.skills = [s for s in section.skills if s.status != "not_tested"]
    return section


class SoftAssessmentService(AssessmentService):
    def __init__(self, rng: random.Random | None = None):
        super().__init__()
        self.rng = rng or random.SystemRandom()

    # ==========================================
    # Common checks
    # ==========================================
    def _check_soft_running(self, db: Session, assessment: Assessment, now: datetime) -> None:
        if assessment.soft_status != "in_progress":
            raise AssessmentNotInProgressError()
        if expire_soft_if_due(db, assessment, now):
            db.commit()
            raise AssessmentExpiredError()

    def _open(self, db, assessment_id, user, session_token, now) -> Assessment:
        """The locked assessment, with part 2 running and held by this session."""
        assessment = self._load(db, assessment_id, user, for_update=True)
        self._check_soft_running(db, assessment, now)
        self._require_session(db, assessment, session_token, now)
        return assessment

    @staticmethod
    def _soft_remaining(assessment: Assessment, now: datetime) -> int:
        return max(0, int((assessment.soft_expires_at - now).total_seconds()))

    # ==========================================
    # Start and session
    # ==========================================
    def _add_questions(self, db: Session, assessment: Assessment) -> None:
        last_tested = {
            construct_id: assessed_at
            for construct_id, assessed_at in db.query(SoftSkillResult.construct_id, SoftSkillResult.assessed_at)
            .filter(SoftSkillResult.employee_id == assessment.employee_id)
            .order_by(SoftSkillResult.assessed_at)
        }
        seen = {
            item_id
            for (item_id,) in db.query(AssessmentSoftQuestion.item_id)
            .join(Assessment, Assessment.id == AssessmentSoftQuestion.assessment_id)
            .filter(Assessment.employee_id == assessment.employee_id)
        }
        items = choose_items(choose_skills(soft_skill_demand(assessment.position), last_tested), seen, self.rng)
        db.add_all(
            AssessmentSoftQuestion(
                assessment_id=assessment.id,
                construct_id=item.construct_id,
                item_id=item.item_id,
                display_order=order,
                option_order=self.rng.sample("ABCD", 4),
            )
            for order, item in enumerate(items, start=1)
        )

    def open_soft_session(
        self,
        db: Session,
        assessment_id: int,
        user: User,
        session_token: str | None = None,
        now: datetime | None = None,
    ) -> SoftSession:
        """Start part 2, or continue it."""
        # Matching may call Gemini: before the lock
        position = self._load(db, assessment_id, user).position
        if position is not None:
            ensure_occupation(db, position)

        now = now or utc_now()
        assessment = self._load(db, assessment_id, user, for_update=True)

        if assessment.soft_status == "pending":
            self._add_questions(db, assessment)
            db.flush()
            assessment.soft_status = "in_progress"
            assessment.soft_started_at = now
            assessment.soft_expires_at = now + timedelta(
                seconds=len(_questions(db, assessment.id)) * ASSESSMENT_SOFT_SECONDS_PER_SITUATION
                + ASSESSMENT_GRACE_SECONDS
            )
        self._check_soft_running(db, assessment, now)

        if self._token_matches(assessment, session_token):
            token = session_token
        elif self._session_is_fresh(assessment, now):
            raise self._open_elsewhere(db, assessment, now)
        else:
            token = secrets.token_urlsafe(32)
            assessment.session_token_hash = _hash_token(token)
            assessment.session_user_id = user.id
        assessment.session_last_seen_at = now
        db.commit()

        return SoftSession(session_token=token, test=self._soft_detail(db, assessment, now))

    def _soft_detail(self, db: Session, assessment: Assessment, now: datetime) -> SoftDetail:
        bank = item_bank()
        questions = []
        for q in _questions(db, assessment.id):
            item = bank[q.item_id]
            # Neither the skill nor anything about the correct order is sent
            questions.append(SoftQuestionPublic(
                question_id=q.id,
                scenario=item.scenario,
                options=[
                    AssessmentOptionPublic(id=position, text=item.option(letter).text)
                    for position, letter in enumerate(q.option_order, start=1)
                ],
                ranking=[q.option_order.index(letter) + 1 for letter in q.ranking] if q.ranking else None,
            ))
        return SoftDetail(
            assessment_id=assessment.id,
            administered_by=assessment.administered_by.value if assessment.administered_by else None,
            position_title=assessment.position_title,
            remaining_seconds=self._soft_remaining(assessment, now),
            seconds_per_question=ASSESSMENT_SOFT_SECONDS_PER_SITUATION,
            violation_count=assessment.soft_violation_count,
            max_violations=assessment.max_violations or ASSESSMENT_MAX_VIOLATIONS,
            questions=questions,
        )

    def soft_heartbeat(self, db, assessment_id, user, session_token, now=None) -> HeartbeatResponse:
        now = now or utc_now()
        assessment = self._open(db, assessment_id, user, session_token, now)
        db.commit()
        return HeartbeatResponse(remaining_seconds=self._soft_remaining(assessment, now))

    # ==========================================
    # Writing
    # ==========================================
    def save_ranking(
        self, db, assessment_id, question_id, ranking: list[int], user, session_token, now=None,
    ) -> SoftAnswerSaved:
        """ranking: the shown option positions (1-4) from most to least effective."""
        now = now or utc_now()
        assessment = self._open(db, assessment_id, user, session_token, now)
        question = db.get(AssessmentSoftQuestion, question_id)
        if question is None or question.assessment_id != assessment.id:
            raise AssessmentQuestionNotFoundError()

        question.ranking = [question.option_order[position - 1] for position in ranking]
        question.answered_at = now
        db.commit()
        return SoftAnswerSaved(question_id=question.id, ranking=ranking)

    def record_soft_violation(self, db, assessment_id, user, session_token, now=None) -> ViolationRecorded:
        now = now or utc_now()
        assessment = self._open(db, assessment_id, user, session_token, now)
        limit = assessment.max_violations or ASSESSMENT_MAX_VIOLATIONS
        assessment.soft_violation_count += 1
        terminated = assessment.soft_violation_count >= limit
        if terminated:
            finalize_soft(db, assessment, "terminated", now)
        db.commit()
        return ViolationRecorded(
            violation_count=assessment.soft_violation_count, max_violations=limit, terminated=terminated,
        )

    def submit_soft(self, db, assessment_id, user, session_token, now=None) -> None:
        now = now or utc_now()
        assessment = self._load(db, assessment_id, user, for_update=True)
        if assessment.soft_status != "in_progress":
            raise AssessmentNotInProgressError()
        if not expire_soft_if_due(db, assessment, now):
            self._require_session(db, assessment, session_token, now)
            finalize_soft(db, assessment, "submitted", now)
        db.commit()


def close_earlier_soft_parts(db: Session, employee_id: int, now: datetime) -> None:
    """When a new test starts, an unfinished part 2 of an earlier one is closed."""
    earlier = (
        db.query(Assessment)
        .filter(
            Assessment.employee_id == employee_id,
            Assessment.soft_status.in_(("pending", "in_progress")),
        )
        .with_for_update()
        .all()
    )
    for assessment in earlier:
        if assessment.soft_status == "in_progress":
            finalize_soft(db, assessment, "expired", now)
        else:
            assessment.soft_status = "skipped"
