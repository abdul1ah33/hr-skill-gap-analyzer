# The demo website

A separate copy of the app for marketing: its own address (or `/demo` on a shared one), database, passwords and Gemini key. It is the same code with `DEMO_MODE` on, which is off everywhere else.

## What visitors can do

| | |
|---|---|
| **Try as HR** | One shared HR account: employees, gap reports, critical skills, course suggestions, PDF, CV import. Can assign tests, change skill levels and mark critical skills |
| **Try as employee** | A new "Guest" employee in the job they choose, removed after 3 hours. Then "See it as HR" opens their own result |
| **Turned off** | Everything that isn't in `ALLOWED` (`backend/app/demo/guard.py`): names, jobs, employees, passwords, login links, company settings. A new feature is off until it is added there |
| **CVs** | Only the three invented ones in `backend/app/demo/cvs`; the server refuses any other file |
| **AI** | No limit of our own. Google's free limit (500 calls a day, 15 a minute) is shared by every copy that uses the same key. Prepared reports need no calls |
| **Reset** | Every night at 1:00 UTC the database becomes a new copy of `<database>_clean` |

In the website, elements with `data-demo-off` are hidden. That is only for looks; the server does the blocking.

The first page also has an introduction video (`my_frontend/public/introduction.mp4`, not in git, so copy it there before building), a contact section (`src/lib/contact.ts`), a privacy policy and terms of use (`src/pages/DemoLegalPage.tsx`). The policy describes what the demo stores and sends, so change it when that changes, for example a move to another server.

## The data

12 jobs with their skills and questions, taken from the institute's database, and 20 of its made-up employees. The company is called "Port Demo Company". Left out: the institute's name, its job descriptions and all other jobs. The course titles come from its catalogue.

The script and the data are not in git (`institutions/demo/`). From `backend/`:

```bash
python ../institutions/demo/build_demo.py build      # new demo database, ai_hr_demo
python ../institutions/demo/build_demo.py reports    # AI reports in both languages; run again after a limit
```

`build` only reads the normal database. Both commands end by saving the clean copy and `demo.sql` for the server. Run both again after a new database migration.

## On this computer

```bash
python deploy/demo/run_local.py
```

Then open http://localhost:5183. To reset by hand: `python -m app.demo.reset` with the demo's `DATABASE_URL`.

## On a server

1. Copy the project and `institutions/demo/demo.sql` to the same place on the server.
2. Copy `deploy/demo/env.example` to `deploy/demo/.env` and fill it in.
3. Start it: `docker compose -f deploy/demo/docker-compose.yml --env-file deploy/demo/.env up -d --build`

`demo.sql` is only loaded into an empty database. For new data, remove the demo's own volume first: the same command with `down -v` instead of `up -d --build`.

### Only for invited people

Optional, and off on the test server: there, anyone with the address can open the demo.

With `DEMO_CADDYFILE=./private.Caddyfile` and a `DEMO_LINK_CODE` in `.env`, the site only opens on a device that has once visited `https://<domain>/open/<code>`. Everyone else sees "This demo is private". A new code locks out all devices.

### The test server on Azure

A small Ubuntu server (B2ats v2, 1 GB of memory plus 2 GB of swap) in Spain, in the resource group `hr-demo-test`. It also runs the main version ([deployment.md](deployment.md#two-copies-on-one-server)). SSH is only open to the owner's internet address. The images are too heavy to build there, so they are built on the laptop and copied:

```bash
docker compose -f deploy/demo/docker-compose.yml --env-file deploy/demo/.env build
docker save hr-skill-gap-demo-api hr-skill-gap-demo-proxy | gzip | ssh <server> "gunzip | sudo docker load"
```

Then start it on the server with the demo command from that page, plus `--no-build`.

In Git Bash, a website build outside Docker needs `MSYS2_ENV_CONV_EXCL="VITE_API_URL;VITE_BASE"`, or Windows turns `/demo/api` into a folder path.

Deleting the resource group removes the server, its disk and its address.
