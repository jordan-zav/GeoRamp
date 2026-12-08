"""Optional dock host for the existing GeoRamp dialog."""

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QDockWidget, QVBoxLayout, QWidget

from .qt_compat import QAction

DOCK_SETTING = "georamp/docked"

TEXT = {
    "en": {"dock_toggle": "Dock GeoRamp panel"},
    "es": {"dock_toggle": "Acoplar panel GeoRamp"},
}


class GeoRampDockWidget(QDockWidget):
    def __init__(self, iface):
        super().__init__("GeoRamp", iface.mainWindow())
        self.setObjectName("GeoRampDockWidget")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable
                         | QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.iface = iface
        self.dialog = None
        self.floating_geometry = None
        self.area = Qt.DockWidgetArea.RightDockWidgetArea
        host = QWidget(self)
        self.content = QVBoxLayout(host)
        self.content.setContentsMargins(0, 0, 0, 0)
        self.setWidget(host)

    def attach(self, dialog):
        self.floating_geometry = dialog.saveGeometry()
        dialog.hide()
        dialog.setParent(self.widget(), Qt.WindowType.Widget)
        dialog.set_dock_layout(True)
        self.content.addWidget(dialog)
        self.dialog = dialog
        dialog.finished.connect(self.hide)
        self.iface.addDockWidget(self.area, self)

    def detach(self):
        dialog = self.dialog
        if dialog is None:
            return
        self.area = self.iface.mainWindow().dockWidgetArea(self)
        self.hide()
        self.iface.removeDockWidget(self)
        dialog.finished.disconnect(self.hide)
        self.content.removeWidget(dialog)
        dialog.setParent(self.iface.mainWindow(), dialog.floating_flags)
        dialog.set_dock_layout(False)
        dialog.restoreGeometry(self.floating_geometry)
        self.dialog = None

    def closeEvent(self, event):
        if self.dialog is not None:
            self.dialog.close()
        super().closeEvent(event)


def dock_action(parent, docked, toggle):
    action = QAction(parent)
    action.setCheckable(True)
    action.setChecked(docked)
    action.toggled.connect(toggle)
    return action
