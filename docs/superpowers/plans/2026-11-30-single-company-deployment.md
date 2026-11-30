# One Server Per Company Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the many-clients-on-one-server deployment with one simple Docker setup per company.

**Architecture:** `docker-compose.yml` runs `postgres`, `api` and `proxy`, configured by one root `.env`. The multi-client scripts are deleted; the existing single-database scripts are run through `api`.

**Tech Stack:** Docker Compose, Caddy 2, PostgreSQL 16, FastAPI, pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-single-company-deployment-design.md`

## Global Constraints

- No changes to app features, the database schema, migrations or `backend/app/data/templates/`.
- No company or tenant columns.
- The one settings file is the root `.env`: `POSTGRES_PASSWORD`, `SECRET_KEY`, `GEMINI_API_KEY`, `SITE_ADDRESS`.
- Do not touch `backend/.env` (local development) or the uncommitted `docs/plans/port_institute_skills_tasks.md` and `demo logins.txt`.
- Work on branch `single-company-deployment`. No `Co-Authored-By` or other attribution lines in commits.
- Run tests from `backend/` with `.venv/Scripts/python -m pytest`.

## Review Focus

- A required setting left empty: Compose stops and names it, instead of starting with a blank `SECRET_KEY`.
- `POSTGRES_PASSWORD` with `@ : / # %`: it goes into a URL, so `.env.example` and the docs say to use letters and digits only.
- A leftover `hr-skill-gap_pgdata` volume from the old demo: login fails because the `hr` user was never created; the docs say how to check, and nobody deletes a volume without asking.
- Setup or update commands run a second time: nothing is duplicated.
- A real domain in `SITE_ADDRESS`: certificates survive restarts (`caddy_data` volume) and port 443 is published.

---

### Task 1: Single-company Docker stack

**Files:**
- Modify: `docker-compose.yml`, `deploy/Caddyfile`, `deploy/compose.env.example`, `backend/Dockerfile` (comments), `my_frontend/Dockerfile` (comments)

**Interfaces:**
- Produces: services `postgres`, `api`, `proxy`; database and user both named `hr`; volumes `pgdata`, `caddy_data`.

- [ ] **Step 1: Rewrite `docker-compose.yml`** (keep `name: hr-skill-gap`)
  - `postgres`: `postgres:16`, `POSTGRES_USER: hr`, `POSTGRES_DB: hr`, `POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?...}`, healthcheck `pg_isready -U hr -d hr`.
  - `api`: builds `backend/Dockerfile` from `.`, waits for healthy postgres. Environment: `DATABASE_URL: postgresql+psycopg://hr:${POSTGRES_PASSWORD}@postgres:5432/hr`, `SECRET_KEY: ${SECRET_KEY:?...}`, `ALGORITHM: HS256`, `ACCESS_TOKEN_EXPIRE_MINUTES: 60`, `GEMINI_API_KEY: ${GEMINI_API_KEY:-}`.
  - `proxy`: builds `my_frontend`, `SITE_ADDRESS: ${SITE_ADDRESS:?...}`, ports `80:80` and `443:443`, mounts the Caddyfile and `caddy_data`, depends on `api`.
  - All three: `restart: unless-stopped`. No `tools` service, no anchors.
- [ ] **Step 2: Rewrite `deploy/Caddyfile`** as one site block `{$SITE_ADDRESS}` with the current `handle_path /api/*` → `api:8000` and frontend `handle` rules; drop `auto_https off` and the snippet.
- [ ] **Step 3: Rewrite `deploy/compose.env.example`** with the four settings, `SITE_ADDRESS=http://localhost`, and comments: letters and digits only for the password; a long random `SECRET_KEY`, different on every server; a bare domain (`hr.example.com`) turns on HTTPS. Remove `HOST_UID`/`HOST_GID`.
- [ ] **Step 4: Update the comments** in both Dockerfiles.
- [ ] **Step 5: Verify**
  - `docker compose --env-file deploy/compose.env.example config --services` → `postgres`, `api`, `proxy` (the example needs non-empty placeholders for the two required secrets).
  - `docker compose --env-file /dev/null config` → fails naming a missing setting.
- [ ] **Step 6: Commit** `refactor: simplified deployment to one company per server`

### Task 2: Remove the multi-client tooling

**Files:**
- Delete: `clients/`, `backend/app/scripts/{provision_client,upgrade_clients,client_env}.py`, `backend/tests/test_provisioning.py`
- Modify: `.gitignore`, `.dockerignore`, `backend/app/core/config.py`, `backend/app/scripts/init_client.py` (docstring), `backend/tests/test_production_settings.py`

- [ ] **Step 1: Write the failing test** in `test_production_settings.py` (and change its docstring to "Production settings: ..."):

```python
def test_pool_defaults_suit_a_single_server():
    assert (DB_POOL_SIZE, DB_MAX_OVERFLOW) == (5, 10)
```

- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_production_settings.py` → the new test FAILS with `(2, 3)`.
- [ ] **Step 3:** In `config.py` set the defaults to `"5"` and `"10"`, and replace the "one backend per client" and pool comments.
- [ ] **Step 4:** Delete the files listed above with `git rm`. Remove the `clients` rules from both ignore files. Reword `init_client.py`'s docstring: first data on a new server, run by hand (see `docs/deployment.md`).
- [ ] **Step 5:** `.venv/Scripts/python -m pytest` → all pass.
- [ ] **Step 6: Commit** `refactor: removed multi-client provisioning scripts`

### Task 3: Documentation

**Files:**
- Modify: `docs/deployment.md` (rewrite), `README.md`, `docs/backend.md`, `docs/templates.md`, `docs/database.md`, `docs/plans/industry_templates_plan.md`

- [ ] **Step 1: Rewrite `docs/deployment.md`:** layout; first install (copy `.env`, the five commands from the spec); update (`git pull`, `docker compose build`, `docker compose run --rm api alembic upgrade head`, same for `import_question_bank`, `docker compose up -d`); backup and restore with `pg_dump -U hr -Fc hr` and `pg_restore -U hr -d hr`, plus backing up `.env`; the password and leftover-volume notes from Review Focus.
- [ ] **Step 2:** Update the project tree and docs table in `README.md`, the scripts list in `docs/backend.md`, and the `provision_client` sentence in `docs/templates.md`. Reword `docs/database.md` line 216 to "Each company has its own server and database".
- [ ] **Step 3:** At the top of `industry_templates_plan.md`, note that its hosting and provisioning sections are replaced by the spec above.
- [ ] **Step 4: Verify:** search for `provision_client|upgrade_clients|client_env|clients/` → matches only in `docs/plans/`, `docs/superpowers/` and the port template's `template.json` description. That description is template data and stays unchanged.
- [ ] **Step 5: Commit** `docs: documented the one-server-per-company deployment`

### Task 4: End-to-end check (needs Docker Desktop running)

- [ ] **Step 1:** Under a separate project name so no existing volume is touched, with a temporary env file outside the repo (`-p hr-check --env-file <temp>`): `up -d --build`, then the four setup commands from the spec.
- [ ] **Step 2:** `POST http://localhost/api/auth/login` (path as in `backend/app/auth/router.py`) with the HR user → 200 with a token.
- [ ] **Step 3:** Run the setup commands again → they succeed and add nothing.
- [ ] **Step 4:** `docker compose -p hr-check down -v` (removes only this check's volumes).

If Docker is not running, skip and report it as not verified.
