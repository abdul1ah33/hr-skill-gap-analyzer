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
