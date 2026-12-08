"""Scientific stretch, presets and table export controls for the QGIS dialog."""

import math
from pathlib import Path

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QLocale
from qgis.PyQt.QtGui import QDoubleValidator
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
)

from .exporters import TABLE_EXTENSIONS, PresetStore, export_colour_table
from .science import SCIENCE_DEFAULTS
from .styling import style_labels

SCIENCE_TRANSLATIONS = {
    "en": {
        "symlog": "Symmetric logarithmic (SymLog)",
        "symlog_help": "Linear near zero or the pivot, logarithmic for larger magnitudes.",
        "gamma": "Gamma (power law)",
        "gamma_help": "Gamma 1 is linear. Higher values place more breaks near the lower bound of each stretch.",
        "gamma_value": "Gamma exponent:",
        "linthresh": "Linear threshold:",
        "auto_value": "Auto",
        "invalid_gamma": "Gamma must be finite and greater than zero.",
        "invalid_linthresh": "The linear threshold must be finite.",
        "invalid_pivot": "The pivot and its mode are invalid.",
        "pivot_enabled": "Anchor the middle colour at a pivot",
        "pivot_value": "Pivot value:",
        "pivot_mode": "Pivot mode:",
        "symmetric": "Symmetric bounds",
        "asymmetric": "Keep bounds (interior pivot)",
        "shared_range": "Share range and histogram across selected layers",
        "shared_range_help": "Samples the selected band and area of every layer. Apply uses a fixed shared stretch, including when the area follows the current canvas.",
        "shared_invalid_band": "Band {band} is unavailable in {name}.",
        "shared_preview": "Shared statistics ({count} layers)",
        "legend_decimals": "Legend decimal places:",
        "legend_scientific": "Scientific notation",
        "legend_unit": "Legend unit:",
        "legend_range_labels": "Label discrete intervals with both bounds",
        "save_preset": "Save preset…",
        "load_preset": "Load preset…",
        "delete_preset": "Delete preset…",
        "preset_name": "Preset name:",
        "preset_empty": "There are no saved presets.",
        "preset_replace": "Replace the preset “{name}”?",
        "preset_delete": "Delete the preset “{name}”?",
        "preset_invalid": "Invalid GeoRamp preset settings.",
        "preset_failed": "The preset could not be processed.",
        "export_table": "Export table…",
        "export_table_failed": "The colour table could not be exported.",
    },
    "es": {
        "symlog": "Logarítmica simétrica (SymLog)",
        "symlog_help": "Lineal cerca de cero o del pivote y logarítmica para magnitudes mayores.",
        "gamma": "Gamma (ley de potencia)",
        "gamma_help": "Gamma 1 es lineal. Valores mayores concentran los cortes cerca del límite inferior de cada tramo.",
        "gamma_value": "Exponente gamma:",
        "linthresh": "Umbral lineal:",
        "auto_value": "Automático",
        "invalid_gamma": "Gamma debe ser finito y mayor que cero.",
        "invalid_linthresh": "El umbral lineal debe ser finito.",
        "invalid_pivot": "El pivote o su modo no son válidos.",
        "pivot_enabled": "Anclar el color central a un pivote",
        "pivot_value": "Valor del pivote:",
        "pivot_mode": "Modo del pivote:",
        "symmetric": "Límites simétricos",
        "asymmetric": "Conservar límites (pivote interior)",
        "shared_range": "Compartir rango e histograma entre capas seleccionadas",
        "shared_range_help": "Muestrea la banda y el área seleccionadas en cada capa. Aplicar fija el estiramiento común, incluso si el área sigue el lienzo.",
        "shared_invalid_band": "La banda {band} no está disponible en {name}.",
        "shared_preview": "Estadísticas compartidas ({count} capas)",
        "legend_decimals": "Decimales de la leyenda:",
        "legend_scientific": "Notación científica",
        "legend_unit": "Unidad de la leyenda:",
        "legend_range_labels": "Etiquetar zonas discretas con ambos límites",
        "save_preset": "Guardar preajuste…",
        "load_preset": "Cargar preajuste…",
        "delete_preset": "Eliminar preajuste…",
        "preset_name": "Nombre del preajuste:",
        "preset_empty": "No hay preajustes guardados.",
        "preset_replace": "¿Reemplazar el preajuste «{name}»?",
        "preset_delete": "¿Eliminar el preajuste «{name}»?",
        "preset_invalid": "Los ajustes del preajuste de GeoRamp no son válidos.",
        "preset_failed": "No se pudo procesar el preajuste.",
        "export_table": "Exportar tabla…",
        "export_table_failed": "No se pudo exportar la tabla de colores.",
    },
}


class ScienceSpinBox(QDoubleSpinBox):
    """Allow small thresholds and scientific input without a long decimal field."""

    def __init__(self, minimum, value):
        super().__init__()
        locale = QLocale.c()
        locale.setNumberOptions(QLocale.NumberOption.RejectGroupSeparator)
        self.validator = QDoubleValidator(minimum, 1e100, 100, self)
        self.validator.setLocale(locale)
        self.setLocale(locale)
        self.setDecimals(100)
        self.setRange(minimum, 1e100)
        self.setValue(value)
        self.setKeyboardTracking(False)
        self.setMaximumWidth(190)

    def textFromValue(self, value):
        return format(value, ".17g")

    def valueFromText(self, text):
        return float(text)

    def validate(self, text, position):
        return self.validator.validate(text, position)


class ScienceControlsMixin:
    def build_shared_range_control(self, form):
        self.shared_range_check = QCheckBox()
        self.shared_range_check.setEnabled(False)
        form.addRow(self.shared_range_check)

    def build_science_controls(self, form):
        self.pivot_enabled_check = QCheckBox()
        self.pivot_value_spin = ScienceSpinBox(-1e100, 0)
        self.pivot_mode_combo = QComboBox()
        for mode in ("symmetric", "asymmetric"):
            self.pivot_mode_combo.addItem(self.t(mode), mode)
        self.linthresh_spin = ScienceSpinBox(0, 0)
        self.gamma_spin = ScienceSpinBox(1e-100, 1)
        self.legend_decimals_spin = QSpinBox()
        self.legend_decimals_spin.setRange(-1, 16)
        self.legend_decimals_spin.setValue(-1)
        self.legend_unit_edit = QLineEdit()
        self.legend_scientific_check = QCheckBox()
        self.legend_range_check = QCheckBox()
        form.addRow(self.pivot_enabled_check)
        self.add_row(form, "pivot_value", self.pivot_value_spin)
        self.add_row(form, "pivot_mode", self.pivot_mode_combo)
        self.add_row(form, "linthresh", self.linthresh_spin)
        self.add_row(form, "gamma_value", self.gamma_spin)
        self.add_row(form, "legend_decimals", self.legend_decimals_spin)
        self.add_row(form, "legend_unit", self.legend_unit_edit)
        form.addRow(self.legend_scientific_check)
        form.addRow(self.legend_range_check)

    def build_preset_buttons(self, layout):
        self.save_preset_button = QPushButton()
        self.load_preset_button = QPushButton()
        self.delete_preset_button = QPushButton()
        self.save_preset_button.clicked.connect(self.save_named_preset)
        self.load_preset_button.clicked.connect(self.load_named_preset)
        self.delete_preset_button.clicked.connect(self.delete_named_preset)
        row = QHBoxLayout()
        for button in (self.save_preset_button, self.load_preset_button, self.delete_preset_button):
            row.addWidget(button)
        layout.addLayout(row)

    def update_science_controls(self):
        method = self.method_combo.currentData()
        for key, widget, visible in (
            ("linthresh", self.linthresh_spin, method == "symlog"),
            ("gamma_value", self.gamma_spin, method == "gamma"),
            ("pivot_value", self.pivot_value_spin, self.pivot_enabled_check.isChecked()),
            ("pivot_mode", self.pivot_mode_combo, self.pivot_enabled_check.isChecked()),
        ):
            widget.setVisible(visible)
            self.form_labels[key].setVisible(visible)
        self.legend_range_check.setEnabled(self.render_combo.currentData() == "discrete")

    def science_widgets(self):
        return (
            self.pivot_enabled_check, self.pivot_value_spin, self.pivot_mode_combo,
            self.linthresh_spin, self.gamma_spin, self.shared_range_check,
            self.legend_decimals_spin, self.legend_scientific_check,
            self.legend_unit_edit, self.legend_range_check,
        )

    def connect_science_signals(self):
        for signal in (
            self.pivot_enabled_check.toggled, self.pivot_value_spin.valueChanged,
            self.pivot_mode_combo.currentIndexChanged, self.linthresh_spin.valueChanged,
            self.gamma_spin.valueChanged, self.legend_decimals_spin.valueChanged,
            self.legend_scientific_check.toggled, self.legend_unit_edit.textChanged,
            self.legend_range_check.toggled,
        ):
            signal.connect(self.science_style_changed)
        self.shared_range_check.toggled.connect(self.save_settings)
        self.shared_range_check.toggled.connect(self.queue_live_analysis)
        self.render_combo.currentIndexChanged.connect(self.update_science_controls)

    def science_style_changed(self, *unused):
        self.update_science_controls()
        self.save_settings()
        self.refresh_live_style()

    def science_settings(self):
        decimals = self.legend_decimals_spin.value()
        return {
            "pivot_enabled": self.pivot_enabled_check.isChecked(),
            "pivot_value": self.pivot_value_spin.value(),
            "pivot_mode": self.pivot_mode_combo.currentData(),
            "linthresh": self.linthresh_spin.value() or None,
            "gamma": self.gamma_spin.value(),
            "shared_range": self.shared_range_check.isChecked(),
            "legend_decimals": None if decimals == -1 else decimals,
            "legend_scientific": self.legend_scientific_check.isChecked(),
            "legend_unit": self.legend_unit_edit.text().strip(),
            "legend_range_labels": self.legend_range_check.isChecked(),
        }

    def restore_science_settings(self, state):
        options = {**SCIENCE_DEFAULTS, **state}
        pivot_value = float(options["pivot_value"])
        mode = options["pivot_mode"]
        threshold = float(options["linthresh"] or 0)
        gamma = float(options["gamma"])
        decimals = options["legend_decimals"]
        unit = options["legend_unit"]
        if (not all(map(math.isfinite, (pivot_value, threshold, gamma))) or gamma <= 0
                or mode not in ("symmetric", "asymmetric")
                or (decimals is not None and (type(decimals) is not int or not 0 <= decimals <= 16))
                or not isinstance(unit, str)):
            raise ValueError(self.t("preset_invalid"))
        self.pivot_enabled_check.setChecked(bool(options["pivot_enabled"]))
        self.pivot_value_spin.setValue(pivot_value)
        self.pivot_mode_combo.setCurrentIndex(self.pivot_mode_combo.findData(mode))
        self.linthresh_spin.setValue(threshold)
        self.gamma_spin.setValue(gamma)
        self.shared_range_check.setChecked(bool(options["shared_range"]))
        self.legend_decimals_spin.setValue(-1 if decimals is None else decimals)
        self.legend_scientific_check.setChecked(bool(options["legend_scientific"]))
        self.legend_unit_edit.setText(unit)
        self.legend_range_check.setChecked(bool(options["legend_range_labels"]))

    def uses_shared_range(self):
        return self.multi_check.isChecked() and self.shared_range_check.isChecked()

    def preset_store(self):
        directory = self.settings.value("georamp/preset_directory", "") or (
            Path(QgsApplication.qgisSettingsDirPath()) / "georamp" / "presets"
        )
        return PresetStore(directory)

    def save_named_preset(self):
        title = self.t("save_preset")
        name, accepted = QInputDialog.getText(self, title, self.t("preset_name"))
        if not accepted or not name.strip():
            return
        try:
            store = self.preset_store()
            settings = self.style_parameters()
            try:
                store.save(name, settings)
            except FileExistsError:
                if self.confirm_preset(title, "preset_replace", name):
                    store.save(name, settings, overwrite=True)
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.warning(self, self.t("preset_failed"), str(error))

    def confirm_preset(self, title, message, name):
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        return QMessageBox.question(
            self, title, self.t(message).format(name=name), yes | no, no,
        ) == yes

    def pick_preset(self, store, title):
        names = store.list()
        if not names:
            QMessageBox.information(self, title, self.t("preset_empty"))
            return None
        name, accepted = QInputDialog.getItem(self, title, self.t("preset_name"), names, 0, False)
        return name if accepted else None

    def load_named_preset(self):
        try:
            store = self.preset_store()
            name = self.pick_preset(store, self.t("load_preset"))
            if name:
                self.restore_stretch_parameters(store.load(name), name)
                self.save_settings()
                self.queue_live_analysis()
        except (OSError, TypeError, ValueError, KeyError) as error:
            QMessageBox.warning(self, self.t("preset_failed"), str(error))

    def delete_named_preset(self):
        title = self.t("delete_preset")
        try:
            store = self.preset_store()
            name = self.pick_preset(store, title)
            if name and self.confirm_preset(title, "preset_delete", name):
                store.delete(name)
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.warning(self, self.t("preset_failed"), str(error))

    def export_current_table(self):
        self.start_calculation("export")

    def save_calculated_table(self, calculated):
        table_filters = {
            "RGBA (*.clr)": ".clr", "GMT (*.cpt)": ".cpt",
            "RGB (*.tbl)": ".tbl", "Geosoft (*.zon)": ".zon",
        }
        path, selected = QFileDialog.getSaveFileName(
            self, self.t("export_table"), "", ";;".join(table_filters),
        )
        if not path:
            return
        if Path(path).suffix.lower() not in TABLE_EXTENSIONS:
            path += table_filters.get(selected, ".clr")
        settings = self.style_parameters()
        _, values, colours, edges = calculated
        try:
            export_colour_table(
                path, values, [colour.getRgb() for colour in colours],
                edges=edges if settings["render"] == "discrete" else None,
                labels=style_labels(calculated, settings),
            )
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, self.t("export_table_failed"), str(error))

    def translate_science_controls(self):
        self.update_combo_text(self.pivot_mode_combo, {
            mode: self.t(mode) for mode in ("symmetric", "asymmetric")
        })
        self.legend_decimals_spin.setSpecialValueText(self.t("auto_value"))
        self.linthresh_spin.setSpecialValueText(self.t("auto_value"))
        self.shared_range_check.setToolTip(self.t("shared_range_help"))
        for widget, key in (
            (self.pivot_enabled_check, "pivot_enabled"),
            (self.shared_range_check, "shared_range"),
            (self.legend_scientific_check, "legend_scientific"),
            (self.legend_range_check, "legend_range_labels"),
            (self.save_preset_button, "save_preset"),
            (self.load_preset_button, "load_preset"),
            (self.delete_preset_button, "delete_preset"),
            (self.export_table_button, "export_table"),
        ):
            widget.setText(self.t(key))
