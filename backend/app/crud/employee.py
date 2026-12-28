from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import EmployeeConflictError, PositionNotFoundError

from app.models.employee import Employee
from app.models.employee_skill import EmployeeSkill
from app.models.position import Position
from app.models.position_skill import PositionSkill
from app.models.user import User
from app.schemas.employee import EmployeeCreate, EmployeeUpdate


def _base_query(db: Session):
    """
    Shared query with all relationship eager-loads to avoid N+1 queries
    and prevent lazy-loading errors when Pydantic serializes the response.
    """
    return db.query(Employee).options(
        selectinload(Employee.department),
        selectinload(Employee.position)
            .selectinload(Position.position_skills)
            .selectinload(PositionSkill.skill),
        selectinload(Employee.position)
            .selectinload(Position.department),
        selectinload(Employee.employee_skills).selectinload(EmployeeSkill.skill),
        selectinload(Employee.education),
        selectinload(Employee.certifications),
        selectinload(Employee.user).selectinload(User.role),
    )


# ─── Checks ──────────────────────────────────────────────────────────────────

def ensure_contact_is_free(
    db: Session,
    email: str | None = None,
    phone: str | None = None,
    employee_id: int | None = None,
) -> None:
    """
    Raise EmployeeConflictError when another employee (or another person's
    login) has this email or phone. employee_id is the employee being edited.
    """
    others = db.query(Employee.id).filter(Employee.id.is_distinct_from(employee_id))

    if email and others.filter(func.lower(Employee.email) == email.lower()).first():
        raise EmployeeConflictError(f"An employee with the email {email} already exists.")

    if phone and others.filter(Employee.phone == phone).first():
        raise EmployeeConflictError(f"An employee with the phone number {phone} already exists.")


def _commit(db: Session) -> None:
    """Commit; a duplicate saved by someone else a moment ago is a conflict."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505":  # unique violation
            raise EmployeeConflictError(
                "Another employee or account already uses this email, phone or employee number."
            ) from exc
        raise


# ─── Create ──────────────────────────────────────────────────────────────────

def create_employee(db: Session, employee: EmployeeCreate) -> Employee:
    ensure_contact_is_free(db, email=employee.email, phone=employee.phone)
    if db.get(Position, employee.position_id) is None:
        raise PositionNotFoundError()

    # employee_number is NOT NULL and comes from the ID, which only exists
    # after the insert: insert with a unique placeholder, then replace it
    db_employee = Employee(
        **employee.model_dump(),
        employee_number=f"TMP-{uuid4().hex[:16]}",
    )

    db.add(db_employee)

    # Generate the database ID
    db.flush()

    # Generate employee number from the database ID
    db_employee.employee_number = f"EMP{db_employee.id:04d}"

    _commit(db)
    db.refresh(db_employee)

    # Re-fetch with relationships loaded
    return (
        _base_query(db)
        .filter(Employee.id == db_employee.id)
        .first()
    )


# ─── Read all ────────────────────────────────────────────────────────────────

def get_employees(db: Session) -> list[Employee]:
    return _base_query(db).all()


# ─── Read one ────────────────────────────────────────────────────────────────

def get_employee(db: Session, employee_id: int) -> Employee | None:
    return _base_query(db).filter(Employee.id == employee_id).first()


# ─── Update (partial) ────────────────────────────────────────────────────────

def update_employee(
    db: Session,
    employee_id: int,
    employee: EmployeeUpdate,
) -> Employee | None:
    db_employee = get_employee(db, employee_id)

    if not db_employee:
        return None

    # Only update fields that were explicitly provided (not None)
    update_data = employee.model_dump(exclude_unset=True)

    ensure_contact_is_free(
        db,
        email=update_data.get("email"),
        phone=update_data.get("phone"),
        employee_id=employee_id,
    )

    for field, value in update_data.items():
        setattr(db_employee, field, value)

    # Employees can sign in with their email, so the login follows it
    if update_data.get("email") and db_employee.user:
        db_employee.user.email = update_data["email"]

    _commit(db)
    db.refresh(db_employee)

    # Re-fetch with eager-loaded relationships
    return _base_query(db).filter(Employee.id == db_employee.id).first()


# ─── Delete ──────────────────────────────────────────────────────────────────

def delete_employee(db: Session, employee_id: int) -> Employee | None:
    db_employee = get_employee(db, employee_id)

    if not db_employee:
        return None

    # The login goes with the employee. An HR login stays: it isn't only
    # this employee's, and deleting it could lock HR out
    user = db_employee.user
    if user is not None and user.role.name == "Employee":
        db.delete(user)

    db.delete(db_employee)
    db.commit()

    return db_employee


# ─── Count ───────────────────────────────────────────────────────────────────

def get_employee_count(db: Session) -> int:
    return db.query(Employee).count()
