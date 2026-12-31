"""
Alerts for the critical skills of a position, which HR marks on the position
page (for example safety procedures). They are separate from the readiness
score and always calculated from the current skills, so they need no gap
analysis and are never out of date.

The most common gaps of all employees (dashboard) are found the same way,
from the essential skills.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel
from sqlalchemy import ColumnElement, func
from sqlalchemy.orm import Session, joinedload

from app.models.employee import Employee
from app.models.employee_skill import EmployeeSkill
from app.models.gap_report import GapReport
from app.models.position_skill import PositionSkill
from app.models.skill import Skill
from app.services.skill_comparison_service import SkillComparisonService

AlertReason = Literal["missing", "below_level", "not_confirmed", "other_name"]


class CriticalAlert(BaseModel):
    skill: str
    # "missing" and "below_level" are red. "not_confirmed" (the last test did
    # not show the skill) and "other_name" (only the AI says that a skill of
    # the employee is the same one) are for HR to check.
    reason: AlertReason
    severity: Literal["red", "amber"]
    employee_level: str | None = None
    required_level: str
    # The employee's own skill name, for "other_name"
    employee_skill: str | None = None


class EmployeeCriticalAlerts(BaseModel):
    employee_id: int
    alerts: list[CriticalAlert]


class EmployeeGap(BaseModel):
    employee_id: int
    employee_level: str | None = None  # None: missing
    required_level: str


class CommonGap(BaseModel):
    skill: str
    # Employees whose position needs the skill
    needed_by: int
    # Those who don't have it at the level their position needs
    employees: list[EmployeeGap]


def get_common_gaps(db: Session, limit: int) -> list[CommonGap]:
    """The essential skills that the most employees don't have at the level they need."""
    needed_by = dict(
        db.query(Skill.name, func.count(Employee.id))
        .join(PositionSkill, PositionSkill.skill_id == Skill.id)
        .join(Employee, Employee.position_id == PositionSkill.position_id)
        .filter(PositionSkill.is_essential)
        .group_by(Skill.name)
        .all()
    )
    gaps: dict[str, list[EmployeeGap]] = {}
    for employee in _find_alerts(db, PositionSkill.is_essential):
        for alert in employee.alerts:
            if alert.severity == "red":
                gaps.setdefault(alert.skill, []).append(EmployeeGap(
                    employee_id=employee.employee_id,
                    employee_level=alert.employee_level,
                    required_level=alert.required_level,
                ))
    common = [CommonGap(skill=skill, needed_by=needed_by[skill], employees=found) for skill, found in gaps.items()]
    # With equal numbers, first the skill that a larger share is missing
    common.sort(key=lambda gap: (-len(gap.employees), gap.needed_by, gap.skill))
    return common[:limit]


def get_critical_alerts(db: Session, employee_id: int | None = None) -> list[EmployeeCriticalAlerts]:
    """The employees with an alert (or only the given one), red alerts first."""
    return _find_alerts(db, PositionSkill.is_critical, employee_id)


def _find_alerts(db: Session, which: ColumnElement[bool], employee_id: int | None = None) -> list[EmployeeCriticalAlerts]:
    """Checks the required skills that match `which`, for every employee or the given one."""
    query = (
        db.query(Employee.id, Employee.position_id)
        .filter(Employee.position_id.in_(db.query(PositionSkill.position_id).filter(which)))
        .order_by(Employee.id)
    )
    if employee_id is not None:
        query = query.filter(Employee.id == employee_id)
    employees = query.all()
    if not employees:
        return []
    employee_ids = [row.id for row in employees]

    needed: dict[int, list[PositionSkill]] = {}
    for row in (
        db.query(PositionSkill)
        .options(joinedload(PositionSkill.skill))
        .filter(which, PositionSkill.position_id.in_({e.position_id for e in employees}))
    ):
        needed.setdefault(row.position_id, []).append(row)

    owned: dict[int, dict[int, EmployeeSkill]] = {}
    for row in (
        db.query(EmployeeSkill)
        .options(joinedload(EmployeeSkill.skill))
        .filter(EmployeeSkill.employee_id.in_(employee_ids))
    ):
        owned.setdefault(row.employee_id, {})[row.skill_id] = row

    links = SkillComparisonService.alias_links(
        db,
        {row.skill_id for rows in needed.values() for row in rows}
        | {skill_id for skills in owned.values() for skill_id in skills},
    )
    same_skills = _same_skills(db, employee_ids)

    result = []
    for employee in employees:
        skills = owned.get(employee.id, {})
        alerts = [
            alert for required in needed[employee.position_id]
            if (alert := _check(required, skills, links, same_skills.get(employee.id, {})))
        ]
        if alerts:
            alerts.sort(key=lambda alert: (alert.severity != "red", alert.skill))
            result.append(EmployeeCriticalAlerts(employee_id=employee.id, alerts=alerts))
    return result


def _check(
    required: PositionSkill,
    skills: dict[int, EmployeeSkill],
    links: dict[int, set[int]],
    same_skills: dict[str, str],
) -> CriticalAlert | None:
    rank = SkillComparisonService.LEVEL_RANK
    needed = rank[required.required_skill_level.value]
    found, _ = SkillComparisonService.find_skill(required.skill_id, skills, links)

    def alert(reason: AlertReason, own: EmployeeSkill | None = None, **values) -> CriticalAlert:
        return CriticalAlert(
            skill=required.skill.name,
            reason=reason,
            severity="red" if reason in ("missing", "below_level") else "amber",
            employee_level=own.level.value if own else None,
            required_level=required.required_skill_level.value,
            **values,
        )

    if found is not None and rank[found.level.value] >= needed:
        return alert("not_confirmed", found) if found.not_confirmed else None

    # The gap analysis may have found it under another name. That is only the
    # AI's opinion, so it softens the alert but doesn't remove it.
    other_name = same_skills.get(required.skill.name.lower())
    other = next((own for own in skills.values() if own.skill.name.lower() == other_name), None)
    if other is not None and rank[other.level.value] >= needed:
        return alert("other_name", other, employee_skill=other.skill.name)
    if other is not None and (found is None or rank[other.level.value] > rank[found.level.value]):
        found = other  # the same level as in the gap report

    return alert("below_level", found) if found is not None else alert("missing")


def _same_skills(db: Session, employee_ids: list[int]) -> dict[int, dict[str, str]]:
    """{employee_id: {required skill: the employee's skill}} from each newest gap analysis."""
    rows = (
        db.query(GapReport.employee_id, GapReport.gap_analysis["reconciled_skills"])
        .distinct(GapReport.employee_id)
        .filter(GapReport.employee_id.in_(employee_ids))
        .order_by(GapReport.employee_id, GapReport.created_at.desc(), GapReport.id.desc())
    )
    return {
        employee_id: {
            match["target_skill"].strip().lower(): match["employee_skill"].strip().lower() for match in matches or []
        }
        for employee_id, matches in rows
    }
