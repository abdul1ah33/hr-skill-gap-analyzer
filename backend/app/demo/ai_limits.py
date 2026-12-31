"""
Limits on new AI requests in the demo. Every Gemini call of the app passes
here, whichever feature makes it. Saved reports need no call, so they don't count.
"""
import logging
import threading
from collections import Counter
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from google.genai import models
from google.genai.errors import ClientError

from app.core.config import DEMO_AI_CALLS_PER_DAY, DEMO_AI_REQUESTS_PER_VISITOR

logger = logging.getLogger(__name__)

VISITOR_LIMIT = (
    "You have used all your new AI requests in this demo for today. "
    "Everything else, including the prepared reports, still works."
)
DAILY_LIMIT = (
    "The demo has used all its new AI requests for today. "
    "Everything else, including the prepared reports, still works."
)


class DemoLimitError(Exception):
    pass


@dataclass
class Visit:
    """One HTTP request of a visitor."""
    visitor: str
    counted: bool = False
    # Why the AI wasn't available; the middleware shows it instead of the app's own error
    limit: str | None = None


current_visit: ContextVar[Visit | None] = ContextVar("current_visit", default=None)

_lock = threading.Lock()
_day: date | None = None
_calls = 0
_requests: Counter[str] = Counter()


def _today() -> date:
    """Google's quota day, which starts at midnight in California."""
    return (datetime.now(UTC) - timedelta(hours=8)).date()


def count_call() -> None:
    """Raises DemoLimitError when the visitor or the whole demo is out of requests."""
    global _day, _calls
    visit = current_visit.get()
    with _lock:
        if _day != _today():
            _day, _calls = _today(), 0
            _requests.clear()

        limit = None
        if visit and not visit.counted and _requests[visit.visitor] >= DEMO_AI_REQUESTS_PER_VISITOR:
            limit = VISITOR_LIMIT
        elif _calls >= DEMO_AI_CALLS_PER_DAY:
            limit = DAILY_LIMIT
        if limit:
            if visit:
                visit.limit = limit
            raise DemoLimitError(limit)

        _calls += 1
        if visit and not visit.counted:
            visit.counted = True
            _requests[visit.visitor] += 1


def reset_counts() -> None:
    global _day
    with _lock:
        _day = None


def install() -> None:
    call_gemini = models.Models.generate_content
    if getattr(call_gemini, "demo_limited", False):
        return

    def limited(self, **request):
        count_call()
        try:
            return call_gemini(self, **request)
        except ClientError as error:
            visit = current_visit.get()
            if error.code == 429 and visit:
                visit.limit = DAILY_LIMIT
            raise

    limited.demo_limited = True
    models.Models.generate_content = limited
