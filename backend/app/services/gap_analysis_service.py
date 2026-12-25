from __future__ import annotations

from sqlalchemy.orm import Session

from app.crud.organization import get_organization
from app.models.employee import Employee
from app.services.skill_comparison_service import SkillComparisonService

from app.ai.gap_analysis_ai import generate_gap_report


class SkillGapService:
    """
    Combines:

        Phase C:
        EmployeeSkill vs PositionSkill comparison

        Phase D:
        AI-generated gap analysis

    The service itself does not perform any AI logic.
    It simply connects the two phases.
    """

    def __init__(self):
        self.comparison_service = SkillComparisonService()

    def generate_employee_gap_analysis(
        self,
        db: Session,
        employee_id: int,
        api_key: str,
    ) -> dict:
        """
        Generate the complete skill gap analysis for an employee.

        Flow:

            1. Find employee
            2. Get employee's position
            3. Run Phase C skill comparison
            4. Send Phase C result to Phase D AI
            5. Return both results

        Args:
            db: SQLAlchemy database session.
            employee_id: ID of the employee.
            api_key: Gemini API key.

        Returns:
            Dictionary containing:
                employee_id
                job_title
                skill_diff
                gap_analysis

        Raises:
            ValueError: If employee does not exist.
        """

        # ---------------------------------------------------------
        # 1. Get employee
        # ---------------------------------------------------------

        employee = (
            db.query(Employee)
            .filter(Employee.id == employee_id)
            .first()
        )

        if employee is None:
            raise ValueError(
                f"Employee with id={employee_id} was not found."
            )

        # ---------------------------------------------------------
        # 2. Get the employee's position
        # ---------------------------------------------------------

        if employee.position is None:
            raise ValueError(
                f"Employee with id={employee_id} does not have a position."
            )

        job_title = employee.position.title

        # ---------------------------------------------------------
        # 3. PHASE C
        # ---------------------------------------------------------
        # Compare the employee's actual skills against
        # the required skills of their position.

        skill_diff = (
            self.comparison_service.compare_employee_to_position(
                db=db,
                employee_id=employee_id,
            )
        )

        # ---------------------------------------------------------
        # 4. PHASE D
        # ---------------------------------------------------------
        # Send the Phase C result (without skill ids) to the AI.

        # skill_id and verified are only for our own code and the UI;
        # keep them out of the prompt
        prompt_skill_diff = {
            category: [
                {key: value for key, value in entry.items() if key not in ("skill_id", "verified")}
                for entry in entries
            ]
            for category, entries in skill_diff.items()
        }

        # Who the client is, when organization settings exist
        organization = get_organization(db)

        gap_analysis = generate_gap_report(
            job_title=job_title,
            skill_diff=prompt_skill_diff,
            api_key=api_key,
            industry=organization.industry if organization else None,
            company_name=organization.name if organization else None,
        )

        # ---------------------------------------------------------
        # 4b. Strip reconciled skills out of the gap
        # ---------------------------------------------------------
        # The AI may determine that a skill in "unmatched" or
        # "needs_improvement" is actually already possessed by the
        # employee under a different name (see "reconciled_skills"
        # in gap_analysis_ai.py). Those skills should no longer be
        # reported as gaps, nor as additional skills (since they're
        # already accounted for as a match to a required skill).

        if gap_analysis:

            reconciled_skills = gap_analysis.get("reconciled_skills", [])

            self._keep_reconciled_gaps(skill_diff, reconciled_skills)

            # Only skills at the required level are no longer gaps
            reconciled_target_names = {
                reconciled_skill["target_skill"].strip().lower()
                for reconciled_skill in reconciled_skills
                if reconciled_skill["match_status"] == "Matched"
            }

            reconciled_employee_names = {
                reconciled_skill["employee_skill"].strip().lower()
                for reconciled_skill in reconciled_skills
            }

            if reconciled_target_names:

                for gap_category in ("needs_improvement", "unmatched"):

                    skill_diff[gap_category] = [
                        skill_entry
                        for skill_entry in skill_diff[gap_category]
                        if skill_entry["skill"].strip().lower()
                        not in reconciled_target_names
                    ]

            if reconciled_employee_names:

                skill_diff["additional_skills"] = [
                    skill_entry
                    for skill_entry in skill_diff["additional_skills"]
                    if skill_entry["skill"].strip().lower()
                    not in reconciled_employee_names
                ]

                gap_analysis["bonus_skills_analysis"] = [
                    bonus_skill
                    for bonus_skill in gap_analysis.get(
                        "bonus_skills_analysis", []
                    )
                    if bonus_skill["skill"].strip().lower()
                    not in reconciled_employee_names
                ]

        # ---------------------------------------------------------
        # 5. Return the complete result
        # ---------------------------------------------------------

        return {
            "employee_id": employee_id,
            "job_title": job_title,
            "skill_diff": skill_diff,
            "gap_analysis": gap_analysis,
        }

    @staticmethod
    def _keep_reconciled_gaps(
        skill_diff: dict,
        reconciled_skills: list[dict],
    ) -> None:
        """
        A required skill the employee has under another name, but
        at too low a level, is still a gap: move it from
        "unmatched" to "needs_improvement" with the employee's
        level from the other skill.
        """

        additional = {
            entry["skill"].strip().lower(): entry
            for entry in skill_diff["additional_skills"]
        }

        for reconciled_skill in reconciled_skills:

            employee_entry = additional.get(
                reconciled_skill["employee_skill"].strip().lower()
            )

            if (
                reconciled_skill["match_status"] != "Needs Improvement"
                or employee_entry is None
            ):
                continue

            target_name = reconciled_skill["target_skill"].strip().lower()

            for entry in list(skill_diff["unmatched"]):

                if entry["skill"].strip().lower() == target_name:
                    skill_diff["unmatched"].remove(entry)
                    skill_diff["needs_improvement"].append(
                        {
                            **entry,
                            "employee_level": employee_entry["employee_level"],
                            "verified": employee_entry.get("verified", False),
                            "matched_via": employee_entry["skill"],
                        }
                    )
