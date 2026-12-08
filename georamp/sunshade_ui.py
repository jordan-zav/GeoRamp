"""Compact bilingual controls for a QGIS sun-shading companion."""

from qgis.core import QgsProject
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .sunshade import (
    PARAMS_PROPERTY,
    apply_sunshade_companion,
    remove_sunshade_companion,
    sunshade_companion,
    validate_sunshade_params,
)

TEXT = {
    "en": {
        "shade_title": "Sun-shading",
        "shade_azimuth": "Azimuth (°)",
        "shade_altitude": "Altitude (°)",
        "shade_z_factor": "Z factor",
        "shade_opacity": "Opacity",
        "shade_multi": "Multidirectional",
        "shade_apply": "Apply shading",
        "shade_remove": "Remove shading",
        "shade_single": "Select one raster and an elevation band.",
        "shade_ready": "Uses the selected band as elevation.",
        "shade_active": "Shading is active on band {band}.",
        "shade_error": "Could not apply shading. Check the raster, band and layer group.",
    },
    "es": {
        "shade_title": "Sombreado",
        "shade_azimuth": "Acimut (°)",
        "shade_altitude": "Altitud (°)",
        "shade_z_factor": "Factor Z",
        "shade_opacity": "Opacidad",
        "shade_multi": "Multidireccional",
        "shade_apply": "Aplicar sombreado",
        "shade_remove": "Quitar sombreado",
        "shade_single": "Selecciona un ráster y una banda de elevación.",
        "shade_ready": "Usa la banda seleccionada como elevación.",
        "shade_active": "Sombreado activo en la banda {band}.",
        "shade_error": "No se pudo aplicar el sombreado. Revisa el ráster, la banda y el grupo de capas.",
    },
}


class SunshadeControls(QWidget):
    def __init__(self, dialog):
        super().__init__(dialog)
        self.dialog = dialog
        self.project = QgsProject.instance()
        self.header = QToolButton()
        self.header.setCheckable(True)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.toggled.connect(self.set_expanded)
        self.fields = QWidget()
        form = QFormLayout(self.fields)
        self.spins = {}
        self.labels = {}
        for name, minimum, maximum, decimals, step in (
            ("azimuth", 0, 360, 1, 1),
            ("altitude", 0, 90, 1, 1),
            ("z_factor", 0.000001, 1000000, 6, 0.1),
            ("opacity", 0, 1, 2, 0.05),
        ):
            spin = QDoubleSpinBox()
            spin.setDecimals(decimals)
            spin.setRange(minimum, maximum)
            spin.setSingleStep(step)
            self.spins[name] = spin
            label = QLabel()
            self.labels[name] = label
            form.addRow(label, spin)
        self.multi = QCheckBox()
        form.addRow(self.multi)
        self.apply_button = QPushButton()
        self.remove_button = QPushButton()
        self.apply_button.clicked.connect(self.apply)
        self.remove_button.clicked.connect(self.remove)
        buttons = QHBoxLayout()
        buttons.addWidget(self.apply_button)
        buttons.addWidget(self.remove_button)
        form.addRow(buttons)
        self.status = QLabel()
        self.status.setWordWrap(True)
        form.addRow(self.status)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.header)
        layout.addWidget(self.fields)
        self.set_expanded(False)
        self.update_target()

    def set_expanded(self, expanded):
        self.header.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.fields.setVisible(expanded)
        if expanded:
            self.update_target()

    def source_layer(self):
        return None if self.dialog.multi_check.isChecked() else self.dialog.current_layer()

    def update_target(self):
        self.status.setToolTip("")
        layer = self.source_layer()
        companion = sunshade_companion(layer, self.project) if layer else None
        stored = companion.customProperty(PARAMS_PROPERTY) if companion else None
        try:
            settings = validate_sunshade_params(stored)
        except (TypeError, ValueError):
            settings = validate_sunshade_params()
        for name, spin in self.spins.items():
            spin.setValue(settings[name])
        self.multi.setChecked(settings["multidirectional"])
        self.update_status(layer, companion, settings["band"])

    def update_status(self, layer, companion, band):
        t = self.dialog.t
        self.apply_button.setEnabled(bool(layer))
        self.remove_button.setEnabled(bool(companion))
        if not layer:
            self.status.setText(t("shade_single"))
        elif companion:
            self.status.setText(t("shade_active").format(band=band))
        else:
            self.status.setText(t("shade_ready"))

    def translate(self):
        t = self.dialog.t
        self.header.setText(t("shade_title"))
        for name, label in self.labels.items():
            label.setText(t(f"shade_{name}"))
        self.multi.setText(t("shade_multi"))
        self.apply_button.setText(t("shade_apply"))
        self.remove_button.setText(t("shade_remove"))
        layer = self.source_layer()
        companion = sunshade_companion(layer, self.project) if layer else None
        params = companion.customProperty(PARAMS_PROPERTY, {}) if companion else {}
        band = params.get("band", 1) if isinstance(params, dict) else 1
        self.update_status(layer, companion, band)

    def apply(self):
        layer = self.source_layer()
        if layer is None:
            return
        params = {name: spin.value() for name, spin in self.spins.items()}
        params.update(multidirectional=self.multi.isChecked(), band=self.dialog.band_spin.value())
        try:
            apply_sunshade_companion(layer, self.project, params)
        except (TypeError, ValueError) as error:
            self.status.setText(self.dialog.t("shade_error"))
            self.status.setToolTip(str(error))
        else:
            self.status.setToolTip("")
            self.update_target()

    def remove(self):
        layer = self.source_layer()
        if layer is not None:
            remove_sunshade_companion(layer, self.project)
        self.update_target()
