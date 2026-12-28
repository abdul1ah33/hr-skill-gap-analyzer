"""
The readiness score, calculated from the skill comparison: the same skills
always give the same score.

- Each required skill earns employee level / required level, at most 1
  (Beginner 1, Intermediate 2, Advanced 3), so a missing skill earns 0.
- Essential skills weigh 3, optional skills 1.
- With an essential skill missing completely, the score is at most 74.

90-100 is "Ready", 35-89 "Needs Upskilling", below 35 "Not a Fit".
"""

SCORING_VERSION = "2026-12-28.v1"

LEVEL_POINTS = {"None": 0, "Beginner": 1, "Intermediate": 2, "Advanced": 3}
PRIORITY_WEIGHTS = {"Essential": 3, "Optional": 1}

MISSING_ESSENTIAL_CAP = 74
READY_FROM = 90
UPSKILLING_FROM = 35


def calculate_readiness(required_skills: list[dict]) -> tuple[int, str]:
    """
    Score and status for all required skills of a position, each with
    employee_level, required_level and priority. Must not be empty.
    """
    earned = 0.0
    possible = 0
    missing_essential = False

    for skill in required_skills:
        weight = PRIORITY_WEIGHTS[skill["priority"]]
        points = LEVEL_POINTS[skill["employee_level"]]

        possible += weight
        earned += weight * min(1.0, points / LEVEL_POINTS[skill["required_level"]])
        if points == 0 and skill["priority"] == "Essential":
            missing_essential = True

    score = round(100 * earned / possible)
    if missing_essential:
        score = min(score, MISSING_ESSENTIAL_CAP)

    if score >= READY_FROM:
        return score, "Ready"
    if score >= UPSKILLING_FROM:
        return score, "Needs Upskilling"
    return score, "Not a Fit"
