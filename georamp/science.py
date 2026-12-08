"""Shared sampled statistics and legend formatting without QGIS or Qt."""

import math
from heapq import merge

from .distributions import percentile_range, sampled_histogram

SCIENCE_DEFAULTS = {
    "pivot_enabled": False,
    "pivot_value": 0.0,
    "pivot_mode": "symmetric",
    "linthresh": None,
    "gamma": 1.0,
    "shared_range": False,
    "legend_decimals": None,
    "legend_scientific": False,
    "legend_unit": "",
    "legend_range_labels": False,
}


def shared_statistics(results, settings, histogram_bins=256, percentile_bins=1024,
                      translate=None):
    """Pool the same sampled pixels used for individual statistics on a common grid."""
    samples = list(merge(*(result["sorted_samples"] for result in results)))
    if not samples:
        raise ValueError(translate("histogram_failed") if translate else "No valid samples.")
    data_minimum, data_maximum = samples[0], samples[-1]
    minimum, maximum = data_minimum, data_maximum
    if settings.get("manual"):
        minimum, maximum = settings["minimum"], settings["maximum"]
    elif settings.get("percentiles"):
        preliminary = sampled_histogram(samples, minimum, maximum, percentile_bins)
        minimum, maximum = percentile_range(
            preliminary, minimum, maximum, settings["low_percentile"],
            settings["high_percentile"], translate,
        )
    if not math.isfinite(maximum - minimum) or maximum <= minimum:
        raise ValueError(translate("invalid_range") if translate else "Invalid shared range.")
    counts = sampled_histogram(samples, minimum, maximum, histogram_bins)
    if not sum(counts):
        raise ValueError(translate("histogram_failed") if translate else "No samples in range.")

    count = len(samples)
    mean = math.fsum(value / count for value in samples)
    scale = max(abs(data_minimum), abs(data_maximum))
    stddev = 0.0
    if count > 1 and scale:
        normalized_mean = mean / scale
        variance = math.fsum((value / scale - normalized_mean) ** 2 for value in samples)
        stddev = scale * math.sqrt(variance / (count - 1))
    middle = count // 2
    median = samples[middle] if count % 2 else samples[middle - 1] / 2 + samples[middle] / 2
    return {
        "minimum": minimum, "maximum": maximum, "counts": counts,
        "data_minimum": data_minimum, "data_maximum": data_maximum,
        "mean": mean, "stddev": stddev, "median": median,
        "sorted_samples": samples, "sample_count": count,
    }


def format_legend_value(value, settings):
    decimals = settings.get("legend_decimals")
    if settings.get("legend_scientific"):
        return f"{value:.{7 if decimals is None else decimals}e}"
    return f"{value:.8g}" if decimals is None else f"{value:.{decimals}f}"


def legend_label(value, settings, lower=None):
    text = format_legend_value(value, settings)
    if lower is not None and settings.get("legend_range_labels"):
        text = f"{format_legend_value(lower, settings)} - {text}"
    unit = settings.get("legend_unit", "").strip()
    return f"{text} {unit}" if unit else text
