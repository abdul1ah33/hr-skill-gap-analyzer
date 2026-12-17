"""
Deterministic rank-order scoring for SJT items. No database, no LLM.

Item level
    d = number of discordant option pairs between the employee's ranking and the
    key (0-6 for 4 options). Kendall's tau = 1 - 2d / (n(n-1)/2) = 1 - d/3, and the
    0-100 score = 100 * (1 - d/6). A random ranking averages d = 3 (score 50).

    Each discordant pair is an inversion, typed by how far apart the two key ranks
    are: 1 = nuance (e.g. Optimal vs Acceptable), 2 = moderate, 3 = polar
    (Optimal vs Counterproductive).

    Red flag: the rank-4 (Counterproductive) option placed 1st or 2nd, or the
    rank-1 (Optimal) option placed 4th.

    Unanswered item: score 0 (d counted as 6), no inversions, red flag or tags.

Construct level (provisional thresholds, recalibrated after the pilot)
    Advanced:     mean d <= 1, every answered Strategic item d <= 1 (at least one), no red flags
    Intermediate: mean d <= 2, at most 1 red flag
    Beginner:     otherwise
    Rules use integer pair counts (sum of d compared with k * items), so there are
    no float edge cases.

Patterns
    A behaviour tag is "overrated" on an item when its option is placed 1st or 2nd
    and better than its key rank (constructive options are never counted). A tag
    overrated on 2+ items of one construct is a construct pattern; on 3+ items
    across the whole test it is a cross-test pattern.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Mapping, Sequence
from itertools import combinations

from app.soft_skills.schemas import (
    SCORABLE_STATUSES,
    ConstructResult,
    Inversion,
    ItemResponse,
    ItemScore,
    SJTItem,
    SoftSkillScoringResult,
    SoftSkillSubmission,
)

logger = logging.getLogger(__name__)

# Stored with every result; change it whenever a rule or threshold changes
SCORING_VERSION = "2026-12-15.v1"

N_OPTIONS = 4
N_PAIRS = N_OPTIONS * (N_OPTIONS - 1) // 2

ADVANCED_MAX_MEAN_D = 1
INTERMEDIATE_MAX_MEAN_D = 2
ADVANCED_MAX_STRATEGIC_D = 1
INTERMEDIATE_MAX_RED_FLAGS = 1
CONSTRUCT_PATTERN_MIN_ITEMS = 2
CROSS_TEST_PATTERN_MIN_ITEMS = 3

_INVERSION_KIND = {1: "nuance", 2: "moderate", 3: "polar"}


class ScoringError(ValueError):
    """The submission does not fit the bank (unknown, unusable or repeated items)."""


def discordant_pairs(ranking: Sequence[str], key: Mapping[str, int]) -> int:
    """Pairs of options the ranking orders differently from the key."""
    return sum(1 for a, b in combinations(ranking, 2) if key[a] > key[b])


def kendall_tau(d: int, n: int = N_OPTIONS) -> float:
    pairs = n * (n - 1) // 2
    return 1 - 2 * d / pairs


def score_from_d(d: int, n: int = N_OPTIONS) -> float:
    pairs = n * (n - 1) // 2
    return 100 * (1 - d / pairs)


def score_item(item: SJTItem, response: ItemResponse) -> ItemScore:
    if response.item_id != item.item_id:
        raise ScoringError(f"response for {response.item_id} scored against {item.item_id}")

    if response.ranking is None:
        return ItemScore(
            item_id=item.item_id,
            construct_id=item.construct_id,
            tier=item.tier,
            answered=False,
            discordant_pairs=N_PAIRS,
            kendall_tau=-1.0,
            score=0.0,
        )

    key = item.key
    ranking = response.ranking
    inversions = [
        Inversion(
            kind=_INVERSION_KIND[key[a] - key[b]],
            better_option=b,
            worse_option=a,
            better_key_rank=key[b],
            worse_key_rank=key[a],
        )
        for a, b in combinations(ranking, 2)
        if key[a] > key[b]
    ]
    d = len(inversions)
    position = {option_id: i + 1 for i, option_id in enumerate(ranking)}
    worst = next(o for o, r in key.items() if r == 4)
    best = next(o for o, r in key.items() if r == 1)
    red_flag = position[worst] <= 2 or position[best] == 4

    return ItemScore(
        item_id=item.item_id,
        construct_id=item.construct_id,
        tier=item.tier,
        answered=True,
        discordant_pairs=d,
        kendall_tau=kendall_tau(d),
        score=score_from_d(d),
        inversions=inversions,
        red_flag=red_flag,
        top_two_tags=[item.option(o).behavior_tag for o in ranking[:2]],
    )


def overrated_tags(item: SJTItem, response: ItemResponse) -> list[str]:
    """Non-constructive tags whose option was placed 1st/2nd and better than its key rank."""
    if response.ranking is None:
        return []
    tags = []
    for place, option_id in enumerate(response.ranking[:2], start=1):
        option = item.option(option_id)
        if option.behavior_tag != "constructive" and place < option.key_rank:
            tags.append(option.behavior_tag)
    return tags


def construct_proficiency(scores: Sequence[ItemScore]) -> tuple[str, str]:
    """Proficiency for one construct and a plain description of the rule that decided it."""
    if not scores:
        raise ScoringError("no items to score for this construct")

    k = len(scores)
    total_d = sum(s.discordant_pairs for s in scores)
    red_flags = sum(1 for s in scores if s.red_flag)
    strategic = [s for s in scores if s.tier == "Strategic" and s.answered]
    mean_d = f"mean d {total_d}/{k}"

    blockers = []
    if total_d > ADVANCED_MAX_MEAN_D * k:
        blockers.append(f"{mean_d} > {ADVANCED_MAX_MEAN_D}")
    if not strategic:
        blockers.append("no Strategic item answered")
    elif max(s.discordant_pairs for s in strategic) > ADVANCED_MAX_STRATEGIC_D:
        blockers.append(f"Strategic item d = {max(s.discordant_pairs for s in strategic)}")
    if red_flags:
        blockers.append(f"{red_flags} red flag(s)")

    if not blockers:
        return "Advanced", f"Advanced: {mean_d} <= 1, Strategic item d <= 1, no red flags"

    not_advanced = "; ".join(blockers)
    if total_d <= INTERMEDIATE_MAX_MEAN_D * k and red_flags <= INTERMEDIATE_MAX_RED_FLAGS:
        return "Intermediate", f"Intermediate: {mean_d} <= 2, <= 1 red flag (not Advanced: {not_advanced})"
    return "Beginner", f"Beginner: not Intermediate ({mean_d}, {red_flags} red flag(s))"


def score_submission(
    submission: SoftSkillSubmission,
    bank: Mapping[str, SJTItem],
) -> SoftSkillScoringResult:
    seen: set[str] = set()
    by_construct: dict[str, list[ItemScore]] = defaultdict(list)
    construct_tags: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    test_tags: dict[str, list[str]] = defaultdict(list)

    for response in submission.responses:
        if response.item_id in seen:
            raise ScoringError(f"item {response.item_id} answered more than once")
        seen.add(response.item_id)

        item = bank.get(response.item_id)
        if item is None:
            raise ScoringError(f"item {response.item_id} is not in the bank")
        if item.status not in SCORABLE_STATUSES:
            raise ScoringError(f"item {response.item_id} has status {item.status} and cannot be scored")

        score = score_item(item, response)
        by_construct[item.construct_id].append(score)
        for tag in overrated_tags(item, response):
            construct_tags[item.construct_id][tag].append(item.item_id)
            test_tags[tag].append(item.item_id)

    constructs = []
    for construct_id, scores in by_construct.items():
        level, rule = construct_proficiency(scores)
        tier_scores: dict[str, list[float]] = defaultdict(list)
        for s in scores:
            tier_scores[s.tier].append(s.score)
        evidence = {
            tag: ids
            for tag, ids in construct_tags[construct_id].items()
            if len(ids) >= CONSTRUCT_PATTERN_MIN_ITEMS
        }
        constructs.append(
            ConstructResult(
                construct_id=construct_id,
                items_scored=len(scores),
                mean_score=sum(s.score for s in scores) / len(scores),
                tier_scores={t: sum(v) / len(v) for t, v in tier_scores.items()},
                red_flags=sum(1 for s in scores if s.red_flag),
                proficiency=level,
                rule_applied=rule,
                patterns=sorted(evidence),
                pattern_evidence=evidence,
                item_scores=scores,
            )
        )

    cross = {tag: ids for tag, ids in test_tags.items() if len(ids) >= CROSS_TEST_PATTERN_MIN_ITEMS}
    logger.info(
        "Scored soft-skill submission for employee %s: %d constructs, %d items",
        submission.employee_id, len(constructs), len(seen),
    )
    return SoftSkillScoringResult(
        employee_id=submission.employee_id,
        assessment_id=submission.assessment_id,
        form_id=submission.form_id,
        scoring_version=SCORING_VERSION,
        constructs=constructs,
        cross_test_patterns=cross,
    )
