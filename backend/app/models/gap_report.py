from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class GapReport(Base):
    """
    A saved gap analysis. It is shown again until its input (skills, levels,
    position, organization) changes, which input_hash detects.
    """

    __tablename__ = "gap_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    job_title: Mapped[str] = mapped_column(String(100), nullable=False)
    # The texts by the AI are in this language; names stay as they are in the database
    language: Mapped[str] = mapped_column(String(2), server_default="en", nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    readiness_score: Mapped[int] = mapped_column(nullable=False)
    readiness_status: Mapped[str] = mapped_column(String(30), nullable=False)
    skill_diff: Mapped[dict] = mapped_column(JSONB, nullable=False)
    gap_analysis: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # The course recommendations for this report; courses_hash detects catalog changes
    courses: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    courses_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
