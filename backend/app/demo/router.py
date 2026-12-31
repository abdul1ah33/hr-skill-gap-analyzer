"""
The demo's first page (one click instead of a password), and its own versions
of the requests that would accept a visitor's files or texts. Included before
the normal routers, so these answer first.
"""
import hashlib
import secrets
import threading
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.endpoints import position_skill, resume
from app.auth.dependencies import get_current_hr
from app.auth.schemas import TokenResponse
from app.auth.service import token_for
from app.core.config import DEMO_CONTACT_URL
from app.dependencies import get_db
from app.models.employee import Employee
from app.models.employee_skill import EmployeeSkill
from app.models.position import Position
from app.models.role import Role
from app.models.user import User
from app.schemas.position_skill import PositionSkillResponse, PositionSkillUpdate
from app.services.resume_privacy import ContactDetails
from app.services.translation_service import find_translations

router = APIRouter()

# Marks what visitors added, which is removed after a few hours
VISITOR_NOTE = "Added by a demo visitor"
VISITOR_HOURS = 3

GUESTS_PER_HOUR = 20

CV_FOLDER = Path(__file__).parent / "cvs"


class SampleCV(BaseModel):
    file: str
    name: str
    job: str


SAMPLE_CVS = [
    SampleCV(file="electrician.pdf", name="Tarek Elsharkawy", job="Electrician"),
    SampleCV(file="driver.pdf", name="Ramadan Atia", job="Driver"),
    SampleCV(file="software_engineer.pdf", name="Salma Radwan", job="Software Engineer"),
]
_CV_BY_HASH = {hashlib.sha256((CV_FOLDER / cv.file).read_bytes()).hexdigest(): cv for cv in SAMPLE_CVS}


# ─── First page ──────────────────────────────────────────────────────────────

class DemoJob(BaseModel):
    id: int
    title: str
    title_ar: str


class DemoInfo(BaseModel):
    jobs: list[DemoJob]
    contact_url: str


class GuestRequest(BaseModel):
    position_id: int


class GuestResponse(TokenResponse):
    employee_id: int


@router.get("/demo", response_model=DemoInfo)
def demo_info(db: Session = Depends(get_db)):
    jobs = db.query(Position.id, Position.title).order_by(Position.title).all()
    arabic = find_translations(db, [job.title for job in jobs])
    return DemoInfo(
        jobs=[DemoJob(id=job.id, title=job.title, title_ar=arabic.get(job.title, job.title)) for job in jobs],
        contact_url=DEMO_CONTACT_URL,
    )


@router.post("/demo/hr", response_model=TokenResponse)
def try_as_hr(db: Session = Depends(get_db)):
    return token_for(db.query(User).join(Role).filter(Role.name == "HR").order_by(User.id).first())


_recent_guests: dict[str, list[float]] = defaultdict(list)
_guests_lock = threading.Lock()


def _check_guest_limit(visitor: str) -> None:
    now = time.monotonic()
    with _guests_lock:
        for key in [key for key, times in _recent_guests.items() if times[-1] < now - 3600]:
            del _recent_guests[key]
        recent = [moment for moment in _recent_guests.get(visitor, []) if moment > now - 3600]
        if len(recent) >= GUESTS_PER_HOUR:
            raise HTTPException(status_code=429, detail="Too many tries from your network. Please try again later.")
        _recent_guests[visitor] = [*recent, now]


def _remove_old_visitors(db: Session) -> None:
    old = [
        employee_id for (employee_id,) in db.query(Employee.id).filter(
            Employee.notes == VISITOR_NOTE,
            Employee.created_at < datetime.now(UTC) - timedelta(hours=VISITOR_HOURS),
        )
    ]
    if old:
        db.query(User).filter(User.employee_id.in_(old)).delete(synchronize_session=False)
        db.query(Employee).filter(Employee.id.in_(old)).delete(synchronize_session=False)
        db.commit()


@router.post("/demo/employee", response_model=GuestResponse)
def try_as_employee(data: GuestRequest, request: Request, db: Session = Depends(get_db)):
    """
    An employee of their own for every visitor, because an employee can have
    only one open test. The skills are copied from someone in the same job.
    """
    position = db.get(Position, data.position_id)
    if position is None:
        raise HTTPException(status_code=404, detail="Position not found")
    _check_guest_limit(request.client.host if request.client else "")
    _remove_old_visitors(db)

    colleague = (
        db.query(Employee)
        .filter(Employee.position_id == position.id, Employee.notes.is_distinct_from(VISITOR_NOTE))
        .order_by(Employee.id)
        .first()
    )
    now = datetime.now(UTC)
    key = secrets.token_hex(6)
    guest = Employee(
        employee_number=f"G-{key}", first_name="Guest", last_name="-", email=f"guest-{key}@example.com",
        years_experience=colleague.years_experience if colleague else None,
        position_id=position.id, department_id=position.department_id, notes=VISITOR_NOTE, created_at=now,
    )
    guest.employee_skills = [
        EmployeeSkill(skill_id=own.skill_id, level=own.level) for own in (colleague.employee_skills if colleague else [])
    ]
    db.add(guest)
    db.flush()
    guest.last_name = str(guest.id)
    user = User(
        username=f"guest-{key}", email=guest.email, password_hash="no password",
        role_id=db.query(Role.id).filter(Role.name == "Employee").scalar_subquery(), employee_id=guest.id,
        # After the nightly reset the same id can be someone else's
        password_changed_at=now,
    )
    db.add(user)
    db.commit()
    return GuestResponse(**token_for(user).model_dump(), employee_id=guest.id)


# ─── CV import: only the sample CVs ──────────────────────────────────────────

@router.get("/demo/cvs", response_model=list[SampleCV])
def sample_cvs():
    return SAMPLE_CVS


@router.get("/demo/cvs/{file}", response_class=FileResponse)
def sample_cv(file: str):
    if file not in {cv.file for cv in SAMPLE_CVS}:
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(CV_FOLDER / file, media_type="application/pdf")


def _sample(file: UploadFile = File(...)) -> SampleCV:
    """Refuses any other file, so nobody's real CV is read or sent to the AI."""
    sample = _CV_BY_HASH.get(hashlib.file_digest(file.file, "sha256").hexdigest())
    file.file.seek(0)
    if sample is None:
        raise HTTPException(
            status_code=403, detail="The demo only accepts its sample CVs, to protect real people's data.",
        )
    return sample


def _contact(file: UploadFile) -> ContactDetails:
    """From the file itself: what the visitor typed would be shown to others."""
    contact = resume.find_details(file)
    file.file.seek(0)
    return contact


@router.post("/resume/details", response_model=ContactDetails, dependencies=[Depends(get_current_hr), Depends(_sample)])
def find_details(file: UploadFile = File(...)):
    return _contact(file)


@router.post("/resume/preview", dependencies=[Depends(get_current_hr), Depends(_sample)])
def preview(file: UploadFile = File(...), also_hide: str | None = Form(None, max_length=200)):
    return resume.preview(file, _contact(file), also_hide)


@router.post("/resume/extract", dependencies=[Depends(get_current_hr)])
def extract_resume(
    file: UploadFile = File(...),
    sample: SampleCV = Depends(_sample),
    also_hide: str | None = Form(None, max_length=200),
    position_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    contact = _contact(file)
    _remove_old_visitors(db)
    # The same CV can be imported by many visitors, but an email belongs to one employee
    name, _, domain = contact.email.partition("@")
    contact = contact.model_copy(update={"email": f"{name}.{secrets.token_hex(3)}@{domain}", "phone": ""})
    if position_id is None:
        position_id = db.query(Position.id).filter(Position.title == sample.job).scalar()

    result = resume.extract_resume(file, contact, also_hide, position_id, db)
    employee = db.get(Employee, result["employee_id"])
    employee.notes = VISITOR_NOTE
    employee.department_id = employee.position.department_id
    db.commit()
    return result


# ─── Position skills: without the free text ──────────────────────────────────

@router.put(
    "/positionSkills/{position_id}/skills/{ps_id}",
    response_model=PositionSkillResponse,
    dependencies=[Depends(get_current_hr)],
)
def update_position_skill(position_id: int, ps_id: int, data: PositionSkillUpdate, db: Session = Depends(get_db)):
    changes = data.model_dump(exclude_unset=True, exclude={"short_description"})
    return position_skill.update_position_skill(position_id, ps_id, PositionSkillUpdate(**changes), db)
