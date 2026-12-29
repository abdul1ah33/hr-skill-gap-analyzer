"""
The O*NET occupation of a position, which gives the soft skill levels the job
needs. It is matched once (template, HR or Gemini) and saved on the position.
"""
import logging

from sqlalchemy.orm import Session

from app.core.config import GEMINI_API_KEY
from app.models.position import Position
from app.soft_skills.required_levels import (
    demand_by_construct,
    gemini_occupation_picker,
    load_onet_levels,
    load_overrides,
    match_occupation,
    required_levels_for_occupation,
)
from app.soft_skills.schemas import RequiredLevel

logger = logging.getLogger(__name__)


def is_occupation(code: str) -> bool:
    return code in load_onet_levels()["occupations"]


def occupation_title(position: Position | None) -> str | None:
    if position is None or not position.onet_code:
        return None
    occupation = load_onet_levels()["occupations"].get(position.onet_code)
    return occupation["title"] if occupation else None


def occupation_titles(codes: set[str]) -> list[str]:
    occupations = load_onet_levels()["occupations"]
    return [occupations[code]["title"] for code in codes if code in occupations]


def ensure_occupation(db: Session, position: Position) -> None:
    """
    Match the position if it has no occupation yet. Commits, so call it before
    taking locks. Without a match (Gemini unavailable, or nothing similar) the
    position stays unmatched and the next call tries again.
    """
    if occupation_title(position) is not None:
        return
    try:
        match = match_occupation(
            position.title,
            load_onet_levels(),
            picker=gemini_occupation_picker(GEMINI_API_KEY) if GEMINI_API_KEY else None,
            overrides=load_overrides(),
            description=position.description,
        )
    except Exception:
        logger.exception("Could not match position %s to an O*NET occupation", position.id)
        return
    if match is not None:
        position.onet_code = match.soc_code
        position.onet_source = "ai"
        db.commit()


def required_soft_levels(position: Position | None) -> dict[str, RequiredLevel]:
    """Empty when the position has no occupation."""
    if occupation_title(position) is None:
        return {}
    # Only the title says whether it's a trainee post; the position's "level"
    # is also "Junior" for experienced staff who don't manage anyone
    return required_levels_for_occupation(position.onet_code, load_onet_levels(), seniority=position.title)


def soft_skill_demand(position: Position | None) -> dict[str, float]:
    if occupation_title(position) is None:
        return {}
    return demand_by_construct(position.onet_code, load_onet_levels())
