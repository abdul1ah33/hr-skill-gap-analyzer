import pytest

from app.soft_skills.validation.kendall_w import chi_square_sf, kendall_w

pytestmark = pytest.mark.unit

KEY = {"A": 1, "B": 2, "C": 3, "D": 4}


def test_perfect_agreement():
    result = kendall_w([KEY, KEY, KEY, KEY, KEY])
    assert result.w == pytest.approx(1.0)
    assert result.chi_square == pytest.approx(15.0)  # m (n - 1) W
    assert result.df == 3
    assert result.mean_spearman == pytest.approx(1.0)
    assert result.mean_ranks == {"A": 1.0, "B": 2.0, "C": 3.0, "D": 4.0}


def test_opposite_raters():
    result = kendall_w([KEY, {"A": 4, "B": 3, "C": 2, "D": 1}])
    assert result.w == pytest.approx(0.0)
    assert result.mean_spearman == pytest.approx(-1.0)


def test_hand_computed_three_raters():
    raters = [KEY, {"A": 2, "B": 1, "C": 3, "D": 4}, {"A": 1, "B": 3, "C": 2, "D": 4}]
    # R = A4, B6, C8, D12; mean 7.5; S = 12.25 + 2.25 + 0.25 + 20.25 = 35
    # W = 12 * 35 / (9 * 60) = 0.7778
    result = kendall_w(raters)
    assert result.w == pytest.approx(420 / 540)
    assert result.chi_square == pytest.approx(3 * 3 * 420 / 540)


def test_chi_square_survival_function():
    assert chi_square_sf(7.815, 3) == pytest.approx(0.05, abs=1e-3)
    assert chi_square_sf(11.345, 3) == pytest.approx(0.01, abs=1e-3)
    assert chi_square_sf(3.841, 1) == pytest.approx(0.05, abs=1e-3)
    assert chi_square_sf(0.0, 3) == 1.0


def test_three_raters_cannot_reach_significance_at_w_070():
    # Documents why 5 raters are recommended
    assert chi_square_sf(3 * 3 * 0.70, 3) > 0.05
    assert chi_square_sf(5 * 3 * 0.70, 3) < 0.05


def test_needs_two_raters_and_consistent_options():
    with pytest.raises(ValueError):
        kendall_w([KEY])
    with pytest.raises(ValueError):
        kendall_w([KEY, {"A": 1, "B": 2, "C": 3}])
    with pytest.raises(ValueError):
        kendall_w([KEY, {"A": 1, "B": 1, "C": 3, "D": 4}])
