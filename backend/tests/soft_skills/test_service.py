import random
from collections import Counter
from datetime import datetime, timezone

import pytest

from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.required_levels import demand_by_construct, load_onet_levels
from app.soft_skills.service import SITUATIONS_PER_TEST, choose_items, choose_skills, item_bank

pytestmark = pytest.mark.unit


def test_first_test_covers_what_the_job_needs_most_and_the_next_one_the_rest():
    demand = {c: n / 10 for n, c in enumerate(CONSTRUCTS)}
    first = choose_skills(demand, {})
    assert first == list(reversed(CONSTRUCTS))[:4]
    tested = dict.fromkeys(first, datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert set(choose_skills(demand, tested)) == set(CONSTRUCTS) - set(first)


def test_when_all_are_tested_the_oldest_come_first():
    tested = {c: datetime(2026, 1, 1 + n, tzinfo=timezone.utc) for n, c in enumerate(CONSTRUCTS)}
    assert choose_skills({}, tested) == list(CONSTRUCTS)[:4]


def test_two_situations_per_skill_and_new_ones_on_a_retest():
    skills = list(CONSTRUCTS)[:4]
    first = choose_items(skills, set(), random.Random(1))
    assert len(first) == SITUATIONS_PER_TEST == 8
    assert set(Counter(i.construct_id for i in first).values()) == {2}
    seen = {i.item_id for i in first}
    assert not seen & {i.item_id for i in choose_items(skills, seen, random.Random(1))}


def test_situations_repeat_only_when_all_were_seen():
    assert len(choose_items(list(CONSTRUCTS)[:4], set(item_bank()), random.Random(1))) == 8


@pytest.mark.parametrize("code, most_needed", [
    ("13-2011.00", "integrity"),              # Accountants and Auditors
    ("11-2021.00", "conflict_negotiation"),   # Marketing Managers
    ("15-1252.00", "problem_solving_judgment"),  # Software Developers
    ("33-9032.00", "integrity"),              # Security Guards
])
def test_jobs_need_different_skills_most(code, most_needed):
    demand = demand_by_construct(code, load_onet_levels())
    assert max(demand, key=demand.get) == most_needed
