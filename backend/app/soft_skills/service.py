"""
Which soft skills to test, and with which situations. No database access here.

A test is short: SKILLS_PER_TEST skills with one situation per tier in TEST_TIERS.
In a simulation this placed people as well as three situations for each of the 8
skills, and clearly better than one situation for each of the 8.
"""
from __future__ import annotations

import random
from collections.abc import Collection, Mapping
from datetime import datetime
from functools import lru_cache

from app.soft_skills.bank import bank_by_id, load_bank
from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.schemas import SCORABLE_STATUSES, SJTItem

SKILLS_PER_TEST = 4
TEST_TIERS = ("CrossFunctional", "Strategic")
SITUATIONS_PER_TEST = SKILLS_PER_TEST * len(TEST_TIERS)


@lru_cache(maxsize=1)
def item_bank() -> dict[str, SJTItem]:
    return bank_by_id(load_bank())


def choose_skills(demand: Mapping[str, float], last_tested: Mapping[str, datetime]) -> list[str]:
    """
    Skills never tested first, then the ones tested longest ago; among equals, the
    ones the job needs most compared with other jobs. So the first test covers the
    most important four and the next test the rest.
    """
    return sorted(
        CONSTRUCTS,
        key=lambda c: (
            c in last_tested,
            last_tested[c].timestamp() if c in last_tested else 0,
            -demand.get(c, 0),
        ),
    )[:SKILLS_PER_TEST]


def choose_items(
    constructs: Collection[str],
    seen: Collection[str],
    rng: random.Random,
    bank: Mapping[str, SJTItem] | None = None,
) -> list[SJTItem]:
    """One situation per skill and tier in random order, preferring ones not seen before."""
    bank = item_bank() if bank is None else bank
    chosen = []
    for construct_id in constructs:
        for tier in TEST_TIERS:
            pool = [
                i for i in bank.values()
                if i.construct_id == construct_id and i.tier == tier and i.status in SCORABLE_STATUSES
            ]
            if not pool:
                raise ValueError(f"no usable situations for {construct_id}/{tier}")
            chosen.append(rng.choice([i for i in pool if i.item_id not in seen] or pool))
    rng.shuffle(chosen)
    return chosen
