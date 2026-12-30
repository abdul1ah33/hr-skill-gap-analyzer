"""
Finds required skills the employee has under another name ("pc repair" for
"computer hardware maintenance"), which comparing names can't see.

The AI answers for every gap, one by one. It only decides whether two skills
are the same; levels and the score are handled in code.
"""
import json
import logging
from typing import List, Optional

from google import genai
from pydantic import BaseModel, Field, ValidationError

from app.ai.gemini import generate_with_retry

logger = logging.getLogger(__name__)

TARGET_MODEL = "gemini-3.5-flash-lite"

SYSTEM_INSTRUCTION = """
You compare the skills a job requires with the skills an employee has, to find the same skill written under two names.

Return one entry for EVERY required skill, in the given order. Look through all of the employee's skills and decide whether one of them is practically the same skill:
- Same: other words, an abbreviation, another language, a narrower or product-specific version, or a small difference in wording. Examples: "Natural Language Processing" and "NLP"; "database administration" and "Oracle DBA work"; "recruit staff" and "hiring".
- Not the same: a more general skill that doesn't prove the specific one the job asks for. Examples: "safety compliance" and "forklift safety"; "teamwork" and "shift handover"; "finding addresses" and "use of route planning software".
- Not the same: a neighbouring field, or a skill that only helps with it. Examples: "deep learning" and "computer vision"; "nursing" and "pharmacy"; "teaching" and "public speaking".

For each entry:
- required_skill: copied exactly.
- employee_skill: the matching skill copied exactly, or null when none is the same. Null is a normal, correct answer, also for every skill.
- reason: 1 short sentence on why they are the same, or empty.

An employee skill may be the match for more than one required skill only if it really is the same as each of them. Ignore skill levels.
"""


class SkillPair(BaseModel):
    required_skill: str
    reason: str = Field(description="Why they are the same skill, or empty.")
    employee_skill: Optional[str]


class SkillPairs(BaseModel):
    pairs: List[SkillPair]


def match_same_skills(
    job_title: str,
    required_skills: list[str],
    employee_skills: list[str],
    api_key: str,
) -> list[dict] | None:
    """
    [{"target_skill", "employee_skill", "justification"}] for the required
    skills the employee has under another name; None when the AI call fails.
    """
    if not required_skills or not employee_skills:
        return []

    try:
        response = generate_with_retry(
            genai.Client(api_key=api_key),
            model=TARGET_MODEL,
            # Sorted, so the same skills always give the same prompt
            contents=(
                f"Job title: {job_title}\n\n"
                f"Required skills:\n{json.dumps(sorted(required_skills), ensure_ascii=False, indent=2)}\n\n"
                f"Employee's skills:\n{json.dumps(sorted(employee_skills), ensure_ascii=False, indent=2)}"
            ),
            config={
                "system_instruction": SYSTEM_INSTRUCTION,
                "temperature": 0.0,
                "seed": 42,
                "response_mime_type": "application/json",
                "response_schema": SkillPairs,
            },
        )
        answer = SkillPairs.model_validate_json(response.text or "")
    except ValidationError:
        logger.exception("The skill matching answer was not valid")
        return None
    except Exception:
        logger.exception("The skill matching call failed")
        return None

    return [
        {
            "target_skill": pair.required_skill,
            "employee_skill": pair.employee_skill,
            "justification": pair.reason,
        }
        for pair in answer.pairs
        if pair.employee_skill
    ]
