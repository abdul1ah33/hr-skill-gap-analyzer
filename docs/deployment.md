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
| `SECRET_KEY` | A long random string, different on every server: `openssl rand -hex 32`, or `python -c "import secrets; print(secrets.token_hex(32))"` |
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

### Port Training Institute

The institute's template is built from its own documents, so it is **not in git**. On your computer it is in `institutions/template/port_institute/`.

1. Copy that folder to the same path inside the project on the institute's server, for example (from your computer, in the project folder):

   ```bash
   ssh user@server "mkdir -p /path/to/project/institutions/template"
   scp -r institutions/template/port_institute user@server:/path/to/project/institutions/template/
   ```

2. Follow the install commands above, but use this **instead of** `apply_template port` (that one is mock data):

   ```bash
   docker compose run --rm -v ./institutions/template/port_institute:/srv/port_institute api python -m app.scripts.apply_template /srv/port_institute
   ```

It adds 16 departments, 184 positions, their skills and questions. It warns that the template has not been reviewed: it stays that way until the institute signs it off.

Don't run the made-up employee script (`add_mock_employees.py`) or use demo passwords on the institute's server.

**Real domain:** point the domain at the server, open ports 80 and 443, and set `SITE_ADDRESS` to the bare domain. Caddy then gets an HTTPS certificate automatically.

---

## Two copies on one server

The test server runs the main version and the demo next to each other. Each keeps its own database and passwords. A shared Caddy (`deploy/server/`) takes ports 80 and 443. Both use one domain and one IP address, because Azure charges for every address.

| Address | Copy | Settings on the server |
|---|---|---|
| `https://<MAIN_DOMAIN>/` | Main version, HR and employees sign in | `.env`, with `COPY_NAME=main` |
| `https://<MAIN_DOMAIN>/demo` | Demo ([demo.md](demo.md)) | `deploy/demo/.env`, with `COPY_NAME=demo` and `BASE_PATH=/demo` |

The demo's website is built for its folder (`VITE_BASE=/demo/`, `VITE_API_URL=/demo/api`; Docker does this from `BASE_PATH`). It saves its sign-in and settings under its own names, so both can be open in one browser.

`deploy/server/.env` holds `MAIN_DOMAIN`. Every command for a copy also needs `deploy/server/behind.yml`:

```bash
docker compose -f deploy/server/docker-compose.yml --env-file deploy/server/.env up -d
docker compose -f docker-compose.yml -f deploy/server/behind.yml --env-file .env up -d
docker compose -f deploy/demo/docker-compose.yml -f deploy/server/behind.yml --env-file deploy/demo/.env up -d
```

The main version's data on the test server is a copy of the laptop's made-up data, made by `institutions/build_online_copy.py` (git-ignored). It gives HR a new password and turns off the employees' old ones.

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

If the company has a template, run its `apply_template` command again before the last line. It keeps the existing data and adds new questions and Arabic texts.

---

## Backups

These commands work in bash and PowerShell. Don't replace `-f` and `cp` with `>` or `<`: Windows PowerShell corrupts the file that way.

```bash
docker compose exec postgres pg_dump -U hr -Fc -f /tmp/hr.dump hr
docker compose cp postgres:/tmp/hr.dump hr.dump
```

To restore on a new server, create `.env`, start **only** the database (the database must be empty, so run none of the setup commands first), restore, then start the rest:

```bash
docker compose up -d postgres
docker compose cp hr.dump postgres:/tmp/hr.dump
docker compose exec postgres pg_restore -U hr -d hr --no-owner /tmp/hr.dump
docker compose up -d --build
```

Also back up `.env`. Without it the database password and `SECRET_KEY` are lost.

---

## Troubleshooting

- **A command stops with "set ... in .env":** that setting is empty or missing.
- **"password authentication failed for user hr":** run `docker compose exec postgres psql -U hr -d hr -c "select 1"`.
  - It answers: `POSTGRES_PASSWORD` in `.env` differs from the one used when the database was created. Put the original back.
  - It says `role "hr" does not exist`: the `hr-skill-gap_pgdata` volume is left over from an older setup. To keep it untouched, add `COMPOSE_PROJECT_NAME=hr` to `.env`, run `docker compose -p hr-skill-gap down`, and install again; a new, empty volume is created.
  - Don't delete a volume without first checking what is in it: it is the database.

---

## Local development

Nothing changes: run the backend with `uvicorn` and the frontend with `npm run dev` ([setup.md](setup.md)). The Docker setup is only for deployments.
