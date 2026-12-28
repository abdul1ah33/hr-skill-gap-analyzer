import logging
import os
import tempfile

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_hr
from app.core.exceptions import EmployeeConflictError, PositionNotFoundError, ResumeEmailRequiredError
from app.dependencies import get_db
from app.services.resume_service import ResumeService


logger = logging.getLogger(__name__)

MAX_FILE_BYTES = 10 * 1024 * 1024


router = APIRouter(
    dependencies=[Depends(get_current_hr)]
)


# A plain `def`: FastAPI runs it in a worker thread, so the slow AI call
# doesn't block everyone else's requests (an `async def` would)
@router.post("/extract")
def extract_resume(
    file: UploadFile = File(...),
    email: str | None = Form(None),
    position_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    """
    Extract a resume and create the employee in the database. `email` is for
    resumes without one (error code RESUME_EMAIL_REQUIRED). Without a
    `position_id`, the position is taken from the resume.
    """

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file was provided.",
        )

    extension = os.path.splitext(file.filename)[1].lower()

    if extension not in {".pdf", ".docx"}:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are supported.",
        )

    contents = file.file.read(MAX_FILE_BYTES + 1)

    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The file is too large (at most 10 MB).",
        )

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=extension,
        ) as temp_file:

            temp_path = temp_file.name
            temp_file.write(contents)

        service = ResumeService()

        # AI extraction
        candidate = service.extract_candidate(temp_path)

        # Save everything to database
        employee = service.create_employee_from_resume(
            db=db,
            candidate=candidate,
            email=email,
            position_id=position_id,
        )

        return {
            "message": "Employee created successfully",
            "employee_id": employee.id,
            "employee_number": employee.employee_number,
            "candidate": candidate,
            # False: the AI couldn't compare the resume with the position
            "skills_checked": service.skills_checked,
        }

    except (ResumeEmailRequiredError, EmployeeConflictError, PositionNotFoundError):
        # Turned into 422 / 409 / 404 by the exception handlers
        db.rollback()
        raise

    except ValueError as exc:

        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:

        db.rollback()
        logger.exception("Resume import failed")

        raise HTTPException(
            status_code=500,
            detail="The resume could not be processed. Please try again, or add the employee manually.",
        )

    finally:

        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
