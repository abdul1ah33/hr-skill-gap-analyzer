import numpy as np
import pytest

from app.soft_skills.schemas import ItemResponse, SoftSkillSubmission
from app.soft_skills.scoring import score_submission
from app.soft_skills.validation.item_analysis import (
    analyse_scale,
    corrected_item_total,
    cronbach_alpha,
    mcdonald_omega,
    option_endorsement,
    score_matrix,
)

from .helpers import make_item

pytestmark = pytest.mark.unit


def test_alpha_parallel_items_is_one():
    base = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    m = np.column_stack([base, base, base])
    assert cronbach_alpha(m) == pytest.approx(1.0)


def test_alpha_hand_computed():
    m = np.array([[1, 2, 2], [2, 2, 3], [3, 4, 3], [4, 4, 5]], dtype=float)
    item_var = m.var(axis=0, ddof=1).sum()
    total_var = m.sum(axis=1).var(ddof=1)
    expected = 3 / 2 * (1 - item_var / total_var)
    assert cronbach_alpha(m) == pytest.approx(expected)


def simulate(n=5000, k=4, loading=0.7, seed=0):
    rng = np.random.default_rng(seed)
    factor = rng.standard_normal(n)
    noise = rng.standard_normal((n, k)) * np.sqrt(1 - loading ** 2)
    return factor[:, None] * loading + noise


def test_omega_recovers_simulated_one_factor_reliability():
    k, loading = 4, 0.7
    expected = (k * loading) ** 2 / ((k * loading) ** 2 + k * (1 - loading ** 2))  # 0.7935
    assert mcdonald_omega(simulate(k=k, loading=loading)) == pytest.approx(expected, abs=0.02)


def test_corrected_item_total_flags_a_bad_item():
    m = simulate(n=2000, k=4)
    rng = np.random.default_rng(1)
    m = np.column_stack([m, rng.standard_normal(2000)])  # unrelated fifth item
    r = corrected_item_total(m)
    assert r[4] < 0.1
    assert all(v > 0.4 for v in r[:4])


def test_zero_variance_item_excluded_and_reported():
    m = simulate(n=300, k=3)
    m = np.column_stack([m, np.full(300, 50.0)])
    analysis = analyse_scale(m, ["i1", "i2", "i3", "i4"])
    assert analysis.excluded_zero_variance == ["i4"]
    assert analysis.items_used == ["i1", "i2", "i3"]
    assert analysis.alpha is not None and 0 < analysis.alpha < 1
    assert set(analysis.alpha_if_deleted) == {"i1", "i2", "i3"}


def test_too_few_items_or_people_gives_none():
    analysis = analyse_scale(np.array([[1.0, 2.0]]), ["a", "b"])
    assert analysis.alpha is None and analysis.omega is None


def results_for(rankings_per_person):
    items = [make_item(item_id=f"COL-{c}-001", tier=t) for c, t in (("F", "Foundational"), ("C", "CrossFunctional"))]
    bank = {i.item_id: i for i in items}
    out = []
    for person, rankings in enumerate(rankings_per_person):
        submission = SoftSkillSubmission(
            employee_id=person, form_id="f",
            responses=[ItemResponse(item_id=i.item_id, ranking=r) for i, r in zip(items, rankings)],
        )
        out.append(score_submission(submission, bank))
    return out, items


def test_score_matrix_and_option_endorsement():
    results, items = results_for([
        (["A", "B", "C", "D"], ["B", "A", "C", "D"]),
        (["C", "A", "B", "D"], ["A", "B", "C", "D"]),
    ])
    matrix, ids = score_matrix(results, "collaboration")
    assert ids == ["COL-C-001", "COL-F-001"]
    assert matrix.shape == (2, 2)
    assert matrix[0].tolist() == pytest.approx([83.333, 100.0], abs=1e-3)

    endorsement = option_endorsement(
        [(items[0], ["A", "B", "C", "D"]), (items[0], ["C", "A", "B", "D"]), (items[0], None)]
    )
    assert endorsement["COL-F-001"]["A"]["first_choice_rate"] == 0.5
    assert endorsement["COL-F-001"]["C"]["first_choice_rate"] == 0.5
    assert endorsement["COL-F-001"]["A"]["mean_position"] == 1.5
    assert endorsement["COL-F-001"]["n"] == 2
