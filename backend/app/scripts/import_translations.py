"""
Import the Arabic translations. Safe to run again: translations are replaced.

Usage (from backend/):
    python -m app.scripts.import_translations              # app/data/translations
    python -m app.scripts.import_translations path/to/dir  # e.g. a template's translations/
"""
import sys
from pathlib import Path

from app.db.database import SessionLocal
from app.services.translation_service import TRANSLATIONS_DIR, import_translation_files


def main() -> int:
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else TRANSLATIONS_DIR
    if not directory.is_dir():
        print(f"Not a directory: {directory}")
        return 1
    with SessionLocal() as db:
        count = import_translation_files(db, directory)
        db.commit()
    print(f"{count} translations imported from {directory}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
