"""
Finds which of a position's required skills a resume shows.

The resume parser lists skills in the resume's own words ("Django", "used a
multimeter"), which often don't match the names of the required skills ("web
development", "use measurement instruments"). Here the AI gets the required
skills and looks for each one in the resume. It must quote the resume; code
drops skills that weren't asked about and quotes that aren't in the resume.
"""
import json
import logging
import re
import unicodedata
from datetime import date
from typing import List, Literal, Optional

from google import genai
from pydantic import BaseModel, Field

from app.ai.gemini import generate_with_retry

logger = logging.getLogger(__name__)

TARGET_MODEL = "gemini-3.5-flash-lite"

SYSTEM_INSTRUCTION = """
You check which skills required by a job are shown by a candidate's resume. The resume can be in English or Arabic.

Return one entry for EVERY required skill, in the given order. Set shown to true only if the resume shows that the candidate has the skill:
- The resume names the skill, in any wording or language.
- Or it describes work, a tool or training that cannot be done without that skill. Example: building sites with Laravel shows "web development"; using Git shows "software configuration management".

Set shown to false when:
- it is only related to something in the resume, or is a neighbouring field. Examples: negotiating is not "procurement", auditing is not "financial analysis", cooking is not "food purchasing".
- the candidate only sold, bought, transported or managed the thing instead of doing the work with it.
- it can only be guessed from the job title, the employer or the education level.
False is a normal, correct answer, also for every skill.

For each entry:
- skill: the required skill's name, copied exactly.
- evidence: the most relevant part of the resume, as one short, continuous quote copied exactly, without changes or "...". Empty when nothing is relevant.
- level (null when not shown). Work out how long the candidate used it from the dates of the job where it appears:
  - "Beginner": studied, listed without context, trainee work, or less than 1 year of use.
  - "Intermediate": used at work for 1 to 3 years.
  - "Advanced": used at work for more than 3 years, or led or taught others in it.
  - For languages: basic is "Beginner", good is "Intermediate", fluent or native is "Advanced".
"""


class SkillCheck(BaseModel):
    skill: str = Field(description="Name of the required skill, copied exactly.")
    # Before `shown`, so the AI looks at the resume before it decides
    evidence: str = Field(description="Short exact quote from the resume, or empty.")
    shown: bool
    level: Optional[Literal["Beginner", "Intermediate", "Advanced"]]


class ResumeMatch(BaseModel):
    skills: List[SkillCheck]


def _plain(text: str) -> str:
    """Only letters and digits, so line breaks and punctuation don't matter."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text)).lower()


def match_resume_to_skills(
    resume_text: str,
    job_title: str,
    required_skills: list[str],
    api_key: str,
) -> list[dict]:
    """
    The required skills the resume shows, as {"name", "proficiency"}.
    Raises when the AI call fails.
    """
    response = generate_with_retry(
        genai.Client(api_key=api_key),
        model=TARGET_MODEL,
        contents=(
            # Without it the AI can't work out "2020 - Present"
            f"Today's date: {date.today().isoformat()}\n\n"
            f"Job title: {job_title}\n\n"
            f"Required skills:\n{json.dumps(sorted(required_skills), ensure_ascii=False, indent=2)}\n\n"
            f"Resume:\n{resume_text}"
        ),
        config={
            "system_instruction": SYSTEM_INSTRUCTION,
            "temperature": 0.0,
            "seed": 42,
            "response_mime_type": "application/json",
            "response_schema": ResumeMatch,
        },
    )
    answer = ResumeMatch.model_validate_json(response.text or "")

    names = {name.strip().lower(): name for name in required_skills}
    resume = _plain(resume_text)
    matches = []

    for item in answer.skills:
        if not item.shown or item.level is None:
            continue
        name = names.get(item.skill.strip().lower())
        quote = _plain(item.evidence)
        if name is None or not quote or quote not in resume:
            logger.warning("Dropped resume match %r: unknown skill or quote not in the resume", item.skill)
            continue
        matches.append({"name": name, "proficiency": item.level})

    return matches
