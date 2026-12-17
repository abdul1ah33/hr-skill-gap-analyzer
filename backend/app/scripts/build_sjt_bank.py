"""
Generate the universal SJT bank with Gemini (resumable).

    # from backend/
    python -m app.scripts.build_sjt_bank --dry-run                  # list the slots still to fill
    python -m app.scripts.build_sjt_bank                            # 5 items per tier per construct = 120
    python -m app.scripts.build_sjt_bank --constructs integrity --per-tier 2
    python -m app.scripts.build_sjt_bank --retry-failed             # regenerate LINT_FAILED items

Each item is drafted, reviewed by an adversarial critic call and linted, then saved
to app/soft_skills/data/sjt_bank.jsonl straight away. Slots that already have an item
are skipped, so the script can be re-run after an interruption or a quota stop
(exit code 2). Generated items are drafts for SME review (sjt_sme_review), not
validated items.
"""
import argparse
import logging
import os
import sys
from pathlib import Path

from app.soft_skills.bank import BANK_PATH, load_bank
from app.soft_skills.bank_builder import build_bank, item_id_for, plan_targets
from app.soft_skills.generator import DEFAULT_MODELS, FallbackLLM, gemini_llm

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
for noisy in ("httpx", "httpcore", "google_genai"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bank", type=Path, default=BANK_PATH)
    parser.add_argument("--per-tier", type=int, default=5, help="items per construct and tier (default 5)")
    parser.add_argument("--constructs", help="comma-separated construct ids (default: all 8)")
    parser.add_argument("--model", default=",".join(DEFAULT_MODELS),
                        help="comma-separated Gemini models, tried in order when one is unavailable or out of quota")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--max-attempts", type=int, default=4)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    constructs = [c.strip() for c in args.constructs.split(",")] if args.constructs else None
    targets = plan_targets(args.per_tier, constructs)
    existing = {i.item_id: i.status for i in load_bank(args.bank)}
    todo = [
        t for t in targets
        if item_id_for(*t) not in existing or (args.retry_failed and existing[item_id_for(*t)] == "LINT_FAILED")
    ]
    print(f"{len(targets)} slots, {len(targets) - len(todo)} already filled, {len(todo)} to generate")
    if args.dry_run:
        for t in todo:
            print(" ", item_id_for(*t), t[0], t[1])
        return 0

    from dotenv import load_dotenv
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY is not set", file=sys.stderr)
        return 1

    stats = build_bank(
        FallbackLLM([gemini_llm(api_key, model=m.strip()) for m in args.model.split(",") if m.strip()]),
        args.bank,
        todo,
        seed=args.seed,
        max_attempts=args.max_attempts,
        retry_failed=args.retry_failed,
    )
    print(
        f"Generated {stats.generated} (lint passed {stats.passed}, failed {stats.failed}), "
        f"skipped {stats.skipped}, errors {len(stats.errors)}"
    )
    for error in stats.errors:
        print("  ", error)
    if stats.stopped_by_quota:
        print("Stopped: Gemini quota used up or service unavailable. Run the same command again later to continue.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
