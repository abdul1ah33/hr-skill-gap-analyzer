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
PERFECT, ONE, TWO, THREE = (
    ["A", "B", "C", "D"], ["B", "A", "C", "D"], ["B", "C", "A", "D"], ["C", "B", "A", "D"],
)


@pytest.mark.parametrize(
    "first, second, level",
    [
        (PERFECT, PERFECT, "Advanced"),
        (PERFECT, ONE, "Advanced"),
        (ONE, ONE, "Intermediate"),
        (ONE, TWO, "Intermediate"),
        (TWO, TWO, "Beginner"),
        (TWO, THREE, "Beginner"),
        (THREE, THREE, None),  # what a random ranking averages
    ],
)
def test_level_of_two_situations(first, second, level):
    assert construct_proficiency([scored(first), scored(second, "Strategic")])[0] == level


def test_a_red_flag_can_never_be_advanced():
    assert construct_proficiency([scored(PERFECT), scored(["A", "D", "B", "C"])])[0] == "Intermediate"


def test_an_unanswered_situation_counts_as_all_wrong():
    assert construct_proficiency([scored(PERFECT), scored(None)])[0] is None


def test_always_the_shown_order_is_not_a_strategy():
    """Over all 24 orders of the options, a fixed ranking averages chance level."""
    from itertools import permutations
    ds = [discordant_pairs(p, KEY) for p in permutations("ABCD")]
    assert sum(ds) / len(ds) == 3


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
