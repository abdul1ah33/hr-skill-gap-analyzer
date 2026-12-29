"""
The readiness score, calculated from the skill comparison: the same skills
always give the same score.

- Each required skill earns employee level / required level, at most 1
  (Beginner 1, Intermediate 2, Advanced 3), so a missing skill earns 0.
- Essential skills weigh 3, optional skills 1.
- With an essential skill missing completely, the score is at most 74.

90-100 is "Ready", 75-89 "Nearly Ready", 50-74 "Needs Upskilling", 35-49 "Major Gaps",
below 35 "Not a Fit". So with an essential skill missing nobody is "Nearly Ready".
"""
from typing import NamedTuple

# A new version makes saved reports out of date
SCORING_VERSION = "2026-12-29.v2"

LEVEL_POINTS = {"None": 0, "Beginner": 1, "Intermediate": 2, "Advanced": 3}
PRIORITY_WEIGHTS = {"Essential": 3, "Optional": 1}

MISSING_ESSENTIAL_CAP = 74
STATUSES = ((90, "Ready"), (75, "Nearly Ready"), (50, "Needs Upskilling"), (35, "Major Gaps"), (0, "Not a Fit"))


class ScoreLimit(NamedTuple):
    """Why the score is lower than the skill levels alone would give."""
    score_without_limit: int
    missing_skills: list[str]


class Readiness(NamedTuple):
    score: int
    status: str
    limit: ScoreLimit | None  # None when the limit didn't change the score


def calculate_readiness(required_skills: list[dict]) -> Readiness:
    """
    For all required skills of a position, each with skill, employee_level,
    required_level and priority. Must not be empty.
    """
    earned = 0.0
    possible = 0
    missing_essential = []

    for skill in required_skills:
        weight = PRIORITY_WEIGHTS[skill["priority"]]
        points = LEVEL_POINTS[skill["employee_level"]]

        possible += weight
        earned += weight * min(1.0, points / LEVEL_POINTS[skill["required_level"]])
        if points == 0 and skill["priority"] == "Essential":
            missing_essential.append(skill["skill"])

    score = round(100 * earned / possible)
    limit = None
    if missing_essential and score > MISSING_ESSENTIAL_CAP:
        limit = ScoreLimit(score, sorted(missing_essential))
        score = MISSING_ESSENTIAL_CAP

    status = next(name for minimum, name in STATUSES if score >= minimum)
    return Readiness(score, status, limit)
