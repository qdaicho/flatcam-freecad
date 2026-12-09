"""Native FreeCAD/Qt checks for the scoped host Save presentation.

The host callback is recorded at its boundary; native CAD Save and Save As are
executed through their real, unchanged C++ actions and inspected on disk.
"""
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
import zipfile

PROFILE = tempfile.TemporaryDirectory(prefix="flatcam-file-actions-")
(Path(PROFILE.name) / "config" / "FreeCAD").mkdir(parents=True)
(Path(PROFILE.name) / "data" / "FreeCAD").mkdir(parents=True)
os.environ["XDG_CONFIG_HOME"] = str(Path(PROFILE.name) / "config")
os.environ["XDG_DATA_HOME"] = str(Path(PROFILE.name) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import FreeCAD
preferences = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/NotificationArea")
preferences.SetBool("NotificationAreaEnabled", False)
preferences.SetBool("NonIntrusiveNotificationsEnabled", False)
import FreeCADGui
FreeCADGui.showMainWindow()
sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__

from flatcam_host.qt import QtCore, QtGui, QtWidgets
from flatcam_host.file_actions import FileActions


class FileActionsTestWorkbench(FreeCADGui.Workbench):
    def Initialize(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


class RecordingHost(QtCore.QObject):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_window = main_window
        self.mdi = main_window.findChild(QtWidgets.QMdiArea)
        self.window = self.mdi.addSubWindow(QtWidgets.QWidget())
        self.window.setObjectName("FlatCAMOriginalWorkspace")
        self.window.widget().setFocusPolicy(QtCore.Qt.StrongFocus)
        self._active = True
        self._closing = False
        self.calls = []
        self.window.showMaximized()
        self.mdi.setActiveSubWindow(self.window)

    def save_project(self, save_as=False):
        self.calls.append(save_as)


def process_until(predicate, timeout=4):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QtWidgets.QApplication.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Native UI condition did not complete")


class FileActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FreeCADGui.addWorkbench(FileActionsTestWorkbench())
        FreeCADGui.activateWorkbench("FileActionsTestWorkbench")
        cls.main_window = FreeCADGui.getMainWindow()
        cls.main_window.resize(1200, 900)

    def setUp(self):
        self.native = {name: self.main_window.findChild(QtWidgets.QAction, name)
                       for name in ("Std_Save", "Std_SaveAs")}
        self.original = {name: (action.isVisible(), action.shortcuts())
                         for name, action in self.native.items()}
        self.host = RecordingHost(self.main_window)
        self.actions = FileActions(self.host)
        self.proxies = {name: self.actions._pairs[name]["proxy"] for name in self.native}
        QtWidgets.QApplication.processEvents()

    def tearDown(self):
        self.actions.close()
        self.host._active = False
        self.host.window.deleteLater()
        self.host.deleteLater()
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
        QtWidgets.QApplication.processEvents()

    def test_save_available_without_a_cad_document_and_menu_rebuild(self):
        self.assertIsNone(FreeCAD.ActiveDocument)
        for name, proxy in self.proxies.items():
            self.assertTrue(proxy.isEnabled())
            self.assertTrue(proxy.isVisible())
            self.assertFalse(self.native[name].isVisible())
            self.assertEqual(self.native[name].shortcuts(), [])
            menus = [widget for widget in FileActions._associated(self.native[name])
                     if isinstance(widget, QtWidgets.QMenu)]
            self.assertTrue(menus)
            menu = menus[0]
            self.assertEqual(menu.actions().index(proxy) + 1,
                             menu.actions().index(self.native[name]))
            menu.removeAction(proxy)
            self.actions.sync()
            self.assertIn(proxy, menu.actions())
        self.proxies["Std_Save"].trigger()
        self.proxies["Std_SaveAs"].trigger()
        self.assertEqual(self.host.calls, [False, True])
        toolbar = self.main_window.findChild(QtWidgets.QToolBar, "File")
        self.assertIsNotNone(toolbar.widgetForAction(self.proxies["Std_Save"]))

    def test_host_shortcuts_and_deactivation_restore_native_state(self):
        self.main_window.activateWindow()
        self.host.window.widget().setFocus()
        QtWidgets.QApplication.processEvents()
        for modifiers in (QtCore.Qt.ControlModifier,
                          QtCore.Qt.ControlModifier | QtCore.Qt.ShiftModifier):
            QtWidgets.QApplication.sendEvent(self.host.window.widget(), QtGui.QKeyEvent(
                QtCore.QEvent.KeyPress, QtCore.Qt.Key_S, modifiers, "s"))
        self.assertEqual(self.host.calls, [False, True])
        self.host._active = False
        self.actions.sync()
        for name, action in self.native.items():
            self.assertEqual((action.isVisible(), action.shortcuts()), self.original[name])
            self.assertFalse(self.proxies[name].isVisible())
            self.assertEqual(self.proxies[name].shortcuts(), [])
        self.proxies["Std_Save"].trigger()
        self.assertEqual(self.host.calls, [False, True])

    def test_native_cad_save_and_save_as_still_execute_cpp_handlers(self):
        doc = FreeCAD.newDocument("FileActionsNativeCAD")
        feature = doc.addObject("App::FeaturePython", "Probe")
        feature.addProperty("App::PropertyInteger", "Counter")
        feature.Counter = 1
        doc.recompute()
        try:
            process_until(lambda: self.host.mdi.activeSubWindow() is not self.host.window
                          and self.native["Std_SaveAs"].isEnabled())
            self.assertTrue(self.host._active)  # The workbench can still be selected.
            self.assertFalse(self.proxies["Std_Save"].isVisible())
            self.assertEqual(self.native["Std_Save"].shortcuts(), self.original["Std_Save"][1])
            destination = Path(PROFILE.name) / "native_save_as.FCStd"
            timer = QtCore.QTimer(self.host)
            dialogs = []

            def select_destination():
                dialog = QtWidgets.QApplication.activeModalWidget()
                if isinstance(dialog, QtWidgets.QFileDialog):
                    dialogs.append(dialog)
                    timer.stop()
                    dialog.setDirectory(str(destination.parent))
                    editor = dialog.findChild(QtWidgets.QLineEdit, "fileNameEdit")
                    self.assertIsNotNone(editor)
                    editor.setText(destination.name)
                    dialog.accept()

            timer.timeout.connect(select_destination)
            timer.start(20)
            self.native["Std_SaveAs"].trigger()
            timer.stop()
            self.assertTrue(dialogs, "The original native Save As dialog was not invoked")
            self.assertTrue(destination.exists(),
                            "Native filename: %r; files: %r" %
                            (doc.FileName, list(Path(PROFILE.name).glob("*.FCStd*"))))
            self.assertEqual(Path(doc.FileName), destination)
            self.assertEqual(self.host.calls, [])
            feature.Counter = 2
            doc.recompute()
            process_until(lambda: self.native["Std_Save"].isEnabled())
            self.native["Std_Save"].trigger()
            with zipfile.ZipFile(destination) as saved:
                document = saved.read("Document.xml").decode("utf-8")
            self.assertIn('name="Counter"', document)
            self.assertIn('<Integer value="2"', document)
            self.assertEqual(self.host.calls, [])
            saved_cad = destination.read_bytes()
            feature.Counter = 3  # Leave a real, modified CAD document open.
            self.host.mdi.setActiveSubWindow(self.host.window)
            self.actions.sync()
            self.host.window.widget().setFocus()
            QtWidgets.QApplication.processEvents()
            QtWidgets.QApplication.sendEvent(self.host.window.widget(), QtGui.QKeyEvent(
                QtCore.QEvent.KeyPress, QtCore.Qt.Key_S, QtCore.Qt.ControlModifier, "s"))
            self.assertEqual(self.host.calls, [False])
            self.assertEqual(destination.read_bytes(), saved_cad)
        finally:
            FreeCAD.closeDocument(doc.Name)

    def test_close_restores_shortcuts_and_removes_proxy_presentations(self):
        presentations = [(proxy, list(FileActions._associated(proxy)))
                         for proxy in self.proxies.values()]
        self.actions.close()
        for name, original in self.native.items():
            self.assertEqual((original.isVisible(), original.shortcuts()), self.original[name])
        for proxy, widgets in presentations:
            for widget in widgets:
                if isinstance(widget, QtWidgets.QWidget):
                    self.assertNotIn(proxy, widget.actions())
        self.assertEqual(self.actions._pairs, {})


if __name__ == "__main__":
    unittest.main()
