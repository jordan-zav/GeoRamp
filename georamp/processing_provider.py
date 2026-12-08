"""GeoRamp Processing tools, usable without the configuration dialog."""

import json
import math
import re
from pathlib import Path

from qgis import core
from qgis.core import (
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputMultipleLayers,
    QgsProcessingOutputRasterLayer,
    QgsProcessingParameterBand,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFile,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterFolderDestination,
    QgsProcessingParameterMultipleLayers,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterString,
    QgsProcessingProvider,
    QgsRasterLayer,
    QgsReadWriteContext,
)
from qgis.PyQt.QtCore import QCoreApplication, QIODevice, QSaveFile
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtXml import QDomDocument

from .distributions import percentile_range
from .recipes import BUILTIN_RAMPS, METHODS, RENDERS, create_recipe, load_recipe
from .styling import apply_style, calculate_style

_RAMP_IDS = tuple(BUILTIN_RAMPS)
_GRID_SIZE = 512
_IDENTITY_CURVE = ((0, 0), (1, 1))


def _tr(message):
    return QCoreApplication.translate("GeoRampProcessing", message)


def _histogram(values, minimum, maximum, bins):
    counts = [0] * bins
    span = maximum - minimum
    for value in values:
        if minimum <= value <= maximum:
            counts[min(bins - 1, int((value - minimum) / span * bins))] += 1
    return counts


def _analyse(layer, recipe, feedback, start, end):
    band = recipe["band"]
    provider = layer.dataProvider()
    extent = layer.extent()
    width = min(_GRID_SIZE, layer.width() or _GRID_SIZE)
    height = min(_GRID_SIZE, layer.height() or _GRID_SIZE)
    block = provider.block(band, extent, width, height)
    if block is None or not block.isValid():
        raise ValueError(_tr("Could not read raster samples."))

    values = []
    mean, m2 = 0.0, 0.0
    for row in range(height):
        if feedback.isCanceled():
            return None
        for column in range(width):
            if block.isNoData(row, column):
                continue
            value = block.value(row, column)
            if math.isfinite(value):
                values.append(value)
                delta = value - mean
                mean += delta / len(values)
                m2 += delta * (value - mean)
        feedback.setProgress(start + (end - start) * (row + 1) / height)
    if not values:
        raise ValueError(_tr("The band contains no valid samples."))

    data_minimum, data_maximum = min(values), max(values)
    minimum, maximum = recipe["manual_limits"] or (data_minimum, data_maximum)
    if maximum <= minimum or not math.isfinite(maximum - minimum):
        raise ValueError(_tr("The stretch needs an increasing range with a finite span."))
    if recipe["percentiles"]:
        counts = _histogram(values, minimum, maximum, 1024)
        minimum, maximum = percentile_range(counts, minimum, maximum, *recipe["percentiles"])
    return {
        "band": band,
        "minimum": minimum,
        "maximum": maximum,
        "data_minimum": data_minimum,
        "data_maximum": data_maximum,
        "mean": mean,
        "stddev": math.sqrt(m2 / (len(values) - 1)) if len(values) > 1 else 0,
        "counts": _histogram(values, minimum, maximum, 256),
        "sample_count": len(values),
        "sample_extent": [extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum()],
        "sample_crs": layer.crs().toWkt(),
        "user_nodata": [[item.min(), item.max()] for item in provider.userNoDataValues(band)],
        "use_source_nodata": provider.useSourceNoDataValue(band),
    }


def _style_settings(recipe):
    palette = recipe["ramp"]
    if isinstance(palette, str):
        colours = BUILTIN_RAMPS[palette]
        palette = [(index / (len(colours) - 1), colour) for index, colour in enumerate(colours)]
    if recipe["invert"]:
        palette = [(1 - position, colour) for position, colour in reversed(palette)]
    low, high = recipe["percentiles"] or (2, 98)
    return dict(
        recipe,
        palette=palette,
        curve=recipe["curve"] or _IDENTITY_CURVE,
        percentiles=recipe["percentiles"] is not None,
        low_percentile=low,
        high_percentile=high,
        manual=recipe["manual_limits"] is not None,
        dynamic_follow=False,
    )


def _prepare_styles(layers, recipe, feedback):
    for layer in layers:
        if not isinstance(layer, QgsRasterLayer) or not layer.isValid():
            raise QgsProcessingException(_tr("Select valid raster layers."))
        if recipe["band"] > layer.bandCount():
            raise QgsProcessingException(
                _tr("Band {band} does not exist in {layer}.").format(
                    band=recipe["band"], layer=layer.name()
                )
            )

    settings = _style_settings(recipe)
    prepared = []
    step = 90 / len(layers)
    for index, layer in enumerate(layers):
        if feedback.isCanceled():
            return None
        try:
            result = _analyse(layer, recipe, feedback, step * index, step * (index + 1))
            if result is None or feedback.isCanceled():
                return None
            calculated = calculate_style(result, settings)
        except ValueError as exc:
            raise QgsProcessingException(f"{layer.name()}: {exc}") from exc
        prepared.append(calculated)
    return prepared, settings


def _save_qml(layer, path):
    document = QDomDocument()
    message = layer.exportNamedStyle(document, QgsReadWriteContext())
    if not message:
        data = document.toByteArray(2)
        output = QSaveFile(str(path))
        if (
            output.open(QIODevice.OpenModeFlag.WriteOnly)
            and output.write(data) == len(data)
            and output.commit()
        ):
            return str(path)
        message = output.errorString()
    raise QgsProcessingException(
        _tr("Could not export {path}: {message}").format(path=path, message=message)
    )


class _GeoRampAlgorithm(QgsProcessingAlgorithm):
    def group(self):
        return _tr("Raster styling")

    def groupId(self):
        return "raster_styling"

    def flags(self):
        # Both algorithms change live project layers and emit style signals.
        if hasattr(core.Qgis, "ProcessingAlgorithmFlag"):
            no_threading = core.Qgis.ProcessingAlgorithmFlag.NoThreading
        else:
            no_threading = QgsProcessingAlgorithm.Flag.FlagNoThreading
        return super().flags() | no_threading


class ApplyGeoRampStyleAlgorithm(_GeoRampAlgorithm):
    def name(self):
        return "apply_style"

    def displayName(self):
        return _tr("Apply GeoRamp style")

    def shortHelpString(self):
        return _tr(
            "Style a raster layer using samples from its full extent. Enter both values "
            "for one pair of optional limits. For Custom, enter a JSON array of [x, y] "
            "control points from [0, 0] to [1, 1]. Optionally export a QML style file."
        )

    def createInstance(self):
        return ApplyGeoRampStyleAlgorithm()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterRasterLayer("INPUT", _tr("Input raster")))
        self.addParameter(QgsProcessingParameterBand(
            "BAND", _tr("Band"), defaultValue=1, parentLayerParameterName="INPUT"
        ))
        self.addParameter(QgsProcessingParameterEnum("RAMP", _tr("Colour ramp"), list(_RAMP_IDS), defaultValue=0))
        self.addParameter(QgsProcessingParameterBoolean("INVERT", _tr("Invert ramp"), defaultValue=False))
        self.addParameter(QgsProcessingParameterEnum("METHOD", _tr("Distribution"), list(METHODS), defaultValue=0))
        self.addParameter(QgsProcessingParameterEnum("RENDER", _tr("Rendering"), list(RENDERS), defaultValue=0))
        self.addParameter(QgsProcessingParameterNumber(
            "BINS", _tr("Bins"), QgsProcessingParameterNumber.Type.Integer,
            defaultValue=39, minValue=2, maxValue=255,
        ))
        self.addParameter(QgsProcessingParameterNumber(
            "SIGMA", _tr("Normal distribution sigma"), QgsProcessingParameterNumber.Type.Double,
            defaultValue=2, minValue=0.5, maxValue=6,
        ))
        self.addParameter(QgsProcessingParameterBoolean(
            "SHIFT_LOG", _tr("Shift nonpositive values for log-linear"), defaultValue=False
        ))
        for name, label, minimum, maximum in (
            ("LOW_PERCENTILE", _tr("Lower percentile"), 0, 100),
            ("HIGH_PERCENTILE", _tr("Upper percentile"), 0, 100),
            ("MINIMUM", _tr("Manual minimum"), -1e300, 1e300),
            ("MAXIMUM", _tr("Manual maximum"), -1e300, 1e300),
        ):
            self.addParameter(QgsProcessingParameterNumber(
                name, label, QgsProcessingParameterNumber.Type.Double,
                optional=True, minValue=minimum, maxValue=maximum,
            ))
        self.addParameter(QgsProcessingParameterString("CURVE", _tr("Custom curve (JSON)"), optional=True))
        self.addParameter(QgsProcessingParameterBoolean(
            "COMPACT_LEGEND", _tr("Compact legend for continuous rendering"), defaultValue=False
        ))
        self.addParameter(QgsProcessingParameterFileDestination(
            "OUTPUT_QML", _tr("QML style file"), "QGIS layer style (*.qml)",
            optional=True, createByDefault=False,
        ))
        self.addOutput(QgsProcessingOutputRasterLayer("OUTPUT", _tr("Styled raster")))

    def _limits(self, parameters, context, low, high):
        present = [parameters.get(key) not in (None, "") for key in (low, high)]
        if all(present):
            return [self.parameterAsDouble(parameters, key, context) for key in (low, high)]
        if any(present):
            raise ValueError(_tr("Supply both {low} and {high}.").format(low=low, high=high))
        return None

    def processAlgorithm(self, parameters, context, feedback):
        layer = self.parameterAsRasterLayer(parameters, "INPUT", context)
        curve = self.parameterAsString(parameters, "CURVE", context).strip()
        output = self.parameterAsFileOutput(parameters, "OUTPUT_QML", context)
        if output and Path(output).suffix.lower() != ".qml":
            raise QgsProcessingException(_tr("OUTPUT_QML must end in .qml."))
        try:
            recipe = create_recipe(
                ramp=_RAMP_IDS[self.parameterAsEnum(parameters, "RAMP", context)],
                invert=self.parameterAsBool(parameters, "INVERT", context),
                band=self.parameterAsInt(parameters, "BAND", context),
                method=METHODS[self.parameterAsEnum(parameters, "METHOD", context)],
                render=RENDERS[self.parameterAsEnum(parameters, "RENDER", context)],
                bins=self.parameterAsInt(parameters, "BINS", context),
                sigma=self.parameterAsDouble(parameters, "SIGMA", context),
                shift_log=self.parameterAsBool(parameters, "SHIFT_LOG", context),
                percentiles=self._limits(parameters, context, "LOW_PERCENTILE", "HIGH_PERCENTILE"),
                manual_limits=self._limits(parameters, context, "MINIMUM", "MAXIMUM"),
                curve=json.loads(curve) if curve else None,
                compact_legend=self.parameterAsBool(parameters, "COMPACT_LEGEND", context),
            )
        except (IndexError, ValueError) as exc:
            raise QgsProcessingException(str(exc)) from exc

        prepared = _prepare_styles([layer], recipe, feedback)
        if prepared is None:
            return {}
        styles, settings = prepared
        apply_style(layer, styles[0], settings)
        results = {"OUTPUT": layer.id()}
        if output:
            results["OUTPUT_QML"] = _save_qml(layer, Path(output))
        feedback.setProgress(100)
        return results


class ApplyGeoRampRecipeAlgorithm(_GeoRampAlgorithm):
    def name(self):
        return "apply_recipe"

    def displayName(self):
        return _tr("Apply GeoRamp recipe")

    def shortHelpString(self):
        return _tr(
            "Apply one GeoRamp v1 JSON recipe to each selected raster layer using samples "
            "from its full extent. If an output directory is provided, each QML filename "
            "starts with the layer's position in the input list."
        )

    def createInstance(self):
        return ApplyGeoRampRecipeAlgorithm()

    def initAlgorithm(self, config=None):
        if hasattr(core.Qgis, "ProcessingSourceType"):
            raster_type = core.Qgis.ProcessingSourceType.Raster
        else:
            raster_type = QgsProcessing.SourceType.TypeRaster
        layers = QgsProcessingParameterMultipleLayers("INPUT", _tr("Input rasters"), raster_type)
        layers.setMinimumNumberInputs(1)
        self.addParameter(layers)
        self.addParameter(QgsProcessingParameterFile(
            "RECIPE", _tr("GeoRamp recipe"), extension="json"
        ))
        self.addParameter(QgsProcessingParameterFolderDestination(
            "OUTPUT_DIRECTORY", _tr("QML output directory"), optional=True, createByDefault=False
        ))
        self.addOutput(QgsProcessingOutputMultipleLayers("OUTPUT", _tr("Styled rasters")))

    def processAlgorithm(self, parameters, context, feedback):
        layers = self.parameterAsLayerList(parameters, "INPUT", context)
        if not layers:
            raise QgsProcessingException(_tr("Select at least one raster layer."))
        output = self.parameterAsFileOutput(parameters, "OUTPUT_DIRECTORY", context)
        try:
            recipe = load_recipe(self.parameterAsFile(parameters, "RECIPE", context))
            prepared = _prepare_styles(layers, recipe, feedback)
            if prepared is None:
                return {}
            if output:
                Path(output).mkdir(parents=True, exist_ok=True)
        except (OSError, ValueError) as exc:
            raise QgsProcessingException(str(exc)) from exc

        styles, settings = prepared
        layer_ids = []
        for index, (layer, calculated) in enumerate(zip(layers, styles), 1):
            if feedback.isCanceled():
                break
            apply_style(layer, calculated, settings)
            if output:
                name = re.sub(r"[^\w-]+", "_", layer.name()).strip("_")[:80] or "raster"
                _save_qml(layer, Path(output) / f"{index:03d}_{name}.qml")
            layer_ids.append(layer.id())
            feedback.setProgress(90 + 10 * index / len(layers))
        results = {"OUTPUT": layer_ids}
        if output:
            results["OUTPUT_DIRECTORY"] = output
        return results


class GeoRampProcessingProvider(QgsProcessingProvider):
    def id(self):
        return "georamp"

    def name(self):
        return "GeoRamp"

    def icon(self):
        return QIcon(str(Path(__file__).with_name("icon.png")))

    def loadAlgorithms(self):
        self.addAlgorithm(ApplyGeoRampStyleAlgorithm())
        self.addAlgorithm(ApplyGeoRampRecipeAlgorithm())
