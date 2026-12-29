"""
The soft skills section of the gap report, built from the assessed levels, the
O*NET-derived levels of the position and the fixed insights library
(data/insights_library.json). No LLM: the same answers always give the same text.

The score uses the same rule as the readiness score, but stays separate from it:
each tested skill earns assessed level / required level, at most 1.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Optional

from app.soft_skills.constructs import CONSTRUCTS, PROFICIENCY_ORDER
from app.soft_skills.schemas import RequiredLevel, SoftSkillEntry, SoftSkillSection

LIBRARY_PATH = Path(__file__).resolve().parent / "data" / "insights_library.json"

NOTE = (
    "The test shows how well someone recognises effective behaviour at work, not how they behave every day. "
    "Use these results together with the manager's judgement."
)

MEETS_FROM = 85
SOME_GAPS_FROM = 50


@dataclass(frozen=True)
class AssessedSkill:
    level: Optional[str]  # None: the answers did not show the skill
    patterns: list[str] = field(default_factory=list)
    assessed_at: Optional[datetime] = None


@lru_cache(maxsize=1)
def load_insights_library() -> dict:
    with open(LIBRARY_PATH, encoding="utf-8") as f:
        return json.load(f)


def _points(level: Optional[str]) -> int:
    return 0 if level is None else PROFICIENCY_ORDER.index(level) + 1


def _pattern_text(patterns: list[str], library: dict) -> Optional[str]:
    if not patterns:
        return None
    # The library says "tends to ..." about a person; here the subject is the answers
    parts = [library["patterns"][tag]["description"].replace("tends to", "tend to", 1) for tag in patterns]
    return f"The answers {'; they also '.join(parts)}."


def _entry(construct_id: str, assessed: Optional[AssessedSkill], required: Optional[RequiredLevel]) -> SoftSkillEntry:
    construct = CONSTRUCTS[construct_id]
    required_level = required.level if required else None
    entry = SoftSkillEntry(
        construct_id=construct_id,
        name=construct.name,
        definition=construct.definition,
        status="not_tested",
        required_level=required_level,
        required_behaviour=construct.behavioral_anchors[required_level] if required_level else None,
    )
    if assessed is None:
        return entry

    library = load_insights_library()
    entry.assessed_level = assessed.level
    entry.assessed_at = assessed.assessed_at
    entry.assessed_behaviour = construct.behavioral_anchors[assessed.level] if assessed.level else None
    entry.pattern = _pattern_text(assessed.patterns, library)

    if required_level is None:
        entry.status = "no_requirement"
    elif _points(assessed.level) >= _points(required_level):
        entry.status = "matched"
    else:
        entry.status = "needs_improvement"

    if entry.status == "needs_improvement" or (required_level is None and _points(assessed.level) <= 1):
        text = library["constructs"][construct_id]
        entry.why_it_matters = text["why_it_matters"]
        entry.habits = list(text["habits"])
        if assessed.patterns:
            # The habit that answers the observed pattern is the most useful one
            entry.habits = [library["patterns"][assessed.patterns[0]]["habit"], *entry.habits[:2]]
    return entry


def build_section(
    assessed: Mapping[str, AssessedSkill],
    required: Mapping[str, RequiredLevel],
    demand: Mapping[str, float],
    occupation: Optional[str] = None,
) -> SoftSkillSection:
    """All 8 skills: gaps first, then matched, then untested; most needed by the job first."""
    order = {"needs_improvement": 0, "no_requirement": 1, "matched": 2, "not_tested": 3}
    skills = sorted(
        (_entry(cid, assessed.get(cid), required.get(cid)) for cid in CONSTRUCTS),
        key=lambda e: (order[e.status], -demand.get(e.construct_id, 0)),
    )

    scored = [e for e in skills if e.status in ("matched", "needs_improvement")]
    score = status = None
    if scored:
        earned = sum(min(1.0, _points(e.assessed_level) / _points(e.required_level)) for e in scored)
        score = round(100 * earned / len(scored))
        # A skill far below what the job needs must not disappear in a good average
        far_below = any(_points(e.required_level) - _points(e.assessed_level) >= 2 for e in scored)
        if score >= MEETS_FROM and far_below:
            status = "some_gaps"
        else:
            status = "meets_needs" if score >= MEETS_FROM else "some_gaps" if score >= SOME_GAPS_FROM else "large_gaps"

    return SoftSkillSection(
        score=score,
        status=status,
        tested=sum(1 for e in skills if e.status != "not_tested"),
        total=len(skills),
        occupation=occupation,
        skills=skills,
        note=NOTE,
    )
