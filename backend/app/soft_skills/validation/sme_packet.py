"""
Blinded SME review (layer 2 of the defensibility pipeline).

export_packet writes one CSV per rater. Each item's four actions appear under
neutral labels W/X/Y/Z in an order shuffled per rater and per item (seeded, so the
packet can be rebuilt). The CSVs contain no key ranks, rationales, behaviour tags
or A-D option ids; the label -> option mapping is kept in packet_key.json, which
is not sent to raters.

load_ratings reads the returned CSVs back (files with no ranks filled are treated
as not yet returned) and apply_sme_ratings computes Kendall's W per item:
    SME_VALIDATED  W >= threshold and the SMEs' mean ranks put the key's rank-1
                   option strictly first and its rank-4 option strictly last
    SME_REVISE     otherwise (the SME mean ranks are stored for the revision)
Items with fewer than min_raters ratings are left unchanged.
"""
from __future__ import annotations

import csv
import json
import random
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path

from app.soft_skills.schemas import KNOWLEDGE_INSTRUCTION, SJTItem, SMEValidation
from app.soft_skills.validation.kendall_w import kendall_w

LABELS = ("W", "X", "Y", "Z")
FIELDS = ["item_id", "scenario", "label", "action", "rank"]
KEY_FILE = "packet_key.json"
EXPORTABLE_STATUSES = {"LINT_PASSED", "SME_REVISE", "SME_VALIDATED"}
DEFAULT_THRESHOLD = 0.70
DEFAULT_MIN_RATERS = 3

README = f"""Situational judgment review
===========================

Thank you for reviewing these workplace situations.

Each situation in your file has four possible actions, labelled W, X, Y and Z.
{KNOWLEDGE_INSTRUCTION}

Write a number in the "rank" column for every action:
  1 = most effective, 4 = least effective.
Use each number exactly once per situation. Judge the actions as they would work
in most organisations, not only your own. Please work alone and do not discuss
the situations with other reviewers until everyone has finished.

Save the file as CSV under the same name and send it back.
"""


def export_packet(
    items: Sequence[SJTItem],
    rater_ids: Sequence[str],
    out_dir: Path,
    seed: int,
) -> Path:
    out_dir = Path(out_dir)
    blocked = [i.item_id for i in items if i.status not in EXPORTABLE_STATUSES]
    if blocked:
        raise ValueError(f"items must pass the linter before SME review: {blocked}")
    if len(set(rater_ids)) != len(rater_ids):
        raise ValueError("rater ids must be unique")
    out_dir.mkdir(parents=True, exist_ok=True)

    key: dict = {
        "seed": seed,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "items": [i.item_id for i in items],
        "raters": {},
    }
    for rater in rater_ids:
        rng = random.Random(f"{seed}:{rater}")
        order = list(items)
        rng.shuffle(order)
        mapping: dict[str, dict[str, str]] = {}
        rows = []
        for item in order:
            options = list(item.options)
            rng.shuffle(options)
            mapping[item.item_id] = {label: o.option_id for label, o in zip(LABELS, options)}
            rows.extend(
                {"item_id": item.item_id, "scenario": item.scenario, "label": label, "action": o.text, "rank": ""}
                for label, o in zip(LABELS, options)
            )
        key["raters"][rater] = mapping
        with open(out_dir / f"rater_{rater}.csv", "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)

    (out_dir / KEY_FILE).write_text(json.dumps(key, indent=2), encoding="utf-8")
    (out_dir / "README.txt").write_text(README, encoding="utf-8")
    return out_dir


def _read_rater_file(path: Path, mapping: Mapping[str, Mapping[str, str]]) -> dict[str, dict[str, int]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if all(not (r.get("rank") or "").strip() for r in rows):
        return {}  # not returned yet

    by_item: dict[str, dict[str, int]] = {}
    for line, row in enumerate(rows, start=2):
        item_id, label, raw = row["item_id"].strip(), row["label"].strip(), (row.get("rank") or "").strip()
        if item_id not in mapping:
            raise ValueError(f"{path.name} line {line}: unknown item {item_id}")
        if label not in mapping[item_id]:
            raise ValueError(f"{path.name} line {line}: unknown label {label!r} for {item_id}")
        if raw not in {"1", "2", "3", "4"}:
            raise ValueError(f"{path.name} line {line}: rank must be 1-4, got {raw!r}")
        by_item.setdefault(item_id, {})[mapping[item_id][label]] = int(raw)

    for item_id, ranks in by_item.items():
        if sorted(ranks.values()) != [1, 2, 3, 4] or len(ranks) != 4:
            raise ValueError(f"{path.name}: item {item_id} must use ranks 1, 2, 3 and 4 exactly once")
    missing = set(mapping) - set(by_item)
    if missing:
        raise ValueError(f"{path.name}: no ranks for items {sorted(missing)}")
    return by_item


def load_ratings(packet_dir: Path) -> dict[str, list[dict[str, int]]]:
    packet_dir = Path(packet_dir)
    key = json.loads((packet_dir / KEY_FILE).read_text(encoding="utf-8"))
    ratings: dict[str, list[dict[str, int]]] = {}
    for rater, mapping in key["raters"].items():
        path = packet_dir / f"rater_{rater}.csv"
        if not path.exists():
            continue
        for item_id, ranks in _read_rater_file(path, mapping).items():
            ratings.setdefault(item_id, []).append(ranks)
    return ratings


def _key_match(item: SJTItem, mean_ranks: Mapping[str, float]) -> bool:
    best = next(o.option_id for o in item.options if o.key_rank == 1)
    worst = next(o.option_id for o in item.options if o.key_rank == 4)
    others_best = min(v for o, v in mean_ranks.items() if o != best)
    others_worst = max(v for o, v in mean_ranks.items() if o != worst)
    return mean_ranks[best] < others_best and mean_ranks[worst] > others_worst


def apply_sme_ratings(
    items: Iterable[SJTItem],
    ratings: Mapping[str, list[Mapping[str, int]]],
    threshold: float = DEFAULT_THRESHOLD,
    min_raters: int = DEFAULT_MIN_RATERS,
) -> list[SJTItem]:
    updated = []
    for item in items:
        item_ratings = ratings.get(item.item_id, [])
        if len(item_ratings) < min_raters:
            updated.append(item)
            continue
        result = kendall_w(item_ratings)
        match = _key_match(item, result.mean_ranks)
        validation = SMEValidation(
            n_raters=result.n_raters,
            kendall_w=round(result.w, 4),
            chi_square=round(result.chi_square, 4),
            p_value=round(result.p_value, 4),
            mean_ranks=result.mean_ranks,
            key_match=match,
            validated_at=datetime.now(timezone.utc),
        )
        status = "SME_VALIDATED" if result.w >= threshold and match else "SME_REVISE"
        updated.append(item.model_copy(update={"sme": validation, "status": status}))
    return updated
