import pytest

from app.soft_skills.bank import load_bank, save_bank
from app.soft_skills.bank_builder import build_bank, item_id_for, plan_targets, tension_for
from app.soft_skills.generator import QuotaExhausted

from .helpers import make_item
from .test_generator import critic_json, draft_json

pytestmark = pytest.mark.unit


class ScriptedLLM:
    """Returns a valid draft and critic response forever, or raises after `limit` calls."""

    def __init__(self, limit=None, scenario=None):
        self.calls = 0
        self.limit = limit
        self.draft = draft_json(**({"scenario": scenario} if scenario else {}))

    def __call__(self, system, prompt, schema, temperature):
        self.calls += 1
        if self.limit is not None and self.calls > self.limit:
            raise QuotaExhausted("daily quota")
        return self.draft if schema.__name__ == "DraftItem" else critic_json(self.draft)


def test_plan_targets():
    targets = plan_targets(2, ["collaboration"])
    assert targets == [
        ("collaboration", "Foundational", 1), ("collaboration", "Foundational", 2),
        ("collaboration", "CrossFunctional", 1), ("collaboration", "CrossFunctional", 2),
        ("collaboration", "Strategic", 1), ("collaboration", "Strategic", 2),
    ]
    assert len(plan_targets(5)) == 120
    with pytest.raises(ValueError):
        plan_targets(1, ["charisma"])


def test_tensions_rotate():
    assert tension_for("collaboration", "Foundational", 1) != tension_for("collaboration", "Foundational", 2)
    assert tension_for("collaboration", "Foundational", 1) != tension_for("collaboration", "Strategic", 1)


def test_builds_and_skips_existing(tmp_path):
    bank = tmp_path / "bank.jsonl"
    save_bank([make_item(item_id="COL-F-001", tier="Foundational")], bank)
    llm = ScriptedLLM()
    stats = build_bank(llm, bank, plan_targets(2, ["collaboration"]))
    assert stats.skipped == 1 and stats.generated == 5 and stats.passed == 5
    ids = [i.item_id for i in load_bank(bank)]
    assert ids == sorted(item_id_for("collaboration", t, n) for t in ("Foundational", "CrossFunctional", "Strategic") for n in (1, 2))
    # second run does nothing
    again = build_bank(ScriptedLLM(), bank, plan_targets(2, ["collaboration"]))
    assert again.generated == 0 and again.skipped == 6


def test_quota_stop_keeps_what_was_saved(tmp_path):
    bank = tmp_path / "bank.jsonl"
    stats = build_bank(ScriptedLLM(limit=4), bank, plan_targets(2, ["collaboration"]))
    assert stats.stopped_by_quota
    assert stats.generated == 2
    assert len(load_bank(bank)) == 2


def test_failed_items_kept_and_retried_only_on_request(tmp_path):
    bank = tmp_path / "bank.jsonl"
    stats = build_bank(ScriptedLLM(scenario="Far too short."), bank, plan_targets(1, ["collaboration"]), max_attempts=1)
    assert stats.failed == 3
    assert {i.status for i in load_bank(bank)} == {"LINT_FAILED"}
    assert build_bank(ScriptedLLM(), bank, plan_targets(1, ["collaboration"])).generated == 0
    retried = build_bank(ScriptedLLM(), bank, plan_targets(1, ["collaboration"]), retry_failed=True)
    assert retried.passed == 3


def test_service_outage_stops_cleanly(tmp_path):
    from app.soft_skills.generator import ServiceUnavailable

    def down(system, prompt, schema, temperature):
        raise ServiceUnavailable("503 high demand")

    bank = tmp_path / "bank.jsonl"
    stats = build_bank(down, bank, plan_targets(1, ["collaboration"]))
    assert stats.stopped_by_quota and stats.generated == 0
    assert load_bank(bank) == []
