"""
Entry points for the rest of the backend: build a test form, and turn a submission
into the soft-skills section of the gap analysis. No database access here; the
caller passes the position data and stores the result.
"""
from __future__ import annotations

import logging
import random
from collections.abc import Iterable, Mapping, Sequence
from typing import Optional

from app.soft_skills.bank_builder import TIERS
from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.insights import build_gap_section
from app.soft_skills.required_levels import (
    Picker,
    load_onet_levels,
    load_overrides,
    match_occupation,
    required_levels_for_occupation,
)
from app.soft_skills.schemas import SJTItem, SoftSkillGapSection, SoftSkillSubmission
from app.soft_skills.scoring import score_submission

logger = logging.getLogger(__name__)


def assemble_form(
    bank: Iterable[SJTItem],
    seed: int | str,
    constructs: Optional[Sequence[str]] = None,
    allow_unvalidated: bool = False,
) -> list[SJTItem]:
    """
    One item per construct and tier (24 items for all 8 constructs), chosen at random
    from SME_VALIDATED items (LINT_PASSED too when allow_unvalidated, e.g. for the pilot).
    Items are shuffled so the same construct rarely appears twice in a row.
    """
    usable = {"SME_VALIDATED", "LINT_PASSED"} if allow_unvalidated else {"SME_VALIDATED"}
    rng = random.Random(seed)
    pool: dict[tuple[str, str], list[SJTItem]] = {}
    for item in bank:
        if item.status in usable:
            pool.setdefault((item.construct_id, item.tier), []).append(item)

    chosen, missing = [], []
    for construct_id in constructs or list(CONSTRUCTS):
        for tier in TIERS:
            candidates = sorted(pool.get((construct_id, tier), []), key=lambda i: i.item_id)
            if not candidates:
                missing.append(f"{construct_id}/{tier}")
                continue
            chosen.append(rng.choice(candidates))
    if missing:
        raise ValueError(f"no usable items for: {', '.join(missing)}")
    rng.shuffle(chosen)
    return chosen


def evaluate_soft_skills(
    submission: SoftSkillSubmission,
    bank: Mapping[str, SJTItem],
    position_title: str,
    position_level: Optional[str] = None,
    position_description: Optional[str] = None,
    picker: Optional[Picker] = None,
    overrides: Optional[Mapping[str, str]] = None,
    table: Optional[Mapping] = None,
) -> SoftSkillGapSection:
    """Score the submission and compare it with the position's O*NET-derived levels."""
    result = score_submission(submission, bank)
    table = table or load_onet_levels()
    match = match_occupation(
        position_title,
        table,
        picker=picker,
        overrides=load_overrides() if overrides is None else overrides,
        description=position_description,
    )
    required = {}
    if match is None:
        logger.warning("No O*NET occupation for %r; soft skills reported without required levels", position_title)
    else:
        seniority = " ".join(x for x in (position_level, position_title) if x)
        required = required_levels_for_occupation(match.soc_code, table, seniority=seniority)
    return build_gap_section(result, required, occupation=match.title if match else None)
