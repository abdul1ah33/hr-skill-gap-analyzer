# Course Recommendations: Design and Plan

**Goal:** match an employee's skill gaps to the company's own training courses, using the AI teammate's `course_recommender.py`.

## Design (approved 2026-12-25)

- **Approach:** a separate HR-only `GET /employees/{id}/course-recommendations`. Rejected: adding it to the skill-gap response (one Gemini failure would break both) and using the module unchanged (hardcoded catalog, no dates, no retry).
- **Input:** the stored skill comparison (`SkillComparisonService`), not the AI gap report, so it takes one Gemini call and doesn't depend on another AI answer. Additional skills are sent as existing skills.
- **Catalog:** the `courses` table, filled by the company's template. The institute's real catalog stays out of git in `institutions/`.
- **Ended courses** (`end_date` before today) are only tried, in a second AI call, for gaps no current course covers (changed 2026-12-25). Courses without dates count as current. The frontend shows no dates.
- **Level:** for a course offered at several levels, code picks the level from the employee's current level, whether or not that course has ended.
- **Privacy:** no employee name in the prompt or logs.
- **Checked in code, not by the AI:** course ids and names, gap names, that every gap is accounted for, and the summary counts.
- **Failure:** temporary Gemini errors are retried like gap analysis (3 attempts), then 503.
- **Not included:** frontend display, saving to the `recommendations` table, screens for editing courses.

## Tasks

1. `app/ai/course_recommender.py`: the teammate's module without the catalog, demo block and logging/dotenv setup; company-neutral prompt; retries; additional skills; no name; summary built in code. Tests: `tests/test_course_recommender.py`.
2. `courses.code`, `category`, `start_date`, `end_date`: model, Alembic revision `e7b52c90d1f4`, `TemplateCourse`, `TemplateService`. Tests: `tests/test_templates.py`.
3. `app/services/course_recommendation_service.py` and the endpoint. Tests: `tests/test_course_recommendations_api.py`.
4. `gap_analysis_service.py`: a gap the AI matches to another skill name at too low a level stays a gap, as "needs improvement" with the employee's level. Tests: `tests/test_gap_analysis.py`.
5. Institute `courses.json` (75 courses), migrate the local database, apply the template after a dry run, live check.
6. Docs: `api.md`, `database.md`, `templates.md`, `ai-analysis.md`.
