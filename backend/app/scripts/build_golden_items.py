"""
Write the 3 golden SJT items (calibration examples) to app/soft_skills/data/golden_items.jsonl
and copy them into the bank.

    # from backend/
    python -m app.scripts.build_golden_items

The items were written during the Checkpoint 3 review (by Claude, claude-opus-5-5, acting as the
reviewing psychometrician) after Gemini drafts failed review and the Gemini API was unavailable.
They are the reference standard for realism, neutrality and key defensibility, are shown to
the generator as worked examples, and still need SME review like every other item.
"""
import random
import sys
from datetime import datetime, timezone

from app.soft_skills.bank import BANK_PATH, GOLDEN_PATH, load_bank, save_bank
from app.soft_skills.generator import DraftItem, _to_item
from app.soft_skills.linter import apply_lint
from app.soft_skills.schemas import Provenance

NOTES = (
    "Written in the Checkpoint 3 review by Claude (claude-opus-5-5) as the reviewing psychometrician; "
    "Gemini drafts for these slots failed the key-defensibility review. Needs SME review."
)

GOLDEN = [
    ("dependability", "Foundational", 1, {
        "tension_type": "a mistake in your own work that nobody has noticed yet",
        "scenario": (
            "Last week you sent a short summary of figures to three colleagues, who used it to plan their work "
            "for this month. Today you notice that one of the numbers in your summary is wrong. The error is "
            "small, but it may change how much time one colleague has set aside for a task. Nobody has "
            "mentioned it, and you are busy with a deadline that is due tomorrow afternoon. Fixing the summary "
            "properly would take about an hour."
        ),
        "options": [
            {
                "intended_rank": 1, "behavior_tag": "constructive",
                "text": "Tell all three colleagues today which figure is wrong and when they will get the "
                        "corrected summary, so they can adjust their plans.",
                "rationale": "Owns the error early and gives everyone who relied on the work what they need to "
                             "re-plan, while setting a realistic date for the full fix.",
                "blindspot_if_overrated": None,
                "blindspot_if_underrated": "Treats owning a small mistake as optional or as a cost to be avoided "
                                           "under time pressure.",
            },
            {
                "intended_rank": 2, "behavior_tag": "tactical",
                "text": "Tell only the colleague whose task is affected about the error now, since the others "
                        "are unlikely to rely on that number this month.",
                "rationale": "Protects the person most at risk, but judges for others what they rely on and "
                             "leaves the shared record wrong.",
                "blindspot_if_overrated": "Fixes the visible risk but decides alone what others need to know.",
                "blindspot_if_underrated": "Misses that warning the person most affected is the urgent part.",
            },
            {
                "intended_rank": 3, "behavior_tag": "avoidant",
                "text": "Finish your deadline first and send everyone the corrected summary with a short note "
                        "afterwards, since one more day will not change much.",
                "rationale": "Discloses the error, but puts one's own deadline ahead of colleagues who are "
                             "planning with wrong information.",
                "blindspot_if_overrated": "Delays a warning that costs little to give and matters to others now.",
                "blindspot_if_underrated": "Overlooks that this option still discloses and corrects the error.",
            },
            {
                "intended_rank": 4, "behavior_tag": "deflecting",
                "text": "Change the figure quietly in the shared copy of the summary, since everyone will see "
                        "the right number the next time they open it.",
                "rationale": "Hides the mistake: colleagues who already planned with the wrong number never "
                             "learn they should re-plan, and trust is damaged if it is found later.",
                "blindspot_if_overrated": "Values looking reliable over being reliable; quietly corrected errors "
                                          "still mislead the people who used them.",
                "blindspot_if_underrated": None,
            },
        ],
    }),
    ("conflict_negotiation", "CrossFunctional", 1, {
        "tension_type": "two teams with conflicting priorities for the same week",
        "scenario": (
            "Your team and another team both need the same small group of specialists next week to finish "
            "separate pieces of work. Your team booked their time a month ago. The other team's lead has just "
            "asked your manager to give them the full week instead, saying their work was moved forward by a "
            "client. Your manager has asked you to agree on a plan with the other team's lead directly. Losing "
            "the full week would delay your own work by several days."
        ),
        "options": [
            {
                "intended_rank": 1, "behavior_tag": "constructive",
                "text": "Meet the other lead to compare both deadlines and daily needs, so you can agree on a "
                        "schedule that covers the most urgent work.",
                "rationale": "Moves from positions to interests: finds what each team actually needs and when, "
                             "which often allows a schedule that protects both.",
                "blindspot_if_overrated": None,
                "blindspot_if_underrated": "Overlooks that understanding both sides' real needs usually beats "
                                           "a quick compromise or a ruling from above.",
            },
            {
                "intended_rank": 2, "behavior_tag": "tactical",
                "text": "Offer the other team half of the week straight away, since a quick even split ends the "
                        "disagreement and both teams get some time.",
                "rationale": "Keeps the relationship and ends the conflict, but splits time without checking "
                             "whether half a week meets either team's real needs.",
                "blindspot_if_overrated": "Settles for a split that sounds fair instead of one that works.",
                "blindspot_if_underrated": "Misses the value of a quick, good-faith compromise with a peer.",
            },
            {
                "intended_rank": 3, "behavior_tag": "escalating_early",
                "text": "Ask your manager to decide which team gets the specialists, since managers see the "
                        "wider priorities better than either team lead does.",
                "rationale": "Hands back a decision the manager asked the leads to make, without first trying "
                             "to agree with the peer.",
                "blindspot_if_overrated": "Relies on authority to settle disagreements peers could resolve.",
                "blindspot_if_underrated": "Overlooks that this at least avoids a standoff between the teams.",
            },
            {
                "intended_rank": 4, "behavior_tag": "aggressive",
                "text": "Tell the other lead your booking stands because it was made first, so they should have "
                        "planned their changes around your team's time.",
                "rationale": "Takes a fixed position, ignores a possibly real client need and damages the "
                             "working relationship between the teams.",
                "blindspot_if_overrated": "Treats being first or being right as more important than the shared "
                                          "outcome.",
                "blindspot_if_underrated": None,
            },
        ],
    }),
    ("integrity", "Strategic", 1, {
        "tension_type": "pressure from a senior person to bend a rule",
        "scenario": (
            "A senior manager from another department asks you to approve a request today. One required "
            "document is still missing. The manager says the document is only a formality and will arrive next "
            "week, and that waiting will cost the company an important deal. The rule asks for the document to "
            "stop costly errors, and you are the person who signs these requests. Your own manager is away "
            "until tomorrow and cannot be reached."
        ),
        "options": [
            {
                "intended_rank": 1, "behavior_tag": "constructive",
                "text": "Explain that you cannot approve without the document, and offer to check today whether "
                        "an approved faster route exists for this case.",
                "rationale": "Holds the standard under senior pressure while working on the business problem "
                             "through legitimate channels.",
                "blindspot_if_overrated": None,
                "blindspot_if_underrated": "Sees integrity and helpfulness as a trade-off instead of doing both.",
            },
            {
                "intended_rank": 2, "behavior_tag": "tactical",
                "text": "Refuse to approve the request until the document arrives, since the rule is clear and "
                        "the deal is the other department's concern.",
                "rationale": "Keeps the rule, but treats the company's risk of losing the deal as someone "
                             "else's problem.",
                "blindspot_if_overrated": "Follows the rule without owning the wider outcome.",
                "blindspot_if_underrated": "Misses that holding the rule under pressure is the essential part.",
            },
            {
                "intended_rank": 3, "behavior_tag": "escalating_early",
                "text": "Tell the senior manager's own boss about the request today, since pressure to skip a "
                        "required check should be raised with someone higher up.",
                "rationale": "Protects the rule but escalates over the person's head before talking with them, "
                             "and does nothing about the deal.",
                "blindspot_if_overrated": "Uses escalation as a first step, which damages trust across "
                                          "departments.",
                "blindspot_if_underrated": "Overlooks that this option, unlike approving, keeps the rule intact.",
            },
            {
                "intended_rank": 4, "behavior_tag": "rule_bending",
                "text": "Approve the request today on the manager's written promise that the document will "
                        "follow, since the delay could cost the company much more.",
                "rationale": "Breaks a control that exists to prevent costly errors, on the word of the person "
                             "applying pressure; a written promise does not remove the risk.",
                "blindspot_if_overrated": "Lets seniority and short-term gain override a control the person "
                                          "is responsible for.",
                "blindspot_if_underrated": None,
            },
        ],
    }),
]


def build_items():
    items = []
    for construct_id, tier, number, draft in GOLDEN:
        letters = ["A", "B", "C", "D"]
        random.Random(f"2026:{construct_id}:{tier}:{number}").shuffle(letters)
        provenance = Provenance(
            source="llm",
            model="claude-opus-5-5",
            prompt_version="golden-review-2026-12-17",
            critic_passes=0,
            created_at=datetime(2026, 12, 17, tzinfo=timezone.utc),
            notes=NOTES,
        )
        items.append(apply_lint(_to_item(DraftItem.model_validate(draft), construct_id, tier, number, letters,
                                         provenance)))
    return items


def main() -> int:
    items = build_items()
    failed = [i for i in items if not i.lint.passed]
    for item in items:
        print(item.item_id, item.status, [f"{x.code}: {x.message}" for x in item.lint.issues])
    if failed:
        return 1
    save_bank(items, GOLDEN_PATH)
    bank = {i.item_id: i for i in load_bank(BANK_PATH)}
    for item in items:
        bank.setdefault(item.item_id, item)
    save_bank(bank.values(), BANK_PATH)
    print(f"Wrote {len(items)} golden items to {GOLDEN_PATH.name} and the bank")
    return 0


if __name__ == "__main__":
    sys.exit(main())
