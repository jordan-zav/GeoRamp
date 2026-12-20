"""Built-in raster palettes, RGB colour-table parsing and previews."""

import math
import re
from io import StringIO
from itertools import pairwise

from qgis.PyQt.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPixmap

_MAX_PALETTE_BYTES = 8 * 1024 * 1024

PALETTE_ERRORS_ES = {
    "not_enough_rgb": "No se encontraron al menos dos filas RGB.",
    "rgb_range": "RGB debe estar entre 0 y 255.",
    "invalid_positions": "Las posiciones no son válidas.",
    "palette_too_large": "La tabla de colores supera 8 MiB.",
    "mixed_format": "Todas las filas deben tener el mismo formato.",
}


def make_palette(colours):
    return [(i / (len(colours) - 1), QColor(c)) for i, c in enumerate(colours)]


def palette_icon(stops, width=150, height=18):
    pixmap = QPixmap(width, height)
    gradient = QLinearGradient(0, 0, width, 0)
    for position, colour in stops:
        gradient.setColorAt(position, colour)
    painter = QPainter(pixmap)
    painter.fillRect(pixmap.rect(), gradient)
    painter.end()
    return QIcon(pixmap)


PALETTES = {
    "classic_geophysics": make_palette([
        "#0000ff", "#0055ff", "#007fff", "#00aaff", "#00d4ff", "#00e9ff", "#00ffff",
        "#00ffc8", "#00ff91", "#00ff3f", "#00ff31", "#00ff24", "#00ff00", "#48ff00",
        "#63ff00", "#6dff00", "#8eff00", "#b6ff00", "#c9ff00", "#f4ff00", "#ffec00",
        "#ffd500", "#ffcb00", "#ffbc00", "#ffaf00", "#ffaa00", "#ff9400", "#ff8700",
        "#ff7700", "#ff6a00", "#ff5500", "#ff3500", "#ff1500", "#ff0000", "#ff0037",
        "#ff006d", "#ff00b6", "#ff0bda", "#ff41ec", "#ff79ff", "#ff9fff",
    ]),
    "intense_geophysics": make_palette(["#000000", "#0000a0", "#006cff", "#00ffff", "#00c800", "#ffff00", "#ff7800", "#d00000", "#ffffff"]),
    "full_spectrum": make_palette(["#6a00a8", "#0000ff", "#00bfff", "#00ff80", "#ffff00", "#ff8000", "#ff0000"]),
    "viridis": make_palette(["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"]),
    "terrain": make_palette(["#0033a0", "#18a6a6", "#4caf50", "#d8c477", "#8c5a32", "#ffffff"]),
    "blue_white_red": make_palette(["#053061", "#2166ac", "#67a9cf", "#f7f7f7", "#ef8a62", "#b2182b", "#67001f"]),
    "grayscale": make_palette(["#000000", "#ffffff"]),
    "turbo": make_palette(["#30123b", "#4662d7", "#35abf8", "#1ae4b6", "#72fe5e", "#c8ef34", "#faba39", "#f66b19", "#ca2a04", "#7a0403"]),
    "plasma": make_palette(["#0d0887", "#6a00a8", "#b12a90", "#e16462", "#fca636", "#f0f921"]),
    "inferno": make_palette(["#000004", "#320a5f", "#781c6d", "#bb3754", "#ed6925", "#fbb61a", "#fcffa4"]),
    "magma": make_palette(["#000004", "#2c115f", "#721f81", "#b73779", "#f1605d", "#feb078", "#fcfdbf"]),
    "cividis": make_palette(["#00204c", "#31446b", "#666970", "#958f78", "#c8b866", "#ffea46"]),
    "cubehelix": make_palette(["#000000", "#1a2441", "#154e4b", "#5a6a3a", "#a07963", "#c29abd", "#c6d3f1", "#ffffff"]),
    "spectral": make_palette(["#9e0142", "#d53e4f", "#f46d43", "#fee08b", "#ffffbf", "#e6f598", "#66c2a5", "#3288bd", "#5e4fa2"]),
    "coolwarm": make_palette(["#3b4cc0", "#7092f3", "#aac7fd", "#dddddd", "#f7b89c", "#e7755b", "#b40426"]),
    "seismic": make_palette(["#00004c", "#0000ff", "#00ffff", "#ffffff", "#ffff00", "#ff0000", "#4c0000"]),
    "jet": make_palette(["#00007f", "#0000ff", "#007fff", "#00ffff", "#7fff7f", "#ffff00", "#ff7f00", "#ff0000", "#7f0000"]),
    "rainbow": make_palette(["#6e40aa", "#417de0", "#1ac7c2", "#6ee263", "#d5e21a", "#ffb31a", "#f75c2f", "#d62f8c"]),
    "ocean": make_palette(["#00112b", "#003f5c", "#007f8b", "#29b6a8", "#a8e6cf", "#f5ffff"]),
    "bathymetry": make_palette(["#081d58", "#253494", "#225ea8", "#1d91c0", "#41b6c4", "#7fcdbb", "#c7e9b4", "#edf8b1"]),
    "elevation": make_palette(["#0b5d1e", "#4c9a2a", "#b7c95b", "#d9c28f", "#9b7653", "#6b4f3a", "#ffffff"]),
    "hot": make_palette(["#000000", "#7f0000", "#ff0000", "#ff7f00", "#ffff00", "#ffffff"]),
    "copper": make_palette(["#000000", "#3d2618", "#7a4b2f", "#b8734a", "#e8a878", "#ffd8b1"]),
    "blue_green": make_palette(["#081d58", "#225ea8", "#1d91c0", "#41b6c4", "#7fcdbb", "#c7e9b4", "#ffffcc"]),
    "green_magenta": make_palette(["#276419", "#7fbc41", "#d9f0d3", "#f7f7f7", "#fde0ef", "#de77ae", "#8e0152"]),
    "ice_fire": make_palette(["#001f4d", "#0066cc", "#66ccff", "#e8f8ff", "#fff2d8", "#ff9933", "#cc2200", "#4d0000"]),
    "earth": make_palette(["#1b4332", "#52734d", "#9b8b5a", "#c2a878", "#8d6e63", "#5d4037", "#eeeeee"]),
}

PALETTE_TEXT_KEYS = (
    "palette_classic_geophysics",
    "palette_intense_geophysics",
    "palette_full_spectrum",
    "palette_viridis",
    "palette_terrain",
    "palette_blue_white_red",
    "palette_grayscale",
    "palette_turbo",
    "palette_plasma",
    "palette_inferno",
    "palette_magma",
    "palette_cividis",
    "palette_cubehelix",
    "palette_spectral",
    "palette_coolwarm",
    "palette_seismic",
    "palette_jet",
    "palette_rainbow",
    "palette_ocean",
    "palette_bathymetry",
    "palette_elevation",
    "palette_hot",
    "palette_copper",
    "palette_blue_green",
    "palette_green_magenta",
    "palette_ice_fire",
    "palette_earth",
)

PALETTE_IDS = tuple(PALETTES)
PALETTE_CATEGORIES = {
    "classic_geophysics": "geophysics", "intense_geophysics": "geophysics",
    "full_spectrum": "geophysics", "blue_white_red": "geophysics",
    "viridis": "scientific", "turbo": "scientific", "plasma": "scientific",
    "inferno": "scientific", "magma": "scientific", "cividis": "scientific",
    "cubehelix": "scientific", "grayscale": "scientific",
    "spectral": "diverging", "coolwarm": "diverging", "seismic": "diverging",
    "green_magenta": "diverging", "ice_fire": "diverging",
    "terrain": "topographic", "ocean": "topographic", "bathymetry": "topographic",
    "elevation": "topographic", "earth": "topographic", "blue_green": "topographic",
    "jet": "classic", "rainbow": "classic", "hot": "classic", "copper": "classic",
}
CATEGORY_IDS = ("all", "geophysics", "scientific", "diverging", "topographic", "classic", "custom")


def interpolate_colour(stops, position):
    for i in range(len(stops) - 1):
        lp, left = stops[i]
        rp, right = stops[i + 1]
        if position <= rp:
            f = (position - lp) / (rp - lp) if rp > lp else 0
            return QColor(
                round(left.red() + f * (right.red() - left.red())),
                round(left.green() + f * (right.green() - left.green())),
                round(left.blue() + f * (right.blue() - left.blue())),
            )
    return QColor(stops[-1][1])


def read_palette(path, translate=None):
    tr = translate or (lambda key: PALETTE_ERRORS_ES.get(key, key))
    rows = []
    clr = str(path).lower().endswith(".clr")
    with open(path, "rb") as source:
        data = source.read(_MAX_PALETTE_BYTES + 1)
    if len(data) > _MAX_PALETTE_BYTES:
        raise ValueError(tr("palette_too_large"))
    with StringIO(data.decode("utf-8-sig"), newline=None) as source:
        for line in source:
            line = line.strip()
            if not line or line.startswith(("#", "//", "!")):
                continue
            if clr:
                fields = re.split(r"[\s,;]+", line, maxsplit=5)
                if len(fields) < 3:
                    continue
                try:
                    float(fields[0])
                except ValueError:
                    continue
                if len(fields) == 3:
                    rows.append((None, list(map(float, fields))))
                else:
                    value, r, g, b = map(float, fields[:4])
                    alpha = float(fields[4]) if len(fields) >= 5 else 255
                    rows.append((value, [r, g, b, alpha]))
                continue
            tokens = re.findall(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", line)
            if len(tokens) >= 3:
                numbers = [float(token) for token in tokens]
                rows.append((None, numbers) if len(numbers) == 3 else (numbers[0], numbers[-3:]))
    if len(rows) < 2:
        raise ValueError(tr("not_enough_rgb"))
    if any(any(not 0 <= c <= 255 for c in rgb) for _, rgb in rows):
        raise ValueError(tr("rgb_range"))
    if all(p is not None for p, _ in rows):
        if any(not math.isfinite(position) for position, _ in rows):
            raise ValueError(tr("invalid_positions"))
        rows.sort()
        low, high = rows[0][0], rows[-1][0]
        span = high - low
        if not math.isfinite(span) or any(left[0] == right[0] for left, right in pairwise(rows)):
            raise ValueError(tr("invalid_positions"))
        positions = [(p - low) / span for p, _ in rows]
    elif all(p is None for p, _ in rows):
        positions = [i / (len(rows) - 1) for i in range(len(rows))]
    else:
        raise ValueError(tr("mixed_format"))
    return [(p, QColor(*[round(channel) for channel in rgb])) for p, (_, rgb) in zip(positions, rows)]
