from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Translation(Base):
    """
    The Arabic version of an English text: a name, a test question, an answer.
    The key is the hash of the English text, so after an edit of that text the
    old translation is no longer used and the English is shown.
    """

    __tablename__ = "translations"

    text_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    arabic: Mapped[str] = mapped_column(Text, nullable=False)
