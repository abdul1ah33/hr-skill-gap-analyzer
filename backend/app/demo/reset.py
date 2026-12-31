"""
Puts the demo database back to its clean copy, "<database>_clean".

By hand (from backend/, with the demo's DATABASE_URL):
    python -m app.demo.reset
"""
import logging
import threading
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from app.core.config import DATABASE_URL, DEMO_RESET_HOUR_UTC
from app.db.database import engine

logger = logging.getLogger(__name__)

ATTEMPTS = 10


def reset_database(database_url: str = DATABASE_URL) -> None:
    """
    The new copy is made first and then swapped in, so the site is only away
    for a moment and keeps its data if the copy fails.
    """
    url = make_url(database_url)
    name = url.database
    if "demo" not in name:
        raise RuntimeError(f"Refusing to reset {name}: it is not a demo database.")

    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            def run(sql: str) -> None:
                connection.execute(text(sql))

            run(f'DROP DATABASE IF EXISTS "{name}_new" WITH (FORCE)')
            run(f'DROP DATABASE IF EXISTS "{name}_old" WITH (FORCE)')
            run(f'CREATE DATABASE "{name}_new" TEMPLATE "{name}_clean"')

            for attempt in range(1, ATTEMPTS + 1):
                # A database can't be renamed while someone is connected to it
                connection.execute(
                    text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = :name"),
                    {"name": name},
                )
                try:
                    run(f'ALTER DATABASE "{name}" RENAME TO "{name}_old"')
                    break
                except OperationalError:
                    if attempt == ATTEMPTS:
                        raise
                    time.sleep(0.2)
            run(f'ALTER DATABASE "{name}_new" RENAME TO "{name}"')
            run(f'DROP DATABASE "{name}_old" WITH (FORCE)')
    finally:
        admin.dispose()
    engine.dispose()
    logger.info("The demo was reset.")


def next_reset(now: datetime) -> datetime:
    today = now.replace(hour=DEMO_RESET_HOUR_UTC, minute=0, second=0, microsecond=0)
    return today if today > now else today + timedelta(days=1)


def start_nightly_reset() -> threading.Event:
    """Runs until the returned event is set."""
    stop = threading.Event()

    def work() -> None:
        while not stop.wait((next_reset(datetime.now(UTC)) - datetime.now(UTC)).total_seconds()):
            try:
                reset_database()
            except Exception:
                logger.exception("The nightly reset of the demo failed")

    threading.Thread(target=work, name="demo-reset", daemon=True).start()
    return stop


if __name__ == "__main__":
    reset_database()
    print("The demo was reset.")
