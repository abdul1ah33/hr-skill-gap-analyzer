# Port Training Institute — Skill Extraction Task List

Turns the institute's translated job descriptions (184 jobs, 16 departments) into a skill map that you review before it becomes the real port template. The working files live in `institutions/translation/skills/` and are not committed.

Legend: ✅ done · ⏸️ deferred · 🧑 needs you (a decision or review, not code) · ⬜ to do

---

## Step 0 — Setup
- ✅ Translate all 184 jobs into `jobs_en.json` and build the English PDF
- ✅ Keep `institutions/` (client documents) out of git
- ✅ Keep `datasets/` (downloaded ESCO and O*NET files) out of git
- ✅ Write this task list

## Step 1 — Group duplicate jobs
- ✅ Script that groups jobs with the same or near-identical duties (`group_jobs.py`)
- ✅ Check the groups by hand and save them as `groups.json`: 26 families covering 83 jobs (e.g. 11 administrative secretaries, 15 lecturers and simulator instructors); 101 jobs stand alone

**Done when:** every job belongs to exactly one group, and each group has one set of duties to extract from.

## Step 2 — Extract skills per group
- ✅ Dean's Office
- ✅ Material Affairs and Logistics
- ✅ Education and Training
- ✅ Planning and Quality
- ✅ Human Resources
- ✅ Financial Affairs
- ✅ Information Systems Section
- ✅ Business Development
- ✅ Security Affairs
- ✅ Legal Affairs
- ✅ Scientific Research
- ✅ International Cooperation and Agreements
- ✅ Crane Equipment Section
- ✅ Public Relations
- ✅ Student Career Development Unit
- ✅ Port Said Training Section

Each skill records the job, page and duty it came from (`batches/*.json`).

**Done when:** every group has 4–8 assessable skills, and each skill links back to its source duty. Most positions land at 4–9; craft and service jobs get 1–3 because their source duties are thin (open question in the report).

## Step 3 — Shared skills from the requirements
- ✅ Map the common requirements (English, computer and internet skills, dealing with clients, planning) to a small set of shared skills: English language, office software, customer service, planning and organising, decision making, time management
- ✅ Set each job's level for these from the wording ("full proficiency" / "proficiency" / "working knowledge")
- ✅ Keep traits (accuracy, good appearance, teamwork, etc.) as notes, not skills

## Step 4 — Match against ESCO
- ✅ Matching script against the local ESCO v1.2.1 CSVs in `datasets/` (preferred and alternative labels), so no API calls (`match_esco.py`, `esco_lookup.py`)
- ✅ Pick a match per skill (`esco_choices.json`): 89 **ESCO** (store `esco_uri`), 50 **close** (nearest ESCO kept for reference), 36 **custom**
- ✅ Merge skills that end up as the same thing; aliases checked for clashes

## Step 5 — Levels and essential flags
- ✅ Suggest `required_level` from grade and wording (core/supporting × grade band; rules in the review report)
- ✅ `is_essential: false` for skills only listed as "preferred"

## Step 6 — Output for review
- ✅ `skills_draft.json`: skills with name, description, ESCO match or custom, aliases, positions that use them
- ✅ `positions_draft.json`: 184 positions with department, grade, level, skills, levels, essential flags and source duties
- ✅ Review report `skills_review.md`: numbers, level rules, open questions, custom skills, close and exact ESCO matches, every position's skills

## Step 6b — Global-standard skills
The app measures employees against global and institutional standards at the same time, so each position also gets the important skills its international occupation profile expects but the document doesn't mention.
- ✅ Link every position to its closest ESCO occupation (`occupations.json`; ESCO follows ISCO-08). Two jobs have no fitting occupation (Discipline Supervisor, Head of Permits Unit)
- ✅ Pick the most important essential skills of each occupation that the position doesn't already have and that a multiple-choice test can assess (`global_skills.json`), plus a custom *STCW convention and IMO model courses* skill for maritime teaching
- ✅ Top each position up towards 10 skills (4 global skills for small jobs, down to 1 for jobs that already have 9 or more), all essential, so they count in the main gap score
- ✅ Rebuild drafts and report: 422 skills (175 institutional + 247 global), 1754 links, average 9.5 per position (6.8 institutional + 2.7 global); global skills are marked † and listed with their ESCO occupation
- ✅ 🧑 You review the drafts

**Note:** 134 of the 247 global skills are used by only one position. Each still needs questions, so this is the biggest part of the question-writing work in Step 7.

## Step 7 — Later (after your review)
- ✅ Build the real template and run the validator: kept out of git in `institutions/template/port_institute/` (`build_template.py`), applied to the local `ai_hr_port` database with 184 made-up employees (`add_mock_employees.py`); the mock `port` template stays in the repo
- ✅ Reuse the main bank: 29 skills that already have questions there (customer service, procurement, payroll, Excel, risk management…) take the bank's name, keep ours as an alias, and get no new questions (`bank_matches.json`)
- ✅ Questions for the other 393 skills: 1,965 questions, 5 per skill (1 Beginner, 2 Intermediate, 2 Advanced, the coverage-gate minimum, as in the mock port template), six options each in the main bank's format (`questions/*.json` → `build_questions.py` → `question_bank/port_institute.jsonl`). Every question passes the platform's schema and answer-length rule; no duplicates
- ✅ Global skills for the two positions with no ESCO occupation, researched by hand (`global_skills.json` overrides): Discipline Supervisor gets student safety, conflict management, first aid and incident records; Head of Permits Unit gets a custom *ISPS Code port facility security* skill, visitor identification, security regulations and data protection
- ✅ Bring every new skill to 15 questions (5 Beginner, 5 Intermediate, 5 Advanced, as in the main bank), with options of equal length so the answer can't be guessed from its length: every option within 25% of the question's average, and the correct option the longest in at most 4 of a skill's 15 questions (`build_questions.py` checks both). The original 5 per skill are rewritten with full explanations and plausible distractors. Done: all 398 skills, 5,970 questions, build passes with no errors
- ✅ Remove answer-pattern cues found after the first pass: in 1,388 questions the correct option was the only list of several items, so at least one wrong option in each became a list too, and 2,884 generic explanations ("That isn't the reason.", "Unsafe.") were rewritten to say why that option is wrong. `todo_q.py` lists any that come back; 2,548 of the 5,970 questions changed
- ✅ CSV export of all the institute's skills and questions for an outside reviewer (`export_csv.py`, one row per question with empty reviewer columns; it reads the template files, since the questions only reach the database when the template is applied; re-run it once all batches are done)
- ✅ 🧑 Review the questions, mainly the institute-specific skills (PHP training-hours system, customs-zone permits, seafarer certificate endorsement), which are written as general good practice because the document gives no detail on local procedure
- ⏸️ 🧑 The institute signs off; until then the template stays `reviewed: false`

## Later / optional (not now)
- ⏸️ Show the gap against the job description and the gap against the global standard separately. The essential global skills already count in the main gap score; this would add a split view, and needs each position skill to carry its source (institutional or global) in the template
- ⏸️ Institute sign-off: once the institute approves the skills and questions, set the template to `reviewed: true`

---

## Notes
- **Rebuild:** `python build_drafts.py` (validates every skill, source reference and ESCO label, then writes both drafts), then `python build_report.py`.
- **Datasets:** ESCO v1.2.1 (English CSVs) is used offline for matching in Step 4. O*NET (essential, transferable and software skills with importance/level scores) is US-based and doesn't map 1:1 to these jobs; it may help later as a sanity check on levels for generic skills, but nothing depends on it.
- **Open questions** found during extraction are in the review report.
