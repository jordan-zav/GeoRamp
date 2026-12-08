"""Colour-vision simulation and design metadata for GeoRamp's built-in ramps."""

from dataclasses import dataclass
from itertools import pairwise
from types import MappingProxyType

# Machado, Oliveira & Fernandes (2009), severity 1.0, applied to linear sRGB.
# https://doi.org/10.1109/TVCG.2009.113
_LUMINANCE = (0.2126, 0.7152, 0.0722)
_MATRICES = {
    "normal": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
    "grayscale": (_LUMINANCE,) * 3,
}
PREVIEW_MODES = tuple(_MATRICES)


@dataclass(frozen=True)
class RampMetadata:
    design: str
    perceptually_uniform: bool
    cvd_friendly: bool


# Design classifications for the built-in approximations. Luminance ordering
# is measured separately and does not establish perceptual uniformity.
_SEQUENTIAL = RampMetadata("sequential", True, True)
_RAINBOW = RampMetadata("rainbow", False, False)
_TERRAIN = RampMetadata("terrain", False, False)
_DIVERGING = RampMetadata("diverging", False, False)
_ORDERED = RampMetadata("sequential", False, True)
RAMP_METADATA = MappingProxyType({
    "classic_geophysics": _RAINBOW,
    "intense_geophysics": _RAINBOW,
    "full_spectrum": _RAINBOW,
    "viridis": _SEQUENTIAL,
    "terrain": _TERRAIN,
    "blue_white_red": _DIVERGING,
    "grayscale": _ORDERED,
    "turbo": _RAINBOW,
    "plasma": _SEQUENTIAL,
    "inferno": _SEQUENTIAL,
    "magma": _SEQUENTIAL,
    "cividis": _SEQUENTIAL,
    "cubehelix": _ORDERED,
    "spectral": _RAINBOW,
    "coolwarm": RampMetadata("diverging", True, True),
    "seismic": _DIVERGING,
    "jet": _RAINBOW,
    "rainbow": _RAINBOW,
    "ocean": _ORDERED,
    "bathymetry": _ORDERED,
    "elevation": _TERRAIN,
    "hot": RampMetadata("sequential", False, False),
    "copper": _ORDERED,
    "blue_green": _ORDERED,
    "green_magenta": _DIVERGING,
    "ice_fire": _DIVERGING,
    "earth": _TERRAIN,
})


def _linear(channel):
    channel /= 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def _srgb(channel):
    channel = min(1.0, max(0.0, channel))
    encoded = 12.92 * channel if channel <= 0.0031308 else 1.055 * channel ** (1 / 2.4) - 0.055
    return round(255 * encoded)


def _dot(left, right):
    return sum(a * b for a, b in zip(left, right))


def simulate_rgb(r, g, b, mode):
    """Transform 8-bit sRGB channels and return a clipped 8-bit RGB tuple."""
    if mode not in _MATRICES:
        raise ValueError(f"Unknown CVD mode: {mode}")
    rgb = (r, g, b)
    if not all(0 <= channel <= 255 for channel in rgb):
        raise ValueError("RGB channels must be between 0 and 255")
    if mode == "normal":
        return tuple(round(channel) for channel in rgb)
    linear = tuple(map(_linear, rgb))
    return tuple(_srgb(_dot(row, linear)) for row in _MATRICES[mode])


def simulate_palette(stops, mode):
    """Transform (position, RGB or RGBA) stops, preserving positions and alpha."""
    if mode not in _MATRICES:
        raise ValueError(f"Unknown CVD mode: {mode}")
    return [
        (position, (*simulate_rgb(*channels[:3], mode), *channels[3:]))
        for position, channels in stops
    ]


def is_luminance_monotonic(stops):
    """Check for nondecreasing or nonincreasing Rec. 709 luminance at the stops."""
    ordered = sorted(stops, key=lambda stop: stop[0])
    levels = [_dot(_LUMINANCE, tuple(map(_linear, channels[:3]))) for _, channels in ordered]
    differences = [right - left for left, right in pairwise(levels)]
    return all(delta >= -1e-12 for delta in differences) or all(delta <= 1e-12 for delta in differences)
