import ast
import runpy
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def test_no_unscoped_qt_or_qgis_enums_return():
    owners = {'Qt', 'QPainter', 'QColor', 'QAbstractItemView', 'QListWidget',
              'QFrame', 'QDialogButtonBox', 'QgsWkbTypes', 'QgsMapLayerProxyModel',
              'QgsColorRampShader', 'Qgis', 'QDockWidget', 'QHBoxLayout', 'QVBoxLayout'}
    # Methods and non-enum nested types are intentionally allowed.
    types = {'ColorRampItem'}
    errors = []
    for path in (ROOT / 'georamp').glob('*.py'):
        for node in ast.walk(ast.parse(path.read_bytes())):
            if not isinstance(node, ast.Attribute) or not isinstance(node.value, ast.Name):
                continue
            if node.value.id not in owners:
                continue
            # Nested enum scope names are valid; unscoped enumerators are not.
            enum_scopes = {
                'MouseButton', 'Key', 'CursorShape', 'AlignmentFlag', 'WindowType',
                'CheckState', 'TextInteractionFlag', 'Orientation', 'ItemDataRole',
                'WindowModality', 'FocusPolicy', 'BrushStyle', 'PenStyle', 'RenderHint',
                'NameFormat', 'SelectionMode', 'EditTrigger', 'ViewMode', 'ResizeMode',
                'Movement', 'Shape', 'StandardButton', 'ButtonRole', 'GeometryType',
                'Filter', 'Type', 'MessageLevel', 'CompositionMode', 'ArrowType',
                'DockWidgetArea', 'ToolButtonStyle', 'DockWidgetFeature', 'Direction',
            }
            is_enum_like = node.attr.startswith('Key_') or (
                node.attr[0].isupper() and node.attr not in types
            )
            if is_enum_like and node.attr not in enum_scopes:
                errors.append((path.name, node.lineno, node.value.id, node.attr))
    assert not errors, errors


def test_no_assigned_lambdas_reported_by_e731():
    errors = []
    for path in (ROOT / 'georamp').glob('*.py'):
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Lambda):
                errors.append((path.name, node.lineno))
    assert not errors, errors


def test_qaction_uses_qtgui_in_qt6_and_qtwidgets_in_qt5(monkeypatch):
    qt5_action, qt6_action = object(), object()
    qgis = ModuleType('qgis')
    pyqt = ModuleType('qgis.PyQt')
    qgis.PyQt = pyqt
    monkeypatch.setitem(sys.modules, 'qgis', qgis)
    monkeypatch.setitem(sys.modules, 'qgis.PyQt', pyqt)
    pyqt.QtGui = SimpleNamespace(QAction=qt6_action)
    pyqt.QtWidgets = SimpleNamespace()
    assert runpy.run_path(str(ROOT / 'georamp/qt_compat.py'))['QAction'] is qt6_action
    pyqt.QtGui = SimpleNamespace()
    pyqt.QtWidgets = SimpleNamespace(QAction=qt5_action)
    assert runpy.run_path(str(ROOT / 'georamp/qt_compat.py'))['QAction'] is qt5_action
