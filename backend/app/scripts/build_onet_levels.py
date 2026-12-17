"""
Build app/soft_skills/data/onet_levels.json from the O*NET Skills files.

    # from backend/
    python -m app.scripts.build_onet_levels                       # uses ../datasets/O-net
    python -m app.scripts.build_onet_levels --dataset-dir PATH

Re-run after updating the O*NET files; the output is committed so servers do not
need the (git-ignored) datasets folder.
"""
import argparse
import json
import sys
from pathlib import Path

from app.soft_skills.required_levels import LEVELS_PATH, build_onet_levels

DEFAULT_DATASET_DIR = Path(__file__).resolve().parents[3] / "datasets" / "O-net"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--output", type=Path, default=LEVELS_PATH)
    args = parser.parse_args()

    if not args.dataset_dir.exists():
        print(f"O*NET dataset folder not found: {args.dataset_dir}", file=sys.stderr)
        return 1

    table = build_onet_levels(args.dataset_dir)
    args.output.write_text(json.dumps(table, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(table['occupations'])} occupations to {args.output}")
    for eid, cuts in table["cut_points"].items():
        print(f"  {eid}: cut points {cuts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
