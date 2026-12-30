---
# AI Analysis Pipeline

This document explains the AI and data pipelines that power the core features of the AI-Based HR Assisting App.

---

## 1. Automatic Position Skill Generation

When a new position is created, the system must determine what skills are required for that job. This runs as a background task.

### Pipeline Flow

1. **Trigger:** `POST /positions` or `PUT /positions` (if title changes).
2. **ESCO Occupation Search:** 
   - Backend queries `https://ec.europa.eu/esco/api/search?text={title}&type=occupation`
   - Retrieves the closest matching occupation URI.
3. **ESCO Skill Retrieval:**
   - Queries `https://ec.europa.eu/esco/api/resource/occupation?uri={uri}`
   - Extracts two lists: `hasEssentialSkill` and `hasOptionalSkill`.
4. **Gemini Refinement (`perfect_profile.py`):**
   - ESCO skills are often verbose, academic, or contain generic noise (e.g., "use internet").
   - The raw ESCO lists + Job Title are sent to Gemini 3.5 Flash-Lite.
   - **System Prompt Instructions:**
     - Filter out generic noise.
     - Normalize skill names to industry standard ("NodeJS" -> "Node.js").
     - Infer required proficiency (`Beginner`, `Intermediate`, `Advanced`) based on the job title's seniority.
     - Add missing modern industry-standard skills that ESCO might lack.
   - **Output:** A strict JSON schema (`PerfectProfile`) containing normalized `TargetSkill` objects.
5. **Database Storage:**
   - For each skill, the system finds an existing `Skill` or creates a new one.
   - Creates `PositionSkill` records linked to the position.

---

## 2. Deterministic Skill Comparison

Before AI analyzes a skill gap, the system performs a deterministic comparison to ground the AI in hard data.

### Pipeline Flow

1. **Trigger:** `GET /employees/{id}/skill-gap` (Phase C).
2. **Data Loading:** Loads employee skills and position required skills.
3. **Comparison Rules:**
   - A required skill is matched by the **same skill** (names are normalized, so this is an exact match).
   - Otherwise by a **direct alias**: an employee skill whose name is an alias of the required skill, or the other way round (`skill_aliases`). The entry then carries `matched_via` with the employee's skill name; with several aliases the highest level counts. Skills that are only aliases of the same third skill (e.g. `python` and `java`, both aliases of `computer programming`) are **not** matched. Details: [skill_alias_system.md](skill_alias_system.md).
   - Anything still unmatched is left to the AI reconciliation step in section 3.
   - Proficiency levels are mapped to integers: `Beginner (1)`, `Intermediate (2)`, `Advanced (3)`.
4. **Categorization:**
   - **Matched:** Employee has the skill at `employee_level >= required_level`.
   - **Needs Improvement:** Employee has the skill, but `employee_level < required_level`.
   - **Unmatched:** Employee lacks the skill entirely.
   - **Additional Skills:** Employee has a skill not required by the position (not even under an alias).
5. **Output:** A JSON dictionary (`skill_diff`) containing these four lists.

---

## 3. AI Skill Gap Report Generation

Once the deterministic comparison is complete, Gemini generates a human-readable, actionable HR report.

### Pipeline Flow

1. **Trigger:** `GET /employees/{id}/skill-gap` (Phase D).
2. **Input Preparation:** The job title and the `skill_diff` dictionary are serialized to JSON. When organization settings exist (`GET /organization`), the industry is added to the prompt (not the company name: with the job title it could point to one person), with an instruction to tailor steps, timelines and resources to that industry (`build_context_lines`).
3. **Gemini Analysis (`gap_analysis_ai.py`):**
   - The data is sent to Gemini 3.5 Flash-Lite.
   - **System Prompt Instructions:**
     - Act as an expert HR analyst.
     - Never state a score or a verdict; those are calculated in code.
     - Generate tactical `upskill_pathways` with timelines and resources.
     - Provide a `managerial_summary`.
   - **Output:** A strict JSON schema (`GapAnalysisReport`).
4. **Same skill under another name (`skill_matcher.py`):** before the report is written, a separate AI call answers for every gap whether one of the employee's additional skills is the same skill. The AI only decides that; the code compares the levels. Matched skills at the required level are removed from the gaps in `skill_diff`; below it they stay a gap, with the employee's level. Both are removed from `additional_skills`. Matches naming skills that aren't in the comparison are dropped. If this call fails, there is no report, because the score would be too low. The report is written from the corrected comparison.
5. **Readiness (`readiness.py`):** each required skill earns employee level / required level (at most 1; Beginner 1, Intermediate 2, Advanced 3). Essential skills weigh 3, optional ones 1. With an essential skill missing completely the score is at most 74, and `score_limit` names the missing skills and the score without the limit. 90+ is "Ready", 75–89 "Nearly Ready", 50–74 "Needs Upskilling", 35–49 "Major Gaps", below 35 "Not a Fit".
   - **Missing steps:** when a gap has no steps in the report, it is written once more; the better version is kept.
6. **Saving:** the report is stored in `gap_reports` with a hash of its input, and returned again until that input changes or HR re-runs it.
7. **Delivery:** The combined `{ employee_id, job_title, skill_diff, gap_analysis }` is returned and rendered by `GapAnalysisResultPage` in `my_frontend`.

---

## 4. Resume Parsing

When HR uploads a candidate's resume, AI extracts the data to automatically create an employee record.

### Pipeline Flow

1. **Trigger:** `POST /resume/extract`.
2. **Text Extraction:** `pypdfium2` or `python-docx` reads the text of the uploaded PDF/DOCX. Arabic resumes are refused.
   **Personal details (`resume_privacy.py`):** the name, email and phone are found on our own server (`POST /resume/details`) and confirmed by HR. Before the text goes to the AI, these and links, IDs, birth dates, addresses, references and similar details are replaced by placeholders such as `[NAME]`. Both AI steps below get only this text.
3. **Gemini Extraction (`resume_parser.py`):**
   - The text without personal details is sent to Gemini 3.5 Flash-Lite.
   - **System Prompt Instructions:**
     - Extract the job title, total years of experience, education, and certifications.
     - Extract explicit and implicit skills.
     - Normalize skill names.
     - Assign a proficiency level (`Beginner`, `Intermediate`, `Advanced`) based on context (academic vs. professional experience).
   - **Output:** A strict JSON schema (`CandidateProfile`).
4. **Database Storage:**
   - The backend creates the `Employee` record, `Education`, `Certification`, and `EmployeeSkill` records.
   - If a new position title is detected, it creates the `Position` and triggers the Position Skill Generation background task.

5. **Comparison with the position (`resume_matcher.py`):** the resume's own words ("Django") often differ from the required skill's name ("web development"). A second AI call answers for every required skill of the position whether the resume shows it, with a level and a quote. Code drops skills that aren't required and quotes that aren't in the resume; the rest are added to the employee. If this call fails, the import still succeeds and HR is told to check the skills (`skills_checked: false`).

---

## 5. Course Recommendations

`GET /employees/{id}/course-recommendations` matches the gaps to the company's own courses.

1. **Gaps:** taken from the saved gap report, so skills it recognised under another name get no course. Without an up-to-date report, the plain skill comparison is used. The result is saved with the report (`gap_reports.courses`) until the report or the course catalog changes.
2. **Catalog:** the `courses` table. Courses that haven't ended are tried first; a second call tries ended courses for the gaps still open.
3. **Gemini (`course_recommender.py`):** picks courses that really teach the skill at the right level, in Arabic or English. No match is a valid answer. The employee's name is not sent.
4. **Checks in code:** courses that aren't in the catalog and skills that aren't gaps are dropped, every gap ends up either covered or listed with a reason, and the summary counts are calculated.
5. **Level (`utils/course_levels.py`):** when the picked course is part of a series, code chooses the level from the employee's current level, because the AI doesn't follow level rules reliably.

---

## 6. Skill Assessments (in progress)

The unmatched and needs-improvement skills from the comparison feed the assessment feature: employees take timed multiple-choice tests drawn from a pre-generated question bank (`backend/app/data/question_bank/output_question_bank.jsonl`), and the backend grades them to derive a verified proficiency level. No AI call happens at test time. See [assessment.md](assessment.md).
