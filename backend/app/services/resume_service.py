import logging
import os
import re

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai.resume_matcher import match_resume_to_skills
from app.ai.resume_parser import parse_resume
from app.core.exceptions import ArabicResumeError, PositionNotFoundError
from app.crud.employee import ensure_contact_is_free
from app.models.certification import Certification
from app.models.education import Education
from app.models.employee import Employee
from app.models.employee_skill import EmployeeSkill, SkillLevel
from app.models.position import Position
from app.models.position_skill import PositionSkill
from app.models.skill import Skill
from app.services.pdf_extractor import PDFService
from app.services.resume_privacy import ContactDetails, find_contact_details, hide_personal_details, is_arabic_resume
from app.utils.skill_names import normalize_skill_name

logger = logging.getLogger(__name__)

PLACEHOLDER = re.compile(r"\[(?:NAME|EMAIL|PHONE|LINK|ID|ADDRESS|HIDDEN|ARABIC TEXT)\]")

SENIORITY = re.compile(r"^(?:(?:senior|sr|junior|jr|mid[- ]level|entry[- ]level|experienced|trainee)\b\.?\s*)+", re.IGNORECASE)

LEVEL_ORDER = [SkillLevel.BEGINNER, SkillLevel.INTERMEDIATE, SkillLevel.ADVANCED]


def _text(value: str | None, max_length: int) -> str | None:
    """Trimmed and cut to the column's length; None when empty."""
    return (value or "").strip()[:max_length].strip() or None


def _without_placeholders(text: str) -> str:
    return " ".join(PLACEHOLDER.sub("", text).split()).strip(" ,-|:")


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


def _find_position(db: Session, title: str) -> Position | None:
    """
    The company's position with this title. "Senior Electrician" in a resume
    is the company's "Electrician" when it has no senior position of its own.
    """
    for wanted in dict.fromkeys((title, SENIORITY.sub("", title).strip())):
        position = (
            db.query(Position)
            .filter(func.lower(Position.title) == wanted.lower())
            .order_by(Position.id)
            .first()
        )
        if position is not None:
            return position
    return None


class ResumeService:

    def __init__(self):
        self.pdf_service = PDFService()
        # Set by extract_candidate, for comparing the resume with the position.
        # Without the personal details, because it goes to the AI too.
        self.resume_text: str | None = None
        # False when that comparison was needed but the AI call failed
        self.skills_checked = True

    def read(self, file_path: str) -> str:
        """
        The text of the file; nothing leaves the server.

        Raises:
            ArabicResumeError: only English resumes can be imported.
        """
        text = self.pdf_service.extract_text(file_path)
        if is_arabic_resume(text):
            raise ArabicResumeError()
        return text

    def text_for_ai(self, file_path: str, contact: ContactDetails, also_hide: str | None = None) -> str:
        """The resume without personal details. `also_hide`: HR's own words, separated by commas."""
        text = self.read(file_path)
        found = find_contact_details(text)
        return hide_personal_details(
            text,
            contact.first_name,
            contact.last_name,
            also_hide=re.split(r"[,\n]", also_hide or ""),
            # The found name is how the resume writes it, if HR corrected it
            known=[f"{found.first_name} {found.last_name}", contact.email, contact.phone],
        )

    def extract_candidate(self, file_path: str, contact: ContactDetails, also_hide: str | None = None) -> dict:
        """
        What the AI finds in the resume, joined with the contact details that
        HR confirmed. The AI never gets those.
        """

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY environment variable is not configured."
            )

        self.resume_text = self.text_for_ai(file_path, contact, also_hide)

        candidate = parse_resume(
            raw_text=self.resume_text,
            api_key=api_key,
        )

        for field in ("education", "certifications"):
            candidate[field] = [clean for item in candidate[field] if (clean := _without_placeholders(item))]
        candidate["skills"] = [s for s in candidate["skills"] if not PLACEHOLDER.search(s["name"])]
        candidate["position"] = _without_placeholders(candidate["position"] or "") or None

        return {**candidate, **contact.model_dump()}

    def create_employee_from_resume(
        self,
        db: Session,
        candidate: dict,
        position_id: int | None = None,
    ) -> Employee:
        """
        Create the employee. `position_id` (chosen by HR) is used instead of
        the job title in the resume.

        Raises:
            EmployeeConflictError: another employee has this email or phone.
            PositionNotFoundError: there is no position with this id.
            ValueError: no position was chosen and the resume doesn't show one.
        """

        # ---------------------------------------------------------
        # 1. Check the data before saving anything
        # ---------------------------------------------------------

        position_title = _text(candidate.get("position"), 100)

        if position_id is None and not position_title:
            raise ValueError(
                "Could not determine the candidate's position from the resume."
            )

        email = candidate["email"]
        phone = (candidate.get("phone") or "").strip()
        # Too long means it isn't one phone number; HR can add it later
        phone = phone if 0 < len(phone) <= 20 else None

        ensure_contact_is_free(db, email=email, phone=phone)

        # ---------------------------------------------------------
        # 2. Find or create position
        # ---------------------------------------------------------

        if position_id is not None:
            position = db.get(Position, position_id)
            if position is None:
                raise PositionNotFoundError()
        else:
            position = _find_position(db, position_title)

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

        self._add_skills(db, employee, candidate.get("skills") or [])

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

        # ---------------------------------------------------------
        # 8. Look for the position's required skills in the resume
        # ---------------------------------------------------------

        self._add_required_skills_shown(db, employee)

        return employee

    def _add_required_skills_shown(self, db: Session, employee: Employee) -> None:
        """The import still succeeds without this; see skills_checked."""
        required = [
            name for (name,) in db.query(Skill.name)
            .join(PositionSkill, PositionSkill.skill_id == Skill.id)
            .filter(PositionSkill.position_id == employee.position_id)
        ]
        if not self.resume_text or not required:
            return

        try:
            shown = match_resume_to_skills(
                resume_text=self.resume_text,
                job_title=employee.position.title,
                required_skills=required,
                api_key=os.getenv("GEMINI_API_KEY"),
            )
            self._add_skills(db, employee, shown)
            db.commit()
        except Exception:
            db.rollback()
            self.skills_checked = False
            logger.exception("Comparing the resume with the position failed for employee %s", employee.id)

    @staticmethod
    def _add_skills(db: Session, employee: Employee, skills: list[dict]) -> None:
        """Add the skills; one the employee has already keeps its highest level."""
        own = {
            row.skill_id: row
            for row in db.query(EmployeeSkill).filter(EmployeeSkill.employee_id == employee.id)
        }

        for skill_name, level in _unique_skills(skills).items():
            skill = db.query(Skill).filter(Skill.name == skill_name).first()
            if not skill:
                skill = Skill(name=skill_name)
                db.add(skill)
                db.flush()

            existing = own.get(skill.id)
            if existing is None:
                db.add(EmployeeSkill(employee_id=employee.id, skill_id=skill.id, level=level))
            elif LEVEL_ORDER.index(level) > LEVEL_ORDER.index(existing.level):
                existing.level = level
