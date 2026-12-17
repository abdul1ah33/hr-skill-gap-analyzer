"""Reading and writing SJT item banks (JSON Lines, one SJTItem per line)."""
from __future__ import annotations

import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

from app.soft_skills.schemas import SJTItem

DATA_DIR = Path(__file__).resolve().parent / "data"
BANK_PATH = DATA_DIR / "sjt_bank.jsonl"
GOLDEN_PATH = DATA_DIR / "golden_items.jsonl"


def load_bank(path: Path = BANK_PATH) -> list[SJTItem]:
    path = Path(path)
    if not path.exists():
        return []
    items = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if line.strip():
                try:
                    items.append(SJTItem.model_validate_json(line))
                except ValueError as e:
                    raise ValueError(f"{path.name} line {line_no}: {e}") from e
    ids = [i.item_id for i in items]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"{path.name}: duplicate item ids {duplicates}")
    return items


def save_bank(items: Iterable[SJTItem], path: Path = BANK_PATH) -> None:
    """Write atomically so an interrupted run never leaves a half-written bank."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(items, key=lambda i: i.item_id)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            for item in ordered:
                f.write(item.model_dump_json(exclude_none=False) + "\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def bank_by_id(items: Iterable[SJTItem]) -> dict[str, SJTItem]:
    return {i.item_id: i for i in items}
