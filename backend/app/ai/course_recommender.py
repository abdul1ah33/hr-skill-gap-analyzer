"""
Matches an employee's skill gaps to the company's own training courses.

Gemini picks the courses; everything it returns is then checked against the
catalog and the gap list, so an invented course or skill can't get through.
"""
import json
import logging
import time
from typing import Any, Dict, List, Literal, Optional

from google import genai
from google.genai import types
from google.genai.errors import APIError, ServerError
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Constants & Configuration
# -----------------------------------------------------------------------------
TARGET_MODEL = "gemini-3.5-flash-lite"

# Retries for temporary Gemini server errors (5xx)
MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 2

PRIORITY_ORDER = {"Essential": 0, "Optional": 1}
FIT_STRENGTH_ORDER = {"Direct Match": 0, "Strong Partial Match": 1}

ARABIC_INSTRUCTION = """
LANGUAGE: Write every `justification` and `reason` in clear Modern Standard Arabic, with the skill names inside those sentences in Arabic too. Skill names in `addressed_gaps` and `skill` are still copied exactly from the input.
"""

SYSTEM_INSTRUCTION = """You are a strict, precision-focused Enterprise HR Training Matcher.
Your job is to map an employee's ACTUAL skill gaps to genuinely suitable internal training courses from a CLOSED-WORLD course catalog.

The employee analysis inputs are typically in English, while the course catalog may be in Arabic, English or both, often Arabic with embedded English technical terms (e.g., 'البرمجة بلغة python للعاملين بالموانئ', 'التعامل مع قواعد البيانات MS SQL Server', 'تحليل البيانات بالموانئ'). You MUST evaluate suitability accurately across Arabic and English.

NON-NEGOTIABLE RULES:

1. CLOSED-WORLD CATALOG (ZERO HALLUCINATION):
   - You may ONLY recommend courses explicitly present in the provided `courses_catalog`.
   - Copy `catalog_id`, `course_code`, and `course_name` CHARACTER-FOR-CHARACTER verbatim from the catalog JSON. Do NOT translate, paraphrase, normalize, reverse RTL/LTR course codes, or invent IDs. If `course_code` is null in the catalog, output null.
   - Only cite gap skills in `addressed_gaps` that appear verbatim in the provided `skill_gaps` list.

2. ZERO FORCE-FITTING (PRECISION OVER RECALL):
   - Returning an empty `recommended_courses` list is COMPLETELY ACCEPTABLE and REQUIRED when no course genuinely teaches the missing/weak skills.
   - Never recommend a weak, tangential, or stretch course just to show coverage.
   - Before you call a gap unaddressed, compare it with EVERY course in the catalog, one by one. A course that teaches the skill's subject counts even when its title uses other words, another language or a wider scope that includes the skill (e.g. a course on effective communication and dealing with people teaches 'customer service'; a course on accounting teaches 'bookkeeping').
   - Every gap in `skill_gaps` that lacks a genuine, direct, or strongly relevant catalog course MUST be placed in `unaddressed_gaps` with a concise, objective reason.

3. EXPLICIT ANTI-FORCE-FIT PROHIBITIONS:
   - Do NOT map specific enterprise software/tools (e.g., 'Oracle Taleo', 'Applicant Tracking Software', 'ADP Workforce Now', 'Kubernetes') to generic computer literacy ('MS-Word', 'الأرشفة الإلكترونية' / Electronic Archiving, 'صيانة الحاسب الآلي') or general management courses.
   - Do NOT map HR-specific enterprise systems (e.g., 'Employee Performance Management System') to personal self-help courses ('إدارة الذات وتقييم الأداء' / Self-Management and Performance Evaluation).
   - Do NOT map core specialized HR/legal/payroll competencies (e.g., 'Human Resource Management', 'Recruit Personnel', 'Employment Law', 'Manage Payroll') to general leadership, anti-corruption/ISO, training-administration, or corporate finance/accounting courses.
   - Do NOT recommend a course for any skill the employee ALREADY meets or exceeds in `existing_skills` (matched skills, or additional skills at equal/higher level, including the same skill under a different name; then put the gap in `unaddressed_gaps` with the reason that the employee already has it). For example, do NOT recommend 'MS-Excel (مستوى أول)' to someone who already has 'Intermediate' Excel.
   - Do NOT confuse broad generic soft-skill/awareness courses ('تنمية دور المرأة في مجال العمل التطوعي', 'مقاومة السلبية وتنمية الشخصية', 'إدارة الوقت والسيطرة على ضغوط العمل') with technical or domain-specific Essential gaps.

4. CROSS-LINGUAL & LEVEL-AWARE MATCHING:
   - Match accurately across Arabic and English (including domain-contextualized courses like port-sector Python, SQL Server, Data Analysis, or Project Management).
   - Respect current vs. required proficiency levels:
     * For catalog series with Level 1 ('مستوى أول') and Level 2 ('مستوى ثاني') or Advanced ('متقدم'):
       - If employee_level is 'None' and required_level is 'Beginner' or 'Intermediate', prefer Level 1 (and Level 2 only if 'Intermediate'/'Advanced' depth requires it).
       - If employee_level is 'None', never recommend an Advanced course on its own when the catalog has a foundation course for the same subject; recommend the foundation course.
       - If employee_level is 'Beginner' and required_level is 'Advanced' (or 'Intermediate'), prefer Level 2 / Advanced instead of redundant Level 1 courses.
       - If employee_level is 'Intermediate' and required_level is 'Advanced', only recommend Advanced / Level 2 courses that genuinely advance proficiency; never recommend Level 1.
   - Prioritize 'Essential' gaps over 'Optional' gaps.
   - Set `fit_strength` strictly to:
     * "Direct Match": the course directly teaches the exact skill/tool/domain.
     * "Strong Partial Match": the course substantially teaches the core competency (e.g., port-contextualized Python for general Python, or foundational Project Management modules for Project Management). Do NOT use this label for weak/tangential matches—reject weak matches instead.

5. MUTUAL EXCLUSIVITY, DEDUPLICATION & COVERAGE ACCOUNTING:
   - Recommend each unique `catalog_id` at most once. If one course legitimately addresses multiple closely related gaps, list all of them in `addressed_gaps`.
   - Every skill in `skill_gaps` must be accounted for in EITHER `recommended_courses[*].addressed_gaps` OR `unaddressed_gaps` (never both).
   - Set `justification` on each recommendation to exactly 1 concise, objective sentence explaining why the course directly bridges the gap at the right level.
   - Set `priority` on each recommendation to the highest priority among its `addressed_gaps` ('Essential' if any addressed gap is Essential, else 'Optional').
"""


# -----------------------------------------------------------------------------
# Pydantic Schemas (Input & Output Enforcement)
# -----------------------------------------------------------------------------
class CourseCatalogItem(BaseModel):
    catalog_id: str = Field(..., min_length=1, description="Unique deterministic catalog identifier.")
    course_code: Optional[str] = Field(default=None, description="Official course code if present in the source plan.")
    course_name: str = Field(..., min_length=1, description="Exact verbatim course name.")
    category: Optional[str] = Field(default=None, description="Training program category.")
    hours: Optional[int] = Field(default=None, ge=1, description="Course duration in hours, if specified.")


class RecommendedCourse(BaseModel):
    catalog_id: str = Field(..., description="Exact verbatim catalog_id from the input catalog.")
    course_code: Optional[str] = Field(default=None, description="Exact verbatim course_code from the input catalog, or null.")
    course_name: str = Field(..., description="Exact verbatim course_name from the input catalog.")
    addressed_gaps: List[str] = Field(
        ...,
        min_length=1,
        description="Exact skill names from the input gaps genuinely addressed by this course."
    )
    priority: Literal["Essential", "Optional"] = Field(
        ...,
        description="Highest priority among the addressed gaps."
    )
    fit_strength: Literal["Direct Match", "Strong Partial Match"] = Field(
        ...,
        description="Strength of alignment. Weak or tangential matches must be omitted entirely."
    )
    justification: str = Field(
        ...,
        description="Exactly 1 objective sentence explaining how the course bridges the target gap(s)."
    )


class UnaddressedGap(BaseModel):
    skill: str = Field(..., description="Exact name of the skill gap not covered by the catalog.")
    priority: Literal["Essential", "Optional"] = Field(..., description="Priority of the unaddressed skill.")
    required_level: Optional[str] = Field(default=None, description="Required proficiency level if known.")
    reason: str = Field(..., description="Concise objective reason why no catalog course adequately addresses this gap.")


class CourseMatchAnswer(BaseModel):
    """What Gemini returns."""
    recommended_courses: List[RecommendedCourse] = Field(
        default_factory=list,
        description="Strictly verified catalog courses matching real gaps. Empty list if none genuinely fit."
    )
    unaddressed_gaps: List[UnaddressedGap] = Field(
        default_factory=list,
        description="All input skill gaps with no genuinely suitable course in the catalog."
    )


class CourseRecommendationReport(CourseMatchAnswer):
    """The checked result. The summary is written in code, so its counts are always right."""
    target_position: Optional[str] = None
    recommendation_summary: str


# -----------------------------------------------------------------------------
# Deterministic Input Normalization Helpers
# -----------------------------------------------------------------------------
def _normalize_priority(value: Any) -> Literal["Essential", "Optional"]:
    if isinstance(value, str) and value.strip().lower() == "optional":
        return "Optional"
    return "Essential"


def _normalize_catalog(courses_catalog: List[dict]) -> List[CourseCatalogItem]:
    """
    Validates, deterministically assigns fallback catalog_id if omitted,
    deduplicates by catalog_id, and sorts canonically by catalog_id.
    """
    validated_by_id: Dict[str, CourseCatalogItem] = {}

    for idx, raw in enumerate(courses_catalog, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Catalog entry at index {idx - 1} must be a dict.")

        entry = dict(raw)
        raw_id = entry.get("catalog_id")
        if not raw_id or not str(raw_id).strip():
            code = entry.get("course_code")
            if code and str(code).strip():
                entry["catalog_id"] = str(code).strip()
            else:
                entry["catalog_id"] = f"CATALOG_{idx:03d}"

        if entry.get("course_code") is not None:
            cleaned_code = str(entry["course_code"]).strip()
            entry["course_code"] = cleaned_code if cleaned_code else None

        if entry.get("course_name") is not None:
            entry["course_name"] = str(entry["course_name"]).strip()

        if entry.get("category") is not None:
            entry["category"] = str(entry["category"]).strip()

        item = CourseCatalogItem.model_validate(entry)
        validated_by_id[item.catalog_id] = item

    return sorted(validated_by_id.values(), key=lambda c: c.catalog_id)


def extract_gaps_from_analysis(analysis_payload: dict) -> dict:
    """
    Defensively normalizes either a raw `phase_C_gap_analysis.py` report OR a
    richer combined platform analysis payload into a compact, deterministic
    context dictionary for LLM course matching. The employee's name is left out:
    the AI doesn't need it.
    """
    if not isinstance(analysis_payload, dict):
        raise ValueError("analysis_payload must be a dictionary.")

    employee_profile = analysis_payload.get("employee_profile") or {}
    if not isinstance(employee_profile, dict):
        employee_profile = {}

    skill_diff = analysis_payload.get("skill_diff") or {}
    if not isinstance(skill_diff, dict):
        skill_diff = {}

    target_position = (
        employee_profile.get("target_position")
        or analysis_payload.get("target_position")
        or analysis_payload.get("job_title")
        or None
    )

    # Identify reconciled skills that are already effectively Matched
    reconciled_matched: set[str] = set()
    reconciled_list = (
        analysis_payload.get("reconciled_skills")
        or skill_diff.get("reconciled_skills")
        or []
    )
    existing_by_key: Dict[str, dict] = {}

    if isinstance(reconciled_list, list):
        for rec in reconciled_list:
            if not isinstance(rec, dict):
                continue
            target_skill = str(rec.get("target_skill") or "").strip()
            emp_skill = str(rec.get("employee_skill") or "").strip()
            status = str(rec.get("match_status") or "").strip()
            if target_skill and status == "Matched":
                reconciled_matched.add(target_skill.lower())
                existing_by_key[target_skill.lower()] = {
                    "skill": target_skill,
                    "source": "reconciled_match",
                    "employee_level": None,
                    "note": f"Semantically fulfilled by '{emp_skill}'." if emp_skill else "Reconciled as matched.",
                }

    # Collect existing/matched/bonus skills so LLM avoids redundant recommendations
    matched_sources = [
        ("matched", skill_diff.get("matched") or analysis_payload.get("matched") or []),
    ]
    for source_name, items in matched_sources:
        if isinstance(items, list):
            for item in items:
                if not isinstance(item, dict):
                    continue
                skill = str(item.get("skill") or item.get("name") or "").strip()
                if not skill:
                    continue
                existing_by_key[skill.lower()] = {
                    "skill": skill,
                    "source": source_name,
                    "employee_level": item.get("employee_level") or item.get("level"),
                }

    # additional_skills (from the skill comparison) carry the employee's level;
    # bonus_skills_analysis is the AI report's version of the same list
    bonus_sources = (
        skill_diff.get("additional_skills")
        or skill_diff.get("bonus_skills_analysis")
        or analysis_payload.get("bonus_skills_analysis")
        or []
    )
    if isinstance(bonus_sources, list):
        for item in bonus_sources:
            if not isinstance(item, dict):
                continue
            skill = str(item.get("skill") or item.get("name") or "").strip()
            if not skill:
                continue
            key = skill.lower()
            if key not in existing_by_key:
                existing_by_key[key] = {
                    "skill": skill,
                    "source": "bonus_skill",
                    "employee_level": item.get("employee_level") or item.get("level"),
                }

    # Merge skill gaps from skill_diff and/or top-level fields with deterministic priority
    gaps_by_key: Dict[str, dict] = {}

    def _register_gap(raw_item: Any, default_gap_type: str) -> None:
        if isinstance(raw_item, str):
            skill_name = raw_item.strip()
            if not skill_name:
                return
            key = skill_name.lower()
            if key in reconciled_matched:
                return
            if key not in gaps_by_key:
                gaps_by_key[key] = {
                    "skill": skill_name,
                    "gap_type": default_gap_type,
                    "priority": "Essential",
                    "employee_level": None,
                    "required_level": None,
                }
            return

        if not isinstance(raw_item, dict):
            return

        skill_name = str(raw_item.get("skill") or raw_item.get("name") or "").strip()
        if not skill_name:
            return
        key = skill_name.lower()
        if key in reconciled_matched:
            return

        gap_type = str(raw_item.get("gap_type") or default_gap_type).strip()
        if gap_type not in ("Needs Improvement", "Unmatched"):
            gap_type = default_gap_type

        priority = _normalize_priority(raw_item.get("priority"))
        emp_level = raw_item.get("employee_level") or raw_item.get("current_level") or None
        req_level = raw_item.get("required_level") or None

        if key not in gaps_by_key:
            gaps_by_key[key] = {
                "skill": skill_name,
                "gap_type": gap_type,
                "priority": priority,
                "employee_level": emp_level,
                "required_level": req_level,
            }
        else:
            existing = gaps_by_key[key]
            # Upgrade priority or enrich missing level metadata without overwriting good values
            if PRIORITY_ORDER[priority] < PRIORITY_ORDER[existing["priority"]]:
                existing["priority"] = priority
            if not existing["employee_level"] and emp_level:
                existing["employee_level"] = emp_level
            if not existing["required_level"] and req_level:
                existing["required_level"] = req_level
            if existing["gap_type"] == "Unmatched" and gap_type == "Needs Improvement":
                existing["gap_type"] = gap_type

    # 1) Prefer structured skill_diff arrays
    for item in (skill_diff.get("needs_improvement") or []):
        _register_gap(item, "Needs Improvement")
    for item in (skill_diff.get("unmatched") or []):
        _register_gap(item, "Unmatched")

    # 2) Also check top-level fallback arrays
    for item in (analysis_payload.get("needs_improvement") or []):
        _register_gap(item, "Needs Improvement")
    for item in (analysis_payload.get("unmatched") or []):
        _register_gap(item, "Unmatched")
    for item in (analysis_payload.get("missing_skills") or []):
        _register_gap(item, "Unmatched")

    # 3) Finally ingest upskill_pathways (handles raw Phase C output seamlessly)
    for item in (analysis_payload.get("upskill_pathways") or []):
        default_type = (
            item.get("gap_type", "Unmatched")
            if isinstance(item, dict)
            else "Unmatched"
        )
        _register_gap(item, default_type)

    # Sort gaps deterministically: Essential first, then alphabetical skill name
    sorted_gaps = sorted(
        gaps_by_key.values(),
        key=lambda g: (PRIORITY_ORDER[g["priority"]], g["skill"].lower()),
    )

    # Enrich existing_skills levels from employee_profile.current_skills_verified if missing
    verified_skills = employee_profile.get("current_skills_verified") or []
    if isinstance(verified_skills, list):
        for item in verified_skills:
            if not isinstance(item, dict):
                continue
            skill_name = str(item.get("name") or item.get("skill") or "").strip()
            if not skill_name:
                continue
            key = skill_name.lower()
            if key in existing_by_key and not existing_by_key[key].get("employee_level"):
                existing_by_key[key]["employee_level"] = item.get("level")

    sorted_existing = sorted(
        existing_by_key.values(),
        key=lambda s: s["skill"].lower(),
    )

    return {
        "target_position": target_position,
        "skill_gaps": sorted_gaps,
        "existing_skills": sorted_existing,
    }


# -----------------------------------------------------------------------------
# Deterministic Post-LLM Verification Guardrail
# -----------------------------------------------------------------------------
def build_summary(covered: int, total: int) -> str:
    summary = f"{covered} of {total} skill gaps covered by the company's own courses."
    if covered < total:
        summary += " See the reason given for each remaining gap."
    return summary


def _verify_and_sanitize_report(
    report: CourseMatchAnswer,
    catalog_items: List[CourseCatalogItem],
    normalized_context: dict,
) -> CourseRecommendationReport:
    """
    Hard deterministic verification after Pydantic validation:
      1. Discards any recommended course whose catalog_id does not exist or whose
         course_name / course_code does not match the authoritative catalog verbatim.
      2. Discards any hallucinated gap skill not present in normalized_context['skill_gaps'].
      3. Deduplicates courses by catalog_id and enforces mutual exclusivity between
         recommended_courses[*].addressed_gaps and unaddressed_gaps.
      4. Routes any orphaned/unaccounted input gaps deterministically into unaddressed_gaps.
      5. Canonically sorts all output arrays.
    """
    catalog_by_id: Dict[str, CourseCatalogItem] = {
        item.catalog_id: item for item in catalog_items
    }
    gaps_by_key: Dict[str, dict] = {
        g["skill"].lower(): g for g in normalized_context["skill_gaps"]
    }

    verified_by_id: Dict[str, RecommendedCourse] = {}
    discarded_gap_reasons: Dict[str, str] = {}

    for rec in report.recommended_courses:
        auth_item = catalog_by_id.get(rec.catalog_id)
        if auth_item is None:
            logger.warning(
                "GUARDRAIL REJECTED course: unknown catalog_id='%s' (title='%s').",
                rec.catalog_id,
                rec.course_name,
            )
            for gap_name in rec.addressed_gaps:
                key = gap_name.strip().lower()
                if key in gaps_by_key:
                    discarded_gap_reasons.setdefault(
                        key,
                        "Candidate recommendation failed catalog ID verification and was discarded.",
                    )
            continue

        llm_name = rec.course_name.strip()
        auth_name = auth_item.course_name.strip()
        llm_code = rec.course_code.strip() if rec.course_code and rec.course_code.strip() else None
        auth_code = auth_item.course_code.strip() if auth_item.course_code and auth_item.course_code.strip() else None

        if llm_name != auth_name or llm_code != auth_code:
            logger.warning(
                "GUARDRAIL REJECTED course: verbatim mismatch for catalog_id='%s' "
                "(got code=%r name=%r; expected code=%r name=%r).",
                rec.catalog_id,
                llm_code,
                llm_name,
                auth_code,
                auth_name,
            )
            for gap_name in rec.addressed_gaps:
                key = gap_name.strip().lower()
                if key in gaps_by_key:
                    discarded_gap_reasons.setdefault(
                        key,
                        "Candidate recommendation altered authoritative catalog metadata and was discarded.",
                    )
            continue

        # Verify addressed_gaps against authoritative input gaps
        valid_gap_keys: List[str] = []
        seen_local: set[str] = set()
        for gap_name in rec.addressed_gaps:
            key = gap_name.strip().lower()
            if key not in gaps_by_key:
                logger.warning(
                    "GUARDRAIL STRIPPED non-input gap '%s' from course '%s'.",
                    gap_name,
                    auth_item.catalog_id,
                )
                continue
            if key not in seen_local:
                seen_local.add(key)
                valid_gap_keys.append(key)

        if not valid_gap_keys:
            logger.warning(
                "GUARDRAIL REJECTED course '%s': zero valid addressed gaps remained.",
                auth_item.catalog_id,
            )
            continue

        if auth_item.catalog_id not in verified_by_id:
            canonical_gaps = sorted(
                (gaps_by_key[k]["skill"] for k in valid_gap_keys),
                key=lambda s: s.lower(),
            )
            highest_priority: Literal["Essential", "Optional"] = (
                "Essential"
                if any(gaps_by_key[k]["priority"] == "Essential" for k in valid_gap_keys)
                else "Optional"
            )
            verified_by_id[auth_item.catalog_id] = RecommendedCourse(
                catalog_id=auth_item.catalog_id,
                course_code=auth_item.course_code,
                course_name=auth_item.course_name,
                addressed_gaps=canonical_gaps,
                priority=highest_priority,
                fit_strength=rec.fit_strength,
                justification=rec.justification.strip(),
            )
        else:
            existing_rec = verified_by_id[auth_item.catalog_id]
            merged_keys = {s.lower() for s in existing_rec.addressed_gaps} | set(valid_gap_keys)
            existing_rec.addressed_gaps = sorted(
                (gaps_by_key[k]["skill"] for k in merged_keys),
                key=lambda s: s.lower(),
            )
            if any(gaps_by_key[k]["priority"] == "Essential" for k in merged_keys):
                existing_rec.priority = "Essential"
            if FIT_STRENGTH_ORDER[rec.fit_strength] < FIT_STRENGTH_ORDER[existing_rec.fit_strength]:
                existing_rec.fit_strength = rec.fit_strength

    verified_courses = sorted(
        verified_by_id.values(),
        key=lambda c: (
            PRIORITY_ORDER[c.priority],
            FIT_STRENGTH_ORDER[c.fit_strength],
            c.catalog_id,
        ),
    )

    covered_gap_keys: set[str] = {
        gap_name.lower()
        for course in verified_courses
        for gap_name in course.addressed_gaps
    }

    # Build authoritative unaddressed_gaps (no duplicates, no covered gaps, no invented gaps)
    unaddressed_by_key: Dict[str, UnaddressedGap] = {}
    for item in report.unaddressed_gaps:
        key = item.skill.strip().lower()
        if key not in gaps_by_key or key in covered_gap_keys:
            continue
        auth_gap = gaps_by_key[key]
        unaddressed_by_key[key] = UnaddressedGap(
            skill=auth_gap["skill"],
            priority=auth_gap["priority"],
            required_level=auth_gap.get("required_level"),
            reason=item.reason.strip()
            or "No genuinely suitable course found in the provided catalog.",
        )

    # Ensure every uncovered input gap is explicitly accounted for
    for key, auth_gap in gaps_by_key.items():
        if key in covered_gap_keys or key in unaddressed_by_key:
            continue
        fallback_reason = discarded_gap_reasons.get(
            key,
            "No course in the provided catalog genuinely addresses this skill gap.",
        )
        unaddressed_by_key[key] = UnaddressedGap(
            skill=auth_gap["skill"],
            priority=auth_gap["priority"],
            required_level=auth_gap.get("required_level"),
            reason=fallback_reason,
        )

    sorted_unaddressed = sorted(
        unaddressed_by_key.values(),
        key=lambda g: (PRIORITY_ORDER[g.priority], g.skill.lower()),
    )

    return CourseRecommendationReport(
        target_position=normalized_context["target_position"],
        recommended_courses=verified_courses,
        unaddressed_gaps=sorted_unaddressed,
        recommendation_summary=build_summary(len(covered_gap_keys), len(gaps_by_key)),
    )


# -----------------------------------------------------------------------------
# Core Microservice Function
# -----------------------------------------------------------------------------
def recommend_courses(
    analysis_result: dict,
    courses_catalog: List[dict],
    api_key: str,
    model_name: str = TARGET_MODEL,
    language: str = "en",
) -> Optional[dict]:
    """
    Matches an employee's actual skill gaps against a closed-world course catalog
    using deterministic Gemini inference plus hard Python post-validation.

    Args:
        analysis_result (dict): Raw `phase_C_gap_analysis.py` report OR full
                                combined platform analysis payload.
        courses_catalog (List[dict]): Authoritative list of training course dicts.
        api_key (str): Google Generative AI API Key.
        model_name (str): Gemini model identifier (defaults to TARGET_MODEL).
        language (str): "en" or "ar", the language of the justifications and reasons.

    Returns:
        Optional[dict]: Validated dictionary conforming to CourseRecommendationReport,
                        or None if generation/validation fails.
    """
    try:
        normalized_context = extract_gaps_from_analysis(analysis_result)
        catalog_items = _normalize_catalog(courses_catalog)
    except (ValueError, ValidationError) as e:
        logger.error(f"Input validation failed before LLM call: {e}", exc_info=True)
        return None

    target_label = normalized_context["target_position"] or "Unknown Role"
    logger.info(
        f"Initiating course recommendation "
        f"(target role: '{target_label}', gaps: {len(normalized_context['skill_gaps'])}, "
        f"catalog size: {len(catalog_items)})"
    )

    # Short-circuit deterministically when there are zero skill gaps
    if not normalized_context["skill_gaps"]:
        empty_gap_report = CourseRecommendationReport(
            target_position=normalized_context["target_position"],
            recommended_courses=[],
            unaddressed_gaps=[],
            recommendation_summary=(
                "No open skill gaps were found in the provided analysis; "
                "no training courses are required at this time."
            ),
        )
        return empty_gap_report.model_dump()

    # Short-circuit deterministically when the catalog is empty
    if not catalog_items:
        empty_catalog_report = CourseRecommendationReport(
            target_position=normalized_context["target_position"],
            recommended_courses=[],
            unaddressed_gaps=[
                UnaddressedGap(
                    skill=g["skill"],
                    priority=g["priority"],
                    required_level=g.get("required_level"),
                    reason="No courses are available in the provided training catalog.",
                )
                for g in normalized_context["skill_gaps"]
            ],
            recommendation_summary=(
                f"0 of {len(normalized_context['skill_gaps'])} skill gaps covered because "
                "the provided training catalog is empty; external training sourcing is required."
            ),
        )
        return empty_catalog_report.model_dump()

    client = genai.Client(api_key=api_key)

    # Build minimal, canonically ordered JSON catalog payload for the prompt
    canonical_catalog_payload = [
        {
            "catalog_id": item.catalog_id,
            "course_code": item.course_code,
            "course_name": item.course_name,
            "category": item.category,
            "hours": item.hours,
        }
        for item in catalog_items
    ]

    prompt = (
        "Employee Gap Context (normalized & canonically sorted):\n"
        f"{json.dumps(normalized_context, ensure_ascii=False, indent=2)}\n\n"
        "Authoritative Closed-World Courses Catalog (sorted by catalog_id):\n"
        f"{json.dumps(canonical_catalog_payload, ensure_ascii=False, indent=2)}\n\n"
        "Generate the JSON answer strictly following all rules "
        "and copying catalog_id, course_code, and course_name verbatim."
    )

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION + (ARABIC_INSTRUCTION if language == "ar" else ""),
        temperature=0.0,
        top_p=1.0,
        seed=42,
        response_mime_type="application/json",
        response_schema=CourseMatchAnswer,
    )

    response_text: Optional[str] = None
    try:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )
                break
            except ServerError as e:
                if attempt == MAX_ATTEMPTS:
                    raise
                logger.warning(f"Gemini server error (attempt {attempt}/{MAX_ATTEMPTS}), retrying: {e}")
                time.sleep(RETRY_DELAY_SECONDS * attempt)

        response_text = response.text
        if not response_text:
            logger.error("Received an empty response body from Gemini.")
            return None

        parsed_data = json.loads(response_text)
        validated_report = CourseMatchAnswer.model_validate(parsed_data)
        sanitized_report = _verify_and_sanitize_report(
            report=validated_report,
            catalog_items=catalog_items,
            normalized_context=normalized_context,
        )

        logger.info(
            "Course recommendation complete: %d recommended, %d unaddressed.",
            len(sanitized_report.recommended_courses),
            len(sanitized_report.unaddressed_gaps),
        )
        return sanitized_report.model_dump()

    except APIError as e:
        logger.error(f"Gemini API Exception occurred: {e}", exc_info=True)
        return None
    except ValidationError as e:
        logger.error(f"Pydantic Validation failed due to Schema mismatch: {e}", exc_info=True)
        return None
    except json.JSONDecodeError as e:
        logger.error(
            f"Failed to decode the response as valid JSON: {e}\nRaw output: {response_text}"
        )
        return None
    except Exception as e:
        logger.error(f"An unexpected system error occurred: {e}", exc_info=True)
        return None
