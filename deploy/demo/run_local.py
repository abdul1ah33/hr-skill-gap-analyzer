"""
Runs the demo website on this computer, next to the normal app:

    python deploy/demo/run_local.py

Then open http://localhost:5183. Ctrl+C stops it. Needs the demo database
(docs/demo.md); the normal database is not used.
"""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "my_frontend"
API_PORT, SITE_PORT = 8021, 5183
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

# Everything but the database name comes from backend/.env
SETTINGS = {
    "DEMO_MODE": "true",
    "ASSESSMENT_MAX_SKILLS": "2",
    "CORS_ORIGINS": f"http://localhost:{SITE_PORT}",
}
START = """
import os
from dotenv import dotenv_values
from sqlalchemy.engine import make_url
url = make_url(dotenv_values(".env")["DATABASE_URL"]).set(database="ai_hr_demo")
os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
import uvicorn
uvicorn.run("app.main:app", port=%d)
""" % API_PORT


def main() -> None:
    npx = "npx.cmd" if os.name == "nt" else "npx"
    site = {**os.environ, "VITE_DEMO_MODE": "true", "VITE_API_URL": f"http://localhost:{API_PORT}"}
    subprocess.run([npx, "vite", "build", "--outDir", "dist/demo", "--logLevel", "warn"], cwd=FRONTEND, env=site, check=True)

    api = subprocess.Popen([PYTHON, "-c", START], cwd=BACKEND, env={**os.environ, **SETTINGS})
    try:
        print(f"\nThe demo: http://localhost:{SITE_PORT}\n", flush=True)
        subprocess.run(
            [npx, "vite", "preview", "--outDir", "dist/demo", "--port", str(SITE_PORT), "--strictPort"], cwd=FRONTEND,
        )
    except KeyboardInterrupt:
        pass
    finally:
        api.terminate()


if __name__ == "__main__":
    main()
