"""
Diagnostic report and gap section, built from scoring results and the fixed
insights library (data/insights_library.json). No LLM: the same answers always
give the same report, and every sentence can be traced to a reviewed library entry.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Optional

from app.soft_skills.constructs import CONSTRUCTS, PROFICIENCY_ORDER
from app.soft_skills.schemas import (
    ConstructGap,
    ConstructResult,
    ImprovementArea,
    RequiredLevel,
    SoftSkillDiagnosticReport,
    SoftSkillGapSection,
    SoftSkillScoringResult,
)

LIBRARY_PATH = Path(__file__).resolve().parent / "data" / "insights_library.json"

CAVEAT = (
    "Provisional results for development use only. Scores show how well the employee recognises which "
    "workplace actions are most effective (a knowledge-based situational judgment test); they do not "
    "observe actual behaviour. Level thresholds will be recalibrated with pilot data. Do not use these "
    "results for promotion, pay or termination decisions."
)


@lru_cache(maxsize=4)
def load_insights_library(path: Optional[Path] = None) -> dict:
    with open(path or LIBRARY_PATH, encoding="utf-8") as f:
        return json.load(f)


def _rank(level: str) -> int:
    return PROFICIENCY_ORDER.index(level)


def _required_level(required: Optional[Mapping[str, RequiredLevel]], construct_id: str) -> Optional[str]:
    if not required or construct_id not in required:
        return None
    return required[construct_id].level


def _needs_work(result: ConstructResult, required_level: Optional[str]) -> bool:
    if result.red_flags or result.patterns:
        return True
    if required_level is None:
        return result.proficiency == "Beginner"
    return _rank(result.proficiency) < _rank(required_level)


def _evidence(result: ConstructResult) -> list[str]:
    ids: list[str] = []
    for tag in result.patterns:
        ids.extend(i for i in result.pattern_evidence[tag] if i not in ids)
    ids.extend(s.item_id for s in result.item_scores if s.red_flag and s.item_id not in ids)
    if not ids:
        ids = [s.item_id for s in result.item_scores if s.discordant_pairs >= 2]
    return ids


def _improvement_area(
    result: ConstructResult,
    required_level: Optional[str],
    library: dict,
) -> ImprovementArea:
    construct = CONSTRUCTS[result.construct_id]
    entry = library["constructs"][result.construct_id]
    patterns = [library["patterns"][tag] for tag in result.patterns]

    findings = []
    if patterns:
        findings.append("; ".join(p["description"] for p in patterns))
    if result.red_flags:
        findings.append(
            f"ranked a counterproductive action among the best choices, or the best action last, "
            f"in {result.red_flags} scenario(s)"
        )
    if required_level and _rank(result.proficiency) < _rank(required_level):
        findings.append(f"assessed {result.proficiency}, the role calls for {required_level}")
    elif not findings:
        findings.append(f"assessed {result.proficiency}")
    target = required_level if required_level and _rank(required_level) > _rank(result.proficiency) else (
        PROFICIENCY_ORDER[min(_rank(result.proficiency) + 1, 2)]
    )
    what = (
        f"{construct.name}: {'; '.join(findings)}. "
        f"Target behaviour ({target}): {construct.behavioral_anchors[target]}"
    )

    why = " ".join([entry["why_it_matters"], *(p["impact"] for p in patterns)])
    habits = list(entry["habits"])
    if patterns:
        habits[2] = patterns[0]["habit"]

    return ImprovementArea(
        construct_id=result.construct_id,
        construct_name=construct.name,
        onet_anchors=[f"{a.element_id} {a.name}" for a in construct.anchors],
        assessed_level=result.proficiency,
        required_level=required_level,
        pattern_codes=result.patterns,
        what_to_improve=what,
        why_it_matters=why,
        how_to_improve=habits,
        reflection_checkpoints=list(entry["reflection"]),
        evidence_item_ids=_evidence(result),
    )


def build_diagnostic_report(
    result: SoftSkillScoringResult,
    required: Optional[Mapping[str, RequiredLevel]] = None,
) -> SoftSkillDiagnosticReport:
    library = load_insights_library()
    strengths, areas = [], []
    for construct_result in result.constructs:
        level = _required_level(required, construct_result.construct_id)
        if _needs_work(construct_result, level):
            areas.append(_improvement_area(construct_result, level, library))
        elif level is not None or construct_result.proficiency != "Beginner":
            strengths.append(construct_result.construct_id)
    return SoftSkillDiagnosticReport(
        employee_id=result.employee_id,
        scoring_version=result.scoring_version,
        strengths=strengths,
        improvement_areas=areas,
        caveats=CAVEAT,
    )


def build_gap_section(
    result: SoftSkillScoringResult,
    required: Optional[Mapping[str, RequiredLevel]] = None,
    occupation: Optional[str] = None,
) -> SoftSkillGapSection:
    """Soft-skill gaps for the separate section of the gap analysis. Never touches readiness."""
    gaps = []
    for construct_result in result.constructs:
        provenance = (required or {}).get(construct_result.construct_id)
        if provenance is None:
            status = "no_requirement"
        elif _rank(construct_result.proficiency) >= _rank(provenance.level):
            status = "matched"
        else:
            status = "needs_improvement"
        gaps.append(
            ConstructGap(
                construct_id=construct_result.construct_id,
                construct_name=CONSTRUCTS[construct_result.construct_id].name,
                assessed_level=construct_result.proficiency,
                required_level=provenance.level if provenance else None,
                status=status,
                required_level_provenance=provenance,
            )
        )
    return SoftSkillGapSection(
        employee_id=result.employee_id,
        scoring_version=result.scoring_version,
        occupation=occupation,
        constructs=gaps,
        report=build_diagnostic_report(result, required),
    )


def to_employee_skill_rows(result: SoftSkillScoringResult) -> list[dict]:
    """Verified levels in the shape of the existing employee-skill rows."""
    return [
        {"skill": CONSTRUCTS[c.construct_id].name, "level": c.proficiency, "verified": True}
        for c in result.constructs
    ]
