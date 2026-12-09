"""FlatCAM's PyQt spellings, backed by the Qt binding already used by FreeCAD.

Only imports in the bundled FlatCAM tree are redirected here.  Nothing is
installed into PyQt5's namespace or changed on FreeCAD's shared Qt modules.
"""
from importlib import import_module
import sys
from types import ModuleType

try:
    from PySide import QtCore as _core, QtGui as _gui, QtWidgets as _widgets
except ImportError:
    # Standalone verification.  Prefer an already loaded PySide binding so we
    # never introduce a second Qt runtime into an existing application.
    _loaded = next((name for name in ("PySide6", "PySide2") if name in sys.modules), None)
    for _name in ((_loaded,) if _loaded else ("PySide6", "PySide2")):
        try:
            _core = import_module(_name + ".QtCore")
            _gui = import_module(_name + ".QtGui")
            _widgets = import_module(_name + ".QtWidgets")
            break
        except ImportError:
            if _loaded or _name == "PySide2":
                raise

# FreeCAD's shim is named PySide.QtCore even when its types are PySide2/6.
BINDING = _core.QObject.__module__.split(".")[0]
QT_MAJOR = int(_core.qVersion().split(".")[0])


def pyqtSignal(*signatures, **kwargs):
    """Preserve PyQt's overload declarations without changing signal behavior."""
    signatures = tuple(tuple(value) if isinstance(value, list) else value
                       for value in signatures)
    return _core.Signal(*signatures, **kwargs)


pyqtSlot = _core.Slot
pyqtProperty = _core.Property


def _file_dialog(method, *args, **kwargs):
    # PySide preserves Qt's parameter names; original FlatCAM uses PyQt's names.
    for previous, current in (("directory", "dir"), ("initialFilter", "selectedFilter")):
        if previous in kwargs:
            kwargs[current] = kwargs.pop(previous)
    return getattr(_widgets.QFileDialog, method)(*args, **kwargs)


class _FileDialog(_widgets.QFileDialog):
    """Preserve original dialog calls without modifying FreeCAD's shared class."""
    @staticmethod
    def getOpenFileName(*args, **kwargs):
        return _file_dialog("getOpenFileName", *args, **kwargs)

    @staticmethod
    def getOpenFileNames(*args, **kwargs):
        return _file_dialog("getOpenFileNames", *args, **kwargs)

    @staticmethod
    def getSaveFileName(*args, **kwargs):
        return _file_dialog("getSaveFileName", *args, **kwargs)


class _QtModule(ModuleType):
    def __init__(self, suffix, wrapped, aliases=None):
        super().__init__(__name__ + "." + suffix)
        self._wrapped = wrapped
        self._aliases = aliases or {}
        self.__all__ = sorted(set(dir(wrapped)) | set(self._aliases))

    def __getattr__(self, name):
        if self._wrapped is _widgets and name == "qApp":
            return _widgets.QApplication.instance()
        if name in self._aliases:
            return self._aliases[name]
        return getattr(self._wrapped, name)

    def __dir__(self):
        return self.__all__


class _LazyQtModule(ModuleType):
    """Keep optional printing bindings optional until a print action is used."""
    def __getattr__(self, name):
        # inspect.stack() scans sys.modules for __file__. Introspection must not
        # turn an optional printer package into an unrelated import failure.
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(import_module(BINDING + ".QtPrintSupport"), name)


_core_aliases = {"pyqtSignal": pyqtSignal, "pyqtSlot": pyqtSlot,
                 "pyqtProperty": pyqtProperty}
_gui_aliases = {}
_widget_aliases = {"QFileDialog": _FileDialog}
if QT_MAJOR >= 6:
    # Upstream uses QRegExp solely as the argument to a line-edit validator.
    # Both regular-expression APIs use full matches in that validator context.
    _core_aliases["QRegExp"] = _core.QRegularExpression
    _gui_aliases["QRegExpValidator"] = _gui.QRegularExpressionValidator
    for _moved in ("QAction", "QActionGroup", "QShortcut"):
        _widget_aliases[_moved] = getattr(_gui, _moved)

QtCore = _QtModule("QtCore", _core, _core_aliases)
QtGui = _QtModule("QtGui", _gui, _gui_aliases)
QtWidgets = _QtModule("QtWidgets", _widgets, _widget_aliases)
QtPrintSupport = _LazyQtModule(__name__ + ".QtPrintSupport")

# Local aliases allow unchanged submodule import shapes after the mechanical
# rewrite: `from PyQt5.QtCore import ...` -> `from flatcam_host.qt.QtCore ...`.
for _module in (QtCore, QtGui, QtWidgets, QtPrintSupport):
    sys.modules[_module.__name__] = _module

__all__ = ["QtCore", "QtGui", "QtWidgets", "QtPrintSupport", "BINDING",
           "QT_MAJOR", "pyqtSignal", "pyqtSlot", "pyqtProperty"]
