"""
Importing a resume, in two steps: `details` finds the contact details on our
own server for HR to confirm, `extract` hides them, lets the AI read the rest
and creates the employee. `preview` shows exactly what the AI would get.
"""
import logging
import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import EmailStr
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_hr
from app.core.exceptions import ArabicResumeError, EmployeeConflictError, PositionNotFoundError
from app.dependencies import get_db
from app.services.resume_privacy import ContactDetails, find_contact_details
from app.services.resume_service import ResumeService


logger = logging.getLogger(__name__)

MAX_FILE_BYTES = 10 * 1024 * 1024


router = APIRouter(
    dependencies=[Depends(get_current_hr)]
)


@contextmanager
def _saved(file: UploadFile) -> Iterator[str]:
    """The upload as a temporary file, checked first and deleted afterwards."""
    extension = os.path.splitext(file.filename or "")[1].lower()

    if extension not in {".pdf", ".docx"}:
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported.")

    contents = file.file.read(MAX_FILE_BYTES + 1)

    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="The file is too large (at most 10 MB).")

    with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
        temp_file.write(contents)

    try:
        yield temp_file.name
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except (HTTPException, ArabicResumeError, EmployeeConflictError, PositionNotFoundError):
        raise
    except Exception:
        logger.exception("Resume import failed")
        raise HTTPException(
            status_code=500,
            detail="The resume could not be processed. Please try again, or add the employee manually.",
        )
    finally:
        os.remove(temp_file.name)


Name = Annotated[str, Form(min_length=1, max_length=100, pattern=r"\S")]


def _confirmed(
    first_name: Name,
    last_name: Name,
    email: Annotated[EmailStr, Form()],
    phone: Annotated[str, Form(max_length=20)] = "",
) -> ContactDetails:
    return ContactDetails(
        first_name=first_name.strip(), last_name=last_name.strip(), email=email, phone=phone.strip(),
    )


# Plain `def`s: FastAPI runs them in a worker thread, so a slow file or AI
# call doesn't block everyone else's requests (an `async def` would)
@router.post("/details", response_model=ContactDetails)
def find_details(file: UploadFile = File(...)):
    """The contact details for HR to check. No AI: nothing leaves the server."""
    with _saved(file) as path:
        return find_contact_details(ResumeService().read(path))


@router.post("/preview")
def preview(
    file: UploadFile = File(...),
    contact: ContactDetails = Depends(_confirmed),
    also_hide: str | None = Form(None),
):
    """The text the AI would get. Nothing is sent."""
    with _saved(file) as path:
        return {"text": ResumeService().text_for_ai(path, contact, also_hide)}


@router.post("/extract")
def extract_resume(
    file: UploadFile = File(...),
    contact: ContactDetails = Depends(_confirmed),
    also_hide: str | None = Form(None),
    position_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    """
    Create the employee from the resume and the confirmed contact details.
    Without a `position_id`, the position is taken from the resume.
    """
    with _saved(file) as path:
        try:
            service = ResumeService()

            # AI extraction, without the personal details
            candidate = service.extract_candidate(path, contact, also_hide)

            # Save everything to database
            employee = service.create_employee_from_resume(
                db=db,
                candidate=candidate,
                position_id=position_id,
            )
        except Exception:
            db.rollback()
            raise

        return {
            "message": "Employee created successfully",
            "employee_id": employee.id,
            "employee_number": employee.employee_number,
            "candidate": candidate,
            # False: the AI couldn't compare the resume with the position
            "skills_checked": service.skills_checked,
        }
