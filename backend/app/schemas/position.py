from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class DepartmentSimple(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class PositionBase(BaseModel):
    title: str
    department_id: Optional[int] = None
    description: Optional[str] = None
    level: Optional[str] = None
    salary_grade: Optional[str] = None


class PositionCreate(PositionBase):
    pass


class PositionUpdate(BaseModel):
    title: Optional[str] = None
    department_id: Optional[int] = None
    description: Optional[str] = None
    level: Optional[str] = None
    salary_grade: Optional[str] = None


class OccupationOption(BaseModel):
    code: str
    title: str


class OccupationUpdate(BaseModel):
    onet_code: str


class PositionSoftSkill(BaseModel):
    name: str
    required_level: str


class PositionSoftSkills(BaseModel):
    """The soft skill levels a position needs, from its O*NET occupation."""
    occupation: Optional[OccupationOption] = None
    # "template", "manual" (HR) or "ai"
    source: Optional[str] = None
    # Most needed first, compared with other jobs
    skills: list[PositionSoftSkill] = []


class PositionResponse(PositionBase):
    id: int
    # "manual", "ai" or "template:<key>@<version>"; set by the server
    source: str
    created_at: datetime
    updated_at: datetime
    department: Optional[DepartmentSimple] = None

    model_config = ConfigDict(from_attributes=True)
