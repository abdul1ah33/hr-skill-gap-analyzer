"""
Required soft-skill level per position, derived from O*NET ratings: Skills Level (LV)
and Work Styles Impact (WI).

1. The position is matched to one O*NET-SOC occupation: a manual override, else a
   Gemini pick from all occupations, else a near-exact fuzzy title match.
2. Each element anchoring a construct (Skills LV 0-7 or Work Styles WI -3..+3) gets the
   occupation's mid-rank percentile among all O*NET occupations; the construct takes the
   mean of its elements (demand_by_construct, 0-1).
3. Demand in the lowest third is Beginner, the middle third Intermediate, the highest
   third Advanced.
4. If an occupation has no rating for any element of a construct (O*NET rates Work
   Styles for 891 occupations, Skills for 910), that construct takes the median demand
   of the others (source onet_proxy).
5. Positions whose title says junior / entry / trainee go down one level (floor Beginner).

The ratings come from data/onet_levels.json, built from the O*NET database
by app/scripts/build_onet_levels.py (datasets/ is not in git).
"""
from __future__ import annotations

import csv
import json
import logging
import re
import statistics
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Optional

from app.soft_skills.constructs import CONSTRUCTS, ELEMENT_SCALES, LEVEL_ELEMENT_IDS, PROFICIENCY_ORDER
from app.soft_skills.schemas import RequiredLevel

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"
LEVELS_PATH = DATA_DIR / "onet_levels.json"
OVERRIDES_PATH = DATA_DIR / "onet_occupation_overrides.json"

ONET_FILES = ("essential_skills.csv", "transferable_skills.csv", "work_styles.csv")
ATTRIBUTION = (
    "This data includes information from the O*NET Database by the U.S. Department of Labor, "
    "Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license. "
    "O*NET(R) is a trademark of USDOL/ETA. The data has been modified (Level and Work Styles Impact extracts, "
    "combined into percentiles); USDOL/ETA has not approved, endorsed or tested these modifications."
)

JUNIOR_PATTERN = re.compile(r"\b(junior|jr|entry[- ]level|trainee|intern|internship|apprentice)\b", re.IGNORECASE)
SHORTLIST_SIZE = 10
# Without the LLM picker only near-exact title matches are accepted
MIN_FUZZY_SCORE = 0.85

# (title, description, all occupations as (soc, title)) -> chosen soc or None
Picker = Callable[[str, Optional[str], list[tuple[str, str]]], Optional[str]]


# ---------------------------------------------------------------------------
# Building and loading the O*NET extract
# ---------------------------------------------------------------------------
def build_onet_levels(dataset_dir: Path) -> dict:
    """Extract the LV / WI ratings the engine needs."""
    occupations: dict[str, dict] = {}
    for name in ONET_FILES:
        path = Path(dataset_dir) / name
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                soc = row["O*NET-SOC Code"]
                entry = occupations.setdefault(soc, {"title": row["Title"], "levels": {}})
                eid = row["Element ID"]
                if eid not in LEVEL_ELEMENT_IDS or row["Scale ID"] != ELEMENT_SCALES[eid]:
                    continue
                if row.get("Recommend Suppress") == "Y":  # O*NET flags the estimate as unreliable
                    continue
                entry["levels"][row["Element ID"]] = float(row["Data Value"])

    for eid in LEVEL_ELEMENT_IDS:
        if sum(1 for o in occupations.values() if eid in o["levels"]) < 3:
            raise ValueError(f"not enough O*NET data for element {eid}")

    return {
        "attribution": ATTRIBUTION,
        "source_files": list(ONET_FILES),
        "occupations": dict(sorted(occupations.items())),
    }


@lru_cache(maxsize=2)
def load_onet_levels(path: Optional[Path] = None) -> dict:
    with open(path or LEVELS_PATH, encoding="utf-8") as f:
        return json.load(f)


def load_overrides(path: Optional[Path] = None) -> dict[str, str]:
    target = path or OVERRIDES_PATH
    if not Path(target).exists():
        return {}
    with open(target, encoding="utf-8") as f:
        return {k.strip().lower(): v for k, v in json.load(f).items()}


# ---------------------------------------------------------------------------
# Levels
# ---------------------------------------------------------------------------
def demand_by_construct(soc_code: str, table: Mapping) -> dict[str, float]:
    """
    How much an occupation needs each construct compared with all other occupations
    (0-1): the mean mid-rank percentile of its rated elements. Mid-rank places a block
    of tied ratings by its middle, because O*NET ratings are coarse.
    """
    ratings = table["occupations"][soc_code]["levels"]
    percentile = {}
    for element in ELEMENT_SCALES:
        if element in ratings:
            values = [o["levels"][element] for o in table["occupations"].values() if element in o["levels"]]
            below = sum(v < ratings[element] for v in values)
            percentile[element] = (below + values.count(ratings[element]) / 2) / len(values)

    demand = {}
    for construct in CONSTRUCTS.values():
        rated = [percentile[e] for e in construct.level_elements if e in percentile]
        if rated:
            demand[construct.id] = sum(rated) / len(rated)
    return demand


def level_for_demand(demand: float) -> str:
    if demand < 1 / 3:
        return "Beginner"
    if demand < 2 / 3:
        return "Intermediate"
    return "Advanced"


def required_levels_for_occupation(
    soc_code: str,
    table: Mapping,
    seniority: Optional[str] = None,
) -> dict[str, RequiredLevel]:
    """seniority: text to search for junior / trainee words, normally the position title."""
    occupation = table["occupations"][soc_code]
    demand = demand_by_construct(soc_code, table)
    if not demand:
        return {}
    median = statistics.median(demand.values())
    junior = bool(seniority and JUNIOR_PATTERN.search(seniority))

    results = {}
    for construct in CONSTRUCTS.values():
        measured = construct.id in demand
        value = demand.get(construct.id, median)
        level = level_for_demand(value)
        rule = f"needs this more than {value:.0%} of O*NET occupations"
        if not measured:
            rule = "O*NET has no rating for this skill in this occupation; median of the other skills: " + rule
        if junior and level != "Beginner":
            level = PROFICIENCY_ORDER[PROFICIENCY_ORDER.index(level) - 1]
            rule += "; junior position: one level down"
        results[construct.id] = RequiredLevel(
            construct_id=construct.id,
            level=level,
            source="onet" if measured else "onet_proxy",
            soc_code=soc_code,
            occupation_title=occupation["title"],
            element_levels={
                e: occupation["levels"][e] for e in construct.level_elements if e in occupation["levels"]
            },
            rule=rule,
        )
    return results


# ---------------------------------------------------------------------------
# Occupation matching
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class OccupationMatch:
    soc_code: str
    title: str
    method: str  # "override" | "llm" | "fuzzy"
    score: float


def _normalise(text: str) -> list[str]:
    tokens = re.findall(r"[a-z]+", text.lower())
    return [t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t for t in tokens]


def _similarity(a: str, b: str) -> float:
    ta, tb = _normalise(a), _normalise(b)
    if not ta or not tb:
        return 0.0
    overlap = len(set(ta) & set(tb)) / len(set(ta) | set(tb))
    ratio = SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio()
    return 0.5 * overlap + 0.5 * ratio


def shortlist_occupations(title: str, table: Mapping, k: int = SHORTLIST_SIZE) -> list[tuple[str, str, float]]:
    scored = [
        (soc, occ["title"], _similarity(title, occ["title"]))
        for soc, occ in table["occupations"].items()
    ]
    scored.sort(key=lambda x: (-x[2], x[0]))
    return scored[:k]


def match_occupation(
    title: str,
    table: Mapping,
    picker: Optional[Picker] = None,
    overrides: Optional[Mapping[str, str]] = None,
    min_score: float = MIN_FUZZY_SCORE,
    description: Optional[str] = None,
) -> Optional[OccupationMatch]:
    """
    Override first, then the picker over ALL occupations (word similarity misses
    real matches such as "Reach Stacker Operator" -> Industrial Truck and Tractor
    Operators), then a near-exact fuzzy title match.
    """
    occupations = table["occupations"]
    key = title.strip().lower()
    if overrides and key in overrides and overrides[key] in occupations:
        soc = overrides[key]
        return OccupationMatch(soc, occupations[soc]["title"], "override", 1.0)

    shortlist = shortlist_occupations(title, table)
    if picker is not None:
        choice = picker(title, description, [(soc, occ["title"]) for soc, occ in occupations.items()])
        if choice is None:
            logger.info("Occupation picker found no O*NET occupation for %r", title)
            return None
        if choice in occupations:
            return OccupationMatch(
                choice, occupations[choice]["title"], "llm", _similarity(title, occupations[choice]["title"])
            )
        logger.warning("Occupation picker returned unknown code %r for %r; using fuzzy match", choice, title)

    if shortlist and shortlist[0][2] >= min_score:
        soc, occ_title, score = shortlist[0]
        return OccupationMatch(soc, occ_title, "fuzzy", score)
    return None


def gemini_occupation_picker(api_key: str, model: str = "gemini-3.5-flash-lite") -> Picker:
    """A picker that asks Gemini to choose the best O*NET occupation from the shortlist."""
    from google import genai
    from google.genai import types
    from google.genai.errors import APIError, ServerError
    from pydantic import BaseModel, Field

    class OccupationChoice(BaseModel):
        soc_code: Optional[str] = Field(
            None, description="The O*NET-SOC code from the candidate list, or null if none fits."
        )
        reason: str = Field(..., description="One short sentence.")

    client = genai.Client(api_key=api_key)
    instruction = (
        "You map an organisation's job title to the closest O*NET-SOC occupation. Choose only from the "
        "candidate list, judging by the work actually performed (use the description when given), not by "
        "shared words. Expand industry abbreviations (e.g. RTG = rubber-tyred gantry crane). If no "
        "candidate describes the same kind of work, return null."
    )

    def pick(title: str, description: Optional[str], candidates: list[tuple[str, str]]) -> Optional[str]:
        listed = "\n".join(f"{soc}: {occ}" for soc, occ in candidates)
        about = f"Job description: {description[:1500]}\n\n" if description else ""
        prompt = f"Job title: {title}\n\n{about}Candidates:\n{listed}"
        for attempt in range(1, 4):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=instruction,
                        temperature=0.0,
                        response_mime_type="application/json",
                        response_schema=OccupationChoice,
                    ),
                )
                return OccupationChoice.model_validate_json(response.text).soc_code
            except ServerError as e:
                if attempt == 3:
                    logger.error("Gemini occupation picker failed for %r: %s", title, e)
                    raise
                time.sleep(2 * attempt)
            except APIError as e:
                logger.error("Gemini occupation picker failed for %r: %s", title, e)
                raise
        return None

    return pick
