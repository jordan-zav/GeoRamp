import ast
from pathlib import Path

import pytest

from georamp.cvd import (
    PREVIEW_MODES,
    RAMP_METADATA,
    is_luminance_monotonic,
    simulate_palette,
    simulate_rgb,
)


@pytest.mark.parametrize(("mode", "expected"), [
    ("normal", ((255, 0, 0), (0, 255, 0), (0, 0, 255), (120, 64, 200))),
    ("deuteranopia", ((163, 144, 0), (239, 214, 58), (0, 61, 251), (0, 95, 197))),
    ("protanopia", ((109, 95, 0), (255, 229, 0), (0, 89, 255), (0, 97, 204))),
    ("tritanopia", ((255, 0, 15), (0, 247, 217), (0, 107, 150), (100, 96, 127))),
    ("grayscale", ((127, 127, 127), (220, 220, 220), (76, 76, 76), (97, 97, 97))),
])
def test_linear_srgb_simulation(mode, expected):
    colours = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (120, 64, 200)]
    assert tuple(simulate_rgb(*colour, mode) for colour in colours) == expected


@pytest.mark.parametrize("mode", PREVIEW_MODES)
@pytest.mark.parametrize("grey", [0, 1, 10, 11, 128, 255])
def test_neutrals_are_preserved(mode, grey):
    assert simulate_rgb(grey, grey, grey, mode) == (grey, grey, grey)


def test_palette_preserves_positions_alpha_and_input():
    stops = [(0.1, (0, 0, 255, 40)), (0.9, (255, 0, 0))]
    assert simulate_palette(iter(stops), "grayscale") == [(0.1, (76, 76, 76, 40)), (0.9, (127, 127, 127))]
    assert simulate_palette(stops, "normal") == stops
    assert stops == [(0.1, (0, 0, 255, 40)), (0.9, (255, 0, 0))]


def test_invalid_simulations():
    with pytest.raises(ValueError, match="Unknown CVD mode"):
        simulate_palette([], "invalid")
    with pytest.raises(ValueError, match="between 0 and 255"):
        simulate_rgb(256, 0, 0, "normal")
    with pytest.raises(ValueError, match="between 0 and 255"):
        simulate_rgb(float("nan"), 0, 0, "protanopia")


def test_luminance_order_in_both_directions_and_plateaus():
    blue, red, green = (0, 0, 255), (255, 0, 0), (0, 255, 0)
    assert is_luminance_monotonic([(1, green), (0, blue), (0.5, red)])
    assert is_luminance_monotonic([(0, green), (0.3, red), (0.5, red), (1, blue)])
    assert not is_luminance_monotonic([(0, green), (0.5, blue), (1, red)])
    assert is_luminance_monotonic([(0, red)])
    assert is_luminance_monotonic([])


def test_metadata_covers_exact_builtin_palettes():
    plugin = Path(__file__).resolve().parents[1] / "georamp/palettes.py"
    tree = ast.parse(plugin.read_bytes())
    palettes = next(
        node.value for node in tree.body
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "PALETTES" for target in node.targets
        )
    )
    builtins = {
        ast.literal_eval(key): ast.literal_eval(value.args[0]) for key, value in zip(palettes.keys, palettes.values)
    }
    assert len(builtins) == 27
    assert RAMP_METADATA.keys() == builtins.keys()
    for name, expected in (("cividis", True), ("viridis", True), ("jet", False), ("coolwarm", False)):
        stops = [
            (i, tuple(bytes.fromhex(colour[1:]))) for i, colour in enumerate(builtins[name])
        ]
        assert is_luminance_monotonic(stops) is expected
    for name in ("cividis", "viridis", "coolwarm"):
        assert RAMP_METADATA[name].perceptually_uniform
        assert RAMP_METADATA[name].cvd_friendly
    for name in ("jet", "rainbow", "turbo", "classic_geophysics"):
        assert RAMP_METADATA[name].design == "rainbow"
        assert not RAMP_METADATA[name].perceptually_uniform
        assert not RAMP_METADATA[name].cvd_friendly
