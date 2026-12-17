import pytest
from pydantic import ValidationError

from app.soft_skills.constructs import CONSTRUCT_BY_CODE, CONSTRUCTS
from app.soft_skills.schemas import ItemResponse, SJTItem

from .helpers import item_dict, make_item

pytestmark = pytest.mark.unit


def test_valid_item_round_trips_json():
    item = make_item()
    again = SJTItem.model_validate_json(item.model_dump_json())
    assert again == item
    assert item.key == {"A": 1, "B": 2, "C": 3, "D": 4}
    assert item.band_of("A") == "Optimal"
    assert item.band_of("D") == "Counterproductive"


def test_duplicate_key_ranks_rejected():
    data = item_dict()
    data["options"][1]["key_rank"] = 1
    with pytest.raises(ValidationError):
        SJTItem.model_validate(data)


def test_three_options_rejected():
    data = item_dict()
    data["options"] = data["options"][:3]
    with pytest.raises(ValidationError):
        SJTItem.model_validate(data)


def test_duplicate_option_ids_rejected():
    data = item_dict()
    data["options"][1]["option_id"] = "A"
    with pytest.raises(ValidationError):
        SJTItem.model_validate(data)


def test_behavioural_instruction_rejected():
    with pytest.raises(ValidationError):
        SJTItem.model_validate(item_dict(instruction="What would you do in this situation?"))


def test_item_id_must_match_construct_and_tier():
    with pytest.raises(ValidationError):
        SJTItem.model_validate(item_dict(construct_id="dependability"))
    with pytest.raises(ValidationError):
        SJTItem.model_validate(item_dict(tier="Strategic"))
    with pytest.raises(ValidationError):
        SJTItem.model_validate(item_dict(item_id="COL-C-1"))


def test_rank1_option_cannot_carry_negative_tag():
    data = item_dict()
    data["options"][0]["behavior_tag"] = "avoidant"
    with pytest.raises(ValidationError):
        SJTItem.model_validate(data)


@pytest.mark.parametrize("ranking", [["A", "A", "B", "C"], ["A", "B", "C", "E"], ["A", "B", "C"]])
def test_invalid_rankings_rejected(ranking):
    with pytest.raises(ValidationError):
        ItemResponse(item_id="COL-C-001", ranking=ranking)


def test_unanswered_response_allowed():
    assert ItemResponse(item_id="COL-C-001", ranking=None).ranking is None


def test_all_eight_constructs_with_unique_codes():
    assert len(CONSTRUCTS) == 8
    assert len(CONSTRUCT_BY_CODE) == 8
    for construct in CONSTRUCTS.values():
        assert set(construct.behavioral_anchors) == {"Beginner", "Intermediate", "Advanced"}
        assert construct.anchors
        assert construct.level_elements == tuple(a.element_id for a in construct.anchors)
        for anchor in construct.anchors:  # current O*NET codes: Skills 2.*, revised Work Styles 1.D.*
            assert anchor.element_id.startswith("2." if anchor.domain == "Skill" else "1.D.")
