# Skill Assessment Feature

The assessment feature checks an employee's real proficiency in the skills their position requires. The self-reported or resume-derived level is not trusted on its own; the employee takes a timed multiple-choice test, the backend grades it, and the employee's skill levels are updated and marked **verified**.

**Status:** Implemented (backend, question bank, HR and employee screens). Not implemented yet: a retake cooldown (postponed).

See also: [Frontend](frontend.md) | [AI Analysis](ai-analysis.md) | [Database](database.md) | design note `docs/assessment_pipeline.txt`

---

## Flow

This page describes part 1, the job skills. When it is submitted, part 2 follows directly: a short [soft skills test](soft-skills.md).

```
HR opens an employee                    Employee logs in (employee portal)
  ├─ "Start Test"  → runs it now on        └─ starts the assigned test or a new one
  │                  HR's screen (on behalf)
  └─ "Assign Test" → the employee starts it from their account
        │
        ▼
AssessmentTargetService: the position's required skills
  order: never tested first, then not confirmed, then longest ago; within that matched → needs improvement → missing, essential first; max 8 skills;
  skills without enough bank questions are skipped (with a reason)
        │
        ▼
AssessmentGenerationService: per skill 1 Beginner, 2 Intermediate, 2 Advanced,
  random, unseen questions first; options shuffled once and stored
        │
        ▼
One open session (token, heartbeat every 20 s, takeover after 60 s idle)
  answers saved one by one; violations counted (3 → terminated)
        │
        ▼
Submit (or time runs out) → grading per skill (scoring table below)
        │
        ▼
Profile update: level set / skill added (verified), or "not confirmed" if None
```

Grading stays on the server; the browser never receives correct answers, option types, explanations or bank ids. One test can be assigned or running per employee at a time.

### Scoring (per skill, version `2026-12-28.v2`)

The first rule that fits decides:

| Correct answers | Level |
|---|---|
| both Advanced questions, and at least 4 of 5 in total | Advanced |
| both Intermediate questions | Intermediate |
| the Beginner question | Beginner |
| anything else | None |

The previous version counted correct answers only, and a beginner who knew just the Beginner question failed. In a simulation (90% right at or below the own level, blind guessing above it) the share of beginners who fail dropped from 52% to 10%.

Unanswered and timed-out questions count as wrong. The full 18-case table is in `backend/app/services/assessment_scoring_service.py`.

### Profile update

| Result | Employee had the skill | Employee didn't have it |
|---|---|---|
| None | skill kept at its level, `verified = false`, shown as **Not confirmed** (`not_confirmed`) | nothing (`no_change`) |
| Beginner / Intermediate / Advanced | level set, `verified = true` (`upgraded` / `downgraded` / `confirmed`) | skill created, `verified = true` (`created`) |

Submitted and expired tests are applied; terminated tests (too many violations) are graded but not applied. Editing a level by hand sets `verified = false`.

A skill that is not confirmed still counts at its previous level in the gap analysis, with a badge. HR decides on the employee's page: **Keep**, change the level, remove it, or test again. Results from before version 2 can still show `removed`.

---

## Question Bank

**Files:** `backend/app/data/question_bank/output_question_bank.jsonl` (curated) and `backend/app/data/question_bank/generated/*.jsonl` (generated)
**Schema:** `backend/app/schemas/question_bank.py` (`SkillQuestionBank`, `BankQuestion`, `BankOption`). Each question needs exactly six options, one of each type, with unique texts; the tests in `backend/tests/test_question_bank_schema.py` check every bank file against these rules.

One JSON object per line, one line per skill:

```json
{
  "skill_name": "Python",
  "questions": [
    {
      "question_text": "…",
      "proficiency_level": "Beginner",
      "options": [
        { "text": "…", "type": "correct",           "explanation": "…" },
        { "text": "…", "type": "misconception",     "explanation": "…" },
        { "text": "…", "type": "plausible_wrong_1", "explanation": "…" }
      ]
    }
  ]
}
```

| Field | Values |
|---|---|
| `proficiency_level` | `Beginner`, `Intermediate`, `Advanced` (no `Expert` questions) |
| `options[].type` | `correct`, `near_miss`, `misconception`, `plausible_wrong_1`, `plausible_wrong_2`, `plausible_wrong_3` |
| `options[].explanation` | Why the option is right or wrong. Useful for feedback after grading. |

**Current contents:** 150 skills, 3,495 questions, all valid:

- curated: 83 skills × 30 questions (10 per level), 2,490 questions
- generated: 67 position skills × 15 questions (5 per level): 19 skills by Gemini, 48 by Claude

Known issue: in about 1,500 curated questions the correct option is noticeably longer than the other options, which makes it easier to guess. The importer reports these as warnings; the generated files have none.

### Matching skills to the bank

Bank entries are matched to skills by their lowercase name. Position skills are generated by Gemini, so to keep the names aligned, `PositionSkillService` passes the names of all skills with active bank questions to `generate_perfect_profile` as **preferred skill names**; Gemini uses a preferred name exactly whenever a skill means the same thing (it doesn't add a skill just because it is listed). Skills still without questions are reported as not assessable and skipped by the assessment.

---

## API

Endpoints, session header, error codes and response fields are documented in [api.md](api.md#skill-assessments). Schemas: `backend/app/schemas/assessment.py`. Responses are built field by field in `assessment_service.py`; option ids are positions 1–6 in the shuffled order.

---

## Frontend (`my_frontend`)

| Piece | File | Role |
|---|---|---|
| Types / API | `src/types/assessment.ts`, `src/services/assessmentService.ts` | Mirror the backend schemas; all calls, including the HR "start on behalf" (assign + start) |
| Employee portal | `src/layouts/EmployeeLayout.tsx`, `src/pages/MyAssessmentsPage.tsx` | Assigned / in-progress test, skills the next test covers, history |
| HR | `src/components/assessment/EmployeeAssessmentsCard.tsx` (on `EmployeeDetailsPage` and the sidebar's **Assessments** page, `/skill-assessments/:id`) | **Start Test** (runs it now on HR's screen), **Assign Test** (the employee starts it from their account), Cancel, history; "Verified" badges on tested skills |
| Instructions | `src/pages/AssessmentInstructionsPage.tsx` (`/assessments/start[?employee=<id>]`) | Skills in the test, time and violation limits from the server; starts the test and enters fullscreen |
| Test | `src/pages/AssessmentPage.tsx` | Opens the session, resumes after refresh, saves each answer, heartbeat every 20 s, per-question timer capped by the server deadline, "open on another device" screen with retry countdown |
| Result | `src/pages/AssessmentResultPage.tsx` | Per skill: level before → assessed, required, correct / 5, profile change |
| Hooks | `src/hooks/assessment/useAssessmentTimer.ts`, `useAssessmentSecurity.ts` | Deadline countdown; tab / blur / fullscreen violations and copy blocking |

---

## Database

Tables `skill_questions`, `skill_question_options`, `assessments`, `assessment_skills`, `assessment_questions` and the `employee_skills` verification columns are described in [database.md](database.md#question-bank-tables).

---

## Questions for New Skills

When HR adds a position or a skill, the app writes the missing questions itself (`backend/app/services/question_writer_service.py`). A background thread of the API looks every 15 seconds for skills that a position requires but that have too few active questions, and handles one skill at a time:

1. Gemini writes up to 5 questions per level in the bank format (`app/ai/question_generator.py`).
2. Gemini answers them **without seeing the key**. A question it answers differently, or finds more than one right answer for, is dropped.
3. A stronger Gemini model (`TRANSLATION_MODEL`) translates the rest into Arabic (not for a skill that tests English). A translation with a changed number, two equal options, Persian letters or a much longer right answer is dropped.
4. Gemini answers the Arabic version too, again without the key.
5. The questions are saved as **new**: `source = "ai:new"` and inactive, so no test uses them.

HR checks them on the **Skills** page, with the right answer marked, deletes bad ones and approves the rest (`source = "ai:approved"`, active). The sources differ from the importer's, so importing the bank never switches them off.

The same thread translates new position titles, departments and skill names. It never replaces an existing translation.

| Status (`question_jobs`) | Meaning |
|---|---|
| `waiting` | Next in line. With reason `quota`, Gemini's limit was reached: tried again every hour, keeping finished questions. `busy`: Gemini is overloaded or can't be reached, tried again every 10 minutes. `no_key`: no `GEMINI_API_KEY` |
| `writing` | Being written; after a restart it starts again where it was |
| `ready` | Waiting for HR's approval |
| `failed` | `error` (three attempts, 10 minutes apart) or `too_few` good questions. HR can try again |
| `skipped` | `too_broad`: on the list `SKIPPED_SKILLS`. HR can ask for the questions anyway |

The checks catch many mistakes, not all, because the same AI writes and checks. HR's approval is the last check. Only skill names, job titles, departments and the questions are sent to Gemini, never employee data. Set `QUESTION_WRITER_ENABLED=false` to turn the thread off.

## Generated Questions

For filling the bank files that ship with the app, a developer can also generate questions with a script:

```bash
# from backend/
python -m app.scripts.generate_question_bank --dry-run   # list target skills
python -m app.scripts.generate_question_bank             # generate (resumable)
```

- Targets skills required by a position that no file under `app/data/question_bank/` covers, minus a skip list of vague skills (`SKIPPED_SKILLS` in `question_writer_service.py`).
- Writes 5 questions per level (`--per-level`) to `app/data/question_bank/generated/position_skills.jsonl`, in the same format as the curated bank, with lowercase skill names.
- Every question is validated by `app/schemas/question_bank.py` (exactly 6 options, one of each type, unique texts). Invalid ones are regenerated; rejections are logged to `position_skills.rejections.log`.
- If the Gemini quota is reached the script stops with exit code 2. Run it again later to continue from `position_skills.progress.json`.

## Importing the Question Bank

`python -m app.scripts.import_question_bank` (`app/services/question_bank_import_service.py`) loads every bank file into `skill_questions` and `skill_question_options`:

- Each question is validated with `app/schemas/question_bank.py`; invalid ones are skipped and reported (`--strict` aborts instead).
- Skills are matched by their lowercase name and created when missing. `app/data/question_bank/skill_name_map.json` (optional, `{"bank name": "existing skill"}`) merges two names for the same skill.
- `source` is `curated` for files in `app/data/question_bank/` and `generated:<model>` for `generated/<model>_*.jsonl`.
- Questions are immutable and identified by `content_hash` (skill, level, question, options and explanations). Editing a question creates a new row and deactivates the old one; a question removed from a file is deactivated. Deactivation only looks at the sources of the files being imported.
- The report lists skills that are not assessable (fewer than 1 Beginner / 2 Intermediate / 2 Advanced questions) and questions whose correct option is much longer than the rest (a warning only).

## CV Skill Test Endpoint

`POST /assessment/employee/{employee_id}/assess` (`backend/app/api/endpoints/assessment.py`) is a separate, still-used feature: it compares the employee's current (CV) skills with a position and returns an Ollama-generated report. It is kept as is and is unrelated to the new `/assessments` endpoints.

---

## Code Map

| Concern | File |
|---|---|
| Which skills to test | `backend/app/services/assessment_target_service.py` |
| Picking questions, starting | `backend/app/services/assessment_generation_service.py` |
| Scoring table | `backend/app/services/assessment_scoring_service.py` |
| Grading and profile update | `backend/app/services/assessment_grading_service.py` |
| Sessions, answers, violations, submit, HR assign | `backend/app/services/assessment_service.py` |
| Endpoints | `backend/app/api/endpoints/assessments.py`, `employee_assessments.py`, `question_bank.py` |
| Settings | `backend/app/core/config.py` (`ASSESSMENT_*`, see [setup.md](setup.md)) |
| Tests | `backend/tests/test_assessment_*.py`, `test_question_bank_*.py` |

## Limitations and Future Work

- **Retake cooldown** (e.g. 30 days per skill) is postponed; employees can retake a test as soon as the previous one is finished. Unseen questions are preferred, so retakes get different questions until the pool runs out.
- **Proctoring is a deterrent:** tab switches, fullscreen exits and copy attempts are reported by the browser, so a modified client can skip them.
- **Answer-length bias** in the curated bank (see Question Bank).
- Vague position skills (e.g. "troubleshooting", "team leadership") have no questions and are skipped, unless HR asks for them on the Skills page.
