"""Parameter validation and QGIS companion-layer management for sun-shading."""

from collections.abc import Mapping
from math import isfinite
from types import MappingProxyType

SOURCE_PROPERTY = "georamp/sunshade_source"
PARAMS_PROPERTY = "georamp/sunshade_params"
DEFAULT_SUNSHADE_PARAMS = MappingProxyType({
    "azimuth": 315.0,
    "altitude": 45.0,
    "z_factor": 1.0,
    "opacity": 0.45,
    "multidirectional": False,
    "band": 1,
})


def validate_sunshade_params(params=None):
    """Return a new parameter mapping with defaults and validated finite values."""
    if params is not None and not isinstance(params, Mapping):
        raise ValueError("Sun-shading parameters must be a mapping")
    params = {**DEFAULT_SUNSHADE_PARAMS, **(params or {})}
    if unknown := params.keys() - DEFAULT_SUNSHADE_PARAMS.keys():
        raise ValueError(f"Unknown sun-shading parameters: {', '.join(sorted(map(str, unknown)))}")

    limits = {"azimuth": (0, 360), "altitude": (0, 90), "opacity": (0, 1)}
    for name in (*limits, "z_factor", "band"):
        try:
            if isinstance(params[name], bool):
                raise TypeError
            value = float(params[name])
            if not isfinite(value):
                raise ValueError
        except (ValueError, TypeError, OverflowError):
            raise ValueError(f"{name} must be a finite number") from None
        if name in limits and not limits[name][0] <= value <= limits[name][1]:
            raise ValueError(f"{name} must be between {limits[name][0]} and {limits[name][1]}")
        if name == "z_factor" and value <= 0:
            raise ValueError("z_factor must be positive")
        if name == "band" and (value < 1 or not value.is_integer()):
            raise ValueError("band must be a positive integer")
        params[name] = int(value) if name == "band" else value

    if not isinstance(params["multidirectional"], bool):
        raise TypeError("multidirectional must be a boolean")
    return params


def is_sunshade_companion(layer):
    return bool(layer.customProperty(SOURCE_PROPERTY, ""))


def _companions(layer, project):
    return [
        candidate for candidate in project.mapLayers().values()
        if candidate.customProperty(SOURCE_PROPERTY, "") == layer.id()
    ]


def sunshade_companion(layer, project):
    return next(iter(_companions(layer, project)), None)


def apply_sunshade_companion(layer, project, params=None):
    """Update or add a Multiply-blended hillshade immediately above its source."""
    from qgis.core import QgsHillshadeRenderer, QgsRasterLayer
    from qgis.PyQt.QtGui import QPainter

    settings = validate_sunshade_params(params)
    if not isinstance(layer, QgsRasterLayer) or not layer.isValid() or is_sunshade_companion(layer):
        raise ValueError("Select a valid source raster")
    band = settings["band"]
    if band > layer.bandCount():
        raise ValueError(f"Band {band} is unavailable on the source raster")
    root = project.layerTreeRoot()
    source_node = root.findLayer(layer.id())
    if source_node is None:
        raise ValueError("The source raster must be in the project layer tree")
    group = source_node.parent()
    if group.isMutuallyExclusive():
        raise ValueError("The source group must allow multiple visible layers")

    companion = sunshade_companion(layer, project)
    is_new = companion is None
    if is_new:
        companion = layer.clone()
    if not companion.isValid() or band > companion.bandCount():
        raise ValueError("The source raster could not be opened for sun-shading")

    provider = companion.dataProvider()
    source_provider = layer.dataProvider()
    provider.setUserNoDataValue(band, source_provider.userNoDataValues(band))
    provider.setUseSourceNoDataValue(band, source_provider.useSourceNoDataValue(band))
    renderer = QgsHillshadeRenderer(provider, band, settings["azimuth"], settings["altitude"])
    renderer.setZFactor(settings["z_factor"])
    renderer.setOpacity(settings["opacity"])
    renderer.setMultiDirectional(settings["multidirectional"])
    companion.setRenderer(renderer)
    companion.setBlendMode(QPainter.CompositionMode.CompositionMode_Multiply)
    companion.setCrs(layer.crs())
    companion.setName(f"{layer.name()} — Hillshade")
    companion.setCustomProperty(SOURCE_PROPERTY, layer.id())
    companion.setCustomProperty(PARAMS_PROPERTY, settings)

    if is_new:
        # A clone of a styled raster must not be restored as a canvas-follow source.
        companion.removeCustomProperty("georamp/stretch")
        project.addMapLayer(companion, False)
    _place_companion(root, source_node, companion)
    companion.emitStyleChanged()
    companion.triggerRepaint()
    return companion


def _place_companion(root, source_node, companion):
    group = source_node.parent()
    siblings = group.children()
    index = siblings.index(source_node)
    existing = root.findLayer(companion.id())
    if existing is None:
        node = group.insertLayer(index, companion)
        node.setItemVisibilityChecked(source_node.itemVisibilityChecked())
    elif not (index and siblings[index - 1] == existing):
        moved = existing.clone()
        group.insertChildNode(index, moved)
        existing.parent().removeChildNode(existing)

    # A custom canvas order takes precedence over the visible layer tree.
    if root.hasCustomLayerOrder():
        order = root.customLayerOrder()
        source = source_node.layer()
        if source in order:
            order = [layer for layer in order if layer != companion]
            order.insert(order.index(source), companion)
            root.setCustomLayerOrder(order)


def remove_sunshade_companion(layer, project):
    """Remove only registered companions of this raster and return their count."""
    companions = _companions(layer, project)
    if companions:
        project.removeMapLayers([companion.id() for companion in companions])
    return len(companions)
