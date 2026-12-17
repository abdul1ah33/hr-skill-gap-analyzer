"""
Blinded SME review of the SJT bank.

    # from backend/
    # 1. Write one CSV per reviewer (send each reviewer only their own CSV and README.txt)
    python -m app.scripts.sjt_sme_review export --raters r1,r2,r3,r4,r5 --out sme_round1 --seed 2026

    # 2. Put the returned CSVs back in the same folder, then score them and update the bank
    python -m app.scripts.sjt_sme_review apply --packet sme_round1

Items are promoted to SME_VALIDATED when Kendall's W >= 0.70 and the reviewers'
average order puts the key's best option first and its worst option last;
otherwise they are marked SME_REVISE. Use 5 reviewers (3 minimum).
"""
import argparse
import sys
from pathlib import Path

from app.soft_skills.bank import BANK_PATH, load_bank, save_bank
from app.soft_skills.validation.sme_packet import (
    DEFAULT_MIN_RATERS,
    DEFAULT_THRESHOLD,
    EXPORTABLE_STATUSES,
    apply_sme_ratings,
    export_packet,
    load_ratings,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bank", type=Path, default=BANK_PATH)
    sub = parser.add_subparsers(dest="command", required=True)

    export = sub.add_parser("export", help="write blinded review files")
    export.add_argument("--raters", required=True, help="comma-separated reviewer ids, e.g. r1,r2,r3")
    export.add_argument("--out", type=Path, required=True)
    export.add_argument("--seed", type=int, required=True)
    export.add_argument("--items", help="comma-separated item ids (default: all lint-passed items)")

    apply = sub.add_parser("apply", help="score returned review files and update the bank")
    apply.add_argument("--packet", type=Path, required=True)
    apply.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    apply.add_argument("--min-raters", type=int, default=DEFAULT_MIN_RATERS)

    args = parser.parse_args()
    items = load_bank(args.bank)
    if not items:
        print(f"No items in {args.bank}", file=sys.stderr)
        return 1

    if args.command == "export":
        chosen = [i for i in items if i.status in EXPORTABLE_STATUSES]
        if args.items:
            wanted = {s.strip() for s in args.items.split(",")}
            chosen = [i for i in chosen if i.item_id in wanted]
        raters = [r.strip() for r in args.raters.split(",") if r.strip()]
        if len(raters) < DEFAULT_MIN_RATERS:
            print(f"At least {DEFAULT_MIN_RATERS} reviewers are needed (5 recommended).", file=sys.stderr)
            return 1
        out = export_packet(chosen, raters, args.out, args.seed)
        print(f"Wrote review files for {len(chosen)} items and {len(raters)} reviewers to {out}")
        print("Send each reviewer their rater_<id>.csv and README.txt. Keep packet_key.json private.")
        return 0

    ratings = load_ratings(args.packet)
    updated = apply_sme_ratings(items, ratings, args.threshold, args.min_raters)
    save_bank(updated, args.bank)
    for item in updated:
        if item.item_id in ratings and item.sme:
            s = item.sme
            print(
                f"{item.item_id}: {item.status:13} W={s.kendall_w:.2f} p={s.p_value:.3f} "
                f"raters={s.n_raters} key_match={s.key_match}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
