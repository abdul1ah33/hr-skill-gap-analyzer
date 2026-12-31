"""
The company's own courses for each soft skill. The AI chooses them once for the
whole catalog; the answer is saved and used for every employee until it changes.
"""
from __future__ import annotations

import hashlib
from datetime import date

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai.soft_course_matcher import VERSION, match_soft_skill_courses
from app.models.course import Course
from app.models.soft_skill_course_match import SoftSkillCourseMatch
from app.schemas.course_recommendation import SoftSkillCourse
from app.services.course_recommendation_service import CourseRecommendationService
from app.services.translation_service import Language
from app.soft_skills.constructs import CONSTRUCTS

SoftCourses = dict[str, list[SoftSkillCourse]]


def _catalog(db: Session) -> tuple[list[Course], list[Course], str]:
    """The current courses, the ended ones and the hash of both."""
    courses = db.query(Course).order_by(Course.id).all()
    today = date.today()
    ended = [c for c in courses if c.end_date and c.end_date < today]
    catalog = CourseRecommendationService._catalog_hash(courses, ended)
    return (
        [c for c in courses if c not in ended], ended,
        hashlib.sha256(f"{VERSION}:{catalog}".encode()).hexdigest(),
    )


def _with_details(matches: list[dict], courses: list[Course], language: Language) -> SoftCourses:
    by_id = {course.id: course for course in courses}
    found: SoftCourses = {}
    for match in matches:
        course = by_id[match["course_id"]]
        found.setdefault(match["construct_id"], []).append(SoftSkillCourse(
            course_id=course.id, title=course.title, estimated_hours=course.estimated_hours,
            start_date=course.start_date, end_date=course.end_date, justification=match[f"reason_{language}"],
        ))
    return found


def saved_soft_courses(db: Session, language: Language = "en") -> SoftCourses | None:
    """Without the AI; None when nothing is saved for the catalog as it is now."""
    current, ended, catalog_hash = _catalog(db)
    saved = db.get(SoftSkillCourseMatch, catalog_hash)
    return None if saved is None else _with_details(saved.matches, current + ended, language)


def get_soft_courses(db: Session, api_key: str, language: Language = "en") -> SoftCourses | None:
    """By construct id; a skill without a suitable course is left out. None when the AI call fails."""
    saved = saved_soft_courses(db, language)
    if saved is not None:
        return saved

    current, ended, catalog_hash = _catalog(db)
    matches: list[dict] = []
    # Ended courses only for skills that no current course teaches, because the catalog repeats
    for courses in (current, ended):
        covered = {match["construct_id"] for match in matches}
        answer = match_soft_skill_courses(
            [c for c in CONSTRUCTS.values() if c.id not in covered],
            [
                {"catalog_id": str(c.id), "course_name": c.title, "category": c.category, "hours": c.estimated_hours}
                for c in courses
            ],
            api_key,
        )
        if answer is None:
            return None
        matches += answer

    db.query(SoftSkillCourseMatch).delete()
    # Two people can open a report at the same moment
    db.execute(insert(SoftSkillCourseMatch).values(catalog_hash=catalog_hash, matches=matches).on_conflict_do_nothing())
    db.commit()
    return _with_details(matches, current + ended, language)
