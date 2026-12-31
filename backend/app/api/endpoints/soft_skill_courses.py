from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_hr
from app.core.config import GEMINI_API_KEY
from app.dependencies import get_db
from app.schemas.course_recommendation import SoftSkillCourse
from app.services.soft_course_service import get_soft_courses
from app.services.translation_service import Language, get_language

router = APIRouter(dependencies=[Depends(get_current_hr)])


@router.get(
    "",
    response_model=dict[str, list[SoftSkillCourse]],
    summary="The company's own courses for each soft skill",
)
def soft_skill_courses_route(db: Session = Depends(get_db), language: Language = Depends(get_language)):
    """By soft skill id. A skill that no course teaches is left out."""
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=500, detail="Gemini API key is not configured.")
    courses = get_soft_courses(db, GEMINI_API_KEY, language)
    # The AI call failed (e.g. Gemini overloaded); the details are in the log
    if courses is None:
        raise HTTPException(
            status_code=503,
            detail="The AI service is busy or unavailable right now. Please try again in a minute.",
        )
    return courses
