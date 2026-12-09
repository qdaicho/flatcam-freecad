"""Real Qt checks for the binding differences used by original FlatCAM.

Run with FreeCAD's Python, e.g. QT_QPA_PLATFORM=offscreen python3 tests/test_qt.py.
"""
import os
import importlib
import inspect
from pathlib import Path
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flatcam_host.qt import QtCore, QtGui, QtWidgets, QtPrintSupport, BINDING
from flatcam_host.qt.QtCore import pyqtSignal
from flatcam_host.qt.QtWidgets import QAction


class Emitter(QtCore.QObject):
    inform = pyqtSignal([str], [str, bool])
    worker_task = pyqtSignal(dict)


class PanelContext(Emitter):
    """Only application attributes read while constructing the original UI."""
    decimals = 4
    defaults = {"excellon_update": False}
    myKeywords = []
    resource_location = str(Path(__file__).resolve().parents[1] /
                            "flatcam_upstream/assets/resources")

    def on_layout(self, *args):
        pass


class QtCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_original_overloaded_inform_signal(self):
        source = Emitter()
        received = []
        source.inform[str].connect(lambda message: received.append((message,)))
        source.inform[str, bool].connect(lambda message, echo: received.append((message, echo)))
        source.inform.emit("first")
        source.inform[str, bool].emit("second", False)
        self.assertEqual(received, [("first",), ("second", False)])

    def test_worker_dictionary_preserves_callable(self):
        source = Emitter()
        received = []
        callback = lambda value: value + 1
        source.worker_task.connect(received.append)
        source.worker_task.emit({"fcn": callback, "params": [7]})
        self.assertIs(received[0]["fcn"], callback)
        self.assertEqual(received[0]["fcn"](*received[0]["params"]), 8)

    def test_widgets_share_host_application(self):
        self.assertIs(QtWidgets.qApp, self.app)
        action = QAction("Generate Geometry", None)
        calls = []
        action.triggered.connect(lambda: calls.append(True))
        action.trigger()
        self.assertEqual(calls, [True])

    def test_upstream_regex_validator(self):
        editor = QtWidgets.QLineEdit()
        validator = QtGui.QRegExpValidator(QtCore.QRegExp("[#A-Fa-f0-9]*"), editor)
        editor.setValidator(validator)
        self.assertEqual(validator.validate("#f0a023", 7)[0], QtGui.QValidator.Acceptable)
        self.assertEqual(validator.validate("invalid", 7)[0], QtGui.QValidator.Invalid)
        editor.deleteLater()

    def test_shared_modules_are_unchanged(self):
        native_core = sys.modules[BINDING + ".QtCore"]
        native_widgets = sys.modules[BINDING + ".QtWidgets"]
        self.assertIsNot(QtCore, native_core)
        self.assertIsNot(QtWidgets, native_widgets)
        self.assertIs(QtCore.QObject, native_core.QObject)
        self.assertNotIn("PyQt5", sys.modules)

    def test_original_file_dialog_keywords_keep_directory_and_filter(self):
        native = sys.modules[BINDING + ".QtWidgets"].QFileDialog
        parent = QtWidgets.QWidget()
        observed, errors = [], []
        chosen_filter = "All Files (*)"
        with tempfile.TemporaryDirectory(prefix="flatcam-dialog-") as directory:
            for method, mode in (("getOpenFileName", native.ExistingFile),
                                 ("getOpenFileNames", native.ExistingFiles),
                                 ("getSaveFileName", native.AnyFile)):
                def cancel_dialog():
                    dialog = self.app.activeModalWidget()
                    try:
                        self.assertIsInstance(dialog, native)
                        self.assertEqual(dialog.directory().absolutePath(), directory)
                        self.assertEqual(dialog.selectedNameFilter(), chosen_filter)
                        self.assertEqual(dialog.fileMode(), mode)
                        self.assertIs(dialog.parentWidget(), parent)
                        observed.append(method)
                    except Exception as error:
                        errors.append(str(error))
                    finally:
                        if dialog is not None:
                            dialog.reject()

                QtCore.QTimer.singleShot(0, cancel_dialog)
                result = getattr(QtWidgets.QFileDialog, method)(
                    parent=parent, caption="Original FlatCAM file dialog", directory=directory,
                    filter="FlatCAM Project (*.FlatPrj);;" + chosen_filter,
                    initialFilter=chosen_filter, options=native.DontUseNativeDialog)
                self.assertEqual(result, ([] if method == "getOpenFileNames" else "", chosen_filter))
        self.assertFalse(errors, errors)
        self.assertEqual(len(observed), 3)
        self.assertIsNot(QtWidgets.QFileDialog, native)
        parent.deleteLater()

    def test_lazy_print_module_does_not_load_for_introspection(self):
        name = BINDING + ".QtPrintSupport"
        before = name in sys.modules
        self.assertFalse(hasattr(QtPrintSupport, "__file__"))
        frames = inspect.stack()
        self.assertEqual(frames[0].function,
                         "test_lazy_print_module_does_not_load_for_introspection")
        self.assertEqual(name in sys.modules, before)

    def test_original_object_panels(self):
        from flatcam_upstream.appGUI import ObjectUI
        context = PanelContext()
        for kind in ("Gerber", "Excellon", "Geometry", "CNC", "Script", "Document"):
            with self.subTest(kind=kind):
                panel = getattr(ObjectUI, kind + "ObjectUI")(app=context)
                self.assertGreater(len(panel.findChildren(QtWidgets.QWidget)), 0)
                panel.deleteLater()

    def test_all_original_preference_pages(self):
        from flatcam_upstream.appGUI.preferences.OptionsGroupUI import OptionsGroupUI
        context = PanelContext()
        previous = OptionsGroupUI.app
        OptionsGroupUI.app = context
        try:
            for group, name in (("general", "General"), ("gerber", "Gerber"),
                                ("excellon", "Excellon"), ("geometry", "Geometry"),
                                ("cncjob", "CNCJob"), ("tools", "Tools"),
                                ("tools", "Tools2"), ("utilities", "Util")):
                with self.subTest(page=name):
                    cls = name + "PreferencesUI"
                    module = importlib.import_module(
                        "flatcam_upstream.appGUI.preferences." + group + "." + cls)
                    panel = getattr(module, cls)(decimals=context.decimals)
                    self.assertGreater(len(panel.findChildren(QtWidgets.QWidget)), 0)
                    if name == "Excellon":
                        panel.excellon_gen_group.on_update_exc_export(True)
                        panel.excellon_gen_group.on_update_exc_export(False)
                    panel.deleteLater()
        finally:
            OptionsGroupUI.app = previous

    def test_original_optional_sections_follow_checkbox(self):
        from flatcam_upstream.appGUI.GUIElements import (
            FCCheckBox, OptionalInputSection, OptionalHideInputSection)
        for invert in (False, True):
            checkbox = FCCheckBox()
            enabled = QtWidgets.QLineEdit()
            visible = QtWidgets.QLineEdit()
            section = OptionalInputSection(checkbox, [enabled], logic=not invert)
            hidden = OptionalHideInputSection(checkbox, [visible], logic=not invert)
            for checked in (False, True, False):
                checkbox.setChecked(checked)
                self.assertEqual(enabled.isEnabled(), checked != invert)
                self.assertEqual(not visible.isHidden(), checked != invert)
            checkbox.deleteLater()
            enabled.deleteLater()
            visible.deleteLater()

    def test_original_table_drop_position_uses_item_flags(self):
        from flatcam_upstream.appGUI.GUIElements import FCTable
        table = FCTable()
        table.setRowCount(1)
        table.setColumnCount(1)
        item = QtWidgets.QTableWidgetItem("tool 1")
        table.setItem(0, 0, item)
        index = table.model().index(0, 0)
        center = table.visualRect(index).center()
        item.setFlags(item.flags() & ~QtCore.Qt.ItemIsDropEnabled)
        self.assertTrue(table.is_below(center, index))
        item.setFlags(item.flags() | QtCore.Qt.ItemIsDropEnabled)
        self.assertFalse(table.is_below(center, index))
        table.deleteLater()

    def test_original_text_editor_print_preview_renders(self):
        try:
            preview_type = QtPrintSupport.QPrintPreviewDialog
        except ImportError:
            self.skipTest("Host QtPrintSupport package is not installed")
        from flatcam_upstream.appEditors.AppTextEditor import AppTextEditor
        editor = AppTextEditor(PanelContext(), text="G90\nG21\nG0 X1 Y2")
        pages = []

        def close_preview():
            for dialog in self.app.topLevelWidgets():
                if isinstance(dialog, preview_type):
                    preview = dialog.findChild(QtPrintSupport.QPrintPreviewWidget)
                    pages.append(preview.pageCount())
                    dialog.reject()

        QtCore.QTimer.singleShot(100, close_preview)
        editor.handlePreview()
        self.assertTrue(pages and pages[0] > 0)
        editor.deleteLater()


if __name__ == "__main__":
    unittest.main()
