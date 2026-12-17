import json
import random

import pytest

from app.soft_skills.generator import (
    PROMPT_VERSION,
    TENSIONS,
    DraftItem,
    generate_item,
)

from .helpers import CLEAN_ITEM

pytestmark = pytest.mark.unit


def draft_json(**changes) -> str:
    options = [
        {
            "intended_rank": o["key_rank"],
            "behavior_tag": o["behavior_tag"],
            "text": o["text"],
            "rationale": o["rationale"],
            "blindspot_if_overrated": o["blindspot_if_overrated"],
            "blindspot_if_underrated": o["blindspot_if_underrated"],
        }
        for o in CLEAN_ITEM["options"]
    ]
    data = {"tension_type": "missed handoff", "scenario": CLEAN_ITEM["scenario"], "options": options}
    data.update(changes)
    return json.dumps(data)


def critic_json(draft: str, problems=()) -> str:
    return json.dumps({"key_check": "1>2 clear; 2>3 clear; 3>4 clear", "problems": list(problems),
                       "revised": json.loads(draft)})


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, system, prompt, schema, temperature):
        self.calls.append({"system": system, "prompt": prompt, "schema": schema, "temperature": temperature})
        return self.responses.pop(0)


def test_every_construct_has_tensions():
    assert len(TENSIONS) == 8
    assert all(len(v) >= 5 for v in TENSIONS.values())


def test_generates_linted_item_with_shuffled_letters_and_provenance():
    good = draft_json()
    llm = FakeLLM([good, critic_json(good)])
    item = generate_item("collaboration", "CrossFunctional", 7, llm, rng=random.Random(4), model_name="fake-model")
    assert item.item_id == "COL-C-007"
    assert item.status == "LINT_PASSED"
    assert item.lint.passed
    assert item.provenance.model == "fake-model"
    assert item.provenance.prompt_version == PROMPT_VERSION
    assert item.provenance.critic_passes == 1
    # The critic call reviews the draft
    assert "missed handoff" in llm.calls[1]["prompt"] or CLEAN_ITEM["scenario"][:40] in llm.calls[1]["prompt"]
    assert llm.calls[1]["schema"].__name__ == "CriticReview"


def test_key_letters_vary_with_the_seed():
    best_letters = set()
    for seed in range(12):
        good = draft_json()
        item = generate_item("collaboration", "CrossFunctional", 1, FakeLLM([good, critic_json(good)]),
                             rng=random.Random(seed))
        best_letters.add(next(o.option_id for o in item.options if o.key_rank == 1))
    assert len(best_letters) >= 3


def test_lint_errors_are_fed_back_to_the_critic():
    short = draft_json(scenario="Your colleague missed a handoff. The deadline is close and your manager wants an update.")
    good = draft_json()
    llm = FakeLLM([short, critic_json(short), critic_json(good)])
    item = generate_item("collaboration", "CrossFunctional", 1, llm, rng=random.Random(1), max_attempts=3)
    assert item.status == "LINT_PASSED"
    assert "SCENARIO_LENGTH" in llm.calls[2]["prompt"]
    assert item.provenance.critic_passes == 2


def test_invalid_json_counts_as_an_attempt():
    good = draft_json()
    llm = FakeLLM(["{not json", good, critic_json(good)])
    item = generate_item("collaboration", "CrossFunctional", 1, llm, rng=random.Random(1), max_attempts=3)
    assert item.status == "LINT_PASSED"


def test_bad_rank_structure_counts_as_an_attempt():
    data = json.loads(draft_json())
    data["options"][1]["intended_rank"] = 1
    bad = json.dumps(data)
    good = draft_json()
    llm = FakeLLM([bad, critic_json(bad), good, critic_json(good)])
    item = generate_item("collaboration", "CrossFunctional", 1, llm, rng=random.Random(1), max_attempts=3)
    assert item.status == "LINT_PASSED"


def test_gives_up_after_max_attempts_with_lint_failed_item():
    short = draft_json(scenario="Too short to be a scenario.")
    llm = FakeLLM([short, critic_json(short), critic_json(short)])
    item = generate_item("collaboration", "CrossFunctional", 1, llm, rng=random.Random(1), max_attempts=2)
    assert item.status == "LINT_FAILED"
    assert not item.lint.passed


def test_raises_when_no_valid_item_at_all():
    llm = FakeLLM(["{bad", "{bad"])
    with pytest.raises(RuntimeError):
        generate_item("collaboration", "CrossFunctional", 1, llm, rng=random.Random(1), max_attempts=2)


def test_prompt_carries_construct_tier_and_avoid_list():
    good = draft_json()
    llm = FakeLLM([good, critic_json(good)])
    generate_item("integrity", "Strategic", 1, llm, rng=random.Random(1),
                  tension="pressure from a senior person to bend a rule", avoid=["A supplier offers a gift"])
    prompt = llm.calls[0]["prompt"]
    assert "Integrity & Ethical Judgment" in prompt
    assert "1.D.3.d" in prompt
    assert "Strategic" in prompt
    assert "pressure from a senior person to bend a rule" in prompt
    assert "A supplier offers a gift" in prompt
    assert llm.calls[0]["schema"] is DraftItem


def test_draft_prompt_includes_a_golden_example_from_another_construct():
    from app.soft_skills.bank import GOLDEN_PATH, load_bank

    golden = load_bank(GOLDEN_PATH)
    assert len(golden) == 3
    good = draft_json()
    llm = FakeLLM([good, critic_json(good)])
    generate_item("integrity", "Strategic", 1, llm, rng=random.Random(1))
    prompt = llm.calls[0]["prompt"]
    assert "reviewed example" in prompt
    integrity_scenario = next(i.scenario for i in golden if i.construct_id == "integrity")
    assert integrity_scenario[:40] not in prompt


def test_fallback_switches_model_and_records_the_one_used():
    from app.soft_skills.generator import FallbackLLM, GenerationStopped, QuotaExhausted

    def down(system, prompt, schema, temperature):
        raise QuotaExhausted("daily quota")
    down.model_name = "model-a"

    good = draft_json()
    backup = FakeLLM([good, critic_json(good)])
    backup.model_name = "model-b"
    chain = FallbackLLM([down, backup])
    item = generate_item("collaboration", "Foundational", 1, chain, rng=random.Random(1))
    assert item.provenance.model == "model-b"
    assert chain.index == 1

    with pytest.raises(GenerationStopped):
        FallbackLLM([down])("s", "p", DraftItem, 0.2)


def test_gemini_adapter_retries_a_client_timeout(monkeypatch):
    import types

    import httpx

    from app.soft_skills import generator

    calls = []

    class FakeModels:
        def generate_content(self, **kwargs):
            calls.append(kwargs["model"])
            if len(calls) == 1:
                raise httpx.ReadTimeout("The read operation timed out")
            return types.SimpleNamespace(text='{"ok": 1}')

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)
    monkeypatch.setattr(generator.time, "sleep", lambda s: None)
    llm = generator.gemini_llm("key", model="m", min_interval=0)
    assert llm("s", "p", DraftItem, 0.2) == '{"ok": 1}'
    assert len(calls) == 2
