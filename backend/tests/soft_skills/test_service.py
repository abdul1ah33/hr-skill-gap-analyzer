import pytest

from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.schemas import ItemResponse, SoftSkillSubmission
from app.soft_skills.service import assemble_form, evaluate_soft_skills

from .helpers import make_item

pytestmark = pytest.mark.unit

TIERS = (("F", "Foundational"), ("C", "CrossFunctional"), ("S", "Strategic"))


def full_bank(status="SME_VALIDATED", per_slot=2):
    items = []
    for construct in CONSTRUCTS.values():
        for code, tier in TIERS:
            for n in range(1, per_slot + 1):
                items.append(make_item(item_id=f"{construct.code}-{code}-{n:03d}", construct_id=construct.id,
                                       tier=tier, status=status))
    return items


def test_form_has_one_item_per_construct_and_tier():
    form = assemble_form(full_bank(), seed="emp-7")
    assert len(form) == 24
    assert len({(i.construct_id, i.tier) for i in form}) == 24
    assert [i.item_id for i in form] == [i.item_id for i in assemble_form(full_bank(), seed="emp-7")]
    assert [i.item_id for i in form] != [i.item_id for i in assemble_form(full_bank(), seed="emp-8")]


def test_form_needs_validated_items_unless_allowed():
    with pytest.raises(ValueError, match="no usable items"):
        assemble_form(full_bank(status="LINT_PASSED"), seed=1)
    assert len(assemble_form(full_bank(status="LINT_PASSED"), seed=1, allow_unvalidated=True)) == 24


def test_evaluate_produces_separate_section_with_onet_levels():
    form = assemble_form(full_bank(), seed=1, constructs=["collaboration"])
    submission = SoftSkillSubmission(
        employee_id=5, form_id="f1",
        responses=[ItemResponse(item_id=i.item_id, ranking=["A", "B", "C", "D"]) for i in form],
    )
    section = evaluate_soft_skills(
        submission, {i.item_id: i for i in form}, position_title="Software Developers", overrides={},
    )
    assert section.occupation == "Software Developers"
    [gap] = section.constructs
    assert gap.assessed_level == "Advanced"
    assert gap.required_level_provenance.soc_code == "15-1252.00"
    assert gap.status == "matched"


def test_evaluate_without_occupation_match_still_reports():
    form = assemble_form(full_bank(), seed=1, constructs=["collaboration"])
    submission = SoftSkillSubmission(
        employee_id=5, form_id="f1",
        responses=[ItemResponse(item_id=i.item_id, ranking=["D", "C", "B", "A"]) for i in form],
    )
    section = evaluate_soft_skills(submission, {i.item_id: i for i in form}, position_title="Xyzzy", overrides={})
    assert section.occupation is None
    assert section.constructs[0].status == "no_requirement"
    assert section.report.improvement_areas
