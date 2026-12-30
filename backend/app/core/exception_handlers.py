from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette import status

from app.core.exceptions import (
    EmployeeNotFoundError,
    SkillNotFoundError,
    EmployeeSkillAlreadyExistsError,
    EmployeeSkillNotFoundError,
    PositionNotFoundError,
    PositionSkillNotFoundError,
    PositionSkillAlreadyExistsError,
    AssessmentError,
    EmployeeConflictError,
    ResumeEmailRequiredError,
    NotFoundError,
    ConflictError,
)


def register_exception_handlers(app: FastAPI):
    @app.exception_handler(EmployeeNotFoundError)
    async def employee_not_found_exception_handler(
        request: Request, exc: EmployeeNotFoundError
    ):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(SkillNotFoundError)
    async def skill_not_found_exception_handler(
        request: Request, exc: SkillNotFoundError
    ):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(EmployeeSkillAlreadyExistsError)
    async def employee_skill_already_exists_exception_handler(
        request: Request, exc: EmployeeSkillAlreadyExistsError
    ):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )

    @app.exception_handler(EmployeeSkillNotFoundError)
    async def employee_skill_not_found_exception_handler(
        request: Request, exc: EmployeeSkillNotFoundError
    ):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(PositionNotFoundError)
    async def position_not_found_handler(
        request: Request,
        exc: PositionNotFoundError,
    ):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(PositionSkillNotFoundError)
    async def position_skill_not_found_handler(
        request: Request,
        exc: PositionSkillNotFoundError,
    ):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(PositionSkillAlreadyExistsError)
    async def position_skill_already_exists_handler(
        request: Request,
        exc: PositionSkillAlreadyExistsError,
    ):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )

    @app.exception_handler(EmployeeConflictError)
    async def employee_conflict_handler(
        request: Request,
        exc: EmployeeConflictError,
    ):
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError):
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    async def conflict_handler(request: Request, exc: ConflictError):
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})

    @app.exception_handler(ResumeEmailRequiredError)
    async def resume_email_required_handler(
        request: Request,
        exc: ResumeEmailRequiredError,
    ):
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc), "code": exc.code},
        )

    @app.exception_handler(AssessmentError)
    async def assessment_error_handler(
        request: Request,
        exc: AssessmentError,
    ):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": str(exc), "code": exc.code, **exc.extra()},
        )
