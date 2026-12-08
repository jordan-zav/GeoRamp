"""Qt adapters for the gallery, swatches and isolated raster preview."""

from qgis.PyQt.QtGui import QColor

from .cvd import RAMP_METADATA, is_luminance_monotonic, simulate_palette, simulate_rgb

TEXT = {
    "en": {
        "cvd_preview": "Colour preview",
        "cvd_normal": "Normal",
        "cvd_deuteranopia": "Deuteranopia",
        "cvd_protanopia": "Protanopia",
        "cvd_tritanopia": "Tritanopia",
        "cvd_grayscale": "Luminance",
        "cvd_help": "Simulates colour vision in the gallery and preview.",
        "cvd_uniform": "Designed for perceptual uniformity",
        "cvd_friendly": "CVD-friendly design",
        "cvd_rainbow": "Rainbow ramp with uneven perceptual steps",
        "cvd_monotonic": "Monotonic luminance at colour stops",
    },
    "es": {
        "cvd_preview": "Vista previa del color",
        "cvd_normal": "Normal",
        "cvd_deuteranopia": "Deuteranopía",
        "cvd_protanopia": "Protanopía",
        "cvd_tritanopia": "Tritanopía",
        "cvd_grayscale": "Luminancia",
        "cvd_help": "Simula la visión del color en la galería y la vista previa.",
        "cvd_uniform": "Diseño perceptualmente uniforme",
        "cvd_friendly": "Diseño apto para deficiencias de visión cromática",
        "cvd_rainbow": "Rampa arcoíris con pasos perceptuales desiguales",
        "cvd_monotonic": "Luminancia monótona en los puntos de color",
    },
}


def preview_stops(stops, mode):
    if mode == "normal":
        return stops
    return [
        (position, QColor(*channels))
        for position, channels in simulate_palette(
            ((position, colour.getRgb()) for position, colour in stops), mode
        )
    ]


def preview_calculation(calculated, mode):
    if mode == "normal":
        return calculated
    result, values, colours, edges = calculated
    return result, values, [
        QColor(*simulate_rgb(colour.red(), colour.green(), colour.blue(), mode), colour.alpha())
        for colour in colours
    ], edges


def gallery_tooltip(label, palette_id, stops, translate):
    lines = [label]
    metadata = RAMP_METADATA.get(palette_id)
    if metadata:
        if metadata.perceptually_uniform:
            lines.append(translate("cvd_uniform"))
        if metadata.cvd_friendly:
            lines.append(translate("cvd_friendly"))
        if metadata.design == "rainbow":
            lines.append(translate("cvd_rainbow"))
    if is_luminance_monotonic((position, colour.getRgb()) for position, colour in stops):
        lines.append(translate("cvd_monotonic"))
    return "\n".join(lines)
