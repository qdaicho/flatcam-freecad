"""Integration checks with native FreeCAD, Qt and the complete original App.

Run in a fresh process using the Python interpreter and library path of FreeCAD.
Dependencies must be installed first; the tests never substitute CAM engines.
"""
import importlib
import json
import lzma
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import FreeCAD
import FreeCADGui
from flatcam_host.qt import QtCore, QtGui, QtWidgets, BINDING
from flatcam_host.runtime import WorkspaceHost


def flush_deletions():
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    QtWidgets.QApplication.processEvents()


def dispose(host):
    host.shutdown()
    if host.window is not None:
        host.mdi.removeSubWindow(host.app.ui)
        host.window.deleteLater()
        host.app.ui.deleteLater()
    if host.app is not None:
        host.app.deleteLater()
    host.deleteLater()
    flush_deletions()


class NativeSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="flatcam-native-lifecycle-")
        QtCore.QSettings.setPath(QtCore.QSettings.NativeFormat,
                                QtCore.QSettings.UserScope, cls.temp.name)
        FreeCADGui.showMainWindow()
        cls.host = WorkspaceHost()
        cls.host.data_path = str(Path(cls.temp.name) / "project-settings")
        cls.app = cls.host.activate()
        QtWidgets.QApplication.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.app.should_we_save = False
        dispose(cls.host)
        cls.temp.cleanup()

    def _answer_close_dialog(self, answer):
        def choose():
            dialog = QtWidgets.QApplication.activeModalWidget()
            self.assertIsInstance(dialog, QtWidgets.QMessageBox)
            dialog.button(answer).click()
        QtCore.QTimer.singleShot(0, choose)

    def test_native_panels_hide_after_activation_and_restore_exactly(self):
        self.host.deactivate()
        docks = {dock.objectName(): dock
                 for dock in self.host.main_window.findChildren(QtWidgets.QDockWidget)
                 if dock.objectName() in ("Model", "Tasks")}
        # Embedding FreeCAD from Python can precede its first native workbench
        # activation, when these panels are created. Exercise the same real Qt
        # docking behavior with temporary panels in that case.
        created = []
        for name in ("Model", "Tasks"):
            if name not in docks:
                dock = QtWidgets.QDockWidget(name, self.host.main_window)
                dock.setObjectName(name)
                self.host.main_window.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dock)
                docks[name] = dock
                created.append(dock)
        previous = {name: dock.isVisible() for name, dock in docks.items()}
        report = self.host.main_window.findChild(QtWidgets.QDockWidget, "Report view")
        report_visible = report.isVisible() if report is not None else None
        try:
            docks["Model"].show()
            docks["Tasks"].hide()
            self.host.activate()
            # Simulate FreeCAD restoring its layout after the workbench callback.
            docks["Model"].show()
            QtWidgets.QApplication.processEvents()
            self.assertFalse(any(dock.isVisible() for dock in docks.values()))
            self.host.activate()  # Reopening must not overwrite the saved state.
            self.host.deactivate()
            QtWidgets.QApplication.processEvents()  # Pending hide must be inert.
            self.assertTrue(docks["Model"].isVisible())
            self.assertFalse(docks["Tasks"].isVisible())
            if report is not None:
                self.assertEqual(report.isVisible(), report_visible)
        finally:
            self.host.deactivate()
            for name, dock in docks.items():
                dock.setVisible(previous[name])
            for dock in created:
                self.host.main_window.removeDockWidget(dock)
                dock.deleteLater()
            flush_deletions()
            self.host.activate()

    def test_save_and_cancel_use_the_original_project_serializer(self):
        from shapely.geometry import LineString

        def initialize(obj, app):
            obj.solid_geometry = [LineString([(0, 0), (10, 0), (10, 5)])]
        self.app.app_obj.new_object("geometry", "lifecycle_geometry", initialize, plot=False)
        QtWidgets.QApplication.processEvents()
        self.app.project_filename = str(Path(self.temp.name) / "lifecycle.FlatPrj")
        self.app.should_we_save = True
        self._answer_close_dialog(QtWidgets.QMessageBox.Cancel)
        self.assertFalse(self.host._can_close())
        self.assertTrue(self.app.should_we_save)
        self.assertFalse(Path(self.app.project_filename).exists())

        self._answer_close_dialog(QtWidgets.QMessageBox.Save)
        self.assertTrue(self.host._can_close())
        self.assertFalse(self.app.should_we_save)
        self.assertFalse(self.app.save_in_progress)
        opener = lzma.open if self.app.defaults["global_save_compressed"] else open
        with opener(self.app.project_filename, "rt") as saved:
            project = json.load(saved)
        self.assertEqual(project["version"], self.app.version)
        geometry = next(obj for obj in project["objs"]
                        if obj["options"]["name"] == "lifecycle_geometry")
        self.assertEqual(geometry["kind"], "geometry")
        self.assertTrue(geometry["solid_geometry"])

    def test_switching_keeps_original_state_and_workers_alive(self):
        self.host.activate()
        original = self.host.app
        original.should_we_save = True
        workers = list(original.workers.threads)
        pool = original.pool
        original.ui.notebook.setCurrentIndex(1)
        self.host.deactivate()
        self.assertFalse(self.host.window.isVisible())
        self.assertTrue(all(thread.isRunning() for thread in workers))
        self.assertTrue(original.should_we_save)
        reopened = self.host.activate()
        self.assertIs(reopened, original)
        self.assertIs(reopened.pool, pool)
        self.assertEqual(reopened.ui.notebook.currentIndex(), 1)
        self.assertIs(reopened.qapp, QtWidgets.QApplication.instance())
        self.assertIs(reopened.ui.parentWidget(), self.host.window)
        original.should_we_save = False


class ConstructorRecoveryTests(unittest.TestCase):
    def test_real_constructor_failure_stops_workers_and_can_retry(self):
        with tempfile.TemporaryDirectory(prefix="flatcam-constructor-retry-") as directory:
            QtCore.QSettings.setPath(QtCore.QSettings.NativeFormat,
                                    QtCore.QSettings.UserScope, directory)
            FreeCADGui.showMainWindow()
            host = WorkspaceHost()
            host.data_path = directory
            constructed = []
            from flatcam_host.dependencies import configure
            configure()
            from flatcam_upstream.app_Main import MainGUI
            original_gui_init = MainGUI.__init__
            partial_windows = []

            def fail_gui(widget, app):
                original_gui_init(widget, app)
                partial_windows.append(widget)
                raise RuntimeError("simulated incomplete GUI constructor")

            def fail_embedding(widget):
                # Deliberate host failure after the REAL original constructor has
                # created every UI page, editor, tool and background worker.
                constructed.append(widget.app)
                raise RuntimeError("simulated MDI attachment failure")

            try:
                with patch.object(MainGUI, "__init__", fail_gui):
                    with self.assertRaisesRegex(RuntimeError, "incomplete GUI"):
                        host.activate()
                self.assertIsNone(host.app)
                self.assertEqual(host._pools, [])
                flush_deletions()
                shiboken = importlib.import_module("shiboken" + BINDING[-1])
                self.assertFalse(shiboken.isValid(partial_windows[0]))
                with patch.object(host.mdi, "addSubWindow", fail_embedding):
                    with self.assertRaisesRegex(RuntimeError, "MDI attachment"):
                        host.activate()
                self.assertIsNone(host.app)
                self.assertIsNone(host.window)
                self.assertEqual(host._pools, [])
                self.assertFalse(host._closing)
                self.assertFalse(any(thread.isRunning() for thread in constructed[0].workers.threads))
                flush_deletions()
                self.assertFalse(shiboken.isValid(constructed[0].ui))
                app = host.activate()
                self.assertTrue(host.window.isVisible())
                self.assertIsNot(app, constructed[0])
                self.assertTrue(all(thread.isRunning() for thread in app.workers.threads))
            finally:
                dispose(host)


class ShortcutScopeTests(unittest.TestCase):
    def test_real_qt_keys_and_menus_stay_inside_the_focused_workspace(self):
        FreeCADGui.showMainWindow()
        seen = []

        class OriginalWindow(QtWidgets.QMainWindow):
            def keyPressEvent(self, event):
                if (event.modifiers() & QtCore.Qt.ControlModifier
                        and event.key() == QtCore.Qt.Key_S):
                    seen.append("original_save")
                    event.accept()
                else:
                    super().keyPressEvent(event)

        outer = QtWidgets.QMainWindow()
        mdi = QtWidgets.QMdiArea(outer)
        outer.setCentralWidget(mdi)
        original = OriginalWindow()
        original.setWindowFlags(QtCore.Qt.Widget)
        inside = QtWidgets.QWidget(original)
        inside.setFocusPolicy(QtCore.Qt.StrongFocus)
        original.setCentralWidget(inside)
        sub = mdi.addSubWindow(original)
        outside = QtWidgets.QWidget()
        outside.setFocusPolicy(QtCore.Qt.StrongFocus)
        other = mdi.addSubWindow(outside)

        class Filter(QtCore.QObject):
            eventFilter = WorkspaceHost.eventFilter
        handler = Filter(outer)
        handler.app = type("Context", (), {"ui": original})()
        handler._closing = False
        handler.window, handler.main_window = sub, outer
        original.installEventFilter(handler)
        action = QtWidgets.QAction("Host Save", outer)
        action.setShortcut(QtGui.QKeySequence("Ctrl+S"))
        action.triggered.connect(lambda: seen.append("host_save"))
        outer.addAction(action)
        menu_action = original.menuBar().addMenu("File").addAction("Original action")
        menu_action.triggered.connect(lambda: seen.append("original_menu"))
        outer.show()
        sub.show()
        mdi.setActiveSubWindow(sub)
        inside.setFocus()
        QtWidgets.QApplication.processEvents()
        QtWidgets.QApplication.sendEvent(inside, QtGui.QKeyEvent(
            QtCore.QEvent.KeyPress, QtCore.Qt.Key_S, QtCore.Qt.ControlModifier, "s"))
        menu_action.trigger()
        other.show()
        mdi.setActiveSubWindow(other)
        outside.setFocus()
        QtWidgets.QApplication.processEvents()
        QtWidgets.QApplication.sendEvent(outside, QtGui.QKeyEvent(
            QtCore.QEvent.KeyPress, QtCore.Qt.Key_S, QtCore.Qt.ControlModifier, "s"))
        self.assertEqual(seen, ["original_save", "original_menu", "host_save"])
        outer.deleteLater()
        flush_deletions()


if __name__ == "__main__":
    unittest.main()
