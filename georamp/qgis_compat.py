"""QGIS enums whose SIP aliases differ between QGIS 3 and QGIS 4."""

from qgis import core


def polygon_geometry():
    geometry = getattr(core.Qgis, "GeometryType", None)
    if geometry is not None:
        return geometry.Polygon
    return core.QgsWkbTypes.PolygonGeometry


def raster_source():
    sources = getattr(core.Qgis, "ProcessingSourceType", None)
    if sources is not None:
        return sources.Raster
    return core.QgsProcessing.TypeRaster


def polygon_layer_filter():
    filters = getattr(core.Qgis, "LayerFilter", None)
    if filters is None:
        filters = core.QgsMapLayerProxyModel.Filter
    return filters.PolygonLayer


def shader_interpolation(discrete):
    methods = getattr(core.Qgis, "ShaderInterpolationMethod", None)
    if methods is not None:
        return methods.Discrete if discrete else methods.Linear
    legacy = core.QgsColorRampShader.Type
    return legacy.Discrete if discrete else legacy.Interpolated
