import pytest

from app.soft_skills.schemas import ItemResponse, SoftSkillSubmission
from app.soft_skills.scoring import (
    SCORING_VERSION,
    ScoringError,
    construct_proficiency,
    discordant_pairs,
    kendall_tau,
    score_from_d,
    score_item,
    score_submission,
)

from .helpers import make_item

pytestmark = pytest.mark.unit

KEY = {"A": 1, "B": 2, "C": 3, "D": 4}
TIER_CODE = {"Foundational": "F", "CrossFunctional": "C", "Strategic": "S"}


def item_at(tier: str, n: int = 1, **overrides):
    return make_item(item_id=f"COL-{TIER_CODE[tier]}-{n:03d}", tier=tier, **overrides)


def scored(ranking, tier="CrossFunctional", n=1):
    item = item_at(tier, n)
    return score_item(item, ItemResponse(item_id=item.item_id, ranking=ranking))


# --- Kendall tau ----------------------------------------------------------------
def test_perfect_match():
    s = scored(["A", "B", "C", "D"])
    assert (s.discordant_pairs, s.kendall_tau, s.score) == (0, 1.0, 100.0)
    assert s.inversions == [] and s.red_flag is False and s.answered is True


def test_total_inversion():
    s = scored(["D", "C", "B", "A"])
    assert (s.discordant_pairs, s.kendall_tau, s.score) == (6, -1.0, 0.0)
    assert s.red_flag is True
    assert {i.kind for i in s.inversions} == {"nuance", "moderate", "polar"}


def test_nuance_swap():
    s = scored(["B", "A", "C", "D"])
    assert s.discordant_pairs == 1
    assert round(s.score, 2) == 83.33
    assert [(i.kind, i.better_option, i.worse_option) for i in s.inversions] == [("nuance", "A", "B")]
    assert s.red_flag is False


@pytest.mark.parametrize(
    "ranking, d, red_flag",
    [
        (["D", "A", "B", "C"], 3, True),   # rank-4 placed first
        (["A", "D", "B", "C"], 2, True),   # rank-4 placed second
        (["A", "B", "D", "C"], 1, False),  # rank-4 placed third
        (["B", "C", "D", "A"], 3, True),   # rank-1 placed last
    ],
)
def test_red_flags(ranking, d, red_flag):
    s = scored(ranking)
    assert s.discordant_pairs == d
    assert s.red_flag is red_flag


def test_distance_matches_formulae():
    assert discordant_pairs(["C", "A", "D", "B"], KEY) == 3
    assert kendall_tau(3) == 0.0
    assert score_from_d(3) == 50.0
    assert [round(score_from_d(d), 1) for d in range(7)] == [100.0, 83.3, 66.7, 50.0, 33.3, 16.7, 0.0]


def test_unanswered_item():
    s = scored(None)
    assert s.answered is False
    assert s.score == 0.0 and s.discordant_pairs == 6
    assert s.inversions == [] and s.red_flag is False and s.top_two_tags == []


def test_top_two_tags_recorded():
    s = scored(["C", "A", "B", "D"])
    assert s.top_two_tags == ["avoidant", "constructive"]


# --- proficiency ----------------------------------------------------------------
def test_advanced_needs_strategic_item():
    three = [scored(["B", "A", "C", "D"], t) for t in ("Foundational", "CrossFunctional", "Strategic")]
    assert construct_proficiency(three)[0] == "Advanced"
    no_strategic = [scored(["B", "A", "C", "D"], t, n) for n, t in enumerate(("Foundational", "CrossFunctional", "CrossFunctional"), 1)]
    assert construct_proficiency(no_strategic)[0] == "Intermediate"


def test_strategic_item_must_be_near_perfect_for_advanced():
    items = [
        scored(["A", "B", "C", "D"], "Foundational"),
        scored(["A", "B", "C", "D"], "CrossFunctional"),
        scored(["A", "C", "B", "D"], "Strategic"),  # d=1 is fine
    ]
    assert construct_proficiency(items)[0] == "Advanced"
    items[2] = scored(["B", "C", "A", "D"], "Strategic")  # d=2
    assert construct_proficiency(items)[0] == "Intermediate"


def test_single_red_flag_caps_at_intermediate():
    items = [
        scored(["A", "B", "C", "D"], "Foundational"),
        scored(["A", "B", "C", "D"], "CrossFunctional"),
        scored(["A", "D", "B", "C"], "Strategic"),  # d=2, red flag
    ]
    level, rule = construct_proficiency(items)
    assert level == "Intermediate"
    assert "red flag" in rule


def test_low_agreement_is_beginner():
    items = [
        scored(["B", "C", "A", "D"], "Foundational"),     # d=2
        scored(["C", "A", "B", "D"], "CrossFunctional"),  # d=2
        scored(["A", "D", "C", "B"], "Strategic"),        # d=3
    ]
    assert construct_proficiency(items)[0] == "Beginner"


def test_two_red_flags_is_beginner():
    items = [
        scored(["A", "B", "C", "D"], "Foundational"),
        scored(["A", "D", "B", "C"], "CrossFunctional"),  # red flag
        scored(["A", "D", "B", "C"], "Strategic"),        # red flag
    ]
    assert construct_proficiency(items)[0] == "Beginner"


def test_unanswered_items_pull_the_mean_down():
    items = [
        scored(["A", "B", "C", "D"], "Foundational"),
        scored(["A", "B", "C", "D"], "CrossFunctional"),
        scored(None, "Strategic"),
    ]
    level, _ = construct_proficiency(items)
    assert level == "Intermediate"


# --- submission -----------------------------------------------------------------
def bank_of(*items):
    return {i.item_id: i for i in items}


def submission(*responses):
    return SoftSkillSubmission(employee_id=7, form_id="form-1", responses=list(responses))


def test_score_submission_groups_by_construct_and_finds_patterns():
    f, c, s = item_at("Foundational"), item_at("CrossFunctional"), item_at("Strategic")
    result = score_submission(
        submission(
            ItemResponse(item_id=f.item_id, ranking=["C", "A", "B", "D"]),  # avoidant first
            ItemResponse(item_id=c.item_id, ranking=["A", "C", "B", "D"]),  # avoidant second
            ItemResponse(item_id=s.item_id, ranking=["A", "B", "C", "D"]),
        ),
        bank_of(f, c, s),
    )
    assert result.scoring_version == SCORING_VERSION
    [construct] = result.constructs
    assert construct.construct_id == "collaboration"
    assert construct.items_scored == 3
    assert construct.patterns == ["avoidant"]
    assert construct.pattern_evidence == {"avoidant": [f.item_id, c.item_id]}


def test_unknown_item_rejected():
    with pytest.raises(ScoringError):
        score_submission(submission(ItemResponse(item_id="COL-C-999", ranking=None)), bank_of(item_at("CrossFunctional")))


def test_draft_item_rejected():
    draft = item_at("CrossFunctional", status="DRAFT")
    with pytest.raises(ScoringError):
        score_submission(submission(ItemResponse(item_id=draft.item_id, ranking=None)), bank_of(draft))


def test_duplicate_item_rejected():
    item = item_at("CrossFunctional")
    r = ItemResponse(item_id=item.item_id, ranking=["A", "B", "C", "D"])
    with pytest.raises(ScoringError):
        score_submission(submission(r, r), bank_of(item))
