"""Focused tests for palette parsing and drawing independent of a QGIS install."""

import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

PLUGIN = Path(__file__).resolve().parents[1] / "georamp"


class Colour:
    def __init__(self, *values):
        self.channels = values[0].channels if isinstance(values[0], Colour) else values

    def red(self):
        return self.channels[0]

    def green(self):
        return self.channels[1]

    def blue(self):
        return self.channels[2]


@pytest.fixture
def load_module(monkeypatch):
    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtGui", SimpleNamespace(
        QColor=Colour, QIcon=Mock(), QLinearGradient=Mock(), QPainter=Mock(), QPixmap=Mock(),
    ))
    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtCore", SimpleNamespace(Qt=SimpleNamespace(
        AlignmentFlag=SimpleNamespace(AlignRight=1, AlignVCenter=2, AlignCenter=4),
        PenStyle=SimpleNamespace(NoPen=0),
    )))
    return lambda name: SimpleNamespace(**runpy.run_path(str(PLUGIN / f"{name}.py")))


def test_builtin_palettes_and_interpolation(load_module):
    palettes = load_module("palettes")
    assert len(palettes.PALETTE_IDS) == len(palettes.PALETTE_TEXT_KEYS) == 27
    assert set(palettes.PALETTE_IDS) == set(palettes.PALETTE_CATEGORIES)
    assert [p for p, _ in palettes.make_palette(["#000000", "#444444", "#eeeeee"])] == [0, .5, 1]
    stops = [(0, Colour(0, 50, 100)), (1, Colour(100, 100, 0))]
    assert palettes.interpolate_colour(stops, .5).channels == (50, 75, 50)
    assert palettes.interpolate_colour(stops, 1.1).channels == (100, 100, 0)


def test_palette_icon_uses_supplied_stops(load_module):
    palettes = load_module("palettes")
    stops = palettes.PALETTES["grayscale"]
    assert palettes.palette_icon(stops, 120, 20) is palettes.QIcon.return_value
    palettes.QPixmap.assert_called_once_with(120, 20)
    assert palettes.QLinearGradient.return_value.setColorAt.call_args_list == [
        call(position, colour) for position, colour in stops
    ]
    palettes.QPainter.return_value.end.assert_called_once()


def test_read_palette_normalizes_positions_and_keeps_clr_alpha(load_module, tmp_path):
    palette = tmp_path / "table.CLR"
    palette.write_text("Color table\n20,255,0,0,128\n10;0;1;255\n", encoding="utf-8-sig")
    stops = load_module("palettes").read_palette(palette)
    assert [(p, c.channels) for p, c in stops] == [(0, (0, 1, 255, 255)), (1, (255, 0, 0, 128))]


def test_read_palette_keeps_unpositioned_rgb_and_translates_errors(load_module, tmp_path):
    palette = tmp_path / "table.txt"
    palette.write_text("# RGB\n0 1 2\n3 4 5\n", encoding="utf-8")
    read_palette = load_module("palettes").read_palette
    assert [(p, c.channels) for p, c in read_palette(palette)] == [(0, (0, 1, 2)), (1, (3, 4, 5))]
    palette.write_text("0 1 2\n1 3 4 5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="test:mixed_format"):
        read_palette(palette, lambda key: f"test:{key}")


@pytest.mark.parametrize(("language", "heading"), [("es", "Histograma"), ("en", "Histogram")])
def test_histogram_draws_bars_and_distinct_marker_labels(load_module, language, heading):
    painter = Mock()
    load_module("histogram_paint").draw_histogram(
        painter, [1, 3], [5], 0, 10, language,
        sigma_range=(2, 8, 5),
        stat_markers=((9, "P90", "red"), (10, "P90", "red"), (12, "Out", "blue")),
    )
    assert painter.drawRect.call_count == 2
    text = [entry.args[-1] for entry in painter.drawText.call_args_list]
    assert heading in text
    assert text.count("P90: 9") == 1
    assert "P90: 10" not in text
    assert "Out: 12 *" in text

@pytest.mark.parametrize(("row", "error_key"), [
    ("0 nan 2 3", "rgb_range"),
    ("inf 1 2 3", "invalid_positions"),
])
def test_read_palette_rejects_non_finite_clr_values(load_module, tmp_path, row, error_key):
    palette = tmp_path / "table.clr"
    palette.write_text(f"{row}\n2 3 4 5\n", encoding="utf-8")
    with pytest.raises(ValueError, match=error_key):
        load_module("palettes").read_palette(palette, str)
