---
# API Documentation

This document describes the REST API endpoints provided by the backend.

Base URL: `http://localhost:8000`

Interactive docs (always up to date): `http://localhost:8000/docs`.

Authentication uses a Bearer JWT from `POST /auth/login`. Unless stated otherwise, routers require the **HR** role. Collection routes are declared with a trailing slash (e.g. `/departments/`); `my_frontend` calls them that way.

---

## Authentication

### `POST /auth/login`
Authenticates a user and returns a JWT.
- **Body:** `{ "login": "employee@example.com", "password": "secure123" }` (Note: `login` accepts email or username)
- **Response:** `{ "access_token": "eyJhbG...", "token_type": "bearer" }`
- **Errors:** 401 (Incorrect credentials), 429 (locked for `LOGIN_LOCK_MINUTES` after `LOGIN_MAX_ATTEMPTS` wrong passwords in a row).

### `POST /auth/refresh`
Any logged-in user. Returns a new token (same shape as login). Works until `SESSION_MAX_HOURS` after the login, then 401.

### `POST /auth/change-password`
Any logged-in user. Ends the user's other sessions and returns a new token for this one.
- **Body:** `{ "current_password": "...", "new_password": "..." }` (new: at least 8 characters, at most 72 bytes)
- **Errors:** 400 (current password wrong), 422, 429.

### `POST /auth/account-link/check`
No login. What a one-time link from HR is for.
- **Body:** `{ "token": "..." }`
- **Response:** `{ "purpose": "invite" | "reset", "first_name": "...", "username": null }`
- **Errors:** 410 (invalid, expired, used or replaced).

### `POST /auth/account-link/accept`
No login. Creates the login (`invite`, needs `username`) or sets a new password (`reset`), and signs the employee in.
- **Body:** `{ "token": "...", "password": "...", "username": "sam.lee" }`
- **Response:** same as login.
- **Errors:** 409 (username or email taken), 410, 422.

There is no public signup: HR creates the links with `POST /employees/{id}/account-link`.

---

## Languages

The website sends `Accept-Language: ar` when it is shown in Arabic. Test questions, situations, soft skills texts and occupation titles are then returned in Arabic where a translation exists; a question is only translated when all its answers are. Gap reports and course advice are written in that language, with the same score. Anything else means English.

### `GET /translations/names`
Any signed-in user. `{"English name": "Arabic name"}` for the positions, departments and skills in the database that have a translation.

---

## Organization

The company this deployment belongs to (one row per database).

### `GET /organization`
Any logged-in user.
- **Response:** `{ "name", "industry", "template_key", "template_version", "template_applied_at", "updated_at" }`
- **Errors:** 404 (not configured yet).

### `PUT /organization`
HR only. Creates the settings or updates them. `industry` is stored lowercase; the `template_*` fields are read-only (set by the template applier).
- **Body:** `{ "name": "Client A Port", "industry": "port" }`

---

## Current User (Me)

### `GET /me/profile`
Gets the logged-in employee's profile.
- **Headers:** `Authorization: Bearer <token>` (Requires Employee role)
- **Response:** `EmployeeResponse`
- **Errors:** 404 (Employee profile not linked).

### `GET /me/skills`
Gets the logged-in employee's skills.
- **Headers:** `Authorization: Bearer <token>` (Requires Employee role)
- **Response:** `[EmployeeSkillResponse, ...]`

---

## Employees

All `/employees` endpoints require the HR role.

### `GET /employees/count`
Returns `{ "count": <int> }`. Used by the dashboard.

### `GET /employees/critical-alerts`
The employees whose critical skills are missing, too low or unconfirmed, calculated from their current skills. Employees without an alert are not listed.
- **Query:** `employee_id` (optional) for one employee.
- **Response:** `[{ "employee_id": 1, "alerts": [{ "skill": "...", "reason": "missing", "severity": "red", "employee_level": null, "required_level": "Intermediate", "employee_skill": null }] }]`
- `reason`: `missing` or `below_level` (red); `not_confirmed` (the last test didn't show it) or `other_name` (only the AI matched it to `employee_skill`) (amber).

### `GET /employees`
Lists all employees.
- **Response:** `[EmployeeResponse, ...]`

### `POST /employees`
Creates a new employee.
- **Body:** `EmployeeCreate` schema
- **Response:** `201 Created` with `EmployeeResponse`
- **Errors:** 404 (position not found), 409 (email or phone already used by another employee).

### `GET /employees/{id}`
Gets a specific employee by ID.
- **Response:** `EmployeeResponse`
- **Errors:** 404 (Employee not found).

### `PUT /employees/{id}`
Updates an employee.
- **Body:** `EmployeeUpdate` schema (all fields optional)
- **Response:** `EmployeeResponse`
- **Errors:** 404 (Employee not found), 409 (email or phone already used). A new email also becomes the login email.

### `DELETE /employees/{id}`
Deletes an employee with their login, skills, tests and reports. An HR login linked to the employee is kept.
- **Response:** `{ "message": "Employee deleted" }`
- **Errors:** 404 (Employee not found).

### `POST /employees/{id}/account-link`
Creates a one-time link token: `invite` for an employee without a login (`INVITE_LINK_HOURS`), otherwise `reset` (`RESET_LINK_HOURS`). It replaces the employee's earlier unused link. The token is only returned here; the frontend turns it into `/set-password#<token>`.
- **Response:** `201` `{ "token": "...", "purpose": "invite", "expires_at": "..." }`

### `GET /employees/{id}/skill-gap/pdf`

HR only. The last saved gap analysis as a PDF (`application/pdf`), in the language of `Accept-Language`. No AI call; the soft skills section shows the newest test results.

- **Query:** `allow_outdated=true` also returns a report that is out of date; the PDF then says so.
- **Errors:** 404 (employee not found), 409 with `code` `NO_SAVED_REPORT` (nothing saved in this language) or `REPORT_OUTDATED` (skills, position or organization changed since).

### `GET /employees/{id}/skill-gap`
The employee's skill gap analysis for their current position. The report is saved and returned again until the employee's skills, the position or the organization change; `?refresh=true` makes a new one.
- **Response:** 
  ```json
  {
    "employee_id": 1,
    "job_title": "Software Engineer",
    "skill_diff": {
      "matched": [...],
      "needs_improvement": [...],
      "unmatched": [...],
      "additional_skills": [...]
    },
    "gap_analysis": {
      "readiness_score": 74,
      "readiness_status": "Needs Upskilling",
      "score_limit": { "score_without_limit": 90, "missing_skills": ["..."] },
      "managerial_summary": "...",
      "upskill_pathways": [...],
      "bonus_skills_analysis": [{ "skill": "...", "is_relevant": true, "leverage_evaluation": "..." }],
      "core_strengths": ["..."],
      "reconciled_skills": [
        { "target_skill": "...", "employee_skill": "...", "match_status": "Matched", "justification": "..." }
      ]
    },
    "generated_at": "2026-12-28T10:00:00Z"
  }
  ```
- `readiness_score` and `readiness_status` are calculated in code ([ai-analysis.md](ai-analysis.md)), so the same skills always give the same score. `score_limit` is null unless a missing essential skill lowered the score.
- Skills in `reconciled_skills` with status `Matched` are removed from the gaps in `skill_diff`. With `Needs Improvement` they stay a gap, in `needs_improvement`, with the employee's level and `matched_via`. Both are removed from `additional_skills`.
- **Errors:** 404 (Employee/Position not found), 409 (the position has no required skills), 500 (Gemini API error or missing `GEMINI_API_KEY`), 503 (AI unavailable).

`soft_skills` is a separate section: `score`, `status` (`meets_needs`, `some_gaps`, `large_gaps`), `tested` of `total`, and per skill the assessed and required level with advice. It is computed on every request without AI and never changes the readiness score. See [soft-skills.md](soft-skills.md).

### `GET /soft-skill-courses`
The company's own courses for each soft skill, HR only: `{"collaboration": [{"course_id", "title", "estimated_hours", "start_date", "end_date", "justification"}]}`. The same for every employee; a skill that no course teaches is left out. Saved until the catalog changes, otherwise one or two Gemini calls. 500 (missing `GEMINI_API_KEY`), 503 (AI unavailable).

### `GET /employees/{id}/course-recommendations`
Matches the employee's skill gaps to the company's own courses (`courses` table). HR only. The gaps come from the saved gap report when it is up to date; the result is then saved with it until the report or the catalog changes. Otherwise one or two Gemini calls. Courses that have ended are only recommended for gaps no current course covers.
- **Response:**
  ```json
  {
    "employee_id": 1,
    "job_title": "Data Specialist",
    "summary": "1 of 2 skill gaps covered by the company's own courses. See the reason given for each remaining gap.",
    "recommended_courses": [
      {
        "course_id": 12, "code": "C28", "title": "...", "category": "...", "estimated_hours": 25,
        "start_date": "2027-01-03", "end_date": "2027-01-07",
        "addressed_gaps": ["sql"], "priority": "Essential", "fit_strength": "Direct Match", "justification": "..."
      }
    ],
    "unaddressed_gaps": [
      { "skill": "kubernetes", "priority": "Essential", "required_level": "Intermediate", "reason": "..." }
    ]
  }
  ```
- `fit_strength`: `Direct Match` or `Strong Partial Match`.
- **Errors:** 404 (employee not found or without a position), 500 (missing `GEMINI_API_KEY`), 503 (AI unavailable).

---

## Employee Skills

*Requires HR role.*

### `GET /employees/{employee_id}/skills`
Lists all skills for an employee.

### `POST /employees/{employee_id}/skills`
Adds a skill to an employee.
- **Body:** `{ "skill_id": 1, "level": "Intermediate" }`
- **Errors:** 400 (Skill already assigned), 404.

### `PUT /employees/{employee_id}/skills/{skill_id}`
Updates an employee's skill level.
- **Body:** `{ "level": "Advanced" }`
- **Errors:** 404.

### `DELETE /employees/{employee_id}/skills/{skill_id}`
Removes a skill from an employee.

---

## Positions

*All endpoints require HR role.*

### `GET /positions/count`
Returns `{ "count": <int> }`.

### `GET /positions`
Lists all positions.

### `POST /positions`
Creates a new position and triggers background skill generation.
- **Body:** `PositionCreate` schema. `department_id` is optional: leave it out or send `null` for a position without a department. When given, it must exist (otherwise 404).
- **Response:** `PositionResponse` (includes the read-only `source`: `manual`, `ai` or `template:<key>@<version>`)

### `GET /positions/{id}`
Gets a specific position.

### `PUT /positions/{id}`
Updates a position and sets its `source` to `manual`. Sending `"department_id": null` removes the department; leaving the field out keeps it. If the `title` changes, skills chosen by the AI are replaced in the background once new ones are ready (nothing changes if the AI fails). Skills added by HR or a template are kept, and a position that has only those is not regenerated.

### `GET /positions/{id}/soft-skills`
The position's O*NET occupation, who chose it (`template`, `manual`, `ai`) and the soft skill levels it needs, most needed first. Matches the occupation with Gemini the first time.

### `PUT /positions/{id}/occupation`
Body `{"onet_code": "13-2011.00"}`. HR's choice; it is not replaced by a template or a new title.

### `GET /positions/occupations`
All O*NET occupations (`code`, `title`).

### `DELETE /positions/{id}`
Deletes a position and its `PositionSkill` rows. `Skill` rows are kept (they are shared with employees, the question bank and assessment history).

---

## Position Skills

*All endpoints require HR role.*

### `GET /positionSkills/{position_id}/skills`
Lists all required skills for a position.
- **Response:** `[PositionSkillResponse, ...]` (each includes the read-only `source`)

### `POST /positionSkills/{position_id}/skills`
Manually adds a required skill to a position.
- **Body:** `{ "skill_id": 1, "required_skill_level": "Intermediate", "is_essential": true, "is_critical": false, "short_description": "..." }`
- 400 when `is_critical` is set on an optional skill.

### `PUT /positionSkills/{position_id}/skills/{ps_id}`
Updates a required skill. `ps_id` is the **position-skill row id**, not the skill id.
- **Body:** any of `required_skill_level`, `is_essential`, `is_critical`, `short_description`; 400 when the skill would be critical but optional
- Sets the row's `source` to `manual`.

### `DELETE /positionSkills/{position_id}/skills/{ps_id}`
Removes a required skill from a position (`ps_id` = position-skill row id).

### `POST /positionSkills/{position_id}/generate-skills`
Manually triggers AI skill generation for a position.
- **Response:** `{ "message": "Background task started..." }`

---

## Departments

*All endpoints require HR role.*

- `GET /departments/count` → `{ "count": <int> }`
- `GET /departments`
- `POST /departments`
- `GET /departments/{id}`
- `PUT /departments/{id}`
- `DELETE /departments/{id}`

---

## Skills & Aliases

`/skills` and `/skill-aliases` require the HR role.

- `GET /skills/count` → `{ "count": <int> }`
- `GET /skills`
- `POST /skills`: `{ "name", "description"?, "esco_uri"? }`. 400 if the name or ESCO URI is already used.
- `GET /skills/{id}`
- `PUT /skills/{id}`: any of `name`, `description`, `esco_uri`
- `DELETE /skills/{id}`

### `GET /skill-aliases`
Lists all skill aliases.

### `POST /skill-aliases`
Creates a new alias.
- **Body:** `{ "skill_id": 1, "alias": "ReactJS" }`

### `GET /skill-aliases/{id}`
Gets one alias.

### `GET /skill-aliases/skill/{skill_id}`
Lists the aliases of a skill.

### `DELETE /skill-aliases/{id}`
Deletes an alias.

---

## Resume Parsing

*All three need the HR role and take `multipart/form-data` with `file`: an English PDF or DOCX of at most 10 MB. Errors: 400 (file type, unreadable file), 413 (too large), 422 with code `ARABIC_RESUME`.*

### `POST /resume/details`
The contact details found in the resume, for HR to check. No AI is called.
- **Response:** `{ "first_name": "Noha", "last_name": "Saad", "email": "...", "phone": "..." }`; empty strings for what was not found.

### `POST /resume/preview`
The exact text the AI would get. Nothing is sent.
- **Form fields:** `first_name`, `last_name`, `email` (required), `phone`, `also_hide` (words separated by commas).
- **Response:** `{ "text": "[NAME]\n[EMAIL] | [PHONE]..." }`

### `POST /resume/extract`
Hides the personal details, lets the AI read the rest and creates the employee with the confirmed contact details.
- **Form fields:** as for `preview`, and `position_id` (optional) to use that position instead of the job title in the resume (404 if it does not exist). 409 when the employee already exists.
- **Response:**
  ```json
  { "message": "Employee created successfully", "employee_id": 12, "employee_number": "EMP0012", "candidate": { ... }, "skills_checked": true }
  ```
  `skills_checked` is false when comparing the resume with the position's required skills failed; the employee is still created.

---

## Assessment

### `POST /assessment/employee/{employee_id}/assess` (CV skill test)
- **Query:** `position_id` (optional)
- Returns `matched`, `missing`, `needs_improvement`, `match_percentage`, `ai_report`, `employee_data`.
- Uses `backend.app.services.old.assessment_service` and the Ollama agents in the root `ai/` folder (needs a local Ollama server). In use; it is separate from the new question-based `/assessments` endpoints. See [assessment.md](assessment.md).

---

## Skill Assessments

Question-based tests that verify an employee's levels for the skills their position requires (5 questions per skill: 1 Beginner, 2 Intermediate, 2 Advanced). See [assessment.md](assessment.md).

- **Who:** self-service routes need a user linked to an employee (any role). The `/assessments/{assessment_id}/…` routes accept the owning employee **or any HR user** (HR can run a test on the employee's behalf); anyone else gets 404.
- **One open session:** `POST /assessments` and `POST /assessments/{id}/session` return a `session_token`. Send it as the `X-Assessment-Session` header when reading questions and on every write. Without it, or while someone else holds a fresh session, the API returns 409 `ASSESSMENT_OPEN_ELSEWHERE` with `held_by` (`employee` / `hr`) and `retry_after_seconds`. A session not used for `ASSESSMENT_SESSION_TIMEOUT_SECONDS` (60) can be taken over. The deadline (`expires_at`) never moves.
- **Errors:** JSON `{"detail", "code", …}`. Codes: `ASSESSMENT_NOT_FOUND`, `ASSESSMENT_QUESTION_NOT_FOUND` (404); `ASSESSMENT_NOT_IN_PROGRESS`, `ASSESSMENT_EXPIRED`, `ASSESSMENT_NOT_FINALIZED`, `ASSESSMENT_OPEN_ELSEWHERE`, `ACTIVE_ASSESSMENT_EXISTS`, `ASSESSMENT_NOT_ASSIGNED` (409); `NO_ASSESSABLE_SKILLS` (with `not_assessable`), `POSITION_HAS_NO_SKILLS` (422).
- Responses never contain correct answers, option types, explanations or bank ids. Option ids are positions 1–6 in the shuffled order.

### Employee

| Method | Path | Purpose |
|---|---|---|
| GET | `/assessments/preview` | Skills a new test would cover, skipped skills with reasons, question count, estimated minutes |
| POST | `/assessments` | Start, or resume the running / assigned one; opens the session. Returns `{session_token, assessment}` |
| GET | `/assessments` | My assessments |
| GET | `/assessments/{id}` | Assessment; questions only for the session holder while in progress |
| POST | `/assessments/{id}/session` | Open or take over the session (sending the current token keeps it) |
| POST | `/assessments/{id}/heartbeat` | Keep the session alive (every 20 s); returns `remaining_seconds` |
| PUT | `/assessments/{id}/questions/{question_id}/answer` | Body `{"option_id": 1-6}`; save or replace an answer. Returns only `saved`, never correctness |
| POST | `/assessments/{id}/violations` | Body `{"reason": "tab_hidden" \| "window_blur" \| "fullscreen_exit" \| "copy_attempt"}`; at `max_violations` (3) the test is terminated (graded, not applied) |
| POST | `/assessments/{id}/submit` | Grade and update the profile. After the deadline it is finalized as `expired` (also graded and applied) |
| GET | `/assessments/{id}/result` | Per skill: claimed, required and assessed level, `correct`/`total`, `profile_action` |

### Part 2: soft skills (employee, or HR on their behalf)

Available when part 1 is submitted or expired (`soft_status`: `pending`, `in_progress`, `submitted`, `expired`, `terminated`, `skipped`). Same session header as part 1.

| Method | Path | Purpose |
|---|---|---|
| POST | `/assessments/{id}/soft/session` | Start or continue; returns `{session_token, test}` with 8 situations |
| POST | `/assessments/{id}/soft/heartbeat` | Keep the session alive |
| PUT | `/assessments/{id}/soft/questions/{question_id}/answer` | Body `{"ranking": [3, 1, 4, 2]}`: shown option ids, most effective first |
| POST | `/assessments/{id}/soft/violations` | As in part 1; at the limit part 2 ends without a result |
| POST | `/assessments/{id}/soft/submit` | Score it (204); the result is in `GET /assessments/{id}/result` as `soft_skills` |

### HR

| Method | Path | Purpose |
|---|---|---|
| GET | `/employees/{employee_id}/assessments` | Employee's assessments |
| POST | `/employees/{employee_id}/assessments` | Assign (body optional: `{"due_at": …}`); 409 if one is already assigned or running |
| DELETE | `/employees/{employee_id}/assessments/{id}` | Cancel an assigned test that hasn't started |
| POST | `/employees/{employee_id}/assessments/{id}/start` | Start or resume it on the employee's behalf (`administered_by = hr_on_behalf`); opens the session for HR |
| GET | `/question-bank/skills` | Active questions per level for every skill with questions, and whether it is assessable |
| GET | `/question-bank/missing` | Skills that can't be tested yet: status, reason, number of new questions and positions |
| POST | `/question-bank/skills/{skill_id}/write` | Let AI write questions in the background (202). `{"replace": true}` first deletes the ones waiting for approval. 409 while they are being written |
| GET | `/question-bank/skills/{skill_id}/new-questions` | Questions waiting for approval, in English and Arabic, with the right answers |
| POST | `/question-bank/skills/{skill_id}/approve` | Use the new questions in tests. 409 when there are too few for a test |
| DELETE | `/question-bank/new-questions/{question_id}` | Delete a new question |

### Profile update after grading

| Result | Employee had the skill | Employee didn't have it |
|---|---|---|
| None | skill kept, marked not confirmed for HR to review (`not_confirmed`) | nothing (`no_change`) |
| Beginner / Intermediate / Advanced | level set, `verified = true` (`upgraded` / `downgraded` / `confirmed`) | skill created, `verified = true` (`created`) |

