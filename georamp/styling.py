"""Shared native-QGIS style construction for the dialog and canvas following."""

import json
from itertools import pairwise

from qgis.core import (
    QgsColorRampLegendNodeSettings,
    QgsColorRampShader,
    QgsRasterShader,
    QgsRasterTransparency,
    QgsSingleBandPseudoColorRenderer,
)
from qgis.PyQt.QtGui import QColor

from .curves import curve_quantiles, curve_value, shader_knots, validate_curve
from .distributions import (
    calculate_values,
    histogram_counts_in_edges,
    pivot_bounds,
    sampled_histogram,
    symlog_transition_positions,
)
from .science import SCIENCE_DEFAULTS, legend_label


def interpolate_colour(stops, position):
    for (left_pos, left), (right_pos, right) in pairwise(stops):
        if position <= right_pos:
            fraction = (
                (position - left_pos) / (right_pos - left_pos)
                if right_pos > left_pos
                else 0
            )
            return QColor(
                *[
                    round(a + fraction * (b - a))
                    for a, b in zip(left.getRgb(), right.getRgb())
                ]
            )
    return QColor(stops[-1][1])


def shared_layer_styles(calculated):
    result, values, colours, edges = calculated
    # Reuse the same stops while retaining each band's NoData and area.
    return [
        ({**result, **layer}, values, colours, edges)
        for layer in result["shared_layers"]
    ]


def _anchored_curve_segments(points, pivot):
    at_pivot = curve_value(points, pivot)
    segments = []
    for lo, hi, bottom, top in ((0, pivot, 0, at_pivot), (pivot, 1, at_pivot, 1)):
        points_inside = [
            ((x - lo) / (hi - lo), (y - bottom) / (top - bottom))
            for x, y in points if lo < x < hi and top > bottom
        ]
        segments.append([(0, 0), *points_inside, (1, 1)])
    return segments


def _custom_style(points, minimum, maximum, pivot, positions, palette, discrete):
    if pivot is None:
        if discrete:
            values = curve_quantiles(points, positions)
            return [minimum + x * (maximum - minimum) for x in values], positions
        knots = shader_knots(points, palette)
        return [minimum + x * (maximum - minimum) for x, _ in knots], [y for _, y in knots]

    split = (pivot - minimum) / (maximum - minimum)
    halves = _anchored_curve_segments(points, split)
    values, colours = [], []
    for side, (left, right, segment) in enumerate(zip(
        (minimum, pivot), (pivot, maximum), halves,
    )):
        if discrete:
            local_positions = [
                2 * p - side for p in positions if side / 2 < p <= (side + 1) / 2
            ]
            xs = curve_quantiles(segment, local_positions)
        else:
            xs, local_positions = zip(*shader_knots(
                segment, [2 * p - side for p in palette if side / 2 < p < (side + 1) / 2],
            ))
            if side:
                xs, local_positions = xs[1:], local_positions[1:]
        values.extend(right if x == 1 else left + x * (right - left) for x in xs)
        colours.extend((side + p) / 2 for p in local_positions)
    return values, colours


def _discrete_positions(bins, pivot):
    if pivot is None:
        return [i / bins for i in range(1, bins + 1)]
    left = (bins + 1) // 2
    return [i / (2 * left) for i in range(1, left + 1)] + [
        0.5 + i / (2 * (bins - left)) for i in range(1, bins - left + 1)
    ]


def calculate_style(result, settings, translate=None):
    result = dict(result)
    minimum, maximum, counts = result["minimum"], result["maximum"], result["counts"]
    bins, method = int(settings["bins"]), settings["method"]
    discrete = settings["render"] == "discrete"
    stops = [
        (float(position), QColor(colour)) for position, colour in settings["palette"]
    ]
    pivot_options = {
        key: settings.get(key, SCIENCE_DEFAULTS[key])
        for key in ("pivot_enabled", "pivot_value", "pivot_mode", "gamma", "linthresh")
    }
    low, high, pivot = pivot_bounds(
        minimum, maximum, pivot_options["pivot_enabled"], pivot_options["pivot_value"],
        pivot_options["pivot_mode"], translate,
    )
    if (low, high) != (minimum, maximum) and len(counts):
        if "sorted_samples" in result:
            counts = sampled_histogram(result["sorted_samples"], low, high, len(counts))
        else:
            counts = histogram_counts_in_edges(
                counts, minimum, maximum,
                [low + i / len(counts) * (high - low) for i in range(len(counts) + 1)],
            )
    if discrete or (method == "equal_area" and pivot is None):
        positions = _discrete_positions(bins, pivot)
    else:
        positions = [i / (bins - 1) for i in range(bins)]
        if pivot is not None or method in ("gamma", "symlog"):
            positions = sorted({*positions, *(x for x, _ in stops)})
        if pivot is not None:
            positions = sorted({*positions, 0.5})
        if method == "symlog":
            centre = pivot_options["pivot_value"] if pivot_options["pivot_enabled"] else 0.0
            transitions = symlog_transition_positions(
                low, high, centre, pivot_options["linthresh"], pivot,
            )
            positions = sorted({*positions, *transitions})
    if method == "custom":
        points = validate_curve(settings["curve"])
        values, positions = _custom_style(points, low, high, pivot, positions,
                                          [x for x, _ in stops], discrete)
        result["curve"] = points
    else:
        values = calculate_values(
            positions, method, low, high, result["mean"], result["stddev"],
            counts, settings.get("sigma", 2), settings.get("shift_log", False),
            translate, **{**pivot_options, "pivot_mode": "asymmetric"},
        )
    if discrete and pivot is not None:
        # Discrete zones include their upper bounds in the QGIS shader.
        at_pivot = positions.index(0.5)
        positions = [
            0.5 * i / at_pivot if i < at_pivot else positions[i]
            for i in range(len(values))
        ]
    elif discrete or (method == "equal_area" and pivot is None):
        positions = [i / (len(values) - 1) for i in range(len(values))]
    if discrete:
        values[-1] = high
    elif pivot is not None or method in ("symlog", "gamma"):
        knots = dict(zip(values, positions))
        if pivot is not None:
            knots[pivot] = 0.5
        knots[low], knots[high] = 0.0, 1.0
        values, positions = map(list, zip(*sorted(knots.items())))
    colours = [interpolate_colour(stops, y) for y in positions]
    edges = [low, *values] if discrete else values
    result.update(minimum=low, maximum=high, counts=counts)
    transfer = []
    if discrete:
        transfer.append((min(result["data_minimum"], values[0]), 0.0))
        for i, value in enumerate(values[:-1]):
            transfer.extend([(value, positions[i]), (value, positions[i + 1])])
        transfer.append((max(result["data_maximum"], values[-1]), 1.0))
    else:
        if result["data_minimum"] < values[0]:
            transfer.append((result["data_minimum"], 0.0))
        transfer.extend(zip(values, positions))
        if result["data_maximum"] > values[-1]:
            transfer.append((result["data_maximum"], 1.0))
    result.update(transfer=transfer, positions=positions, pivot=pivot)
    return result, values, colours, edges


def style_labels(calculated, settings):
    _, values, _, edges = calculated
    discrete = settings["render"] == "discrete"
    return [
        legend_label(value, settings, edges[i] if discrete else None)
        for i, value in enumerate(values)
    ]


def create_renderer(layer, calculated, settings):
    result, values, colours, _ = calculated
    minimum, maximum = result["minimum"], result["maximum"]
    discrete = settings["render"] == "discrete"
    labels = style_labels(calculated, settings)
    items = [
        QgsColorRampShader.ColorRampItem(value, colour, label)
        for value, colour, label in zip(values, colours, labels)
    ]
    if discrete and items:
        items[-1] = QgsColorRampShader.ColorRampItem(float("inf"), colours[-1], labels[-1])
    ramp = QgsColorRampShader()
    ramp.setClip(False)
    ramp.setColorRampType(
        QgsColorRampShader.Type.Discrete if discrete else QgsColorRampShader.Type.Interpolated
    )
    ramp.setColorRampItemList(items)
    legend = QgsColorRampLegendNodeSettings()
    legend.setUseContinuousLegend(settings.get("compact_legend", False))
    legend.setMinimumLabel(legend_label(minimum, settings))
    legend.setMaximumLabel(legend_label(maximum, settings))
    unit = settings.get("legend_unit", "").strip()
    if unit:
        legend.setSuffix(f" {unit}")
    if settings.get("legend_decimals") is not None or settings.get("legend_scientific"):
        from qgis.core import QgsBasicNumericFormat, QgsScientificNumericFormat

        scientific = settings.get("legend_scientific")
        number_format = QgsScientificNumericFormat() if scientific else QgsBasicNumericFormat()
        decimals = settings.get("legend_decimals")
        number_format.setNumberDecimalPlaces((8 if decimals is None else decimals + 1)
                                            if scientific else decimals)
        number_format.setShowTrailingZeros(decimals is not None)
        legend.setNumericFormat(number_format)
    ramp.setLegendSettings(legend)
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    renderer = QgsSingleBandPseudoColorRenderer(
        layer.dataProvider(), result["band"], shader
    )
    renderer.setClassificationMin(minimum)
    renderer.setClassificationMax(maximum)
    if result.get("user_nodata"):
        transparency = QgsRasterTransparency()
        ranges = []
        for low, high in result["user_nodata"]:
            item = QgsRasterTransparency.TransparentSingleValuePixel()
            item.min, item.max = low, high
            item.includeMinimum = item.includeMaximum = True
            item.percentTransparent = 100.0
            ranges.append(item)
        transparency.setTransparentSingleValuePixelList(ranges)
        renderer.setRasterTransparency(transparency)
    return renderer


def result_style_state(settings, result):
    state = {**SCIENCE_DEFAULTS, **settings}
    state.update(
        format="georamp-stretch",
        version=1,
        minimum=result["minimum"],
        maximum=result["maximum"],
        band=result["band"],
        scope=result.get("scope", "whole"),
        sample_extent=result.get("sample_extent"),
        crs=result.get("sample_crs"),
        sample_count=result.get("sample_count"),
        user_nodata=result.get("user_nodata", []),
        use_source_nodata=result.get("use_source_nodata", True),
        area_wkb_hex=result.get("area_wkb_hex"),
    )
    return state


def apply_style(layer, calculated, settings):
    state = result_style_state(settings, calculated[0])
    layer.setRenderer(create_renderer(layer, calculated, settings))
    layer.setCustomProperty("georamp/stretch", json.dumps(state, allow_nan=False))
    layer.emitStyleChanged()
    layer.triggerRepaint()
    return state
