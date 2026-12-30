# Backend Documentation

This document covers the complete backend implementation of the AI-Based HR Assisting App.

See also: [API Reference](api.md) | [Database](database.md) | [AI Analysis](ai-analysis.md)

---

## Directory Structure

```
backend/
├── .env                         # Environment variables (not committed)
├── alembic.ini                  # Alembic migration configuration
├── requirements.txt             # Python dependencies (pinned, only what the app uses)
├── generate_hash_pass.py        # Utility: generate a bcrypt password hash
├── test_skill_alias_system.py   # Test: skill alias matching
├── test_skill_comparison.py     # Test: skill comparison service
├── pytest.ini                   # pytest config (run `pytest` from backend/)
├── tests/                       # pytest suite: assessments, question bank, skills (separate test DB)
├── alembic/
│   ├── env.py                   # Alembic environment configuration
│   └── versions/                # Migration files
└── app/
    ├── main.py                  # FastAPI application entry point
    ├── dependencies.py          # Database session dependency
    ├── auth/                    # Authentication module
    │   ├── router.py
    │   ├── service.py
    │   ├── crud.py
    │   ├── schemas.py
    │   └── dependencies.py
    ├── core/                    # Application core
    │   ├── config.py            # Environment variable loading
    │   ├── security.py          # JWT and password utilities
    │   ├── exceptions.py        # Custom exception classes
    │   ├── exception_handlers.py# FastAPI exception handlers
    │   └── paths.py             # Path helpers
    ├── db/
    │   └── database.py          # SQLAlchemy engine and session
    ├── models/                  # SQLAlchemy ORM models
    │   ├── __init__.py          # Imports all models for Alembic
    │   ├── user.py
    │   ├── role.py
    │   ├── employee.py
    │   ├── department.py
    │   ├── position.py
    │   ├── skill.py
    │   ├── skill_alias.py
    │   ├── employee_skill.py
    │   ├── position_skill.py
    │   ├── education.py
    │   ├── certification.py
    │   ├── assessment_enums.py  # Assessment status, option types, profile actions, ...
    │   ├── skill_question.py    # SkillQuestion, SkillQuestionOption (question bank)
    │   ├── assessment.py        # One attempt (assignment, session lock, config snapshot)
    │   ├── assessment_skill.py  # Tested skill + grading result
    │   ├── assessment_question.py  # Served question + answer
    │   ├── course.py
    │   ├── course_skill.py
    │   ├── recommendation.py
    │   └── organization_settings.py  # Single row: company name, industry, applied template
    ├── schemas/                 # Pydantic request/response schemas
    │   ├── employee.py
    │   ├── department.py
    │   ├── position.py
    │   ├── skill.py
    │   ├── skill_alias.py
    │   ├── employee_skill.py
    │   ├── position_skill.py
    │   ├── assessment.py        # Assessment requests/responses (never contain answers)
    │   ├── question_bank.py     # Question bank format and validation (SkillQuestionBank)
    │   ├── organization.py
    │   └── template.py          # Industry template format + cross-file checks
    ├── utils/
    │   └── skill_names.py       # normalize_skill_name (lowercase, single spaces)
    ├── data/
    │   ├── question_bank/
    │   │   ├── output_question_bank.jsonl  # curated: 83 skills × 30 questions
    │   │   └── generated/                  # generated: 67 skills × 15 questions
    │   └── templates/           # Industry templates, one folder per key (see templates.md)
    ├── crud/                    # Database CRUD operations
    │   ├── employee.py
    │   ├── department.py
    │   ├── position.py
    │   ├── skill.py
    │   ├── skill_alias.py
    │   ├── employee_skill.py
    │   ├── position_skill.py
    │   ├── assessment.py        # Assessment loaders (owner-scoped, FOR UPDATE), served questions
    │   ├── question_bank.py     # Question counts and pools per skill / level
    │   ├── organization.py      # Get / save the single settings row
    │   └── helpers.py
    ├── api/
    │   └── endpoints/
    │       ├── employees.py
    │       ├── departments.py
    │       ├── positions.py
    │       ├── skills.py
    │       ├── skill_aliases.py
    │       ├── employee_skill.py
    │       ├── position_skill.py
    │       ├── me.py
    │       ├── resume.py
    │       ├── assessment.py    # CV skill test (Ollama, uses root ai/)
    │       ├── assessments.py   # Skill tests (employee / owner or HR)
    │       ├── employee_assessments.py  # HR: assign, cancel, start on behalf, history
    │       ├── question_bank.py # HR: question coverage
    │       └── organization.py  # Company settings (read: any user, update: HR)
    ├── services/                # Business logic
    │   ├── esco_skills_extractor.py
    │   ├── position_skill_service.py
    │   ├── skill_comparison_service.py
    │   ├── course_recommendation_service.py
    │   ├── gap_analysis_service.py
    │   ├── critical_skill_service.py  # Alerts for missing critical skills, separate from the score
    │   ├── report_pdf_service.py   # The saved gap analysis as a PDF (fpdf2, fonts in app/data/fonts)
    │   ├── resume_privacy.py       # Finds and hides personal details in a resume
    │   ├── resume_service.py
    │   ├── pdf_extractor.py
    │   ├── assessment_target_service.py      # Which skills to test
    │   ├── assessment_generation_service.py  # Picks questions, starts tests
    │   ├── assessment_scoring_service.py     # Scoring table
    │   ├── assessment_grading_service.py     # Grading + profile update
    │   ├── assessment_service.py             # Sessions, answers, submit, HR assign
    │   ├── question_bank_import_service.py   # Imports the JSONL bank
    │   ├── template_service.py               # Loads and applies industry templates
    │   └── old/                 # Superseded services (still imported by assessment.py)
    ├── ai/                      # Gemini AI modules
    │   ├── perfect_profile.py
    │   ├── course_recommender.py
    │   ├── gap_analysis_ai.py
    │   ├── resume_parser.py
    │   └── question_generator.py # Gemini question generation
    └── scripts/
        ├── seed_skill_aliases.py
        ├── seed_roles.py
        ├── import_question_bank.py
        ├── generate_question_bank.py
        ├── apply_template.py    # Applies an industry template (see templates.md)
        ├── init_client.py       # Roles, organization settings, first HR user (first install, see deployment.md)
        └── seed_assessment_demo.py
```

---

## app/main.py

The entry point for the FastAPI application.

**Application creation:**
```python
app = FastAPI(
    title="AI-Based HR Assisting App",
    description="REST API for the AI-powered HR assistant.",
    version="1.0.0",
)
```

**Middleware:**
- CORS allows only the origins listed in `CORS_ORIGINS` (`core/config.py`); the default is the local Vite dev server.

**Router registration:**

| Router | Prefix | Tag |
|---|---|---|
| `auth_router` | `/auth` | Authentication |
| `organization_router` | `/organization` | Organization |
| `me_router` | `/me` | Me |
| `employee_router` | `/employees` | Employees |
| `department_router` | `/departments` | Departments |
| `position_router` | `/positions` | Positions |
| `skill_router` | `/skills` | Skills |
| `skill_alias_router` | `/skill-aliases` | Skill Aliases |
| `employee_skill_router` | `/employees/{employee_id}/skills` | Employee Skills |
| `position_skill_router` | `/positionSkills` | Position Skills |
| `resume_router` | `/resume` | Resume Import |
| `assessment_router` | `/assessment` | Assessment (CV skill test) |
| `assessments_router` | `/assessments` | Skill Assessments |
| `employee_assessments_router` | `/employees/{employee_id}/assessments` | Skill Assessments (HR) |
| `question_bank_router` | `/question-bank` | Question Bank |

**Health check:**
- `GET /` returns `{"message": "Welcome to the AI HR Assistant API"}`.

---

## app/core/config.py

Loads environment variables using `python-dotenv`:

- `DATABASE_URL` — PostgreSQL connection string.
- `SECRET_KEY` — JWT signing secret.
- `ALGORITHM` — JWT algorithm (e.g., `"HS256"`).
- `ACCESS_TOKEN_EXPIRE_MINUTES` — Defaults to `60`.
- `GEMINI_API_KEY` — Google Gemini API key.

---

## app/core/security.py

Provides cryptography utilities:

- **`hash_password(password)`** — Returns a bcrypt hash using `passlib`.
- **`verify_password(plain_password, hashed_password)`** — Verifies a bcrypt hash.
- **`create_access_token(user_id, role)`** — Creates a JWT with `sub` (user ID), `role`, and `exp` claims.
- **`decode_access_token(token)`** — Decodes and validates a JWT. Returns `TokenPayload(user_id, role)`. Raises `JWTError` on invalid/expired tokens.

---

## app/dependencies.py

Provides the database session dependency:

```python
def get_db() -> Generator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

Used via `Depends(get_db)` in every route that requires database access.

---

## app/auth/

### router.py

- `POST /auth/refresh`, `POST /auth/change-password` — For logged-in users.
- `POST /auth/account-link/check`, `POST /auth/account-link/accept` — Public; the one-time token from HR is the proof.
- `POST /auth/login` — Returns a JWT access token.

### service.py

- **`_password_is_correct`** — Checks a password and locks the account for a while after too many wrong ones.
- **`refresh`**, **`change_password`**, **`set_password`** — A new password ends the sessions opened before it (`users.password_changed_at`).
- **`login(db, login_data)`** — Looks up user by `login` (can be email or username), verifies the password, updates `last_login`, and returns a `TokenResponse`.

### links.py

One-time invite and reset links: `create_link` (HR), `describe_link`, `accept_link`. Only the token's SHA-256 is stored (`account_links`).

### dependencies.py

- **`get_current_user(payload, db)`** — Extracts and validates the Bearer JWT. Returns the `User` model or raises HTTP 401.
- **`get_current_hr(current_user)`** — Requires `user.role.name == "HR"`. Raises HTTP 403 otherwise.
- **`get_current_employee(current_user)`** — Requires `user.role.name == "Employee"` and `user.employee_id is not None`.

---

## app/models/

### Employee (`employees` table)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | Auto-increment |
| `employee_number` | String(20) | Unique, format EMP0001 |
| `first_name` | String(100) | Required |
| `last_name` | String(100) | Required |
| `email` | String(100) | Unique, required |
| `phone` | String(20) | Optional, unique |
| `gender` | String(20) | Optional |
| `years_experience` | Integer | Optional |
| `department_id` | FK departments.id | Optional |
| `position_id` | FK positions.id | Required |
| `notes` | Text | Optional |
| `created_at` | DateTime | Auto |
| `updated_at` | DateTime | Auto, onupdate |

Relationships: `department`, `position`, `user` (one-to-one), `employee_skills`, `education`, `certifications`, `assessments`, `recommendations`.

Property `role` — returns `user.role` if the user account exists.

### Position (`positions` table)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `title` | String(100) | Required |
| `department_id` | FK departments.id | Optional |
| `description` | Text | Optional |
| `level` | String(50) | Optional (e.g., Senior, Junior) |
| `salary_grade` | String(50) | Optional |
| `created_at` | DateTime | Auto |
| `updated_at` | DateTime | Auto |

Relationships: `department`, `employees`, `position_skills`.

### Skill (`skills` table)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `name` | String(100) | Unique |
| `created_at` | DateTime | Auto |
| `updated_at` | DateTime | Auto |

Relationships: `employee_skills`, `position_skills`, `aliases`.

### SkillAlias (`skill_aliases` table)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `skill_id` | FK skills.id CASCADE | |
| `alias` | String(100) | Unique, indexed |
| `created_at` | DateTime | Auto |
| `updated_at` | DateTime | Auto |

### EmployeeSkill (`employee_skills` table)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `employee_id` | FK employees.id CASCADE | |
| `skill_id` | FK skills.id CASCADE | |
| `level` | Enum(SkillLevel) | Beginner/Intermediate/Advanced |
| `verified` | Boolean | Set by a graded assessment; reset by a manual level change |
| `last_assessed_at`, `last_assessment_id` | DateTime(tz), FK assessments SET NULL | Last assessment that set the level |
| `created_at` | DateTime | Auto |
| `updated_at` | DateTime | Auto |

Unique constraint: `(employee_id, skill_id)`.

### PositionSkill (`position_skills` table)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `position_id` | FK positions.id CASCADE | |
| `skill_id` | FK skills.id CASCADE | |
| `required_skill_level` | Enum(SkillLevel) | Required proficiency |
| `is_essential` | Boolean | True = essential, False = optional |
| `is_critical` | Boolean | Alert when the employee lacks it; only for essential skills |
| `short_description` | Text | Optional |
| `created_at` | DateTime | Auto |
| `updated_at` | DateTime | Auto |

Unique constraint: `(position_id, skill_id)`.

### SkillLevel Enum

Defined in `app/models/employee_skill.py`:
```python
class SkillLevel(str, enum.Enum):
    BEGINNER = "Beginner"
    INTERMEDIATE = "Intermediate"
    ADVANCED = "Advanced"
```

The assessment tables (`skill_questions`, `skill_question_options`, `assessments`, `assessment_skills`, `assessment_questions`) are described in [database.md](database.md#question-bank-tables).

---

## app/schemas/

### employee.py

- **`EmployeeBase`** — Common fields: first_name, last_name, email, phone, gender, years_experience, department_id, position_id, notes.
- **`EmployeeCreate`** — Inherits `EmployeeBase`. No additional fields.
- **`EmployeeUpdate`** — All fields optional (partial updates).
- **`EmployeeResponse`** — Full response including `id`, `employee_number`, timestamps, nested `department`, `position`, `role`, `employee_skills`, `education`, `certifications`.

### position_skill.py

- **`PositionSkillCreate`** — `skill_id`, `required_skill_level`, `is_essential`, `short_description`.
- **`PositionSkillUpdate`** — All optional.
- **`PositionSkillResponse`** — Includes `id`, `position_id`, timestamps, nested `skill`.

### auth/schemas.py

- **`AccountLinkCreated`**, **`AccountLinkInfo`**, **`AccountLinkAccept`**, **`ChangePasswordRequest`** — Links and passwords.
- **`LoginRequest`** — `login` (email or username), `password`.
- **`TokenResponse`** — `access_token`, `token_type`.
- **`TokenPayload`** — `user_id`, `role`, `issued_at`, `logged_in_at` (internal, not exposed to clients).

---

## app/services/

### EscoService (`esco_skills_extractor.py`)

Communicates with the ESCO REST API.

**Key methods:**
- `search_occupation(occupation_name)` — Calls `GET /search?text=...&type=occupation&limit=1` and returns the top result. Cached in `occupation_cache`.
- `get_occupation(occupation_uri)` — Calls `GET /resource/occupation?uri=...` for detailed occupation data.
- `get_skills(occupation_uri)` — Extracts `hasEssentialSkill` and `hasOptionalSkill` from occupation details. Cached in `skills_cache`. Returns `{"essential": [...], "optional": [...]}`.
- `get_role_skills(occupation_name)` — Complete pipeline: search → get skills. Returns `{"occupation": ..., "uri": ..., "skills": {essential, optional}}`.
- `clear_cache()` — Clears in-memory caches.

### PositionSkillService (`position_skill_service.py`)

Orchestrates the full pipeline for generating required position skills.

**`generate_position_skills(db, position_id)`:**
1. Load position from database.
2. Return existing `PositionSkill` records immediately if they exist (cache-first).
3. Fetch ESCO skills via `EscoService.get_role_skills(position.title)`.
4. Send ESCO skills to `generate_perfect_profile()` (Gemini AI), with the names of skills that have question-bank questions as preferred names.
5. For each skill in the `PerfectProfile`: find or create a `Skill` record, create a `PositionSkill` record.
6. Commit to database.

Raises `ValueError` if position is not found, ESCO fails, Gemini fails, or no skills are produced.

### SkillComparisonService (`skill_comparison_service.py`)

Deterministic skill comparison with no external API calls.

**`compare_employee_to_position(db, employee_id)`:**
- Loads employee's skills and the position's required skills.
- Builds a lowercase name map of employee skills.
- For each required skill: checks if employee has it (case-insensitive), compares `SkillLevel` rank.
- Returns a dict with four lists: `matched`, `needs_improvement`, `unmatched`, `additional_skills`.

Each item in the lists is a dict: `{skill, employee_level, required_level, priority}`.

**Proficiency rank:**
```python
LEVEL_RANK = {"Beginner": 1, "Intermediate": 2, "Advanced": 3}
```
A skill is `matched` if `employee_rank >= required_rank`, `needs_improvement` if employee has the skill but at a lower level.

### SkillGapService (`gap_analysis_service.py`)

Orchestrates the two-phase gap analysis:

**`generate_employee_gap_analysis(db, employee_id, api_key)`:**
1. Load employee.
2. Get job title from `employee.position.title`.
3. **Phase C:** Call `SkillComparisonService.compare_employee_to_position()`.
4. **Phase D:** Call `generate_gap_report(job_title, skill_diff, api_key)` (Gemini AI).
5. Return combined dict: `{employee_id, job_title, skill_diff, gap_analysis}`.

### ResumeService (`resume_service.py`)

Handles PDF/DOCX resume import.

**`extract_candidate(file_path, contact, also_hide)`:**
- Reads API key from environment.
- `text_for_ai()` reads the file (Arabic resumes raise `ArabicResumeError`) and hides the personal details (`resume_privacy.py`).
- Calls `parse_resume(raw_text, api_key)` (Gemini AI) with that text.
- Returns the candidate dict, joined with the contact details HR confirmed.

**`create_employee_from_resume(db, candidate)`:**
1. Find or create a `Position` record from `candidate["position"]`.
2. Create `Employee` record with a temporary number, then update to `EMP{id:04d}`.
3. For each skill: find or create `Skill`, create `EmployeeSkill`.
4. Create `Education` records.
5. Create `Certification` records.
6. Commit to database.
7. If the position was newly created, trigger `PositionSkillService.generate_position_skills()`.

---

## app/ai/

### perfect_profile.py

**`generate_perfect_profile(job_title, esco_skills, api_key, model_name, preferred_skill_names)`:**

Uses Gemini with a structured system instruction that:
1. Filters generic ESCO noise ("use internet", "work in teams").
2. Normalizes skill names to industry standards ("NodeJS" → "Node.js").
3. Infers required proficiency levels based on seniority markers in the job title.
4. Adds missing industry-standard skills not covered by ESCO.
5. Uses a name from `preferred_skill_names` (skills the assessment question bank covers) exactly when a skill means the same thing.

Output: `PerfectProfile {position: str, skills: [TargetSkill, ...]}`

Each `TargetSkill`: `{name: str, target_proficiency: Literal["Beginner","Intermediate","Advanced"], priority: Literal["Essential","Optional"]}`.

Note: levels are `Beginner/Intermediate/Advanced` everywhere (`Expert` was removed).

### gap_analysis_ai.py

**`generate_gap_report(job_title, skill_diff, api_key)`:**

Using `GapAnalysisReport` Pydantic schema as the forced response schema, Gemini produces:

- (`readiness_score` and `readiness_status` are added afterwards by `services/readiness.py`.)
- `managerial_summary` — 2–3 sentence executive summary.
- `upskill_pathways` — List of `UpskillRecommendation` objects, each with `skill`, `gap_type`, `priority`, `tactical_steps` (3 items), `estimated_timeline`, `suggested_resources`.
- `bonus_skills_analysis` — Analysis of the employee's additional skills.
- `core_strengths` — 2–3 bullet points on the employee's strongest matching skills.

### resume_parser.py

**`parse_resume(raw_text, api_key, model_name)`:**

Extracts and normalizes candidate information from the resume text without personal details. Uses `CandidateProfile` as the forced response schema:

- `position` — Current or target job title.
- `years_experience` — Calculated total.
- `education` — List of strings.
- `certifications` — List of strings.
- `skills` — List of `{name, proficiency}` objects.

---

## app/core/exception_handlers.py

Registers custom FastAPI exception handlers for domain-specific exceptions:

| Exception | HTTP Status |
|---|---|
| `EmployeeNotFoundError` | 404 |
| `SkillNotFoundError` | 404 |
| `EmployeeSkillAlreadyExistsError` | 400 |
| `EmployeeSkillNotFoundError` | 404 |
| `PositionNotFoundError` | 404 |
| `PositionSkillNotFoundError` | 404 |
| `PositionSkillAlreadyExistsError` | 400 |

All return `{"detail": str(exc)}` JSON body.

---

## Backend Request Lifecycle

```
HTTP Request arrives at uvicorn
     │
     ▼
FastAPI middleware (CORS)
     │
     ▼
FastAPI Router matches path + method
     │
     ▼
Dependency Injection resolves:
  - get_db() → database session
  - get_current_hr() → validates JWT, checks role
     │
     ▼
Pydantic schema validates request body
     │
     ▼
Route handler function executes
  Calls CRUD function or Service
     │
     ▼
SQLAlchemy executes queries against PostgreSQL
     │
     ▼
Pydantic response_model serializes ORM objects
     │
     ▼
HTTP Response returned
```

**Real example (create employee skill):**

```
POST /employees/5/skills {skill_id: 3, level: "Intermediate"}
     │
     ▼
FastAPI router: employee_skill.py
  add_employee_skill_endpoint(employee_id=5, employee_skill=...)
     │
     ▼
Dependencies: get_db(), get_current_hr()
     │
     ▼
Pydantic: EmployeeSkillCreate validates skill_id, level
     │
     ▼
crud.add_skill_to_employee(db, employee_id=5, employee_skill)
  Check employee exists
  Check skill exists
  Check no duplicate (employee_id, skill_id)
  db.add(EmployeeSkill(...))
  db.commit()
  db.refresh()
     │
     ▼
EmployeeSkillResponse serialized
     │
     ▼
201 JSON response
```

---

## Important Notes

- `assessment.py` imports `backend.app.services.old.assessment_service` and `resume.py` imports `backend.app.auth.dependencies`. These `backend.`-prefixed imports only work because `app/core/paths.py` adds the project root to `sys.path` (it also prints that path on startup). Prefer `app.` imports.
- The assessment feature (question bank → sessions → grading) is being built; see [assessment.md](assessment.md).
- `requirements.txt` pins only the packages the app uses. The backend Docker image installs the same file (see deployment.md).
- The SQLAlchemy engine in `database.py` reads `DB_ECHO`, `DB_POOL_SIZE` and `DB_MAX_OVERFLOW` from the environment; SQL logging is off by default.
