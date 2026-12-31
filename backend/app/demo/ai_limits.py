"""
The demo has no AI limit of its own. When Google's daily limit is used up,
visitors are told so instead of "try again in a minute".
"""
from contextvars import ContextVar
from dataclasses import dataclass

from google.genai import models
from google.genai.errors import ClientError

DAILY_LIMIT = (
    "The demo has used all its new AI requests for today. "
    "Everything else, including the prepared reports, still works."
)


@dataclass
class Visit:
    """One HTTP request of a visitor."""
    # Why the AI wasn't available; the middleware shows it instead of the app's own error
    limit: str | None = None


current_visit: ContextVar[Visit | None] = ContextVar("current_visit", default=None)


def install() -> None:
    call_gemini = models.Models.generate_content
    if getattr(call_gemini, "demo_limited", False):
        return

    def limited(self, **request):
        try:
            return call_gemini(self, **request)
        except ClientError as error:
            visit = current_visit.get()
            # Google also has a limit per minute, which is over soon
            if error.code == 429 and "PerDay" in str(error) and visit:
                visit.limit = DAILY_LIMIT
            raise

    limited.demo_limited = True
    models.Models.generate_content = limited
