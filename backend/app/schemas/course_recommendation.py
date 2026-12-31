from datetime import date

from pydantic import BaseModel


class RecommendedCourseResponse(BaseModel):
    course_id: int
    code: str | None
    title: str
    category: str | None
    estimated_hours: int | None
    start_date: date | None
    end_date: date | None
    addressed_gaps: list[str]
    priority: str
    fit_strength: str
    justification: str


class UnaddressedGapResponse(BaseModel):
    skill: str
    priority: str
    required_level: str | None
    reason: str


class CourseRecommendationResponse(BaseModel):
    employee_id: int
    job_title: str
    summary: str
    recommended_courses: list[RecommendedCourseResponse]
    unaddressed_gaps: list[UnaddressedGapResponse]


class SoftSkillCourse(BaseModel):
    """A course for a soft skill. The same for every employee."""
    course_id: int
    title: str
    estimated_hours: int | None
    start_date: date | None
    end_date: date | None
    justification: str
