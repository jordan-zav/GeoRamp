"""Bindings compatibility for classes moved between Qt modules."""

from qgis.PyQt import QtGui, QtWidgets

# QGIS 3.34 with Qt5 exposes QAction in QtWidgets; Qt6 exposes it in QtGui.
QAction = getattr(QtGui, "QAction", None)
if QAction is None:
    QAction = getattr(QtWidgets, "QAction")
