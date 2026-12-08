import runpy
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from georamp.sunshade import (
    SOURCE_PROPERTY,
    is_sunshade_companion,
    remove_sunshade_companion,
    sunshade_companion,
    validate_sunshade_params,
)


def test_sunshade_defaults_are_complete_and_independent():
    assert validate_sunshade_params() == {
        "azimuth": 315.0, "altitude": 45.0, "z_factor": 1.0,
        "opacity": 0.45, "multidirectional": False, "band": 1,
    }
    overrides = {"azimuth": "360", "opacity": 0, "multidirectional": True, "band": "2"}
    result = validate_sunshade_params(overrides)
    assert result == {
        "azimuth": 360.0, "altitude": 45.0, "z_factor": 1.0,
        "opacity": 0.0, "multidirectional": True, "band": 2,
    }
    assert overrides["band"] == "2"
    result["altitude"] = 0.0
    assert validate_sunshade_params()["altitude"] == 45.0


@pytest.mark.parametrize(("params", "error", "message"), [
    ([], ValueError, "mapping"),
    ({"direction": 0}, ValueError, "Unknown"),
    ({"azimuth": -1}, ValueError, "azimuth"),
    ({"azimuth": 361}, ValueError, "azimuth"),
    ({"altitude": 91}, ValueError, "altitude"),
    ({"altitude": float("nan")}, ValueError, "altitude"),
    ({"z_factor": 0}, ValueError, "z_factor"),
    ({"z_factor": -1}, ValueError, "z_factor"),
    ({"z_factor": float("inf")}, ValueError, "z_factor"),
    ({"opacity": 1.1}, ValueError, "opacity"),
    ({"opacity": False}, ValueError, "opacity"),
    ({"band": 0}, ValueError, "band"),
    ({"band": 1.5}, ValueError, "band"),
    ({"band": "bad"}, ValueError, "band"),
    ({"multidirectional": "false"}, TypeError, "multidirectional"),
])
def test_invalid_sunshade_params(params, error, message):
    with pytest.raises(error, match=message):
        validate_sunshade_params(params)


class Layer:
    def __init__(self, layer_id, source_id=None):
        self.layer_id = layer_id
        self.properties = {SOURCE_PROPERTY: source_id} if source_id else {}

    def customProperty(self, name, default):
        return self.properties.get(name, default)

    def id(self):
        return self.layer_id


class Project:
    def __init__(self, *layers):
        self.layers = {layer.id(): layer for layer in layers}

    def mapLayers(self):
        return self.layers.copy()

    def removeMapLayers(self, layer_ids):
        for layer_id in layer_ids:
            del self.layers[layer_id]


def test_lookup_and_removal_use_the_source_id_only():
    source, other, unrelated = Layer("source"), Layer("other"), Layer("hillshade-by-name")
    first, duplicate, other_shade = Layer("first", "source"), Layer("second", "source"), Layer("other-shade", "other")
    project = Project(source, other, unrelated, first, duplicate, other_shade)
    assert sunshade_companion(source, project) is first
    assert sunshade_companion(other, project) is other_shade
    assert is_sunshade_companion(first)
    assert not is_sunshade_companion(unrelated)
    assert remove_sunshade_companion(source, project) == 2
    assert set(project.mapLayers()) == {"source", "other", "hillshade-by-name", "other-shade"}
    assert sunshade_companion(source, project) is None
    assert remove_sunshade_companion(source, project) == 0


class Action:
    def __init__(self, parent):
        self.parent = parent
        self.listeners = []
        self.toggled = SimpleNamespace(connect=self.listeners.append)

    def setCheckable(self, value):
        self.checkable = value

    def setChecked(self, value):
        self.checked = value
        for listener in self.listeners:
            listener(value)


@pytest.mark.parametrize("remembered", [True, False])
def test_dock_action_restores_setting_without_emitting_toggle(monkeypatch, remembered):
    modules = {
        "qgis": ModuleType("qgis"),
        "qgis.PyQt": ModuleType("qgis.PyQt"),
        "qgis.PyQt.QtWidgets": SimpleNamespace(QDockWidget=object, QVBoxLayout=object, QWidget=object),
        "qgis.PyQt.QtCore": SimpleNamespace(Qt=object),
        "georamp.qt_compat": SimpleNamespace(QAction=Action),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    path = Path(__file__).resolve().parents[1] / "georamp/dock.py"
    module = runpy.run_path(str(path), run_name="georamp._dock_test")
    changes = []
    parent = object()
    action = module["dock_action"](parent, remembered, changes.append)
    assert action.parent is parent
    assert action.checkable
    assert action.checked is remembered
    assert changes == []
    action.setChecked(not remembered)
    assert changes == [not remembered]
