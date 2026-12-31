import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import GEMINI_API_KEY
from app.services.course_recommendation_service import CourseRecommendationService
from app.services.critical_skill_service import CommonGap, EmployeeCriticalAlerts, get_common_gaps, get_critical_alerts
from app.services.gap_analysis_service import NoRequiredSkillsError, SkillGapService
from app.services.report_pdf_service import NoSavedReportError, ReportOutdatedError, create_report_pdf
from app.services.soft_assessment_service import employee_section
from app.services.translation_service import Language, get_language, localize

from app.dependencies import get_db
from app.schemas.course_recommendation import CourseRecommendationResponse
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeResponse,
)
from app.crud.employee import (
    create_employee,
    get_employee,
    get_employees,
    update_employee,
    delete_employee,
    get_employee_count,
)
# from app.schemas.employee_skill import (
#     EmployeeSkillCreate,
#     EmployeeSkillUpdate,
#     EmployeeSkillResponse,
# )
# from app.crud.employee_skill import (
#     get_employee_skills,
#     add_skill_to_employee,
#     update_employee_skill,
#     remove_skill_from_employee,
#     get_employee_skills,
# )
# from app.crud.skill import get_skill

from app.auth import links
from app.auth.dependencies import get_current_hr
from app.auth.schemas import AccountLinkCreated
from app.models.user import User


logger = logging.getLogger(__name__)


router = APIRouter(
    dependencies=[Depends(get_current_hr)]
)


# ─── POST /employees ─────────────────────────────────────────────────────────

@router.post(
    "/",
    response_model=EmployeeResponse,
    status_code=201,
    summary="Create a new employee",
)
def create_employee_route(
    employee: EmployeeCreate,
    db: Session = Depends(get_db),
):
    return create_employee(db, employee)


# ─── GET /employees/count ────────────────────────────────────────────────────
# IMPORTANT: This must be registered BEFORE /{employee_id} so that FastAPI
# does not try to parse the string "count" as an integer.

@router.get(
    "/count",
    summary="Get total number of employees",
)
def employee_count_route(
    db: Session = Depends(get_db),
):
    return {"count": get_employee_count(db) if get_employee_count(db) is not None else 0}


# ─── GET /employees/critical-alerts ──────────────────────────────────────────
# Also before /{employee_id}

@router.get(
    "/critical-alerts",
    response_model=list[EmployeeCriticalAlerts],
    summary="Employees whose critical skills are missing, too low or unconfirmed",
)
def critical_alerts_route(
    employee_id: int | None = None,
    db: Session = Depends(get_db),
):
    return get_critical_alerts(db, employee_id)


# ─── GET /employees/common-gaps ──────────────────────────────────────────────

@router.get(
    "/common-gaps",
    response_model=list[CommonGap],
    summary="The essential skills that the most employees lack for their position",
)
def common_gaps_route(
    limit: int = Query(default=8, ge=1, le=50),
    db: Session = Depends(get_db),
):
    return get_common_gaps(db, limit)


# ─── GET /employees ───────────────────────────────────────────────────────────

@router.get(
    "/",
    response_model=list[EmployeeResponse],
    summary="List all employees",
)
def get_employees_route(
    db: Session = Depends(get_db),
):
    return get_employees(db)


# ─── GET /employees/{employee_id} ─────────────────────────────────────────────

@router.get(
    "/{employee_id}",
    response_model=EmployeeResponse,
    summary="Get a single employee by ID",
)
def get_employee_route(
    employee_id: int,
    db: Session = Depends(get_db),
):
    employee = get_employee(db, employee_id)

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    return employee


# ─── PUT /employees/{employee_id} ─────────────────────────────────────────────

@router.put(
    "/{employee_id}",
    response_model=EmployeeResponse,
    summary="Partially update an employee (only provided fields are changed)",
)
def update_employee_route(
    employee_id: int,
    employee: EmployeeUpdate,
    db: Session = Depends(get_db),
):
    updated = update_employee(db, employee_id, employee)

    if not updated:
        raise HTTPException(status_code=404, detail="Employee not found")

    return updated


# ─── DELETE /employees/{employee_id} ──────────────────────────────────────────

@router.delete(
    "/{employee_id}",
    summary="Delete an employee by ID",
)
def delete_employee_route(
    employee_id: int,
    db: Session = Depends(get_db),
):
    employee = delete_employee(db, employee_id)

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    return {"message": "Employee deleted"}



# ─── POST /employees/{employee_id}/account-link ──────────────────────────────

@router.post(
    "/{employee_id}/account-link",
    response_model=AccountLinkCreated,
    status_code=201,
    summary="Create a one-time link to set up a login or reset its password",
)
def create_account_link_route(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_hr),
):
    employee = get_employee(db, employee_id)

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    return links.create_link(db, employee, created_by=current_user)


# ─── GET /employees/{employee_id}/skill-gap ──────────────────────────────────

@router.get(
    "/{employee_id}/skill-gap",
    summary="Employee skill gap analysis: the saved report, or a new one if skills changed",
)
def employee_skill_gap_route(
    employee_id: int,
    refresh: bool = False,
    db: Session = Depends(get_db),
    language: Language = Depends(get_language),
):
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Gemini API key is not configured.",
        )

    service = SkillGapService()

    try:
        result = service.generate_employee_gap_analysis(
            db=db,
            employee_id=employee_id,
            api_key=GEMINI_API_KEY,
            refresh=refresh,
            language=language,
        )

    except NoRequiredSkillsError as e:
        raise HTTPException(
            status_code=409,
            detail=str(e),
        )

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )

    except Exception:
        logger.exception("Gap analysis failed for employee_id=%s", employee_id)
        raise HTTPException(
            status_code=500,
            detail="The gap analysis failed. Please try again.",
        )

    # The AI call failed (e.g. Gemini overloaded); the details are in the log
    if result["gap_analysis"] is None:
        raise HTTPException(
            status_code=503,
            detail="The AI service is busy or unavailable right now. Please try again in a minute.",
        )

    # A separate section with its own score; never part of the readiness score
    result["soft_skills"] = localize(db, employee_section(db, get_employee(db, employee_id)), language)
    return result


# ─── GET /employees/{employee_id}/skill-gap/pdf ──────────────────────────────

@router.get(
    "/{employee_id}/skill-gap/pdf",
    summary="The last saved gap analysis as a PDF",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def employee_skill_gap_pdf_route(
    employee_id: int,
    allow_outdated: bool = False,
    db: Session = Depends(get_db),
    language: Language = Depends(get_language),
):
    employee = get_employee(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    try:
        content = create_report_pdf(db, employee, language, allow_outdated)
    except NoSavedReportError:
        return JSONResponse(status_code=409, content={
            "detail": "There is no saved analysis in this language yet. Run the gap analysis first.",
            "code": "NO_SAVED_REPORT",
        })
    except ReportOutdatedError:
        return JSONResponse(status_code=409, content={
            "detail": "The employee's skills or the position changed after the last analysis.",
            "code": "REPORT_OUTDATED",
        })
    return Response(content, media_type="application/pdf")


# ─── GET /employees/{employee_id}/course-recommendations ─────────────────────

@router.get(
    "/{employee_id}/course-recommendations",
    response_model=CourseRecommendationResponse,
    summary="Recommend the company's own courses for an employee's skill gaps",
)
def employee_course_recommendations_route(
    employee_id: int,
    db: Session = Depends(get_db),
    language: Language = Depends(get_language),
):
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Gemini API key is not configured.",
        )

    try:
        result = CourseRecommendationService().recommend_for_employee(
            db=db,
            employee_id=employee_id,
            api_key=GEMINI_API_KEY,
            language=language,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    # The AI call failed (e.g. Gemini overloaded); the details are in the log
    if result is None:
        raise HTTPException(
            status_code=503,
            detail="The AI service is busy or unavailable right now. Please try again in a minute.",
        )

    return result


# ─── NESTED EMPLOYEE SKILLS ENDPOINTS ──────────────────────────────────────────

# @router.get("/{employee_id}/skills", response_model=list[EmployeeSkillResponse])
# def get_employee_skills_route(employee_id: int, db: Session = Depends(get_db)):
#     employee = get_employee(db, employee_id)
#     if not employee:
#         raise HTTPException(status_code=404, detail="Employee not found")
#     return get_employee_skills(db, employee_id)


# @router.post("/{employee_id}/skills", response_model=EmployeeSkillResponse, status_code=201)
# def add_employee_skill_route(
#     employee_id: int,
#     employee_skill: EmployeeSkillCreate,
#     db: Session = Depends(get_db),
# ):
#     employee = get_employee(db, employee_id)
#     if not employee:
#         raise HTTPException(status_code=404, detail="Employee not found")
    
#     skill = get_skill(db, employee_skill.skill_id)
#     if not skill:
#         raise HTTPException(status_code=404, detail="Skill not found")
        
#     existing = get_employee_skill(db, employee_id, employee_skill.skill_id)
#     if existing:
#         raise HTTPException(status_code=400, detail="Employee already has this skill.")
        
#     return add_skill_to_employee(db, employee_id, employee_skill)


# @router.put("/{employee_id}/skills/{skill_id}", response_model=EmployeeSkillResponse)
# def update_employee_skill_route(
#     employee_id: int,
#     skill_id: int,
#     employee_skill: EmployeeSkillUpdate,
#     db: Session = Depends(get_db),
# ):
#     employee = get_employee(db, employee_id)
#     if not employee:
#         raise HTTPException(status_code=404, detail="Employee not found")
        
#     existing = get_employee_skill(db, employee_id, skill_id)
#     if not existing:
#         raise HTTPException(status_code=404, detail="Employee skill association not found")
        
#     if employee_skill.skill_id is not None and employee_skill.skill_id != skill_id:
#         # Check if the new skill exists
#         skill = get_skill(db, employee_skill.skill_id)
#         if not skill:
#             raise HTTPException(status_code=404, detail="New skill not found")
#         # Check uniqueness for the new pair
#         duplicate_check = get_employee_skill(db, employee_id, employee_skill.skill_id)
#         if duplicate_check:
#             raise HTTPException(status_code=400, detail="Employee already has this skill.")
            
#     updated = update_employee_skill(db, employee_id, skill_id, employee_skill)
#     return updated


# @router.delete("/{employee_id}/skills/{skill_id}")
# def remove_employee_skill_route(
#     employee_id: int,
#     skill_id: int,
#     db: Session = Depends(get_db),
# ):
#     employee = get_employee(db, employee_id)
#     if not employee:
#         raise HTTPException(status_code=404, detail="Employee not found")
        
#     removed = remove_skill_from_employee(db, employee_id, skill_id)
#     if not removed:
#         raise HTTPException(status_code=404, detail="Employee skill association not found")
        
#     return {"message": "Skill removed from employee"}
