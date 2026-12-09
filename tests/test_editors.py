"""Focused original Tcl and editor workflows inside native FreeCAD.

Run with FreeCAD's matching Python and dependency paths in a fresh process.
All UI, Tcl commands, editor tools, and object updates are the original code.
"""
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
import time
import tkinter
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SESSION = tempfile.TemporaryDirectory(prefix="flatcam-original-editors-")
for variable, directory in (("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"),
                            ("XDG_CACHE_HOME", "cache"), ("XDG_RUNTIME_DIR", "runtime")):
    path = Path(SESSION.name) / directory
    path.mkdir(mode=0o700)
    os.environ[variable] = str(path)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import FreeCAD
# Test-only: initialize this before FreeCADGui constructs notification objects.
FreeCAD.ParamGet("User parameter:BaseApp/Preferences/NotificationArea").SetBool(
    "NonIntrusiveNotificationsEnabled", False)
import FreeCADGui
from flatcam_host.qt import QtCore, QtWidgets, BINDING
from flatcam_host.runtime import WorkspaceHost

EVIDENCE = {"scope": "Representative original editor and Tcl workflows in native FreeCAD; not exhaustive feature parity.",
            "python": sys.version.split()[0], "freecad": FreeCAD.Version()[:3],
            "binding": BINDING, "qt": QtCore.qVersion(), "checks": {}, "known_failures": []}


class OriginalEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        QtCore.QSettings.setPath(QtCore.QSettings.NativeFormat, QtCore.QSettings.UserScope,
                                os.environ["XDG_CONFIG_HOME"])
        FreeCADGui.showMainWindow()
        sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
        cls.qapp = QtWidgets.QApplication.instance()
        cls.qt_errors = []
        cls.previous_excepthook = sys.excepthook

        def record_exception(kind, value, tb):
            cls.qt_errors.append("".join(traceback.format_exception(kind, value, tb)))
            traceback.print_exception(kind, value, tb)

        sys.excepthook = record_exception
        cls.host = WorkspaceHost()
        cls.host.data_path = str(Path(SESSION.name) / "flatcam-settings")
        cls.app = cls.host.activate()
        sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
        EVIDENCE["flatcam"] = cls.app.version
        for name in ("base", "base2"):
            logging.getLogger(name).setLevel(logging.WARNING)
        cls.qapp.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.app.should_we_save = False
        cls.host.shutdown(save_preferences=False)
        cls.host.window.hide()
        sys.excepthook = cls.previous_excepthook

    def wait_for(self, predicate, label, timeout=20):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.qapp.processEvents()
            if self.qt_errors:
                self.fail(self.qt_errors[-1])
            if predicate():
                return
            time.sleep(0.01)
        self.fail("Timed out: " + label)

    def command(self, command):
        # Uses the original test entry point; suppress only shell text echo.
        self.app.shell.exec_command_test(command, reraise=True, no_echo=True)
        self.qapp.processEvents()
        self.assertFalse(self.qt_errors, self.qt_errors[-1:] or "")

    def select(self, obj):
        self.app.collection.set_all_inactive()
        self.app.collection.set_active(obj.options["name"])
        self.wait_for(lambda: self.app.collection.get_active() is obj, "object selection")

    def geometry(self, name, through_shell=True):
        path = Path(SESSION.name) / "rectangle.svg"
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="5mm" '
                        'viewBox="0 0 10 5"><rect x="0" y="0" width="10" height="5"/></svg>')
        if through_shell:
            self.command('open_svg "' + str(path) + '" -type geometry -outname ' + name)
        else:
            self.app.app_obj.new_object("geometry", name, lambda obj, app:
                obj.import_svg(str(path), "geometry", units=app.defaults["units"]), plot=True)
        self.wait_for(lambda: self.app.collection.get_by_name(name) is not None, "Tcl SVG geometry import")
        return self.app.collection.get_by_name(name)

    def assert_editor_closed(self):
        self.assertEqual(self.app.call_source, "app")
        self.assertTrue(self.app.ui.project_frame.isEnabled())
        self.assertTrue(self.app.ui.menuobjects.isEnabled())
        self.assertFalse(self.qt_errors, self.qt_errors[-1:] or "")

    def test_04_tcl_creates_and_transforms_original_geometry(self):
        self.command("new_geometry empty_tcl_workflow")
        self.wait_for(lambda: self.app.collection.get_by_name("empty_tcl_workflow") is not None,
                      "Tcl empty geometry creation")
        obj = self.geometry("tcl_workflow")
        self.command("scale tcl_workflow 2 -origin origin")
        self.assertEqual(tuple(obj.bounds()), (0.0, 0.0, 20.0, 10.0))
        EVIDENCE["checks"]["tcl"] = {
            "commands": ["new_geometry", "open_svg", "scale"],
            "bounds_after_scale": list(obj.bounds())}

    def test_01_geometry_editor_circle_cancel_and_save(self):
        obj = self.geometry("geometry_editor_workflow", through_shell=False)
        self.select(obj)
        original = [shape.wkb_hex for shape in obj.solid_geometry]

        def add_circle():
            self.app.object2editor()
            self.assertEqual(self.app.call_source, "geo_editor")
            self.assertFalse(self.app.ui.project_frame.isEnabled())
            editor = self.app.geo_editor
            count = len(list(editor.storage.get_objects()))
            editor.select_tool("circle")
            editor.active_tool.click((30, 10))
            editor.active_tool.click((32, 10))
            self.assertTrue(editor.active_tool.complete)
            editor.on_shape_complete()
            self.assertEqual(len(list(editor.storage.get_objects())), count + 1)

        add_circle()
        self.app.editor2object(cleanup=True)
        self.assert_editor_closed()
        self.assertEqual([shape.wkb_hex for shape in obj.solid_geometry], original)
        add_circle()

        def save_editor():
            dialog = self.qapp.activeModalWidget()
            if not isinstance(dialog, QtWidgets.QMessageBox):
                self.qt_errors.append("Expected the original editor save dialog")
                return
            next(button for button in dialog.buttons()
                 if dialog.buttonRole(button) == QtWidgets.QMessageBox.YesRole).click()

        QtCore.QTimer.singleShot(0, save_editor)
        self.app.editor2object()
        self.qapp.processEvents()
        self.assert_editor_closed()
        self.assertEqual(len(obj.solid_geometry), 2)
        self.assertEqual(tuple(obj.bounds()), (0.0, 0.0, 32.0, 12.0))
        EVIDENCE["checks"]["geometry_editor"] = {
            "tool": "Original circle tool with two click coordinates",
            "cancel_preserved_source_geometry": True,
            "saved_through_original_yes_dialog": True,
            "saved_shape_count": len(obj.solid_geometry), "saved_bounds": list(obj.bounds())}

    def test_02_gerber_editor_enters_and_cancels(self):
        path = ROOT / "flatcam_upstream/tests/gerber_files/simple1.gbr"
        name = "gerber_editor_workflow"
        self.app.f_handlers.open_gerber(str(path), outname=name)
        self.wait_for(lambda: self.app.collection.get_by_name(name) is not None, "Gerber import")
        obj = self.app.collection.get_by_name(name)
        self.select(obj)
        before = obj.bounds()
        loaded = []
        self.app.grb_editor.mp_finished.connect(lambda *args: loaded.append(True))
        self.app.object2editor()
        self.wait_for(lambda: loaded and self.app.grb_editor.ui.apertures_table.rowCount() > 0,
                      "original Gerber editor loading")
        self.assertEqual(self.app.call_source, "grb_editor")
        apertures = len(self.app.grb_editor.storage_dict)
        self.assertGreater(apertures, 0)
        self.app.editor2object(cleanup=True)
        self.assert_editor_closed()
        self.assertEqual(obj.bounds(), before)
        EVIDENCE["checks"]["gerber_editor"] = {
            "fixture": "Original tests/gerber_files/simple1.gbr",
            "loaded_apertures": apertures, "cancel_preserved_bounds": True}

    def test_03_excellon_editor_enters_and_cancels(self):
        path = ROOT / "flatcam_upstream/tests/excellon_files/case1.drl"
        name = "excellon_editor_workflow"
        self.app.f_handlers.open_excellon(str(path), outname=name)
        self.wait_for(lambda: self.app.collection.get_by_name(name) is not None, "Excellon import")
        obj = self.app.collection.get_by_name(name)
        self.select(obj)
        before = {tool: [point.wkb_hex for point in data.get("drills", [])]
                  for tool, data in obj.tools.items()}
        self.app.object2editor()
        self.assertEqual(self.app.call_source, "exc_editor")
        loaded = sum(len(list(storage.get_objects())) for storage in self.app.exc_editor.storage_dict.values())
        self.assertGreater(loaded, 0)
        self.app.editor2object(cleanup=True)
        self.assert_editor_closed()
        self.assertEqual({tool: [point.wkb_hex for point in data.get("drills", [])]
                          for tool, data in obj.tools.items()}, before)
        EVIDENCE["checks"]["excellon_editor"] = {
            "fixture": "Original tests/excellon_files/case1.drl",
            "loaded_drill_shapes": loaded, "cancel_preserved_drill_coordinates": True}

    def test_05_records_inherited_empty_geometry_polygon_failure(self):
        self.command("new_geometry upstream_empty_geometry_bug")
        self.wait_for(lambda: self.app.collection.get_by_name("upstream_empty_geometry_bug") is not None,
                      "empty geometry for inherited-bug reproduction")
        start = len(self.qt_errors)
        with self.assertRaisesRegex(tkinter.TclError, "NoneType.*append"):
            self.app.shell.exec_command_test(
                "add_polygon upstream_empty_geometry_bug 0 0 10 0 10 5 0 5", reraise=True, no_echo=True)
        self.assertTrue(all("add_polygon" in error and "NoneType" in error
                            for error in self.qt_errors[start:]))
        del self.qt_errors[start:]
        EVIDENCE["known_failures"].append({
            "flow": "new_geometry followed by add_polygon",
            "error": "AttributeError: 'NoneType' object has no attribute 'append'",
            "source": "Unchanged original camlib.Geometry.add_polygon appends to a tool geometry initialized as None.",
            "baseline_check": "The method extracted directly from the pinned pristine commit reproduces the same failure.",
            "engine_modified": False})


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2, failfast=True).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(OriginalEditorTests))
    status = ("passed_with_known_upstream_failure" if EVIDENCE["known_failures"] else "passed")
    EVIDENCE.update(status=status if result.wasSuccessful() else "failed",
                    tests_run=result.testsRun,
                    errors=[text for _, text in result.errors + result.failures])
    (ROOT / "tests/editor_validation.json").write_text(json.dumps(EVIDENCE, indent=2) + "\n")
    SESSION.cleanup()
    raise SystemExit(not result.wasSuccessful())
