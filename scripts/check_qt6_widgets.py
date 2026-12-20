"""Exercise GeoRamp's actual Qt widget with an existing Qt6 binding, offscreen.

Only qgis.PyQt is bridged here. This does not emulate or certify QGIS core APIs.
"""
import ast
import json
import os
import sys
from pathlib import Path
from types import ModuleType

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
    binding = 'PyQt6'
except ImportError:
    from PySide6 import QtCore, QtGui, QtTest, QtWidgets
    binding = 'PySide6'

qgis = ModuleType('qgis')
pyqt = ModuleType('qgis.PyQt')
qgis.PyQt = pyqt
sys.modules.update({'qgis': qgis, 'qgis.PyQt': pyqt})
core = ModuleType('qgis.PyQt.QtCore')
for name in dir(QtCore):
    setattr(core, name, getattr(QtCore, name))
core.pyqtSignal = QtCore.pyqtSignal if binding == 'PyQt6' else QtCore.Signal
for name, module in (('QtCore', core), ('QtGui', QtGui), ('QtWidgets', QtWidgets)):
    setattr(pyqt, name, module)
    sys.modules['qgis.PyQt.' + name] = module

owners = {'Qt': QtCore.Qt}
for module in (QtGui, QtWidgets):
    for name in ('QPainter', 'QColor', 'QAbstractItemView', 'QListWidget', 'QFrame', 'QDialogButtonBox',
                 'QDockWidget', 'QHBoxLayout', 'QVBoxLayout'):
        if hasattr(module, name):
            owners[name] = getattr(module, name)


def resolve(node):
    if isinstance(node, ast.Name):
        return owners[node.id]
    return getattr(resolve(node.value), node.attr)


checked = 0
for path in (ROOT / 'georamp').glob('*.py'):
    for node in ast.walk(ast.parse(path.read_bytes())):
        if not isinstance(node, ast.Attribute):
            continue
        root = node
        while isinstance(root, ast.Attribute):
            root = root.value
        if isinstance(root, ast.Name) and root.id in owners:
            resolve(node)
            checked += 1

from georamp.curve_editor import CurveHistogram
from georamp.dock import GeoRampDockWidget
from georamp.qt_compat import QAction

if not __debug__:
    raise RuntimeError("Widget checks require Python assertions.")

app = QtWidgets.QApplication([])
widget = CurveHistogram(lambda *args, **kwargs: None)
widget.resize(640, 360)
widget.plot_data = ([1] * 10, 10, 0.0, 1.0, 'en')
widget.controls = [(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)]
widget.transfer = list(widget.controls)
widget.editable = True
added, moved, removed, edited = [], [], [], []
widget.pointAdded.connect(lambda x, y: added.append((x, y)))
widget.pointMoved.connect(lambda index, x, y: moved.append((index, x, y)))
widget.pointRemoved.connect(removed.append)
widget.pointEditRequested.connect(edited.append)
widget.show()
app.processEvents()
assert not widget.grab().isNull()  # nosec B101 # Test assertion under a non-optimized interpreter.
QtTest.QTest.mouseDClick(widget, QtCore.Qt.MouseButton.LeftButton,
                        pos=widget.to_pixel(0.25, 0.4).toPoint())
assert added and abs(added[-1][0] - 0.25) < 0.01  # nosec B101 # Test assertion under a non-optimized interpreter.
widget.selected = 1
QtTest.QTest.keyClick(widget, QtCore.Qt.Key.Key_Right)
assert moved and abs(moved[-1][1] - 0.51) < 1e-8  # nosec B101 # Test assertion under a non-optimized interpreter.
QtTest.QTest.keyClick(widget, QtCore.Qt.Key.Key_Return)
assert edited == [1]  # nosec B101 # Test assertion under a non-optimized interpreter.
QtTest.QTest.keyClick(widget, QtCore.Qt.Key.Key_Delete)
assert removed == [1]  # nosec B101 # Test assertion under a non-optimized interpreter.
action = QAction('GeoRamp', widget)
assert action.text() == 'GeoRamp'  # nosec B101 # Test assertion under a non-optimized interpreter.
widget.close()
widget.deleteLater()
app.processEvents()
class DockDialog(QtWidgets.QDialog):
    def set_dock_layout(self, docked):
        self.docked = docked


class DockInterface:
    def __init__(self, window):
        self.window = window

    def mainWindow(self):
        return self.window

    def addDockWidget(self, area, dock):
        self.window.addDockWidget(area, dock)

    def removeDockWidget(self, dock):
        self.window.removeDockWidget(dock)


main = QtWidgets.QMainWindow()
iface = DockInterface(main)
dialog = DockDialog(main)
dialog.floating_flags = dialog.windowFlags()
dock = GeoRampDockWidget(iface)
dock.attach(dialog)
main.show()
dock.show()
dialog.show()
app.processEvents()
assert dialog.docked and dialog.isVisible() and not dialog.isWindow()  # nosec B101 # Test assertion under a non-optimized interpreter.
assert main.dockWidgetArea(dock) == QtCore.Qt.DockWidgetArea.RightDockWidgetArea  # nosec B101 # Test assertion under a non-optimized interpreter.
dock.close()
assert not dialog.isVisible()  # nosec B101 # Test assertion under a non-optimized interpreter.
dock.detach()
dialog.show()
assert not dialog.docked and dialog.isWindow()  # nosec B101 # Test assertion under a non-optimized interpreter.
dialog.close()
main.close()
print(json.dumps({'status': 'passed', 'binding': binding, 'qt_version': QtCore.qVersion(),
                  'qt_attributes_checked': checked, 'checks': ['paint', 'double_click_add', 'keyboard_move', 'edit', 'delete', 'QAction', 'dock_attach_close_detach']}))
