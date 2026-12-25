"""
Course series: the same course offered at several levels, recognised by the
level in the title ("Excel (مستوى أول)" / "Excel (مستوى ثاني)", or
"Data Analysis" / "Data Analysis - Advanced").

The AI picks the subject; this picks the level, because the AI doesn't
follow level rules reliably.
"""
import math
import re

_ORDINALS = {
    "أول": 1, "اول": 1, "ثاني": 2, "ثالث": 3, "رابع": 4, "خامس": 5, "سادس": 6, "سابع": 7, "ثامن": 8,
}
_NUMBERED = re.compile(
    r"(?:ال)?مستوى\s+(?:ال)?(" + "|".join(_ORDINALS) + r")(?!\w)|\blevel\s+(\d+)\b", re.IGNORECASE,
)
# Only at the end: "Advanced Trainer Course" is a course of its own
_ADVANCED = re.compile(r"(?<!\w)(?:متقدمة?|advanced)\W*$", re.IGNORECASE)
_ADVANCED_STEP = 100
_BRACKETS_AT_END = re.compile(r"\([^()]*\)\s*$")

LEVEL_RANK = {"Beginner": 1, "Intermediate": 2, "Advanced": 3}


def split_title(title: str) -> tuple[str, int | None]:
    """The course subject and its step; the step is None without a level in the title."""
    step = None
    if match := _NUMBERED.search(title):
        step = _ORDINALS[match[1]] if match[1] else int(match[2])
    elif match := _ADVANCED.search(title):
        step = _ADVANCED_STEP
    if match:
        title = title[:match.start()] + title[match.end():]
    return " ".join(re.sub(r"[\W_]+", " ", title).split()).lower(), step


def course_series(titles: dict[int, str]) -> dict[int, list[int]]:
    """
    For each course that is part of a series: the series' course ids, lowest
    level first. A variant without a level, like "English (Conversation)" next
    to "English (Level 1)" and "English (Level 2)", points to those levels.
    """
    groups: dict[str, list[tuple[int, int]]] = {}
    leveled: set[str] = set()
    for course_id, title in titles.items():
        subject, step = split_title(title)
        groups.setdefault(subject, []).append((step or 1, course_id))
        if step is not None:
            leveled.add(subject)

    series: dict[int, list[int]] = {}
    by_subject: dict[str, list[int]] = {}
    for subject, members in groups.items():
        if subject in leveled and len(members) > 1:
            ids = [course_id for _, course_id in sorted(members)]
            series.update(dict.fromkeys(ids, ids))
            by_subject[subject] = ids

    for course_id, title in titles.items():
        if course_id not in series and (match := _BRACKETS_AT_END.search(title)):
            subject, _ = split_title(title[:match.start()])
            if subject in by_subject:
                series[course_id] = by_subject[subject]
    return series


def course_for_level(series: list[int], employee_level: str | None) -> int:
    """
    Where to start in a series: without the skill at the first course,
    otherwise proportionally further (of 2 courses: Beginner and up take the
    2nd; of 6: Beginner takes the 3rd, Intermediate the 5th).
    """
    rank = LEVEL_RANK.get(employee_level or "", 0)
    return series[min(math.ceil(rank * len(series) / 3), len(series) - 1)]
