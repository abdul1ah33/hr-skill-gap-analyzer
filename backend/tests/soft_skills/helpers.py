"""Shared builders for soft-skills tests."""
from __future__ import annotations

import copy

from app.soft_skills.schemas import KNOWLEDGE_INSTRUCTION, SJTItem

CLEAN_ITEM: dict = {
    "item_id": "COL-C-001",
    "construct_id": "collaboration",
    "tier": "CrossFunctional",
    "tension_type": "missed handoff",
    "scenario": (
        "You and a colleague from another team share a deadline on a joint project. Two days before it is due, "
        "you notice that your colleague's part has not moved forward since last week. Your own part is almost "
        "done. Your manager has asked for a short update tomorrow morning. Your colleague has seemed busy and "
        "has not answered your last two messages. If the joint work is late, both teams will have to delay the "
        "next stage of the project."
    ),
    "instruction": KNOWLEDGE_INSTRUCTION,
    "options": [
        {
            "option_id": "A",
            "text": "Call your colleague today, ask what is blocking their part, and agree together on a plan "
                    "to share with your manager tomorrow.",
            "key_rank": 1,
            "behavior_tag": "constructive",
            "rationale": "Opens direct dialogue, finds the cause and gives the manager an accurate, shared picture.",
            "blindspot_if_overrated": None,
            "blindspot_if_underrated": "Under-values direct contact as the fastest way to unblock shared work.",
        },
        {
            "option_id": "B",
            "text": "Finish your own part early, then offer to take over a small piece of your colleague's "
                    "work so the deadline is met.",
            "key_rank": 2,
            "behavior_tag": "tactical",
            "rationale": "Protects the deadline but skips finding out why the work stalled.",
            "blindspot_if_overrated": "Rescues the task without fixing the coordination problem.",
            "blindspot_if_underrated": "Misses the value of practical help under time pressure.",
        },
        {
            "option_id": "C",
            "text": "Wait until tomorrow's update, since your colleague may still be on track, and mention "
                    "the project only if your manager asks.",
            "key_rank": 3,
            "behavior_tag": "avoidant",
            "rationale": "Delays a visible risk and leaves the manager uninformed.",
            "blindspot_if_overrated": "Treats silence as safety when a shared deadline is at risk.",
            "blindspot_if_underrated": None,
        },
        {
            "option_id": "D",
            "text": "Tell your manager that your part is done and that any delay will come from your "
                    "colleague's team, not from you.",
            "key_rank": 4,
            "behavior_tag": "deflecting",
            "rationale": "Shifts blame without trying to solve the problem and damages trust across teams.",
            "blindspot_if_overrated": "Protects personal standing at the cost of the shared outcome.",
            "blindspot_if_underrated": None,
        },
    ],
    "status": "LINT_PASSED",
    "version": 1,
}


def item_dict(**overrides) -> dict:
    data = copy.deepcopy(CLEAN_ITEM)
    data.update(overrides)
    return data


def make_item(**overrides) -> SJTItem:
    return SJTItem.model_validate(item_dict(**overrides))
