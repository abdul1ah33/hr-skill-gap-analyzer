from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.core.paths

from app.auth.router import router as auth_router

from app.api.endpoints.employees import router as employee_router
from app.api.endpoints.departments import router as department_router
from app.api.endpoints.positions import router as position_router
from app.api.endpoints.skills import router as skill_router
from app.api.endpoints.me import router as me_router
from app.api.endpoints.employee_skill import router as employee_skill_router
# from backend.app.api.endpoints.old.position_skill import router as position_skill_router
from app.api.endpoints.position_skill import router as position_skill_router
from app.api.endpoints.skill_aliases import router as skill_alias_router
from app.api.endpoints.resume import router as resume_router
from app.api.endpoints.assessment import router as assessment_router
from app.api.endpoints.assessments import router as assessments_router
from app.api.endpoints.employee_assessments import router as employee_assessments_router
from app.api.endpoints.question_bank import router as question_bank_router
from app.api.endpoints.soft_skill_courses import router as soft_skill_courses_router
from app.api.endpoints.organization import router as organization_router
from app.api.endpoints.translations import router as translations_router

from app.core.config import CORS_ORIGINS, DEMO_MODE, QUESTION_WRITER_ENABLED
from app.core.exception_handlers import register_exception_handlers
from app.services.question_writer_service import start_worker


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Visitors of the demo must not use up its AI requests in the background
    stops = [start_worker()] if QUESTION_WRITER_ENABLED and not DEMO_MODE else []
    if DEMO_MODE:
        from app.demo.reset import start_nightly_reset
        stops.append(start_nightly_reset())
    yield
    for stop in stops:
        stop.set()


app = FastAPI(
    title="AI-Based HR Assisting App",
    description="REST API for the AI-powered HR assistant.",
    version="1.0.0",
    lifespan=lifespan,
)

register_exception_handlers(app)

if DEMO_MODE:
    from app.demo import ai_limits
    from app.demo.guard import DemoGuard
    from app.demo.router import router as demo_router

    ai_limits.install()
    app.add_middleware(DemoGuard)
    # Before the normal routers, because it replaces some of their requests
    app.include_router(demo_router, tags=["Demo"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Routers ─────────────────────────────────────────────────────────────────

app.include_router(
    auth_router,
    prefix="/auth",
    tags=["Authentication"],
)

app.include_router(
    organization_router,
    prefix="/organization",
    tags=["Organization"],
)

app.include_router(
    translations_router,
    prefix="/translations",
    tags=["Translations"],
)

app.include_router(
    me_router,
    prefix="/me",
    tags=["Me"],
)

app.include_router(
    employee_router,
    prefix="/employees",
    tags=["Employees"],
)

app.include_router(
    department_router,
    prefix="/departments",
    tags=["Departments"],
)

app.include_router(
    position_router,
    prefix="/positions",
    tags=["Positions"],
)

app.include_router(
    skill_router,
    prefix="/skills",
    tags=["Skills"],
)

app.include_router(
    skill_alias_router,
    prefix="/skill-aliases",
    tags=["Skill Aliases"],
)

app.include_router(
    employee_skill_router,
    prefix="/employees/{employee_id}/skills",
    tags=["Employee Skills"],
)

app.include_router(
    position_skill_router,
    prefix="/positionSkills",
    tags=["Position Skills"],
)

app.include_router(
    resume_router,
    prefix="/resume",
    tags=["Resume Import"],
)

app.include_router(
    assessment_router,
    prefix="/assessment",
    tags=["Assessment"],
)

app.include_router(
    assessments_router,
    prefix="/assessments",
    tags=["Skill Assessments"],
)

app.include_router(
    employee_assessments_router,
    prefix="/employees/{employee_id}/assessments",
    tags=["Skill Assessments (HR)"],
)

app.include_router(
    question_bank_router,
    prefix="/question-bank",
    tags=["Question Bank"],
)

app.include_router(
    soft_skill_courses_router,
    prefix="/soft-skill-courses",
    tags=["Soft Skill Courses"],
)

# ─── Health check ─────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    return {"message": "Welcome to the AI HR Assistant API"}