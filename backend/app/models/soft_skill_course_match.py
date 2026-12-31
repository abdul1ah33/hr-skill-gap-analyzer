from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class SoftSkillCourseMatch(Base):
    """
    Which of the company's courses teach which soft skill, chosen by the AI.
    One row for the whole catalog; catalog_hash detects changes to it.
    """

    __tablename__ = "soft_skill_course_matches"

    catalog_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    # [{"construct_id", "course_id", "reason_en", "reason_ar"}], the best course of a skill first
    matches: Mapped[list] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
