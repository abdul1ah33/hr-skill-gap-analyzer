from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class AssessmentSoftQuestion(Base):
    """
    One situation of the soft skills part, and the employee's ranking. The text
    and the correct ranking live in the item bank (app/soft_skills), not here.
    """

    __tablename__ = "assessment_soft_questions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "display_order"),
        UniqueConstraint("assessment_id", "item_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False)
    construct_id: Mapped[str] = mapped_column(String(40), nullable=False)
    item_id: Mapped[str] = mapped_column(String(20), nullable=False)
    display_order: Mapped[int] = mapped_column(nullable=False)
    # Bank option letters in the order shown; the browser only sees positions 1-4
    option_order: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    # Bank option letters from most to least effective; null when unanswered
    ranking: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SoftSkillResult(Base):
    """The level one test showed for one soft skill. The newest per skill counts."""

    __tablename__ = "soft_skill_results"
    __table_args__ = (UniqueConstraint("assessment_id", "construct_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False)
    construct_id: Mapped[str] = mapped_column(String(40), nullable=False)
    # Null: the answers did not show the skill
    level: Mapped[str | None] = mapped_column(String(20))
    mean_score: Mapped[float] = mapped_column(Float, nullable=False)
    # Behaviour tags the employee overrated repeatedly (insights_library.json)
    patterns: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    scoring_version: Mapped[str] = mapped_column(String(30), nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
