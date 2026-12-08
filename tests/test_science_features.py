import statistics

import pytest

from georamp.curves import anchored_curve_position
from georamp.distributions import sampled_histogram
from georamp.science import format_legend_value, legend_label, shared_statistics


def test_custom_curve_handles_use_the_same_pivot_on_both_sides():
    points = [(0, 0), (0.25, 0.2), (0.75, 0.6), (1, 1)]
    assert anchored_curve_position(points, 0.5, 0.5, 0.4) == 0.5
    for x, position in points:
        display = anchored_curve_position(points, 0.5, x, position)
        assert anchored_curve_position(points, 0.5, x, display, inverse=True) == pytest.approx(position)
    assert anchored_curve_position([(0, 0), (0.8, 0), (1, 1)], 0.5, 0.25, 0) == 0.25


def test_shared_range_rebins_raw_samples_and_pools_statistics():
    first = {"sorted_samples": [-8, -4, -2, 0], "counts": [50, 100], "user_nodata": [(-9999, -9999)]}
    second = {"sorted_samples": [0, 2, 4, 8, 8], "counts": [0, 500]}
    combined = shared_statistics([first, second], {}, histogram_bins=4)
    samples = [-8, -4, -2, 0, 0, 2, 4, 8, 8]
    assert combined["sorted_samples"] == samples
    assert combined["counts"] == [1, 2, 3, 3]
    assert (combined["minimum"], combined["maximum"]) == (-8, 8)
    assert (combined["sample_count"], combined["median"]) == (9, 0)
    assert combined["mean"] == pytest.approx(statistics.mean(samples))
    assert combined["stddev"] == pytest.approx(statistics.stdev(samples))
    assert "user_nodata" not in combined
    assert first["counts"] == [50, 100]


def test_shared_manual_range_includes_constant_sources_and_clips_once():
    results = [{"sorted_samples": [-100, 1, 1]}, {"sorted_samples": [2, 2, 2, 2]}]
    combined = shared_statistics(
        results, {"manual": True, "minimum": 1, "maximum": 3, "percentiles": True},
        histogram_bins=2,
    )
    assert (combined["data_minimum"], combined["data_maximum"]) == (-100, 2)
    assert (combined["minimum"], combined["maximum"]) == (1, 3)
    assert combined["counts"] == [2, 4]


def test_shared_percentiles_compute_clipping_from_pooled_histogram():
    results = [{"sorted_samples": list(range(50))}, {"sorted_samples": list(range(50, 101))}]
    options = {"percentiles": True, "low_percentile": 25, "high_percentile": 75}
    combined = shared_statistics(results, options, histogram_bins=5, percentile_bins=100)
    assert (combined["minimum"], combined["maximum"]) == pytest.approx((25.25, 75.75))
    assert sum(combined["counts"]) == 50
    assert combined["counts"] == sampled_histogram(combined["sorted_samples"], 25.25, 75.75, 5)


@pytest.mark.parametrize(("samples", "settings", "message"), [
    ([], {}, "No valid samples"),
    ([1, 1], {}, "Invalid shared range"),
    ([1, 2], {"manual": True, "minimum": 10, "maximum": 20}, "No samples in range"),
    ([1, 2], {"manual": True, "minimum": 2, "maximum": 1}, "Invalid shared range"),
])
def test_shared_invalid_samples_and_limits(samples, settings, message):
    with pytest.raises(ValueError, match=message):
        shared_statistics([{"sorted_samples": samples}], settings)


@pytest.mark.parametrize(("value", "settings", "expected"), [
    (1.23456789123, {}, "1.2345679"),
    (1.0, {"legend_decimals": 0}, "1"),
    (-1.2, {"legend_decimals": 3}, "-1.200"),
    (1.25e-10, {"legend_scientific": True}, "1.2500000e-10"),
    (1.25e-10, {"legend_scientific": True, "legend_decimals": 1}, "1.3e-10"),
])
def test_legend_number_formatting(value, settings, expected):
    assert format_legend_value(value, settings) == expected


def test_legend_range_unit_is_appended_once():
    settings = {"legend_decimals": 2, "legend_range_labels": True, "legend_unit": " mGal "}
    assert legend_label(2.5, settings, -1) == "-1.00 - 2.50 mGal"
    assert legend_label(2.5, settings) == "2.50 mGal"
    assert legend_label(2.5, {**settings, "legend_range_labels": False}, -1) == "2.50 mGal"
