from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import date

from sqlalchemy.orm import Session

from app.ai.course_recommender import (
    FIT_STRENGTH_ORDER,
    PRIORITY_ORDER,
    build_summary,
    recommend_courses,
)
from app.models.course import Course
from app.models.employee import Employee
from app.schemas.course_recommendation import CourseRecommendationResponse
from app.services.gap_analysis_service import SkillGapService
from app.services.skill_comparison_service import SkillComparisonService
from app.services.translation_service import Language, find_translations
from app.utils.course_levels import course_for_level, course_series

ARABIC_LEVELS = {"Beginner": "المبتدئ", "Intermediate": "المتوسط", "Advanced": "المتقدم"}


class CourseRecommendationService:
    """
    Recommends the company's own courses for an employee's skill gaps.

    The gaps come from the saved gap report, so skills it recognised under
    another name aren't treated as gaps here. The result is saved with that
    report and returned again until the course catalog changes. Without an
    up-to-date report, the plain skill comparison is used and nothing is saved.

    Courses that haven't ended are tried first. Ended courses are only used
    for gaps that no current course covers, because the catalog repeats.
    """

    def __init__(self):
        self.comparison_service = SkillComparisonService()
        self.gap_service = SkillGapService()

    def recommend_for_employee(
        self,
        db: Session,
        employee_id: int,
        api_key: str,
        language: Language = "en",
    ) -> dict | None:
        """
        Returns None when the AI call fails.

        Raises:
            ValueError: If the employee doesn't exist or has no position.
        """
        employee = db.get(Employee, employee_id)
        if employee is None:
            raise ValueError(f"Employee with id={employee_id} was not found.")
        if employee.position is None:
            raise ValueError(f"Employee with id={employee_id} does not have a position.")

        job_title = employee.position.title
        report = self.gap_service.current_report(db, employee, language)
        if report is not None:
            skill_diff = report.skill_diff
            reconciled = report.gap_analysis.get("reconciled_skills", [])
        else:
            skill_diff = self.comparison_service.compare_employee_to_position(
                db=db,
                employee_id=employee_id,
            )
            reconciled = []
        gaps = {
            entry["skill"].strip().lower(): entry
            for entry in skill_diff["needs_improvement"] + skill_diff["unmatched"]
        }

        courses = {course.id: course for course in db.query(Course).order_by(Course.id)}
        today = date.today()
        ended = [c for c in courses.values() if c.end_date and c.end_date < today]
        current = [c for c in courses.values() if c not in ended]

        catalog_hash = self._catalog_hash(courses.values(), ended)
        if report is not None and report.courses and report.courses_hash == catalog_hash:
            return report.courses

        answer = self._ask(job_title, skill_diff, reconciled, current, api_key, language)
        if answer is None:
            return None
        matches = answer["recommended_courses"]
        unaddressed = answer["unaddressed_gaps"]

        if unaddressed and ended:
            open_gaps = {gap["skill"].strip().lower() for gap in unaddressed}
            remaining = {
                category: [
                    entry for entry in entries
                    if category not in ("needs_improvement", "unmatched")
                    or entry["skill"].strip().lower() in open_gaps
                ]
                for category, entries in skill_diff.items()
            }
            answer = self._ask(job_title, remaining, reconciled, ended, api_key, language)
            if answer is None:
                return None
            matches = matches + answer["recommended_courses"]
            unaddressed = answer["unaddressed_gaps"]

        arabic_names = (
            find_translations(db, [entry["skill"] for entry in gaps.values()]) if language == "ar" else None
        )
        result = {
            "employee_id": employee_id,
            "job_title": job_title,
            "summary": build_summary(len(gaps) - len(unaddressed), len(gaps)),
            "recommended_courses": self._at_the_right_level(matches, gaps, courses, arabic_names),
            "unaddressed_gaps": unaddressed,
        }

        if report is not None:
            report.courses = CourseRecommendationResponse(**result).model_dump(mode="json")
            report.courses_hash = catalog_hash
            db.commit()

        return result

    @staticmethod
    def _catalog_hash(courses: Iterable[Course], ended: list[Course]) -> str:
        """Changes when a course is added, removed, edited or has ended."""
        ended_ids = {course.id for course in ended}
        data = [
            [
                course.id, course.code, course.title, course.category, course.estimated_hours,
                str(course.start_date), str(course.end_date), course.id in ended_ids,
            ]
            for course in courses
        ]
        return hashlib.sha256(json.dumps(data).encode()).hexdigest()

    @staticmethod
    def _ask(
        job_title: str,
        skill_diff: dict,
        reconciled: list[dict],
        courses: list[Course],
        api_key: str,
        language: Language,
    ) -> dict | None:
        return recommend_courses(
            analysis_result={
                "job_title": job_title,
                "skill_diff": skill_diff,
                "reconciled_skills": reconciled,
            },
            courses_catalog=[
                {
                    "catalog_id": str(course.id),
                    "course_code": course.code,
                    "course_name": course.title,
                    "category": course.category,
                    "hours": course.estimated_hours,
                }
                for course in courses
            ],
            api_key=api_key,
            language=language,
        )

    @staticmethod
    def _at_the_right_level(
        matches: list[dict],
        gaps: dict[str, dict],
        courses: dict[int, Course],
        arabic_names: dict[str, str] | None = None,
    ) -> list[dict]:
        """
        Replace a course by the one in its series that fits the employee's
        level, separately for each skill, and merge what ends up the same.
        With arabic_names, the reasons written here are in Arabic.
        """
        series = course_series({course_id: course.title for course_id, course in courses.items()})
        entries: dict[int, dict] = {}

        for match in matches:
            picked_id = int(match["catalog_id"])

            for skill in match["addressed_gaps"]:
                gap = gaps[skill.strip().lower()]
                level = gap["employee_level"]
                course_id = picked_id
                justification = match["justification"]

                if picked_id in series:
                    course_id = course_for_level(series[picked_id], level)
                if course_id != picked_id and arabic_names is not None:
                    justification = (
                        f"تغطي مهارة \"{arabic_names.get(skill, skill)}\" وهي نقطة البداية المناسبة في هذه السلسلة "
                        + (f"لمن هو في المستوى {ARABIC_LEVELS[level]}." if level != "None" else "لمن يبدأ من الصفر.")
                    )
                elif course_id != picked_id:
                    justification = (
                        f"Covers {skill} and is the right starting point in this course series "
                        + (f"for someone at {level} level." if level != "None" else "for someone new to it.")
                    )

                course = courses[course_id]
                entry = entries.setdefault(course_id, {
                    "course_id": course.id,
                    "code": course.code,
                    "title": course.title,
                    "category": course.category,
                    "estimated_hours": course.estimated_hours,
                    "start_date": course.start_date,
                    "end_date": course.end_date,
                    "addressed_gaps": [],
                    "priority": gap["priority"],
                    "fit_strength": match["fit_strength"],
                    "justification": justification,
                })
                if skill not in entry["addressed_gaps"]:
                    entry["addressed_gaps"].append(skill)
                entry["priority"] = min(entry["priority"], gap["priority"], key=PRIORITY_ORDER.get)
                entry["fit_strength"] = min(
                    entry["fit_strength"], match["fit_strength"], key=FIT_STRENGTH_ORDER.get,
                )

        return sorted(
            entries.values(),
            key=lambda e: (PRIORITY_ORDER[e["priority"]], FIT_STRENGTH_ORDER[e["fit_strength"]], e["course_id"]),
        )
