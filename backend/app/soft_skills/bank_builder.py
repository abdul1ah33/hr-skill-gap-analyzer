"""
Resumable batch generation of the SJT bank.

Targets are (construct, tier, number) slots, e.g. COL-S-004. A slot that already has
an item in the bank is skipped, so an interrupted run continues where it stopped.
The bank is saved after every item. Items that failed the linter stay in the bank
as LINT_FAILED (the record of what was tried) and are regenerated only with
retry_failed=True. A GenerationStopped error (quota used up, or Gemini unavailable after retries) stops the run; everything generated so far
is already saved.
"""
from __future__ import annotations

import logging
import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from app.soft_skills.bank import load_bank, save_bank
from app.soft_skills.constructs import CONSTRUCTS, TIER_CODES
from app.soft_skills.generator import TENSIONS, GenerationStopped, LLMCall, generate_item

logger = logging.getLogger(__name__)

TIERS = ("Foundational", "CrossFunctional", "Strategic")


@dataclass
class BuildStats:
    generated: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    stopped_by_quota: bool = False


def item_id_for(construct_id: str, tier: str, number: int) -> str:
    return f"{CONSTRUCTS[construct_id].code}-{TIER_CODES[tier]}-{number:03d}"


def plan_targets(per_tier: int, constructs: Sequence[str] | None = None) -> list[tuple[str, str, int]]:
    chosen = list(constructs) if constructs else list(CONSTRUCTS)
    unknown = [c for c in chosen if c not in CONSTRUCTS]
    if unknown:
        raise ValueError(f"unknown constructs: {unknown}")
    return [(c, t, n) for c in chosen for t in TIERS for n in range(1, per_tier + 1)]


def tension_for(construct_id: str, tier: str, number: int) -> str:
    """Rotate through the construct's tensions so tiers and numbers get different situations."""
    tensions = TENSIONS[construct_id]
    return tensions[(number - 1 + TIERS.index(tier) * 2) % len(tensions)]


def _first_sentence(text: str) -> str:
    return text.split(". ")[0].strip()[:160]


def build_bank(
    llm: LLMCall,
    bank_path: Path,
    targets: Sequence[tuple[str, str, int]],
    seed: int = 2026,
    max_attempts: int = 4,
    retry_failed: bool = False,
    model_name: str | None = None,
) -> BuildStats:
    items = {i.item_id: i for i in load_bank(bank_path)}
    stats = BuildStats()

    for construct_id, tier, number in targets:
        item_id = item_id_for(construct_id, tier, number)
        existing = items.get(item_id)
        if existing and not (retry_failed and existing.status == "LINT_FAILED"):
            stats.skipped += 1
            continue

        avoid = [_first_sentence(i.scenario) for i in items.values() if i.construct_id == construct_id]
        try:
            item = generate_item(
                construct_id, tier, number, llm,
                tension=tension_for(construct_id, tier, number),
                rng=random.Random(f"{seed}:{item_id}"),
                max_attempts=max_attempts,
                avoid=avoid,
                model_name=model_name,
            )
        except GenerationStopped as e:  # quota used up or Gemini unavailable
            logger.warning("Stopping: %s. Run again later to continue.", e)
            stats.stopped_by_quota = True
            break
        except RuntimeError as e:
            logger.error("%s: %s", item_id, e)
            stats.errors.append(f"{item_id}: {e}")
            continue

        items[item_id] = item
        save_bank(items.values(), bank_path)
        stats.generated += 1
        if item.status == "LINT_PASSED":
            stats.passed += 1
        else:
            stats.failed += 1
        logger.info("%s -> %s", item_id, item.status)

    return stats
