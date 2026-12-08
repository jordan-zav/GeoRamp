"""Portable GeoRamp v1 recipes. This module has no QGIS or Qt dependency.

A recipe uses the `format` and `version` keys and a built-in ramp ID or a
list of [position, colour] pairs spanning 0 to 1. Colours use #RRGGBB or
QGIS-compatible #AARRGGBB. Validation returns a fresh JSON-ready dict.
"""

import json
import math
import re
import tempfile
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType

from .curves import validate_curve

FORMAT = "georamp-recipe"
VERSION = 1
METHODS = ("linear", "normal", "equal_area", "log_linear", "custom")
RENDERS = ("continuous", "discrete")

# Freeze the built-in colours for recipe v1 so GUI changes cannot alter a replay.
BUILTIN_RAMPS = MappingProxyType({
    "classic_geophysics": (
        "#0000ff", "#0055ff", "#007fff", "#00aaff", "#00d4ff", "#00e9ff", "#00ffff",
        "#00ffc8", "#00ff91", "#00ff3f", "#00ff31", "#00ff24", "#00ff00", "#48ff00",
        "#63ff00", "#6dff00", "#8eff00", "#b6ff00", "#c9ff00", "#f4ff00", "#ffec00",
        "#ffd500", "#ffcb00", "#ffbc00", "#ffaf00", "#ffaa00", "#ff9400", "#ff8700",
        "#ff7700", "#ff6a00", "#ff5500", "#ff3500", "#ff1500", "#ff0000", "#ff0037",
        "#ff006d", "#ff00b6", "#ff0bda", "#ff41ec", "#ff79ff", "#ff9fff",
    ),
    "intense_geophysics": ("#000000", "#0000a0", "#006cff", "#00ffff", "#00c800", "#ffff00", "#ff7800", "#d00000", "#ffffff"),
    "full_spectrum": ("#6a00a8", "#0000ff", "#00bfff", "#00ff80", "#ffff00", "#ff8000", "#ff0000"),
    "viridis": ("#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"),
    "terrain": ("#0033a0", "#18a6a6", "#4caf50", "#d8c477", "#8c5a32", "#ffffff"),
    "blue_white_red": ("#053061", "#2166ac", "#67a9cf", "#f7f7f7", "#ef8a62", "#b2182b", "#67001f"),
    "grayscale": ("#000000", "#ffffff"),
    "turbo": ("#30123b", "#4662d7", "#35abf8", "#1ae4b6", "#72fe5e", "#c8ef34", "#faba39", "#f66b19", "#ca2a04", "#7a0403"),
    "plasma": ("#0d0887", "#6a00a8", "#b12a90", "#e16462", "#fca636", "#f0f921"),
    "inferno": ("#000004", "#320a5f", "#781c6d", "#bb3754", "#ed6925", "#fbb61a", "#fcffa4"),
    "magma": ("#000004", "#2c115f", "#721f81", "#b73779", "#f1605d", "#feb078", "#fcfdbf"),
    "cividis": ("#00204c", "#31446b", "#666970", "#958f78", "#c8b866", "#ffea46"),
    "cubehelix": ("#000000", "#1a2441", "#154e4b", "#5a6a3a", "#a07963", "#c29abd", "#c6d3f1", "#ffffff"),
    "spectral": ("#9e0142", "#d53e4f", "#f46d43", "#fee08b", "#ffffbf", "#e6f598", "#66c2a5", "#3288bd", "#5e4fa2"),
    "coolwarm": ("#3b4cc0", "#7092f3", "#aac7fd", "#dddddd", "#f7b89c", "#e7755b", "#b40426"),
    "seismic": ("#00004c", "#0000ff", "#00ffff", "#ffffff", "#ffff00", "#ff0000", "#4c0000"),
    "jet": ("#00007f", "#0000ff", "#007fff", "#00ffff", "#7fff7f", "#ffff00", "#ff7f00", "#ff0000", "#7f0000"),
    "rainbow": ("#6e40aa", "#417de0", "#1ac7c2", "#6ee263", "#d5e21a", "#ffb31a", "#f75c2f", "#d62f8c"),
    "ocean": ("#00112b", "#003f5c", "#007f8b", "#29b6a8", "#a8e6cf", "#f5ffff"),
    "bathymetry": ("#081d58", "#253494", "#225ea8", "#1d91c0", "#41b6c4", "#7fcdbb", "#c7e9b4", "#edf8b1"),
    "elevation": ("#0b5d1e", "#4c9a2a", "#b7c95b", "#d9c28f", "#9b7653", "#6b4f3a", "#ffffff"),
    "hot": ("#000000", "#7f0000", "#ff0000", "#ff7f00", "#ffff00", "#ffffff"),
    "copper": ("#000000", "#3d2618", "#7a4b2f", "#b8734a", "#e8a878", "#ffd8b1"),
    "blue_green": ("#081d58", "#225ea8", "#1d91c0", "#41b6c4", "#7fcdbb", "#c7e9b4", "#ffffcc"),
    "green_magenta": ("#276419", "#7fbc41", "#d9f0d3", "#f7f7f7", "#fde0ef", "#de77ae", "#8e0152"),
    "ice_fire": ("#001f4d", "#0066cc", "#66ccff", "#e8f8ff", "#fff2d8", "#ff9933", "#cc2200", "#4d0000"),
    "earth": ("#1b4332", "#52734d", "#9b8b5a", "#c2a878", "#8d6e63", "#5d4037", "#eeeeee"),
})

_OPTIONAL_FIELDS = {"percentiles", "manual_limits", "curve"}
_REQUIRED_FIELDS = {
    "format", "version", "ramp", "invert", "band", "method", "render",
    "bins", "sigma", "shift_log", "compact_legend",
}
_HEX_COLOUR = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")


def _number(value, field):
    if type(value) in (int, float):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise ValueError(f"{field}: expected a finite number.")


def _pair(value, field):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{field}: expected two values.")
    return value


def _bounds(value, field):
    if value is None:
        return None
    low, high = (_number(item, field) for item in _pair(value, field))
    if low >= high or not math.isfinite(high - low):
        raise ValueError(f"{field}: expected increasing bounds with a finite span.")
    return [low, high]


def _ramp(value):
    if isinstance(value, str):
        if value not in BUILTIN_RAMPS:
            raise ValueError(f"ramp: unknown built-in ramp {value!r}.")
        return value
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        raise ValueError("ramp: expected a built-in name or at least two stops.")
    stops = []
    for index, stop in enumerate(value):
        field = f"ramp[{index}]"
        position, colour = _pair(stop, field)
        if not isinstance(colour, str) or not _HEX_COLOUR.fullmatch(colour):
            raise ValueError(f"{field}: expected a #RRGGBB or #AARRGGBB colour.")
        stops.append([_number(position, field), colour.lower()])
    if (
        stops[0][0] != 0
        or stops[-1][0] != 1
        or any(left[0] >= right[0] for left, right in pairwise(stops))
    ):
        raise ValueError("ramp: stop positions must increase strictly from 0 to 1.")
    return stops


def validate_recipe(data):
    """Validate a decoded v1 recipe and return its normalized values."""
    if not isinstance(data, dict):
        raise ValueError("recipe: expected a JSON object.")  # noqa: TRY004 - Invalid recipe data
    if data.get("format") != FORMAT:
        raise ValueError(f"format: expected {FORMAT!r}.")
    if type(data.get("version")) is not int or data["version"] != VERSION:
        raise ValueError("version: expected recipe version 1.")
    missing = _REQUIRED_FIELDS - data.keys()
    if missing:
        raise ValueError(f"recipe: missing fields {', '.join(sorted(missing))}.")
    unknown = data.keys() - _REQUIRED_FIELDS - _OPTIONAL_FIELDS
    if unknown:
        raise ValueError(f"recipe: unknown fields {', '.join(sorted(map(repr, unknown)))}.")

    recipe = dict(data)
    recipe["ramp"] = _ramp(data["ramp"])
    for field in ("invert", "shift_log", "compact_legend"):
        if type(data[field]) is not bool:
            raise ValueError(f"{field}: expected true or false.")
    if type(data["band"]) is not int or data["band"] < 1:
        raise ValueError("band: expected a positive integer.")
    if type(data["bins"]) is not int or not 2 <= data["bins"] <= 255:
        raise ValueError("bins: expected an integer from 2 to 255.")
    for field, choices in (("method", METHODS), ("render", RENDERS)):
        if data[field] not in choices:
            raise ValueError(f"{field}: expected one of {', '.join(choices)}.")
    recipe["sigma"] = _number(data["sigma"], "sigma")
    if not 0.5 <= recipe["sigma"] <= 6:
        raise ValueError("sigma: expected a value from 0.5 to 6.")

    percentiles = _bounds(data.get("percentiles"), "percentiles")
    manual_limits = _bounds(data.get("manual_limits"), "manual_limits")
    if percentiles and not 0 <= percentiles[0] < percentiles[1] <= 100:
        raise ValueError("percentiles: bounds must be between 0 and 100.")
    if percentiles and manual_limits:
        raise ValueError("manual_limits: choose either manual limits or percentiles.")
    recipe.update(percentiles=percentiles, manual_limits=manual_limits, curve=None)

    curve = data.get("curve")
    if curve is not None:
        if not isinstance(curve, (list, tuple)):
            raise ValueError("curve: expected a list of control points.")
        points = [
            [_number(value, "curve") for value in _pair(point, "curve")] for point in curve
        ]
        try:
            recipe["curve"] = [list(point) for point in validate_curve(points)]
        except ValueError as exc:
            raise ValueError(f"curve: {exc}") from exc
    elif recipe["method"] == "custom":
        raise ValueError("curve: required for the custom method.")
    return recipe


def create_recipe(
    ramp="classic_geophysics", *, invert=False, band=1, method="linear",
    render="continuous", bins=39, sigma=2, shift_log=False, percentiles=None,
    manual_limits=None, curve=None, compact_legend=False,
):
    """Create a validated v1 recipe using GeoRamp defaults."""
    return validate_recipe({
        "format": FORMAT, "version": VERSION, "ramp": ramp, "invert": invert,
        "band": band, "method": method, "render": render, "bins": bins,
        "sigma": sigma, "shift_log": shift_log, "percentiles": percentiles,
        "manual_limits": manual_limits, "curve": curve, "compact_legend": compact_legend,
    })


def _json_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"recipe: duplicate field {key!r}.")
        data[key] = value
    return data


def load_recipe(path):
    """Read and validate a UTF-8 JSON recipe from disk."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=_json_object)
    except json.JSONDecodeError as exc:
        raise ValueError(f"recipe: invalid JSON at line {exc.lineno}, column {exc.colno}.") from exc
    except UnicodeDecodeError as exc:
        raise ValueError("recipe: expected UTF-8 text.") from exc
    return validate_recipe(data)


def save_recipe(recipe, path):
    """Validate and write canonical UTF-8 JSON."""
    data = json.dumps(validate_recipe(recipe), allow_nan=False, indent=2, sort_keys=True)
    destination = Path(path)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=destination.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(data + "\n")
        temporary_path.replace(destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
