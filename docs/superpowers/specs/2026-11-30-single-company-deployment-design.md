# One server per company (short design)

Date: 2026-11-30. Status: awaiting approval.

## Intent

Each contracted company gets its own server, URL, database and copy of the app, with nothing shared. Only 2–3 companies are expected, so tooling for running many companies on one server is unneeded complexity. The port is the first company.

**Goals:** one fixed Docker setup per server; one settings file; few commands to install and update.
**Non-goals:** changing app features, the database schema or templates.
**Anti-goals:** losing any port data; adding company/tenant columns.

## Approaches

1. **Simple Docker (chosen):** proxy, backend, postgres, the same on every server.
2. **No Docker:** fewer files, but manual installs on every server that drift apart.

## Changes

**Delete**
- `clients/` (holds only `README.md` and `example.env`)
- `backend/app/scripts/provision_client.py`, `upgrade_clients.py`, `client_env.py`
- `backend/tests/test_provisioning.py`

**Edit**
- `docker-compose.yml`: services `postgres`, `api`, `proxy` only; `api` reads the root `.env`.
- `deploy/Caddyfile`: one site, address taken from `SITE_ADDRESS`; publish ports 80 and 443 so a real domain gets HTTPS.
- `deploy/compose.env.example`: the one settings file (database password, `SECRET_KEY`, `GEMINI_API_KEY`, `SITE_ADDRESS`).
- `.gitignore`: drop the `clients/` rules. `.dockerignore`: drop `clients`.
- `backend/app/core/config.py`: database pool defaults back to 5 + 10; update comments.
- Comments in both Dockerfiles and `init_client.py`.
- `docs/deployment.md` (rewrite: install, update, backup), `docs/backend.md`, `docs/templates.md`, `README.md`.
- `docs/plans/industry_templates_plan.md`: a note that its deployment section is replaced by this design.

**Keep unchanged**
- App code, migrations, templates (`backend/app/data/templates/port/`), port institute work.
- `init_client.py`, `apply_template.py`, `import_question_bank.py`, `seed_roles.py`.

## Install and update (builder's call)

No new setup script. The existing commands are run through the `api` service:

```bash
docker compose up -d --build
docker compose run --rm api alembic upgrade head
docker compose run --rm -e HR_PASSWORD api python -m app.scripts.init_client --organization-name "..." --industry port --hr-email ...
docker compose run --rm api python -m app.scripts.import_question_bank
docker compose run --rm api python -m app.scripts.apply_template port
```

Update: `git pull`, `docker compose build`, `alembic upgrade head`, `import_question_bank`, `docker compose up -d`.

## Check

Backend tests pass; no references to the removed scripts remain outside `docs/plans/` and this folder; if Docker is available here, a fresh install of the stack reaches a successful HR login.
