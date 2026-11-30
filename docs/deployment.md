# Deployment (one server per company)

Every company gets its own server, URL, database and copy of the app. Nothing is shared between companies.

| File | What it is |
|---|---|
| `docker-compose.yml` | `postgres`, `api`, `proxy` |
| `.env` | This server's settings and secrets (not committed). Copied from `deploy/compose.env.example` |
| `deploy/Caddyfile` | Serves the frontend and forwards `/api/*` to the backend |
| `backend/Dockerfile` | Backend image (build context: repository root) |
| `my_frontend/Dockerfile` | Proxy image: Caddy with the built frontend |

---

## First install

Copy the project to the server, then:

```bash
cp deploy/compose.env.example .env
```

| Setting | Value |
|---|---|
| `POSTGRES_PASSWORD` | Letters and digits only: it is used inside a URL, so `@ : / # %` break the connection. It is applied when the database is first created |
| `SECRET_KEY` | A long random string, different on every server |
| `GEMINI_API_KEY` | This company's key |
| `SITE_ADDRESS` | `http://localhost` for a local run, or the real domain (`hr.example.com`) |

Start the app and set up the data:

```bash
docker compose up -d --build
docker compose run --rm api alembic upgrade head
export HR_PASSWORD='choose-a-password'
docker compose run --rm -e HR_PASSWORD api python -m app.scripts.init_client \
    --organization-name "Company name" --industry port --hr-email hr@company.com
docker compose run --rm api python -m app.scripts.import_question_bank
docker compose run --rm api python -m app.scripts.apply_template port
```

In PowerShell, set the password with `$env:HR_PASSWORD = '...'` and put each command on one line.

- `init_client` creates the roles, the organization settings and the first HR user (username `hr`, change it with `--hr-username`).
- Import the main question bank **before** the template, because templates use its questions for general skills. Leave out `apply_template` if the company has no template ([templates.md](templates.md)).
- Every command is safe to run again.

**Real domain:** point the domain at the server, open ports 80 and 443, and set `SITE_ADDRESS` to the bare domain. Caddy then gets an HTTPS certificate automatically.

---

## Updating

On each server:

```bash
git pull
docker compose build
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m app.scripts.import_question_bank
docker compose up -d
```

---

## Backups

```bash
docker compose exec -T postgres pg_dump -U hr -Fc hr > hr.dump
# restore into an empty database:
docker compose exec -T postgres pg_restore -U hr -d hr --no-owner < hr.dump
```

Also back up `.env`. Without it the database password and `SECRET_KEY` are lost.

---

## Troubleshooting

- **A command stops with "set ... in .env":** that setting is empty or missing.
- **The backend can't log in to the database:** `POSTGRES_PASSWORD` was changed after the database was created, or the `hr-skill-gap_pgdata` volume is left over from an older setup (`docker volume ls`). Don't delete a volume without first checking what is in it: it is the database.

---

## Local development

Nothing changes: run the backend with `uvicorn` and the frontend with `npm run dev` ([setup.md](setup.md)). The Docker setup is only for deployments.
