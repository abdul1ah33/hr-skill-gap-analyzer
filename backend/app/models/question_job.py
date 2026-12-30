from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.skill import Skill


class QuestionJob(Base):
    """
    A skill that needs test questions written by AI
    (app/services/question_writer_service.py). The row is deleted once HR
    has approved the questions.
    """

    __tablename__ = "question_jobs"

    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)

    # waiting, writing, ready (for HR to check), failed or skipped
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="waiting")

    # Why it is waiting, failed or skipped: quota, busy, no_key, error, too_few or too_broad
    reason: Mapped[str | None] = mapped_column(String(20), nullable=True)

    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )

    skill: Mapped[Skill] = relationship()
