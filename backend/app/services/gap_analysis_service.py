from __future__ import annotations

import hashlib
import json

from sqlalchemy.orm import Session

from app.ai.gap_analysis_ai import generate_gap_report
from app.ai.skill_matcher import match_same_skills
from app.crud.organization import get_organization
from app.models.employee import Employee
from app.models.gap_report import GapReport
from app.services.readiness import LEVEL_POINTS, SCORING_VERSION, calculate_readiness
from app.services.skill_comparison_service import SkillComparisonService
from app.services.translation_service import Language, find_translations


# Rule 8 of the prompt in gap_analysis_ai.py
MAX_PATHWAYS = 8


class NoRequiredSkillsError(Exception):
    """The position has no required skills, so there is nothing to compare."""


def _key(name: str) -> str:
    return name.strip().lower()


class SkillGapService:
    """
    The gap analysis of an employee:

        1. compare the employee's skills with the position (code)
        2. let the AI point out skills that are the same under another name
        3. apply those matches and calculate the readiness score (code)
        4. let the AI write the report from the corrected comparison
        5. save the report

    A saved report is returned again until the skills, the position or the
    organization change, or a new one is asked for (refresh). In another
    language only the text is written again: the matches and the score are the
    same in both.
    """

    def __init__(self):
        self.comparison_service = SkillComparisonService()

    def generate_employee_gap_analysis(
        self,
        db: Session,
        employee_id: int,
        api_key: str,
        refresh: bool = False,
        language: Language = "en",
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

        # The newest report in any language decides which skills are the same
        newest = None if refresh else self.latest_report(db, employee_id)
        if newest is not None and newest.input_hash != input_hash:
            newest = None
        if newest is not None:
            saved = self.latest_report(db, employee_id, language)
            if saved is not None and saved.input_hash == input_hash and saved.skill_diff == newest.skill_diff:
                return self._response(saved)

        def write_report(diff: dict) -> dict | None:
            return generate_gap_report(
                job_title=job_title,
                skill_diff=self._for_prompt(diff),
                api_key=api_key,
                industry=industry,
                company_name=company_name,
                language=language,
                arabic_names=arabic_names,
            )

        arabic_names = self._arabic_names(db, job_title, skill_diff) if language == "ar" else None

        no_report = {
            "employee_id": employee_id,
            "job_title": job_title,
            "skill_diff": skill_diff,
            "gap_analysis": None,
            "generated_at": None,
        }

        if newest is not None:
            same_skills = newest.gap_analysis["reconciled_skills"]
        else:
            same_skills = match_same_skills(
                job_title=job_title,
                required_skills=[
                    entry["skill"] for entry in skill_diff["needs_improvement"] + skill_diff["unmatched"]
                ],
                employee_skills=[entry["skill"] for entry in skill_diff["additional_skills"]],
                api_key=api_key,
            )
        # Without this step the score could be far too low
        if same_skills is None:
            return no_report

        reconciled_skills, reconciled_matches = self._apply_same_skills(skill_diff, same_skills)
        corrected = {**skill_diff, "matched": skill_diff["matched"] + reconciled_matches}

        gap_analysis = write_report(corrected)
        if not gap_analysis:
            return no_report

        # The AI sometimes leaves out the steps: ask once more
        missing = self._gaps_without_steps(skill_diff, gap_analysis)
        if missing:
            again = write_report(corrected)
            if again and len(self._gaps_without_steps(skill_diff, again)) < len(missing):
                gap_analysis = again

        self._drop_unknown_skills(skill_diff, gap_analysis)
        gap_analysis["reconciled_skills"] = reconciled_skills

        readiness = calculate_readiness(corrected["matched"] + skill_diff["needs_improvement"] + skill_diff["unmatched"])
        gap_analysis["readiness_score"] = readiness.score
        gap_analysis["readiness_status"] = readiness.status
        gap_analysis["score_limit"] = readiness.limit._asdict() if readiness.limit else None

        report = GapReport(
            employee_id=employee_id,
            job_title=job_title,
            language=language,
            input_hash=input_hash,
            readiness_score=readiness.score,
            readiness_status=readiness.status,
            skill_diff=skill_diff,
            gap_analysis=gap_analysis,
        )
        db.add(report)
        db.commit()

        return self._response(report)

    def current_report(self, db: Session, employee: Employee, language: Language = "en") -> GapReport | None:
        """The saved report, if the skills, position and organization are still the same."""
        saved = self.latest_report(db, employee.id, language)
        return saved if saved is not None and self.is_current(db, employee, saved) else None

    def is_current(self, db: Session, employee: Employee, report: GapReport) -> bool:
        """Whether nothing the report depends on has changed since."""
        if employee.position is None:
            return False
        skill_diff = self.comparison_service.compare_employee_to_position(db=db, employee_id=employee.id)
        organization = get_organization(db)
        input_hash = self._input_hash(
            employee.position.title,
            skill_diff,
            organization.industry if organization else None,
            organization.name if organization else None,
        )
        return report.input_hash == input_hash

    @staticmethod
    def latest_report(db: Session, employee_id: int, language: Language | None = None) -> GapReport | None:
        query = db.query(GapReport).filter(GapReport.employee_id == employee_id)
        if language is not None:
            query = query.filter(GapReport.language == language)
        return (
            query.order_by(GapReport.created_at.desc(), GapReport.id.desc())
            .first()
        )

    @staticmethod
    def _arabic_names(db: Session, job_title: str, skill_diff: dict) -> dict[str, str]:
        """So the text uses the same Arabic names as the rest of the app."""
        return find_translations(
            db, [job_title, *(entry["skill"] for entries in skill_diff.values() for entry in entries)],
        )

    @staticmethod
    def _for_prompt(skill_diff: dict) -> dict:
        """In a fixed order, and without what is only for our own code and the UI."""
        return {
            category: [
                {key: value for key, value in entry.items() if key not in ("skill_id", "verified", "not_confirmed")}
                for entry in sorted(entries, key=lambda entry: entry["skill"])
            ]
            for category, entries in skill_diff.items()
        }

    @staticmethod
    def _gaps_without_steps(skill_diff: dict, gap_analysis: dict) -> list[str]:
        """
        Gaps the report should have steps for but doesn't. The AI is asked for
        at most MAX_PATHWAYS, so with more gaps some are expected to be left out.
        """
        gaps = {_key(entry["skill"]) for entry in skill_diff["needs_improvement"] + skill_diff["unmatched"]}
        covered = {_key(pathway["skill"]) for pathway in gap_analysis.get("upskill_pathways", [])} & gaps
        if len(covered) >= MAX_PATHWAYS:
            return []
        return sorted(gaps - covered)

    @staticmethod
    def _drop_unknown_skills(skill_diff: dict, gap_analysis: dict) -> None:
        """Remove steps for skills that aren't gaps and bonus skills already matched."""
        gaps = {_key(entry["skill"]) for entry in skill_diff["needs_improvement"] + skill_diff["unmatched"]}
        additional = {_key(entry["skill"]) for entry in skill_diff["additional_skills"]}
        gap_analysis["upskill_pathways"] = [
            pathway for pathway in gap_analysis.get("upskill_pathways", []) if _key(pathway["skill"]) in gaps
        ]
        gap_analysis["bonus_skills_analysis"] = [
            bonus for bonus in gap_analysis.get("bonus_skills_analysis", []) if _key(bonus["skill"]) in additional
        ]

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
    def _apply_same_skills(skill_diff: dict, same_skills: list[dict]) -> tuple[list[dict], list[dict]]:
        """
        Apply the "same skill under another name" matches to skill_diff.

        The AI only decides that two skills are the same; whether the level is
        high enough is decided here. A skill at the required level is no longer
        a gap; one below it is listed under "needs_improvement" with the
        employee's level. Either way the employee's skill is no longer an
        additional skill. Matches naming skills that aren't in the comparison
        are dropped.

        Returns the applied matches with their status, and the skills that are
        no longer a gap, with the employee's level.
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

        for reconciled in same_skills:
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
                    "not_confirmed": own.get("not_confirmed", False),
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

        skill_diff["additional_skills"] = [
            entry for entry in skill_diff["additional_skills"] if _key(entry["skill"]) not in used_names
        ]

        return applied, matched
