from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

SECRET_KEY = os.getenv("SECRET_KEY")

ALGORITHM = os.getenv("ALGORITHM")

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)

# An active session is renewed until this long after the login
SESSION_MAX_HOURS = int(os.getenv("SESSION_MAX_HOURS", "12"))

# Wrong passwords in a row before an account is locked for a while
LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_LOCK_MINUTES = int(os.getenv("LOGIN_LOCK_MINUTES", "15"))

# How long the links HR sends to employees work
INVITE_LINK_HOURS = int(os.getenv("INVITE_LINK_HOURS", "168"))
RESET_LINK_HOURS = int(os.getenv("RESET_LINK_HOURS", "24"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Writes missing test questions and Arabic names in the background
# (app/services/question_writer_service.py)
QUESTION_WRITER_ENABLED = os.getenv("QUESTION_WRITER_ENABLED", "true").lower() == "true"

# ==========================================
# Deployment (one company per server)
# ==========================================
# Frontend origins allowed to call the API, comma-separated
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

# Log every SQL query (development only)
DB_ECHO = os.getenv("DB_ECHO", "false").lower() == "true"

# Database connection pool
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "10"))

# ==========================================
# Skill assessments
# ==========================================
# Maximum number of skills tested in one assessment (5 questions each)
ASSESSMENT_MAX_SKILLS = int(os.getenv("ASSESSMENT_MAX_SKILLS", "8"))

# Time allowed per question; the server deadline is
# questions x seconds + grace (plan D15)
ASSESSMENT_SECONDS_PER_QUESTION = int(os.getenv("ASSESSMENT_SECONDS_PER_QUESTION", "60"))
# Part 2 (soft skills): time per situation, which has more to read
ASSESSMENT_SOFT_SECONDS_PER_SITUATION = int(os.getenv("ASSESSMENT_SOFT_SECONDS_PER_SITUATION", "150"))
ASSESSMENT_GRACE_SECONDS = int(os.getenv("ASSESSMENT_GRACE_SECONDS", "120"))

# Tab switches / fullscreen exits allowed before the attempt is terminated
ASSESSMENT_MAX_VIOLATIONS = int(os.getenv("ASSESSMENT_MAX_VIOLATIONS", "3"))

# A session not seen for this long (no heartbeat or answer) can be taken over
# by another device or user (plan §A.5)
ASSESSMENT_SESSION_TIMEOUT_SECONDS = int(os.getenv("ASSESSMENT_SESSION_TIMEOUT_SECONDS", "60"))


# ==========================================
# Demo website (docs/demo.md); never on for a real company
# ==========================================
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"

# New AI requests per visitor and Gemini calls for everyone together, per day
DEMO_AI_REQUESTS_PER_VISITOR = int(os.getenv("DEMO_AI_REQUESTS_PER_VISITOR", "5"))
DEMO_AI_CALLS_PER_DAY = int(os.getenv("DEMO_AI_CALLS_PER_DAY", "400"))

# When the demo goes back to its clean copy (1:00 UTC is 3:00 or 4:00 in Egypt)
DEMO_RESET_HOUR_UTC = int(os.getenv("DEMO_RESET_HOUR_UTC", "1"))

# Behind "Ask for a private trial": mailto:... or https://wa.me/...; empty hides the button
DEMO_CONTACT_URL = os.getenv("DEMO_CONTACT_URL", "")
