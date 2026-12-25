from __future__ import annotations

from datetime import date

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.ai.course_recommender import recommend_courses
from app.models.course import Course
from app.models.employee import Employee
from app.services.skill_comparison_service import SkillComparisonService


class CourseRecommendationService:
    """
    Recommends the company's own courses for an employee's skill gaps.

    The gaps come from the stored skill comparison, not from the AI gap
    report, so this works on its own with a single AI call.
    """

    def __init__(self):
        self.comparison_service = SkillComparisonService()

    def recommend_for_employee(
        self,
        db: Session,
        employee_id: int,
        api_key: str,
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
        skill_diff = self.comparison_service.compare_employee_to_position(
            db=db,
            employee_id=employee_id,
        )
        courses = {str(course.id): course for course in self._available_courses(db)}

        report = recommend_courses(
            analysis_result={"job_title": job_title, "skill_diff": skill_diff},
            courses_catalog=[
                {
                    "catalog_id": catalog_id,
                    "course_code": course.code,
                    "course_name": course.title,
                    "category": course.category,
                    "hours": course.estimated_hours,
                }
                for catalog_id, course in courses.items()
            ],
            api_key=api_key,
        )
        if report is None:
            return None

        return {
            "employee_id": employee_id,
            "job_title": job_title,
            "summary": report["recommendation_summary"],
            "recommended_courses": [
                self._course_entry(courses[item["catalog_id"]], item)
                for item in report["recommended_courses"]
            ],
            "unaddressed_gaps": report["unaddressed_gaps"],
        }

    @staticmethod
    def _available_courses(db: Session) -> list[Course]:
        """Courses that haven't ended; a course without dates counts as available."""
        return (
            db.query(Course)
            .filter(or_(Course.end_date.is_(None), Course.end_date >= date.today()))
            .order_by(Course.id)
            .all()
        )

    @staticmethod
    def _course_entry(course: Course, item: dict) -> dict:
        return {
            "course_id": course.id,
            "code": course.code,
            "title": course.title,
            "category": course.category,
            "estimated_hours": course.estimated_hours,
            "start_date": course.start_date,
            "end_date": course.end_date,
            "addressed_gaps": item["addressed_gaps"],
            "priority": item["priority"],
            "fit_strength": item["fit_strength"],
            "justification": item["justification"],
        }
