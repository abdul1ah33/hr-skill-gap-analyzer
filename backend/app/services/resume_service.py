import logging
import os

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.ai.resume_parser import parse_resume
from app.core.exceptions import ResumeEmailRequiredError
from app.crud.employee import ensure_contact_is_free
from app.models.certification import Certification
from app.models.education import Education
from app.models.employee import Employee
from app.models.employee_skill import EmployeeSkill, SkillLevel
from app.models.position import Position
from app.models.skill import Skill
from app.services.pdf_extractor import PDFService
from app.utils.skill_names import normalize_skill_name

logger = logging.getLogger(__name__)

LEVEL_ORDER = [SkillLevel.BEGINNER, SkillLevel.INTERMEDIATE, SkillLevel.ADVANCED]


def _valid_email(value: str | None) -> str | None:
    try:
        return TypeAdapter(EmailStr).validate_python((value or "").strip())
    except ValidationError:
        return None


def _text(value: str | None, max_length: int) -> str | None:
    """Trimmed and cut to the column's length; None when empty."""
    return (value or "").strip()[:max_length].strip() or None


def _unique_skills(skills: list[dict]) -> dict[str, SkillLevel]:
    """One level per skill; a skill listed more than once keeps its highest."""
    levels: dict[str, SkillLevel] = {}
    for item in skills:
        name = normalize_skill_name(item["name"])
        level = SkillLevel(item["proficiency"])
        if not name or len(name) > 100:
            continue
        if name not in levels or LEVEL_ORDER.index(level) > LEVEL_ORDER.index(levels[name]):
            levels[name] = level
    return levels


class ResumeService:

    def __init__(self):
        self.pdf_service = PDFService()

    def extract_candidate(self, file_path: str) -> dict:
        """
        Extract candidate information from a resume.
        This method only performs AI extraction.
        """

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY environment variable is not configured."
            )

        raw_text = self.pdf_service.extract_text(file_path)

        return parse_resume(
            raw_text=raw_text,
            api_key=api_key,
        )

    def create_employee_from_resume(
        self,
        db: Session,
        candidate: dict,
        email: str | None = None,
    ) -> Employee:
        """
        Create the employee. `email` (typed by HR) is used instead of the
        one in the resume.

        Raises:
            ResumeEmailRequiredError: no usable email in the resume or from HR.
            EmployeeConflictError: another employee has this email or phone.
            ValueError: the resume doesn't show a position.
        """

        # ---------------------------------------------------------
        # 1. Check the data before saving anything
        # ---------------------------------------------------------

        position_title = _text(candidate.get("position"), 100)

        if not position_title:
            raise ValueError(
                "Could not determine the candidate's position from the resume."
            )

        email = _valid_email(email) or _valid_email(candidate.get("email"))

        if email is None:
            raise ResumeEmailRequiredError()

        phone = (candidate.get("phone") or "").strip()
        # Too long means it isn't one phone number; HR can add it later
        phone = phone if 0 < len(phone) <= 20 else None

        ensure_contact_is_free(db, email=email, phone=phone)

        # ---------------------------------------------------------
        # 2. Find or create position
        # ---------------------------------------------------------

        position = (
            db.query(Position)
            .filter(Position.title.ilike(position_title))
            .first()
        )

        position_is_new = position is None

        if not position:
            position = Position(
                title=position_title,
                description=None,
                level=None,
                salary_grade=None,
                department_id=None,
            )

            db.add(position)
            db.flush()

        # ---------------------------------------------------------
        # 3. Create employee
        # ---------------------------------------------------------

        employee = Employee(
            employee_number="TEMP",
            first_name=_text(candidate.get("first_name"), 100) or "Unknown",
            last_name=_text(candidate.get("last_name"), 100) or "Unknown",
            email=email,
            phone=phone,
            years_experience=candidate.get("years_experience"),
            position_id=position.id,
        )

        db.add(employee)

        db.flush()

        # Generate employee number
        employee.employee_number = f"EMP{employee.id:04d}"

        # ---------------------------------------------------------
        # 4. Create / attach skills
        # ---------------------------------------------------------

        for skill_name, level in _unique_skills(candidate.get("skills") or []).items():

            skill = (
                db.query(Skill)
                .filter(Skill.name == skill_name)
                .first()
            )

            if not skill:
                skill = Skill(
                    name=skill_name
                )

                db.add(skill)
                db.flush()

            db.add(
                EmployeeSkill(
                    employee_id=employee.id,
                    skill_id=skill.id,
                    level=level,
                )
            )

        # ---------------------------------------------------------
        # 5. Education and certifications
        # ---------------------------------------------------------

        for item in candidate.get("education") or []:
            if description := _text(item, 255):
                db.add(Education(employee_id=employee.id, description=description))

        for item in candidate.get("certifications") or []:
            if name := _text(item, 255):
                db.add(Certification(employee_id=employee.id, name=name))

        # ---------------------------------------------------------
        # 6. Commit everything
        # ---------------------------------------------------------

        db.commit()

        db.refresh(employee)

        # ---------------------------------------------------------
        # 7. Generate position skills for newly created positions
        # ---------------------------------------------------------

        if position_is_new:
            try:
                from app.services.position_skill_service import PositionSkillService
                PositionSkillService().generate_position_skills(
                    db=db,
                    position_id=position.id,
                )
            except Exception:
                db.rollback()
                logger.exception(
                    "Auto skill generation failed for new position '%s'",
                    position_title,
                )

        return employee
