import math

import pytest

from georamp.exporters import PresetStore, colour_table_text, export_colour_table

VALUES = [-12.5, 0.0, 4.25]
COLOURS = [(0, 5, 255, 255), (255, 255, 255, 255), (255, 10, 0, 128)]


def test_clr_preserves_alpha_and_sanitizes_labels(tmp_path):
    path = tmp_path / "anomaly.CLR"
    export_colour_table(path, VALUES, COLOURS, labels=["Low", "Zero\n(nT)", "High"])
    assert path.read_text() == "-12.5 0 5 255 255 Low\n0 255 255 255 255 Zero (nT)\n4.25 255 10 0 128 High\n"


def test_discrete_clr_preserves_constant_colours_between_upper_bounds():
    rows = colour_table_text(".clr", [1, 2], COLOURS[:2], edges=[0, 1, 2]).splitlines()
    starts = [float(row.split()[0]) for row in rows]
    assert starts == [0, 1, math.nextafter(1, math.inf), 2]
    assert rows[1].split()[1:5] == ["0", "5", "255", "255"]
    assert rows[2].split()[1:5] == ["255", "255", "255", "255"]


def test_continuous_cpt_uses_slices_and_end_colours():
    rows = colour_table_text(".cpt", VALUES, COLOURS).splitlines()
    assert rows[:2] == ["# COLOR_MODEL = RGB", "-12.5 0/5/255 0 255/255/255"]
    assert rows[2].startswith("0 255/255/255 4.25 255/10/0@")
    assert rows[3] == "B 0/5/255"
    assert rows[4].startswith("F 255/10/0@")
    assert rows[5] == "N 0/0/0@100"


def test_discrete_cpt_uses_constant_intervals_and_labels():
    rows = colour_table_text(
        ".cpt", [1, 2], COLOURS[:2], edges=[0, 1, 2], labels=["0 - 1 nT", "1 - 2 nT"],
    ).splitlines()
    assert rows[1:3] == ["0 0/5/255 1 0/5/255 ;0 - 1 nT", "1 255/255/255 2 255/255/255 ;1 - 2 nT"]


def test_cpt_omits_zero_width_slices():
    output = colour_table_text(".cpt", [0, 0, 2], COLOURS)
    assert len(output.splitlines()) == 5
    assert output.splitlines()[1].startswith("0 255/255/255 2 ")
    with pytest.raises(ValueError, match="nonzero interval"):
        colour_table_text(".cpt", [0, 0], COLOURS[:2])


@pytest.mark.parametrize(("extension", "first", "last"), [
    (".tbl", "-12.5,0,5,255", "4.25,255,10,0"),
    (".zon", "{ zone red grn blu}", "4.25 255 10 0"),
])
def test_rgb_tables(extension, first, last):
    rows = colour_table_text(extension, VALUES, COLOURS).splitlines()
    assert rows[0] == first
    assert rows[-1] == last


@pytest.mark.parametrize(("extension", "values", "colours", "options"), [
    (".png", VALUES, COLOURS, {}),
    (".clr", [2, 1], COLOURS[:2], {}),
    (".clr", [float("nan")], COLOURS[:1], {}),
    (".clr", VALUES, COLOURS[:1], {}),
    (".clr", [0], [(0, 0, 0, 256)], {}),
    (".clr", VALUES, COLOURS, {"edges": [0, 1, 2, 3]}),
    (".cpt", VALUES, COLOURS, {"labels": []}),
])
def test_rejects_invalid_table(extension, values, colours, options):
    with pytest.raises(ValueError):
        colour_table_text(extension, values, colours, **options)


def test_named_preset_lifecycle_and_path_independence(tmp_path):
    store = PresetStore(tmp_path / "presets")
    settings = {
        "palette": [[0, "#ff001122"], [1, "#ff334455"]], "method": "symlog",
        "curve": [[0, 0], [0.6, 0.3], [1, 1]], "pivot_enabled": True,
        "pivot_value": 0.0, "pivot_mode": "asymmetric", "gamma": 1.2, "linthresh": 2,
        "legend_decimals": 2, "legend_unit": "nT", "legend_scientific": True,
        "legend_range_labels": True, "shared_range": True,
    }
    assert store.list() == []
    store.save("Anomalías", settings)
    store.save("../B", {"method": "linear"})
    assert store.list() == ["../B", "Anomalías"]
    assert store.load("Anomalías") == settings
    assert len(list((tmp_path / "presets").glob("*.json"))) == 2
    with pytest.raises(FileExistsError):
        store.save("Anomalías", {"method": "normal"})
    assert store.load("Anomalías") == settings
    store.save("Anomalías", {"method": "normal"}, overwrite=True)
    assert store.load("Anomalías") == {"method": "normal"}
    store.delete("Anomalías")
    assert store.list() == ["../B"]
    with pytest.raises(FileNotFoundError):
        store.load("Anomalías")


def test_failed_preset_serialization_retains_existing_json(tmp_path):
    store = PresetStore(tmp_path)
    store.save("One", {"gamma": 1.5})
    with pytest.raises(ValueError):
        store.save("One", {"gamma": float("nan")}, overwrite=True)
    assert store.load("One") == {"gamma": 1.5}
    with pytest.raises(ValueError, match="name"):
        store.save(" ", {})
