# AI-Based HR Assisting App — HR Skill Gap Analyzer

An AI-powered HR system that works out what skills a position needs, compares them against what each employee actually has, and tells HR how to close the gap. It combines the **ESCO** European skills taxonomy with **Google Gemini** to generate position skill profiles, runs a deterministic skill comparison, produces AI gap-analysis reports, and verifies employee skill levels through timed, proctored skill assessments.

---

## Project Overview

HR teams spend a lot of manual effort deciding what a role requires and whether employees meet it. This app automates that:

1. **Generate position requirements** — When HR creates a position, ESCO supplies the occupation's raw skills and Gemini filters them into a "perfect employee profile" (skill + required level + essential/optional).
2. **Capture employee skills** — HR enters skills manually, or uploads a PDF/DOCX resume that Gemini parses into a full employee record (skills, education, certifications).
3. **Compare** — A deterministic service compares employee skills to position requirements and sorts them into *matched*, *needs improvement*, *unmatched* and *additional*.
4. **Report** — The code calculates a readiness score and Gemini writes the upskill pathways, timelines, resources, a managerial summary, and reconciles skills that match semantically under different names.
5. **Verify** — Employees take a timed multiple-choice test on the skills their position requires (5 questions per skill from a 3,495-question bank). The backend grades it, updates their skill levels and marks them verified. HR can run the test for an employee on the HR screen or assign it so the employee takes it from their own account.

**Primary users:** HR managers and analysts, plus employees through a small self-service portal for their skill tests.

---

## Repository Layout

| Folder | Status | What it is |
|---|---|---|
| `backend/` | **Active** | FastAPI + SQLAlchemy + PostgreSQL REST API, ESCO and Gemini integrations |
| `my_frontend/` | **Active — main frontend** | React 19 + TypeScript + Vite + Tailwind v4 + shadcn/ui |
| `frontend/` | Legacy — kept for reference, not maintained | The original React frontend. See [docs/legacy-frontend.md](docs/legacy-frontend.md) |
| `ai/` | Active (CV skill test) | Ollama agents used by `POST /assessment/employee/{id}/assess` |
| `docs/` | — | Project documentation and design notes |

```
hr-skill-gap-analyzer/
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── alembic/                     # Database migrations
│   └── app/
│       ├── main.py                  # FastAPI entry point, router registration
│       ├── auth/                    # Login, one-time account links, JWT, role dependencies
│       ├── core/                    # Config, security, exceptions, paths
│       ├── db/                      # Engine and session
│       ├── models/                  # SQLAlchemy models
│       ├── schemas/                 # Pydantic schemas (incl. assessment + question bank)
│       ├── crud/                    # Database access helpers
│       ├── api/endpoints/           # Route handlers
│       ├── services/                # Business logic (ESCO, comparison, gap analysis, resume, assessments)
│       ├── ai/                      # Gemini modules (perfect profile, gap report, resume parser, question generator)
│       ├── data/question_bank/      # Assessment question bank (JSONL; generated/ for generated questions)
│       └── scripts/                 # Seed, question import/generation, templates, first-time setup
│   ├── Dockerfile                   # Backend image (see docs/deployment.md)
│   └── tests/                       # pytest suite (separate test database)
├── my_frontend/                     # Main frontend (see my_frontend/README.md)
│   └── src/
│       ├── pages/                   # Route pages
│       ├── layouts/                 # AppLayout (HR sidebar + header), EmployeeLayout (employee portal)
│       ├── components/              # ProtectedRoute, FormField, shadcn ui/*
│       ├── services/                # Axios API wrappers, one per resource
│       ├── hooks/assessment/        # Timer and proctoring hooks
│       ├── lib/                     # Auth helpers (role from JWT), assessment labels
│       ├── types/                   # TypeScript types matching backend schemas
│       ├── schemas/                 # Zod form schemas
│       └── contexts/                # ThemeContext (light/dark/system)
├── frontend/                        # Legacy frontend (unused)
├── ai/                              # Ollama agents used by the CV skill test endpoint
├── docker-compose.yml               # Deployment: proxy, postgres, backend; one company per server (docs/deployment.md)
├── deploy/                          # Caddyfile, compose .env example
└── docs/
```

---

## Technology Stack

### Frontend (`my_frontend/`)

| Technology | Purpose |
|---|---|
| React 19 + TypeScript 6 | UI |
| Vite 8 | Dev server and build |
| React Router 7 | Routing |
| Tailwind CSS 4 + shadcn/ui (Base UI) | Styling and UI primitives |
| Axios | HTTP client |
| React Hook Form + Zod 4 | Forms and validation |
| Lucide React | Icons |
| ESLint | Linting |

### Backend

| Technology | Purpose |
|---|---|
| Python 3.10+ / FastAPI / Uvicorn | API server |
| SQLAlchemy 2.0 + Alembic | ORM and migrations |
| PostgreSQL | Database |
| Pydantic 2 | Validation |
| python-jose + passlib (bcrypt) | JWT auth and password hashing |
| google-genai | Gemini client |
| pypdfium2 / python-docx | Resume text extraction |

### AI / External Services

| Service | Purpose |
|---|---|
| Google Gemini (`gemini-3.5-flash-lite`) | Perfect profile generation, gap reports, resume parsing |
| ESCO API (`https://ec.europa.eu/esco/api`) | Occupation search and skill taxonomy |

---

## High-Level Architecture

```
HR user / employee
   │
   ▼
my_frontend (React, Vite)  ── JWT in localStorage ("access_token"), routes by role
   │  services/*.ts → axios (Bearer token)
   ▼
FastAPI backend
   ├── /auth              login, session renewal, passwords, account links
   ├── /me                employee self-service
   ├── /employees         CRUD, counts, /{id}/skill-gap
   ├── /employees/{id}/skills
   ├── /departments       CRUD, counts
   ├── /positions         CRUD, counts, background skill generation
   ├── /positionSkills    position skill CRUD + AI generation
   ├── /skills            CRUD
   ├── /skill-aliases     CRUD
   ├── /resume            resume upload → employee
   ├── /assessments       skill tests: preview, start, session, answers, submit, result
   ├── /employees/{id}/assessments   HR: assign, cancel, start on behalf, history
   ├── /question-bank     HR: question coverage per skill
   └── /assessment        CV skill test (Ollama report; separate feature)
   │
   ├── PostgreSQL (SQLAlchemy)
   ├── ESCO API
   └── Google Gemini
```

Details: [docs/architecture.md](docs/architecture.md).

---

## Quick Start

Prerequisites: Python 3.10+, Node.js 20+, npm 10+, PostgreSQL 14+.

```bash
# 1. Backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env` (it is git-ignored):

```env
DATABASE_URL=postgresql+psycopg://postgres:<password>@localhost:5432/ai_hr_assistant
SECRET_KEY=<long-random-string>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
GEMINI_API_KEY=<your-gemini-api-key>
```

```bash
createdb ai_hr_assistant
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 2. Frontend (new terminal)
cd my_frontend
npm install
npm run dev
```

- Frontend: `http://localhost:5173`
- API: `http://localhost:8000` — Swagger UI at `/docs`

Before logging in, seed the roles, import the question bank and create a first HR user (all from `backend/`):

```bash
python -m app.scripts.seed_roles
python -m app.scripts.import_question_bank
python -m app.scripts.seed_assessment_demo   # optional demo employees with logins
```

Details in [docs/setup.md](docs/setup.md). Backend tests: `cd backend && pytest`.

---

## Documentation Index

| Document | Description |
|---|---|
| [setup.md](docs/setup.md) | Full installation, seeding the first HR user, troubleshooting |
| [architecture.md](docs/architecture.md) | System architecture and request flows |
| [backend.md](docs/backend.md) | Backend structure, routers, services, models |
| [frontend.md](docs/frontend.md) | `my_frontend` pages, routing, services, hooks |
| [assessment.md](docs/assessment.md) | Skill assessment feature: flow, scoring, question bank, code map |
| [soft-skills.md](docs/soft-skills.md) | Soft skills test (part 2 of an assessment): choice of skills, scoring, O*NET levels |
| [todo.md](docs/todo.md) | What comes next: demo site, several companies on one server, backups and monitoring |
| [api.md](docs/api.md) | API endpoint reference |
| [database.md](docs/database.md) | Database schema |
| [ai-analysis.md](docs/ai-analysis.md) | ESCO + Gemini pipelines |
| [skill_alias_system.md](docs/skill_alias_system.md) | Skill alias system |
| [templates.md](docs/templates.md) | Industry templates: format, rules, applying |
| [deployment.md](docs/deployment.md) | Docker deployment, one server per company: install, updates, backups |
| [development.md](docs/development.md) | Conventions, workflow, known tech debt |
| [legacy-frontend.md](docs/legacy-frontend.md) | The old `frontend/` app (reference only) |

Design notes (plain text / images) in `docs/`: `assessment_pipeline.txt`, `phase B.txt`, `frontend flow.txt`, `Creating Employee Flow.txt`, `employee Login flow.txt`, `Routes hierarchy.txt`, `Datatbase design.png/.pdf`.

---

## Project Status

| Feature | Status |
|---|---|
| Employee, department, position CRUD | ✅ Complete |
| Employee skill management | ✅ Complete |
| Position skill management + AI generation (ESCO + Gemini) | ✅ Complete |
| Resume import (PDF/DOCX → employee) | ✅ Complete |
| Deterministic skill comparison | ✅ Complete |
| Gemini gap-analysis report (incl. reconciled skills) | ✅ Complete |
| JWT authentication, login lock, session renewal | ✅ Complete |
| Employee logins and password resets through one-time links from HR | ✅ Complete |
| Dashboard (live counts) and theme settings | ✅ Complete |
| Skill assessments: question bank (3,495 questions), selection, sessions, grading, profile update | ✅ Complete |
| Assessment UI: HR start / assign, test screen with timers and proctoring, per-skill results, verified badges | ✅ Complete |
| Soft skills test after the skill assessment, with its own score in the gap report | ✅ Complete (situations not yet reviewed by experts) |
| Employee self-service portal (skill tests) | ✅ Complete |
| Retake cooldown for assessments | ⏸️ Postponed |
| Skills management page | ⚠️ Placeholder |
| Skill aliases used during comparison | ✅ Complete — direct aliases count as a match; Gemini's `reconciled_skills` covers the remaining semantic matches |

---

## Important Notes

- **`GEMINI_API_KEY` is required** for position skill generation, gap analysis and resume import; those endpoints return 500 without it.
- **ESCO is a live external dependency.** If it is unreachable, automatic position skill generation fails (you can still add position skills manually).
- **`/assessment` (CV skill test) imports `backend.app.services.old.assessment_service`.** It only works because `app/core/paths.py` adds the project root to `sys.path`, and it needs a local Ollama server. It is separate from the new `/assessments` skill tests.
- **CORS allows only `CORS_ORIGINS`** (default: the local Vite dev server). The Docker deployment serves the frontend and API from one address, so it needs no setting there.
