"""Calling Gemini, with retries for its temporary errors."""
import logging
import time

from google import genai
from google.genai.errors import ServerError

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 2


def generate_with_retry(client: genai.Client, **request):
    """generate_content, tried again when Gemini is overloaded (5xx)."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return client.models.generate_content(**request)
        except ServerError as error:
            if attempt == MAX_ATTEMPTS:
                raise
            logger.warning("Gemini server error (attempt %s/%s), retrying: %s", attempt, MAX_ATTEMPTS, error)
            time.sleep(RETRY_DELAY_SECONDS * attempt)
