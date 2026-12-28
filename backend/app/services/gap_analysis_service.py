from __future__ import annotations

import hashlib
import json

from sqlalchemy.orm import Session

from app.ai.gap_analysis_ai import generate_gap_report
from app.crud.organization import get_organization
from app.models.employee import Employee
from app.models.gap_report import GapReport
from app.services.readiness import LEVEL_POINTS, SCORING_VERSION, calculate_readiness
from app.services.skill_comparison_service import SkillComparisonService


class NoRequiredSkillsError(Exception):
    """The position has no required skills, so there is nothing to compare."""


def _key(name: str) -> str:
    return name.strip().lower()


class SkillGapService:
    """
    The gap analysis of an employee:

        1. compare the employee's skills with the position (code)
        2. let the AI write the report and point out skills that are the
           same under another name
        3. apply those matches and calculate the readiness score (code)
        4. save the report

    A saved report is returned again until the skills, the position or the
    organization change, or a new one is asked for (refresh).
    """

    def __init__(self):
        self.comparison_service = SkillComparisonService()

    def generate_employee_gap_analysis(
        self,
        db: Session,
        employee_id: int,
        api_key: str,
        refresh: bool = False,
    ) -> dict:
        """
        Returns employee_id, job_title, skill_diff, gap_analysis (None when
        the AI call failed) and generated_at.

        Raises:
            ValueError: the employee or their position doesn't exist.
            NoRequiredSkillsError: the position has no required skills.
        """
        employee = db.get(Employee, employee_id)

        if employee is None:
            raise ValueError(f"Employee with id={employee_id} was not found.")

        if employee.position is None:
            raise ValueError(f"Employee with id={employee_id} does not have a position.")

        job_title = employee.position.title

        skill_diff = self.comparison_service.compare_employee_to_position(
            db=db,
            employee_id=employee_id,
        )

        if not (skill_diff["matched"] or skill_diff["needs_improvement"] or skill_diff["unmatched"]):
            raise NoRequiredSkillsError(
                "This position has no required skills yet. Add or generate them first."
            )

        # Who the client is, when organization settings exist
        organization = get_organization(db)
        industry = organization.industry if organization else None
        company_name = organization.name if organization else None

        input_hash = self._input_hash(job_title, skill_diff, industry, company_name)

        if not refresh:
            saved = (
                db.query(GapReport)
                .filter(GapReport.employee_id == employee_id)
                .order_by(GapReport.created_at.desc(), GapReport.id.desc())
                .first()
            )
            if saved is not None and saved.input_hash == input_hash:
                return self._response(saved)

        # skill_id and verified are only for our own code and the UI;
        # keep them out of the prompt
        prompt_skill_diff = {
            category: [
                {key: value for key, value in entry.items() if key not in ("skill_id", "verified")}
                for entry in entries
            ]
            for category, entries in skill_diff.items()
        }

        gap_analysis = generate_gap_report(
            job_title=job_title,
            skill_diff=prompt_skill_diff,
            api_key=api_key,
            industry=industry,
            company_name=company_name,
        )

        if not gap_analysis:
            return {
                "employee_id": employee_id,
                "job_title": job_title,
                "skill_diff": skill_diff,
                "gap_analysis": None,
                "generated_at": None,
            }

        reconciled_matches = self._apply_reconciled_skills(skill_diff, gap_analysis)

        score, status = calculate_readiness(
            skill_diff["matched"]
            + skill_diff["needs_improvement"]
            + skill_diff["unmatched"]
            + reconciled_matches
        )
        gap_analysis["readiness_score"] = score
        gap_analysis["readiness_status"] = status

        report = GapReport(
            employee_id=employee_id,
            job_title=job_title,
            input_hash=input_hash,
            readiness_score=score,
            readiness_status=status,
            skill_diff=skill_diff,
            gap_analysis=gap_analysis,
        )
        db.add(report)
        db.commit()

        return self._response(report)

    @staticmethod
    def _response(report: GapReport) -> dict:
        return {
            "employee_id": report.employee_id,
            "job_title": report.job_title,
            "skill_diff": report.skill_diff,
            "gap_analysis": report.gap_analysis,
            "generated_at": report.created_at,
        }

    @staticmethod
    def _input_hash(
        job_title: str,
        skill_diff: dict,
        industry: str | None,
        company_name: str | None,
    ) -> str:
        """Changes whenever a saved report would be out of date."""
        data = {
            "scoring_version": SCORING_VERSION,
            "job_title": job_title,
            "industry": industry,
            "company_name": company_name,
            # The database returns rows in no fixed order
            "skill_diff": {
                category: sorted(entries, key=lambda entry: entry["skill_id"])
                for category, entries in skill_diff.items()
            },
        }
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    @staticmethod
    def _apply_reconciled_skills(skill_diff: dict, gap_analysis: dict) -> list[dict]:
        """
        Apply the AI's "same skill under another name" matches to skill_diff.

        The AI only decides that two skills are the same; whether the level is
        high enough is decided here. A skill at the required level is no longer
        a gap; one below it is listed under "needs_improvement" with the
        employee's level. Either way the employee's skill is no longer an
        additional skill. Matches naming skills that aren't in the comparison
        are dropped.

        Returns the skills that are no longer a gap, with the employee's
        level, for the score.
        """
        additional = {_key(entry["skill"]): entry for entry in skill_diff["additional_skills"]}
        gaps = {
            _key(entry["skill"]): entry
            for category in ("needs_improvement", "unmatched")
            for entry in skill_diff[category]
        }

        applied: list[dict] = []
        matched: list[dict] = []
        used_names: set[str] = set()

        for reconciled in gap_analysis.get("reconciled_skills", []):
            target = _key(reconciled["target_skill"])
            employee_name = _key(reconciled["employee_skill"])
            gap = gaps.get(target)
            own = additional.get(employee_name)

            if gap is None or own is None:
                continue

            # Handled now, so a second match for the same gap is dropped
            del gaps[target]
            used_names.add(employee_name)

            for category in ("needs_improvement", "unmatched"):
                skill_diff[category] = [
                    entry for entry in skill_diff[category] if _key(entry["skill"]) != target
                ]

            # Never below the level already found under the skill's own name
            if LEVEL_POINTS[own["employee_level"]] >= LEVEL_POINTS[gap["employee_level"]]:
                entry = {
                    **gap,
                    "employee_level": own["employee_level"],
                    "verified": own.get("verified", False),
                    "matched_via": own["skill"],
                }
            else:
                entry = gap

            if LEVEL_POINTS[entry["employee_level"]] >= LEVEL_POINTS[entry["required_level"]]:
                matched.append(entry)
                match_status = "Matched"
            else:
                skill_diff["needs_improvement"].append(entry)
                match_status = "Needs Improvement"

            applied.append({**reconciled, "match_status": match_status})

        gap_analysis["reconciled_skills"] = applied

        skill_diff["additional_skills"] = [
            entry for entry in skill_diff["additional_skills"] if _key(entry["skill"]) not in used_names
        ]
        gap_analysis["bonus_skills_analysis"] = [
            bonus
            for bonus in gap_analysis.get("bonus_skills_analysis", [])
            if _key(bonus["skill"]) not in used_names
        ]
        # No steps for a skill that turned out not to be a gap
        matched_names = {_key(entry["skill"]) for entry in matched}
        gap_analysis["upskill_pathways"] = [
            pathway
            for pathway in gap_analysis.get("upskill_pathways", [])
            if _key(pathway["skill"]) not in matched_names
        ]

        return matched
