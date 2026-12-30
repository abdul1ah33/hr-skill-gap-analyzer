"""
Arabic versions of texts that come from the database or from our own files:
names, test questions and the soft skills texts. The texts of the website
itself are in my_frontend/src/locales, and AI reports are written in the
language they are asked for.

Translations are kept in files ({"English text": "Arabic text"}) and imported
with app/scripts/import_translations.py or together with an industry template.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Literal, TypeVar

from fastapi import Header
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.translation import Translation

Language = Literal["en", "ar"]
T = TypeVar("T")

TRANSLATIONS_DIR = Path(__file__).resolve().parent.parent / "data" / "translations"
BATCH_SIZE = 5000


def get_language(accept_language: str | None = Header(default=None)) -> Language:
    """The website sends "ar" when it is shown in Arabic."""
    return "ar" if (accept_language or "").lower().startswith("ar") else "en"


def text_hash(text: str) -> str:
    """The same for texts that differ only in capitals or spaces."""
    return hashlib.sha256(" ".join(text.split()).lower().encode()).hexdigest()


def find_translations(db: Session, texts: Iterable[str]) -> dict[str, str]:
    """English text -> Arabic text, for the texts that have a translation."""
    hashes = {text: text_hash(text) for text in set(texts) if text}
    if not hashes:
        return {}
    rows = db.execute(
        select(Translation.text_hash, Translation.arabic).where(Translation.text_hash.in_(set(hashes.values())))
    )
    arabic = {row.text_hash: row.arabic for row in rows}
    return {text: arabic[key] for text, key in hashes.items() if key in arabic}


def _texts(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, BaseModel):
        return [text for name in type(value).model_fields for text in _texts(getattr(value, name))]
    if isinstance(value, list):
        return [text for item in value for text in _texts(item)]
    return []


def _replace(value, arabic: dict[str, str]):
    if isinstance(value, str):
        return arabic.get(value, value)
    if isinstance(value, list):
        return [_replace(item, arabic) for item in value]
    if isinstance(value, BaseModel):
        # A question is only shown in Arabic when all its answers are too
        options = getattr(value, "options", None)
        if options is not None:
            shown = [getattr(value, name) for name in ("question_text", "scenario") if hasattr(value, name)]
            if any(text not in arabic for text in shown + [option.text for option in options]):
                return value
        return value.model_copy(
            update={name: _replace(getattr(value, name), arabic) for name in type(value).model_fields}
        )
    return value


def localize(db: Session, value: T, language: Language) -> T:
    """A copy of a response in the given language; texts without a translation stay English."""
    if language == "en" or value is None:
        return value
    return _replace(value, find_translations(db, _texts(value)))


def import_translations(db: Session, translations: dict[str, str], replace: bool = True) -> int:
    """Add translations and, with replace, change existing ones; the caller commits."""
    rows = {text_hash(english): arabic.strip() for english, arabic in translations.items() if arabic.strip()}
    items = [{"text_hash": key, "arabic": arabic} for key, arabic in rows.items()]
    for start in range(0, len(items), BATCH_SIZE):
        statement = insert(Translation).values(items[start:start + BATCH_SIZE])
        if replace:
            statement = statement.on_conflict_do_update(
                index_elements=[Translation.text_hash], set_={"arabic": statement.excluded.arabic},
            )
        else:
            statement = statement.on_conflict_do_nothing(index_elements=[Translation.text_hash])
        db.execute(statement)
    return len(items)


def import_translation_files(db: Session, directory: Path = TRANSLATIONS_DIR) -> int:
    """All *.json files in the directory and its subdirectories; the caller commits."""
    translations: dict[str, str] = {}
    for path in sorted(directory.rglob("*.json")):
        translations.update(json.loads(path.read_text(encoding="utf-8")))
    return import_translations(db, translations)
