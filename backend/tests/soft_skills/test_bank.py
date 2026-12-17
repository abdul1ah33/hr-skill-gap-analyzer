import pytest

from app.soft_skills.bank import load_bank, save_bank

from .helpers import make_item

pytestmark = pytest.mark.unit


def test_round_trip_sorted(tmp_path):
    path = tmp_path / "bank.jsonl"
    items = [make_item(item_id="COL-S-001", tier="Strategic"), make_item()]
    save_bank(items, path)
    loaded = load_bank(path)
    assert [i.item_id for i in loaded] == ["COL-C-001", "COL-S-001"]
    assert loaded[0] == items[1]


def test_missing_file_is_empty(tmp_path):
    assert load_bank(tmp_path / "none.jsonl") == []


def test_duplicates_and_bad_lines_rejected(tmp_path):
    path = tmp_path / "bank.jsonl"
    line = make_item().model_dump_json()
    path.write_text(line + "\n" + line + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_bank(path)
    path.write_text(line + "\n{not json}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        load_bank(path)


def test_committed_golden_items_are_valid_and_lint_clean():
    from app.soft_skills.bank import BANK_PATH, GOLDEN_PATH
    from app.soft_skills.linter import lint_item

    golden = load_bank(GOLDEN_PATH)
    assert {(i.construct_id, i.tier) for i in golden} == {
        ("dependability", "Foundational"), ("conflict_negotiation", "CrossFunctional"), ("integrity", "Strategic"),
    }
    for item in golden:
        assert lint_item(item).passed
    bank_ids = {i.item_id for i in load_bank(BANK_PATH)}
    assert {i.item_id for i in golden} <= bank_ids
    # the best answer is not always the same letter
    assert len({next(o.option_id for o in i.options if o.key_rank == 1) for i in golden}) > 1
