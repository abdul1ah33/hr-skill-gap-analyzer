from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field


# Phone numbers are unique, so an empty one must be stored as NULL
Phone = Annotated[
    Optional[Annotated[str, Field(max_length=20)]],
    BeforeValidator(lambda value: (value.strip() or None) if isinstance(value, str) else value),
]



class DepartmentSimple(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class PositionSimple(BaseModel):
    id: int
    title: str
    department: Optional[DepartmentSimple] = None

    model_config = ConfigDict(from_attributes=True)


class RoleSimple(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class AccountSimple(BaseModel):
    username: str
    last_login: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class SkillSimple(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class EmployeeSkillSimple(BaseModel):
    id: int
    skill: SkillSimple
    level: str
    # True when the level was set by a graded skill assessment
    verified: bool = False
    not_confirmed: bool = False
    last_assessed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class EducationSimple(BaseModel):
    id: int
    description: str

    model_config = ConfigDict(from_attributes=True)


class CertificationSimple(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class EmployeeBase(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: Optional[str] = None
    gender: Optional[str] = None
    years_experience: Optional[int] = None
    department_id: Optional[int] = None
    position_id: int
    notes: Optional[str] = None


class EmployeeCreate(EmployeeBase):
    phone: Phone = None


class EmployeeUpdate(BaseModel):
    employee_number: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Phone = None
    gender: Optional[str] = None
    years_experience: Optional[int] = None
    department_id: Optional[int] = None
    position_id: Optional[int] = None
    notes: Optional[str] = None


class EmployeeResponse(EmployeeBase):
    id: int
    employee_number: str
    created_at: datetime
    updated_at: datetime

    department: Optional[DepartmentSimple] = None
    position: Optional[PositionSimple] = None
    role: Optional[RoleSimple] = None
    # The employee's login; null until they accept an invite link
    account: Optional[AccountSimple] = Field(None, validation_alias="user")

    employee_skills: list[EmployeeSkillSimple] = []
    education: list[EducationSimple] = []
    certifications: list[CertificationSimple] = []

    model_config = ConfigDict(from_attributes=True)