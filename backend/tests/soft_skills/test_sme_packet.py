import csv
import json

import pytest

from app.soft_skills.validation.sme_packet import (
    LABELS,
    apply_sme_ratings,
    export_packet,
    load_ratings,
)

from .helpers import make_item

pytestmark = pytest.mark.unit


def items():
    return [make_item(), make_item(item_id="COL-S-001", tier="Strategic")]


def read_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fill(packet_dir, rater, rankings_by_item):
    """Write ranks into a rater file. rankings_by_item: item_id -> {option_id: rank}."""
    key = json.loads((packet_dir / "packet_key.json").read_text(encoding="utf-8"))
    path = packet_dir / f"rater_{rater}.csv"
    rows = read_rows(path)
    for row in rows:
        option_id = key["raters"][rater][row["item_id"]][row["label"]]
        row["rank"] = str(rankings_by_item[row["item_id"]][option_id])
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_packet_hides_the_key(tmp_path):
    packet = export_packet(items(), ["r1", "r2"], tmp_path, seed=7)
    rows = read_rows(packet / "rater_r1.csv")
    assert set(rows[0]) == {"item_id", "scenario", "label", "action", "rank"}
    assert {r["label"] for r in rows} == set(LABELS)
    assert all(r["rank"] == "" for r in rows)
    text = (packet / "rater_r1.csv").read_text(encoding="utf-8-sig")
    for leaked in ("constructive", "deflecting", "Optimal", "key_rank", "rationale"):
        assert leaked not in text
    assert (packet / "README.txt").exists()


def test_orders_differ_between_raters_and_are_reproducible(tmp_path):
    many = [make_item(item_id=f"COL-C-{i:03d}") for i in range(1, 9)]
    export_packet(many, ["r1", "r2"], tmp_path / "a", seed=7)
    export_packet(many, ["r1", "r2"], tmp_path / "b", seed=7)
    key_a = json.loads((tmp_path / "a" / "packet_key.json").read_text())
    key_b = json.loads((tmp_path / "b" / "packet_key.json").read_text())
    assert key_a["raters"] == key_b["raters"]
    assert key_a["raters"]["r1"] != key_a["raters"]["r2"]


def test_round_trip_promotes_consistent_item_and_flags_disputed(tmp_path):
    item_ok, item_disputed = items()
    packet = export_packet([item_ok, item_disputed], ["r1", "r2", "r3"], tmp_path, seed=1)
    agree = {"A": 1, "B": 2, "C": 3, "D": 4}
    for rater, disputed in (
        ("r1", {"A": 3, "B": 1, "C": 4, "D": 2}),
        ("r2", {"A": 1, "B": 4, "C": 2, "D": 3}),
        ("r3", {"A": 4, "B": 2, "C": 1, "D": 3}),
    ):
        fill(packet, rater, {item_ok.item_id: agree, item_disputed.item_id: disputed})

    ratings = load_ratings(packet)
    assert len(ratings[item_ok.item_id]) == 3
    updated = {i.item_id: i for i in apply_sme_ratings([item_ok, item_disputed], ratings)}
    assert updated[item_ok.item_id].status == "SME_VALIDATED"
    assert updated[item_ok.item_id].sme.kendall_w == pytest.approx(1.0)
    assert updated[item_ok.item_id].sme.key_match is True
    assert updated[item_disputed.item_id].status == "SME_REVISE"


def test_high_agreement_on_a_different_best_option_needs_revision(tmp_path):
    item = make_item()
    packet = export_packet([item], ["r1", "r2", "r3"], tmp_path, seed=3)
    swapped = {"A": 2, "B": 1, "C": 3, "D": 4}  # SMEs agree B, not A, is best
    for rater in ("r1", "r2", "r3"):
        fill(packet, rater, {item.item_id: swapped})
    [updated] = apply_sme_ratings([item], load_ratings(packet))
    assert updated.sme.kendall_w == pytest.approx(1.0)
    assert updated.sme.key_match is False
    assert updated.status == "SME_REVISE"


def test_too_few_raters_leaves_item_unchanged(tmp_path):
    item = make_item()
    packet = export_packet([item], ["r1", "r2"], tmp_path, seed=3)
    for rater in ("r1", "r2"):
        fill(packet, rater, {item.item_id: {"A": 1, "B": 2, "C": 3, "D": 4}})
    [updated] = apply_sme_ratings([item], load_ratings(packet))
    assert updated.status == "LINT_PASSED" and updated.sme is None


def test_unreturned_rater_files_are_skipped(tmp_path):
    item = make_item()
    packet = export_packet([item], ["r1", "r2", "r3"], tmp_path, seed=3)
    fill(packet, "r1", {item.item_id: {"A": 1, "B": 2, "C": 3, "D": 4}})
    assert len(load_ratings(packet)[item.item_id]) == 1


@pytest.mark.parametrize("bad", ["0", "5", "x", "2"])
def test_invalid_ranks_rejected(tmp_path, bad):
    item = make_item()
    packet = export_packet([item], ["r1"], tmp_path, seed=3)
    fill(packet, "r1", {item.item_id: {"A": 1, "B": 2, "C": 3, "D": 4}})
    path = packet / "rater_r1.csv"
    rows = read_rows(path)
    rows[0]["rank"] = bad if bad != "2" else rows[1]["rank"]  # "2" case: duplicate rank
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="rater_r1.csv"):
        load_ratings(packet)


def test_unknown_item_in_ratings_rejected(tmp_path):
    item = make_item()
    packet = export_packet([item], ["r1"], tmp_path, seed=3)
    fill(packet, "r1", {item.item_id: {"A": 1, "B": 2, "C": 3, "D": 4}})
    path = packet / "rater_r1.csv"
    text = path.read_text(encoding="utf-8-sig").replace(item.item_id, "COL-C-999")
    path.write_text(text, encoding="utf-8-sig")
    with pytest.raises(ValueError, match="COL-C-999"):
        load_ratings(packet)


def test_draft_items_cannot_be_exported(tmp_path):
    with pytest.raises(ValueError):
        export_packet([make_item(status="DRAFT")], ["r1"], tmp_path, seed=1)
