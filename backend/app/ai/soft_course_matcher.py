"""
Finds the company's own courses that teach the 8 soft skills.

Which course teaches a skill doesn't depend on the employee, so this is asked
once for the whole catalog. Gemini picks; invented courses and skills are dropped.
"""
import json
import logging
from typing import Literal

import httpx
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel, Field, ValidationError

from app.ai.gemini import generate_with_retry
from app.soft_skills.constructs import Construct

logger = logging.getLogger(__name__)

TARGET_MODEL = "gemini-3.5-flash-lite"
MAX_COURSES_PER_SKILL = 2
# Change it together with the instructions, so saved matches are made again
VERSION = 2

FIT_ORDER = {"Direct Match": 0, "Strong Partial Match": 1}

SYSTEM_INSTRUCTION = f"""You are a strict HR training matcher. You decide which courses of a company's own catalog genuinely teach each of the given soft skills. Course titles may be in Arabic, English or both; judge them by meaning in either language.

RULES:
1. Use only courses from the catalog and copy `catalog_id` exactly. Use only the given `soft_skill_id` values.
2. Compare every soft skill with EVERY course, one by one. A course counts when practising this behaviour is a main subject of it, even if its title uses other words.
   - Read the whole definition: a course about one part that it names counts as a "Strong Partial Match". For example, decision making is part of Problem Solving & Judgment, and managing one's time is part of Dependability & Accountability.
3. Give at most {MAX_COURSES_PER_SKILL} courses per soft skill, the best first. One course may serve several soft skills if it genuinely teaches each of them.
4. Never stretch. If no course genuinely teaches a soft skill, return nothing for it; that is a correct answer.
   - A course about a technical subject, a law, a standard, an audit or a management system does not teach a personal behaviour. For example, an anti-bribery standard or a course about finding fraud teaches controls and rules, not a person's own integrity.
   - A course that prepares for a job grade, trains trainers, or teaches a language, software, safety or finance does not teach a soft skill.
   - Managing risks, projects or crises as an organisation is not personal problem solving or composure.
5. If a course exists at several levels, choose only the first level.
6. `fit_strength`: "Direct Match" when the soft skill is the subject of the course, "Strong Partial Match" when it is a substantial part of it. Leave out anything weaker.
7. `reason_en`: one short, plain sentence for an HR reader saying what the course gives an employee for this soft skill. Only the titles are known, so don't invent course contents. `reason_ar`: the same sentence in clear Modern Standard Arabic.
"""


class SoftCourseMatch(BaseModel):
    soft_skill_id: str = Field(..., description="Exact id of the soft skill.")
    catalog_id: str = Field(..., description="Exact catalog_id of the course.")
    fit_strength: Literal["Direct Match", "Strong Partial Match"]
    reason_en: str = Field(..., min_length=1)
    reason_ar: str = Field(..., min_length=1)


class SoftCourseAnswer(BaseModel):
    matches: list[SoftCourseMatch] = Field(default_factory=list)


def match_soft_skill_courses(constructs: list[Construct], catalog: list[dict], api_key: str) -> list[dict] | None:
    """
    catalog: dicts with catalog_id, course_name, category and hours.
    Returns [{construct_id, course_id, reason_en, reason_ar}], or None when the AI call fails.
    """
    if not constructs or not catalog:
        return []

    prompt = (
        "Soft skills:\n"
        + json.dumps([{"soft_skill_id": c.id, "name": c.name, "definition": c.definition} for c in constructs], indent=2)
        + "\n\nCourse catalog:\n"
        + json.dumps(catalog, ensure_ascii=False, indent=2)
    )
    try:
        response = generate_with_retry(
            genai.Client(api_key=api_key),
            model=TARGET_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.0,
                seed=42,
                response_mime_type="application/json",
                response_schema=SoftCourseAnswer,
            ),
        )
        answer = SoftCourseAnswer.model_validate_json(response.text or "")
    except (APIError, httpx.TransportError, ValidationError) as error:
        logger.error("Matching courses to soft skills failed: %s", error)
        return None

    return _checked(answer.matches, {c.id for c in constructs}, {c["catalog_id"] for c in catalog})


def _checked(matches: list[SoftCourseMatch], construct_ids: set[str], catalog_ids: set[str]) -> list[dict]:
    kept: dict[tuple[str, str], SoftCourseMatch] = {}
    for match in sorted(matches, key=lambda m: FIT_ORDER[m.fit_strength]):
        key = (match.soft_skill_id, match.catalog_id)
        if match.soft_skill_id not in construct_ids or match.catalog_id not in catalog_ids:
            logger.warning("Dropped an invented match: %s", key)
        elif sum(skill == match.soft_skill_id for skill, _ in kept) < MAX_COURSES_PER_SKILL:
            kept.setdefault(key, match)
    return [
        {
            "construct_id": match.soft_skill_id, "course_id": int(match.catalog_id),
            "reason_en": match.reason_en.strip(), "reason_ar": match.reason_ar.strip(),
        }
        for match in kept.values()
    ]
