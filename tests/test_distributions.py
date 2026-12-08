import math
import os
import sys
import unittest

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from georamp.distributions import (
    calculate_values,
    percentile_range,
    pivot_bounds,
    symlog_transition_positions,
)


class DistributionTests(unittest.TestCase):
    def test_linear(self):
        self.assertEqual(calculate_values([0, .5, 1], "linear", 0, 100), [0, 50, 100])

    def test_normal_is_ordered_and_clamped(self):
        values = calculate_values([0, .25, .5, .75, 1], "normal", 0, 100, 50, 10, sigma=2)
        self.assertEqual(values, sorted(values))
        self.assertAlmostEqual(values[2], 50)
        self.assertTrue(all(0 <= value <= 100 for value in values))

    def test_equal_area(self):
        self.assertEqual(calculate_values([0, .5, 1], "equal_area", 0, 4, counts=[1, 1, 1, 1]), [0, 2, 4])

    def test_log_linear(self):
        self.assertAlmostEqual(calculate_values([0, .5, 1], "log_linear", 1, 100)[1], 10)

    def test_log_rejects_non_positive_without_shift(self):
        with self.assertRaises(ValueError):
            calculate_values([0, 1], "log_linear", -1, 10)

    def test_log_shift_preserves_endpoints(self):
        values = calculate_values([0, 1], "log_linear", -1, 10, shift_log=True)
        self.assertTrue(math.isclose(values[0], -1))
        self.assertTrue(math.isclose(values[1], 10))

    def test_invalid_range(self):
        with self.assertRaises(ValueError):
            calculate_values([0, 1], "linear", 1, 1)

    def test_errors_use_interface_translation(self):
        with self.assertRaisesRegex(ValueError, "Invalid range"):
            calculate_values(
                [0, 1], "linear", 1, 1,
                translate=lambda key: {"invalid_range": "Invalid range"}[key],
            )

    def test_percentile_range_uses_histogram(self):
        low, high = percentile_range([1] * 100, 0, 100, 2, 98)
        self.assertAlmostEqual(low, 2)
        self.assertAlmostEqual(high, 98)

    def test_percentile_range_rejects_invalid_order(self):
        with self.assertRaises(ValueError):
            percentile_range([1, 1], 0, 2, 90, 10)


def test_symmetric_pivot_expands_about_a_nonzero_value():
    options = {"pivot_enabled": True, "pivot_value": 10}
    values = calculate_values([0, .25, .5, .75, 1], "linear", 4, 12, **options)
    assert values == [4, 7, 10, 13, 16]
    assert calculate_values([0, .5, 1], "linear", 2, 8, pivot_enabled=True) == [-8, 0, 8]


def test_asymmetric_pivot_keeps_bounds_and_splits_inverse_gamma():
    values = calculate_values(
        [0, .25, .5, .75, 1], "gamma", -10, 30, gamma=2,
        pivot_enabled=True, pivot_value=2, pivot_mode="asymmetric",
    )
    assert values == [-10, -7, 2, 9, 30]


@pytest.mark.parametrize("pivot", [-10, -2, 10, 16])
def test_asymmetric_boundary_or_outside_pivot_keeps_original_distribution(pivot):
    assert calculate_values(
        [0, .25, .5, 1], "linear", -2, 10,
        pivot_enabled=True, pivot_value=pivot, pivot_mode="asymmetric",
    ) == [-2, 1, 4, 10]


def test_equal_area_conditioned_on_each_side_uses_partial_histogram_bins():
    values = calculate_values(
        [0, .25, .5, .75, 1], "equal_area", 0, 10, counts=[2, 8],
        pivot_enabled=True, pivot_mode="asymmetric", pivot_value=2.5,
    )
    assert values == pytest.approx([0, 1.25, 2.5, 7.1875, 10])


def test_equal_area_empty_symmetric_tail_uses_linear_fallback():
    values = calculate_values(
        [0, .25, .5, .75, 1], "equal_area", 1, 3, counts=[2, 2], pivot_enabled=True,
    )
    assert values == pytest.approx([-3, -1.5, 0, 2, 3])


def test_normal_pivot_treats_non_overlapping_sigma_range_as_linear():
    values = calculate_values(
        [0, .25, .5, .75, 1], "normal", -10, 100, mean=50, stddev=10,
        pivot_enabled=True, pivot_mode="asymmetric", pivot_value=0,
    )
    assert values == pytest.approx([-10, -5, 0, 50, 100])


def test_symlog_has_default_matplotlib_linear_scaling_and_signed_log_tails():
    # For linthresh=1, base 10 and linscale=1, T(1)=10/9 and T(100)=28/9.
    values = calculate_values(
        [0, 9 / 56, 18 / 56, .5, 38 / 56, 47 / 56, 1],
        "symlog", -100, 100, linthresh=1,
    )
    assert values == pytest.approx([-100, -10, -1, 0, 1, 10, 100])


def test_symlog_transition_positions_make_rendered_linear_region_exact():
    positions = symlog_transition_positions(-100, 1000, centre=0, threshold=1, anchor=0)
    assert calculate_values(
        positions, "symlog", -100, 1000, linthresh=1, pivot_enabled=True, pivot_mode="asymmetric",
    ) == pytest.approx([-1, 0, 1])


def test_pivot_log_linear_uses_one_shift_for_whole_range():
    options = {"pivot_enabled": True, "pivot_value": -4, "pivot_mode": "asymmetric"}
    values = calculate_values([0, .25, .5, .75, 1], "log_linear", -9, 15, shift_log=True, **options)
    assert values == pytest.approx([-9, math.sqrt(6) - 10, -4, math.sqrt(150) - 10, 15])


def test_symlog_auto_threshold_and_offset_pivot():
    options = {"pivot_enabled": True, "pivot_value": 10, "pivot_mode": "asymmetric"}
    positions = [0, .25, .45, .5, .55, .75, 1]
    auto = calculate_values(positions, "symlog", -10, 110, **options)
    explicit = calculate_values(positions, "symlog", -10, 110, linthresh=1, **options)
    assert auto == explicit
    assert auto == sorted(auto)
    assert (auto[0], auto[3], auto[-1]) == (-10, 10, 110)
    assert calculate_values(positions, "symlog", -10, 110, linthresh=-1, **options) == auto


def test_symlog_is_linear_inside_threshold():
    assert calculate_values([0, .25, .5, 1], "symlog", -2, 2, linthresh=3) == pytest.approx([-2, -1, 0, 2])


@pytest.mark.parametrize("threshold", [math.nan, math.inf])
def test_symlog_rejects_nonfinite_threshold(threshold):
    with pytest.raises(ValueError, match="threshold"):
        calculate_values([0, 1], "symlog", -1, 2, linthresh=threshold)


@pytest.mark.parametrize("gamma", [-1, 0, math.inf, math.nan])
def test_gamma_rejects_invalid_exponents(gamma):
    with pytest.raises(ValueError, match="Gamma"):
        calculate_values([0, 1], "gamma", -1, 2, gamma=gamma)


def test_default_gamma_is_linear_and_sublinear_gamma_spreads_low_colours():
    assert calculate_values([0, .25, 1], "gamma", 10, 30) == [10, 15, 30]
    assert calculate_values([0, .25, 1], "gamma", 10, 30, gamma=.5) == [10, 20, 30]


def test_invalid_pivot_mode_and_number_are_rejected():
    for value, mode in [(math.nan, "symmetric"), (0, "other")]:
        with pytest.raises(ValueError, match="pivot"):
            pivot_bounds(-2, 3, True, value, mode)


if __name__ == "__main__":
    unittest.main()
