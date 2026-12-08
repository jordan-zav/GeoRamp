import configparser
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from georamp.recipes import (
    BUILTIN_RAMPS,
    METHODS,
    RENDERS,
    create_recipe,
    load_recipe,
    save_recipe,
    validate_recipe,
)

PLUGIN = Path(__file__).resolve().parents[1] / "georamp"


def test_builtin_ramp_recipes_and_defaults():
    assert len(BUILTIN_RAMPS) == 27
    for name in BUILTIN_RAMPS:
        assert create_recipe(name)["ramp"] == name
    assert create_recipe() == {
        "format": "georamp-recipe", "version": 1, "ramp": "classic_geophysics",
        "invert": False, "band": 1, "method": "linear", "render": "continuous",
        "bins": 39, "sigma": 2.0, "shift_log": False, "compact_legend": False,
        "percentiles": None, "manual_limits": None, "curve": None,
    }


@pytest.mark.parametrize(("field", "value"), [
    ("format", "georamp-stretch"),
    ("version", 2),
    ("version", True),
    ("version", 1.0),
    ("ramp", "unknown"),
    ("ramp", {"name": "viridis"}),
    ("ramp", [[0, "#000000"]]),
    ("ramp", [[0.1, "#000000"], [1, "#ffffff"]]),
    ("ramp", [[0, "#000000"], [0, "#ffffff"], [1, "#ffffff"]]),
    ("ramp", [[0, "#000000"], [1, "white"]]),
    ("ramp", [[False, "#000000"], [1, "#ffffff"]]),
    ("ramp", [[0, "#000000"], [float("nan"), "#ffffff"], [1, "#ffffff"]]),
    ("ramp", [[0], [1, "#ffffff"]]),
    ("invert", 1),
    ("band", 0),
    ("band", 2.5),
    ("band", True),
    ("method", "log"),
    ("render", "interpolated"),
    ("bins", 1),
    ("bins", 256),
    ("bins", 3.0),
    ("sigma", 0),
    ("sigma", 7),
    ("sigma", "2"),
    ("sigma", float("inf")),
    ("sigma", 10**400),
    ("shift_log", "true"),
    ("percentiles", [2]),
    ("percentiles", [-1, 50]),
    ("percentiles", [1, 101]),
    ("percentiles", [90, 10]),
    ("manual_limits", [1, 1]),
    ("manual_limits", [1, float("inf")]),
    ("manual_limits", [-1e308, 1e308]),
    ("manual_limits", [False, 9]),
    ("curve", [[0, 0], [0.4, 0.8], [0.7, 0.5], [1, 1]]),
    ("curve", [[0, 0], [0.4, 0.8], [0.4, 0.9], [1, 1]]),
    ("curve", [[0, 0], [1, 0.9]]),
    ("curve", [[0, 0], [1, True]]),
    ("curve", [[0, 0]]),
    ("curve", ["00", [1, 1]]),
    ("compact_legend", None),
])
def test_rejects_invalid_recipe_fields(field, value):
    with pytest.raises(ValueError, match=rf"^{field}(?:\[|:)"):
        validate_recipe(dict(create_recipe(), **{field: value}))


def test_required_optional_and_conflicting_fields():
    recipe = create_recipe()
    for field in ("curve", "percentiles", "manual_limits"):
        del recipe[field]
    assert validate_recipe(recipe) == create_recipe()
    del recipe["bins"]
    with pytest.raises(ValueError, match="missing fields bins"):
        validate_recipe(recipe)
    with pytest.raises(ValueError, match="unknown fields 'inverted'"):
        validate_recipe(dict(create_recipe(), inverted=True))
    with pytest.raises(ValueError, match="JSON object"):
        validate_recipe([])
    with pytest.raises(ValueError, match="required for the custom method"):
        create_recipe(method="custom")
    with pytest.raises(ValueError, match="choose either manual limits or percentiles"):
        create_recipe(percentiles=[2, 98], manual_limits=[10, 100])


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("render", RENDERS)
def test_recipe_methods_rendering_and_bounds(method, render):
    curve = [[0, 0], [0.2, 0.7], [0.4, 0.7], [1, 1]] if method == "custom" else None
    recipe = create_recipe(
        method=method, render=render, curve=curve, percentiles=[0, 100],
        bins=255, sigma=0.5, shift_log=True, compact_legend=True,
    )
    assert validate_recipe(recipe) == recipe
    assert recipe["percentiles"] == [0.0, 100.0]


def test_inline_recipe_normalizes_without_aliasing_and_round_trips(tmp_path):
    ramp = [[0, "#000000"], [0.25, "#80ABCDEF"], [1, "#FFFFFF"]]
    recipe = create_recipe(
        ramp, invert=True, band=3, method="custom", render="discrete", bins=2,
        manual_limits=(-4, 26), curve=((0, 0), (0.5, 0.8), (1, 1)),
    )
    ramp[1][1] = "#000000"
    assert recipe["ramp"][1] == [0.25, "#80abcdef"]
    assert recipe["curve"][1] == [0.5, 0.8]
    path = tmp_path / "recipe.json"
    save_recipe(recipe, path)
    raw = path.read_bytes()
    assert json.loads(raw) == recipe == load_recipe(path)
    assert raw.endswith(b"\n") and b"\r" not in raw
    save_recipe(load_recipe(path), path)
    assert path.read_bytes() == raw
    with pytest.raises(ValueError, match="^ramp:"):
        save_recipe(dict(recipe, ramp="unknown"), path)
    assert path.read_bytes() == raw
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(("contents", "message"), [
    (b"{", "invalid JSON at line 1, column 2"),
    (b'{"format":"georamp-recipe","format":"georamp-recipe"}', "duplicate field 'format'"),
    (b"\xff", "expected UTF-8"),
])
def test_load_recipe_explains_bad_files(tmp_path, contents, message):
    path = tmp_path / "invalid.json"
    path.write_bytes(contents)
    with pytest.raises(ValueError, match=message):
        load_recipe(path)


def test_plugin_advertises_provider():
    metadata = configparser.ConfigParser(interpolation=None)
    metadata.read(PLUGIN / "metadata.txt", encoding="utf-8")
    assert metadata.getboolean("general", "hasProcessingProvider")


@pytest.fixture
def processing_module(monkeypatch):
    """Record Processing registration calls in Python environments without QGIS."""
    class Parameter:
        def __init__(self, name, label, *args, **kwargs):
            self.name, self.label, self.args, self.kwargs = name, label, args, kwargs

        def setMinimumNumberInputs(self, count):
            self.minimum_inputs = count

    class Algorithm:
        def __init__(self):
            self.parameters = {}
            self.outputs = {}

        def addParameter(self, parameter):
            self.parameters[parameter.name] = parameter

        def addOutput(self, output):
            self.outputs[output.name] = output

        def flags(self):
            return 2

    class Provider:
        def __init__(self):
            self.algorithms = {}

        def addAlgorithm(self, algorithm):
            algorithm.initAlgorithm()
            self.algorithms[f"{self.id()}:{algorithm.name()}"] = algorithm

    parameter_types = (
        "ParameterBand", "ParameterBoolean", "ParameterEnum", "ParameterFile",
        "ParameterFileDestination", "ParameterFolderDestination", "ParameterMultipleLayers",
        "ParameterNumber", "ParameterRasterLayer", "ParameterString",
        "OutputMultipleLayers", "OutputRasterLayer",
    )
    core = SimpleNamespace(**{
        f"QgsProcessing{name}": type(name, (Parameter,), {}) for name in parameter_types
    })
    core.QgsProcessingParameterNumber.Type = SimpleNamespace(Integer=1, Double=2)
    core.QgsProcessing = SimpleNamespace()
    core.Qgis = SimpleNamespace(
        ProcessingAlgorithmFlag=SimpleNamespace(NoThreading=64),
        ProcessingSourceType=SimpleNamespace(Raster=3),
    )
    core.QgsProcessingAlgorithm = Algorithm
    core.QgsProcessingProvider = Provider
    core.QgsProcessingException = RuntimeError
    core.QgsRasterLayer = object
    core.QgsReadWriteContext = object
    monkeypatch.setitem(sys.modules, "qgis", SimpleNamespace(core=core))
    monkeypatch.setitem(sys.modules, "qgis.core", core)
    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtCore", SimpleNamespace(
        QCoreApplication=SimpleNamespace(translate=lambda context, message: message),
        QIODevice=object, QSaveFile=object,
    ))
    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtGui", SimpleNamespace(QIcon=Path))
    monkeypatch.setitem(sys.modules, "qgis.PyQt.QtXml", SimpleNamespace(QDomDocument=object))
    monkeypatch.setitem(sys.modules, "georamp.styling", SimpleNamespace(
        apply_style=None, calculate_style=None
    ))
    spec = importlib.util.spec_from_file_location(
        "georamp.processing_metadata_under_test", PLUGIN / "processing_provider.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_processing_provider_and_algorithm_metadata(processing_module):
    provider = processing_module.GeoRampProcessingProvider()
    assert provider.id() == "georamp"
    assert provider.name() == "GeoRamp"
    assert provider.icon() == PLUGIN / "icon.png"
    provider.loadAlgorithms()
    assert set(provider.algorithms) == {"georamp:apply_style", "georamp:apply_recipe"}
    for algorithm in provider.algorithms.values():
        assert algorithm.flags() == 66
        assert algorithm.groupId() == "raster_styling"
        assert algorithm.displayName()
        assert algorithm.shortHelpString()
        assert type(algorithm.createInstance()) is type(algorithm)


def test_apply_style_processing_parameters(processing_module):
    algorithm = processing_module.ApplyGeoRampStyleAlgorithm()
    algorithm.initAlgorithm()
    params = algorithm.parameters
    assert set(params) == {
        "INPUT", "BAND", "RAMP", "INVERT", "METHOD", "RENDER", "BINS", "SIGMA",
        "SHIFT_LOG", "LOW_PERCENTILE", "HIGH_PERCENTILE", "MINIMUM", "MAXIMUM",
        "CURVE", "COMPACT_LEGEND", "OUTPUT_QML",
    }
    assert type(params["INPUT"]).__name__ == "ParameterRasterLayer"
    assert params["BAND"].kwargs == {"defaultValue": 1, "parentLayerParameterName": "INPUT"}
    assert tuple(params["RAMP"].args[0]) == tuple(BUILTIN_RAMPS)
    assert tuple(params["METHOD"].args[0]) == METHODS
    assert tuple(params["RENDER"].args[0]) == RENDERS
    assert params["BINS"].kwargs == {"defaultValue": 39, "minValue": 2, "maxValue": 255}
    for name in ("LOW_PERCENTILE", "HIGH_PERCENTILE", "MINIMUM", "MAXIMUM", "CURVE", "OUTPUT_QML"):
        assert params[name].kwargs["optional"] is True
    assert params["OUTPUT_QML"].kwargs["createByDefault"] is False
    assert params["OUTPUT_QML"].args[0].endswith("(*.qml)")
    assert type(algorithm.outputs["OUTPUT"]).__name__ == "OutputRasterLayer"


def test_apply_recipe_processing_parameters(processing_module):
    algorithm = processing_module.ApplyGeoRampRecipeAlgorithm()
    algorithm.initAlgorithm()
    params = algorithm.parameters
    assert set(params) == {"INPUT", "RECIPE", "OUTPUT_DIRECTORY"}
    assert type(params["INPUT"]).__name__ == "ParameterMultipleLayers"
    assert params["INPUT"].args == (3,)
    assert params["INPUT"].minimum_inputs == 1
    assert params["RECIPE"].kwargs == {"extension": "json"}
    assert params["OUTPUT_DIRECTORY"].kwargs == {"optional": True, "createByDefault": False}
    assert type(algorithm.outputs["OUTPUT"]).__name__ == "OutputMultipleLayers"
