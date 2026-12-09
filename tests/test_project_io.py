"""Native File > Open and original-format replacement/recovery checks.

Run in a fresh process with FreeCAD's Python, Qt, and the workbench dependencies.
The tests use the original serializer and loader, including actual Qt dialogs.
"""
import json
from importlib import import_module
import logging
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SESSION = tempfile.TemporaryDirectory(prefix="flatcam-project-io-")
for variable, name in (("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"),
                       ("XDG_CACHE_HOME", "cache"), ("XDG_RUNTIME_DIR", "runtime")):
    path = Path(SESSION.name) / name
    path.mkdir(mode=0o700)
    os.environ[variable] = str(path)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import FreeCAD
FreeCAD.ParamGet("User parameter:BaseApp/Preferences/NotificationArea").SetBool(
    "NonIntrusiveNotificationsEnabled", False)
FreeCAD.ParamGet("User parameter:BaseApp/Preferences/NotificationArea").SetBool(
    "NotificationAreaEnabled", False)
import FreeCADGui
FreeCADGui.showMainWindow()
sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
from flatcam_host.qt import QtCore, QtWidgets, BINDING
NativeFileDialog = import_module(BINDING + ".QtWidgets").QFileDialog
from flatcam_host import runtime, project_io
import Init
import InitGui

EVIDENCE = {"scope": "Native FreeCAD File > Open and guarded original FlatCAM project replacement",
            "environment": {"freecad": FreeCAD.Version()[:3], "python": sys.version.split()[0],
                            "qt": QtCore.qVersion(), "binding": BINDING}, "checks": []}


class ProjectIOWitnessWorkbench(FreeCADGui.Workbench):
    def Initialize(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


class NativeProjectIOTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        QtCore.QSettings.setPath(QtCore.QSettings.NativeFormat, QtCore.QSettings.UserScope,
                                os.environ["XDG_CONFIG_HOME"])
        cls.qapp = QtWidgets.QApplication.instance()
        cls.qt_errors = []
        cls.old_hook = sys.excepthook

        def record_error(kind, value, tb):
            cls.qt_errors.append("".join(traceback.format_exception(kind, value, tb)))
            traceback.print_exception(kind, value, tb)

        sys.excepthook = record_error
        FreeCADGui.addWorkbench(ProjectIOWitnessWorkbench())
        cls.host = runtime.prepare()
        cls.host.data_path = str(Path(SESSION.name) / "flatcam-settings")
        FreeCADGui.activateWorkbench("FlatCAMOriginalWorkbench")
        cls.app = cls.host.app
        sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
        for name in ("base", "base2"):
            logging.getLogger(name).setLevel(logging.WARNING)
        cls.plain = Path(SESSION.name) / "plain.FlatPrj"
        cls.compressed = Path(SESSION.name) / "compressed.flatprj"
        cls.fixture(cls.plain, "plain_incoming", 10, compressed=False)
        cls.fixture(cls.compressed, "compressed_incoming", 20, compressed=True)
        cls.app.defaults["global_save_compressed"] = False
        cls.cad = FreeCAD.newDocument("FlatCAMImportWitness")
        cls.cad_object = cls.cad.addObject("App::FeaturePython", "Witness")
        cls.cad_object.addProperty("App::PropertyString", "Evidence")
        cls.cad_object.Evidence = "preserve this CAD document"
        cls.cad.recompute()
        cls.cad_objects = tuple(cls.cad.Objects)
        cls.cad_modified = cls.cad.UndoCount

    @classmethod
    def geometry(cls, name, length):
        from shapely.geometry import LineString

        def initialize(obj, app):
            obj.solid_geometry = [LineString([(0, 0), (length, 0), (length, 3)])]

        return cls.app.app_obj.new_object("geometry", name, initialize, plot=False)

    @classmethod
    def fixture(cls, filename, name, length, compressed):
        cls.app.f_handlers.on_file_new()
        cls.geometry(name, length)
        cls.app.defaults["global_save_compressed"] = compressed
        cls.app.f_handlers.save_project(str(filename))
        cls.app.check_project_file_size(str(filename))
        if cls.app.save_in_progress:
            raise RuntimeError("Original fixture serialization did not complete.")

    @classmethod
    def tearDownClass(cls):
        cls.app.should_we_save = False
        cls.host.shutdown(save_preferences=False)
        cls.host.window.hide()
        FreeCAD.closeDocument(cls.cad.Name)
        sys.excepthook = cls.old_hook

    def idle(self):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            self.qapp.processEvents()
            self.assertFalse(self.qt_errors, self.qt_errors[-1:] or "")
            if not any(self.app.workers.load.values()):
                return
            time.sleep(0.01)
        self.fail("Original workers did not become idle.")

    def setUp(self):
        self.idle()
        FreeCADGui.activateWorkbench("FlatCAMOriginalWorkbench")
        self.app.f_handlers.on_file_new()
        self.geometry("previous_unsaved", 7)
        self.app.project_filename = str(Path(SESSION.name) / "previous.FlatPrj")
        self.app.should_we_save = True
        self.app.block_autosave = False
        self.app.defaults["global_save_compressed"] = False
        self.app.ui.set_ui_title(name="Previous unsaved project")
        self.qapp.processEvents()

    def tearDown(self):
        self.idle()
        self.assertEqual(tuple(self.cad.Objects), self.cad_objects)
        self.assertEqual(self.cad_object.Evidence, "preserve this CAD document")
        self.assertEqual(self.cad.UndoCount, self.cad_modified)
        self.assertEqual(set(FreeCAD.listDocuments()), {self.cad.Name})

    def snapshot(self):
        return {"objects": [(obj.kind, obj.options["name"],
                              [shape.wkb_hex for shape in obj.solid_geometry])
                             for obj in self.app.collection.get_list()],
                "filename": self.app.project_filename, "title": self.app.ui.windowTitle(),
                "dirty": self.app.should_we_save, "autosave": self.app.block_autosave,
                "last_folder": self.app.defaults["global_last_folder"],
                "recent": list(self.app.recent_projects)}

    def answer(self, button):
        def choose():
            dialog = self.qapp.activeModalWidget()
            if not isinstance(dialog, QtWidgets.QMessageBox):
                self.qt_errors.append("Expected a QMessageBox; got " + repr(dialog))
                if dialog is not None:
                    dialog.reject()
                return
            dialog.button(button).click()

        QtCore.QTimer.singleShot(0, choose)

    def test_01_native_file_open_activates_workbench_without_changing_cad_document(self):
        self.app.should_we_save = False
        FreeCADGui.activateWorkbench("ProjectIOWitnessWorkbench")
        dialogs = []

        def choose_file():
            dialog = self.qapp.activeModalWidget()
            if not isinstance(dialog, NativeFileDialog):
                self.qt_errors.append("Native Std_Open did not show a QFileDialog")
                return
            filters = [item for item in dialog.nameFilters() if item.startswith("FlatCAM Project")]
            if len(filters) != 1:
                self.qt_errors.append("Native file filter was not registered exactly once")
                dialog.reject()
                return
            dialog.selectNameFilter(filters[0])
            dialog.findChild(QtWidgets.QLineEdit, "fileNameEdit").setText(str(self.plain))
            dialogs.append(dialog.windowTitle())
            dialog.accept()

        QtCore.QTimer.singleShot(50, choose_file)
        watchdog = QtCore.QTimer()

        def unexpected_dialog():
            dialog = self.qapp.activeModalWidget()
            if isinstance(dialog, QtWidgets.QMessageBox):
                self.qt_errors.append(dialog.text())
                dialog.reject()

        watchdog.timeout.connect(unexpected_dialog)
        watchdog.start(500)
        FreeCADGui.runCommand("Std_Open")
        watchdog.stop()
        self.idle()
        self.assertEqual(len(dialogs), 1)
        self.assertEqual(FreeCADGui.activeWorkbench().name(), "FlatCAMOriginalWorkbench")
        self.assertEqual(self.app.project_filename, str(self.plain))
        self.assertEqual(self.app.collection.get_names(), ["plain_incoming"])
        self.assertEqual(tuple(self.app.collection.get_list()[0].bounds()), (0., 0., 10., 3.))
        self.assertFalse(self.app.should_we_save)
        self.assertFalse(self.app.block_autosave)
        EVIDENCE["checks"].append("Native Std_Open dialog dispatches registered module, activates workbench, replaces one project, leaves existing CAD document unchanged")

    def test_02_compressed_original_project_and_discard(self):
        self.answer(QtWidgets.QMessageBox.Discard)
        self.assertTrue(project_io.open(str(self.compressed)))
        self.idle()
        self.assertEqual(self.app.collection.get_names(), ["compressed_incoming"])
        self.assertEqual(tuple(self.app.collection.get_list()[0].bounds()), (0., 0., 20., 3.))
        self.assertFalse(self.app.should_we_save)
        EVIDENCE["checks"].append("Original LZMA project loads after Discard, using original decoder/loader")

    def test_03_cancel_preserves_unsaved_session(self):
        before = self.snapshot()
        self.answer(QtWidgets.QMessageBox.Cancel)
        self.assertFalse(project_io.open(str(self.plain)))
        self.assertEqual(self.snapshot(), before)
        EVIDENCE["checks"].append("Cancel preserves original object geometry, filename, title, dirty flag, autosave and recent projects")

    def test_04_missing_invalid_and_wrong_schema_do_not_touch_session(self):
        invalid = Path(SESSION.name) / "invalid.FlatPrj"
        invalid.write_text("this is not a project")
        schema = Path(SESSION.name) / "wrong-schema.FlatPrj"
        schema.write_text('{"unrelated": true}')
        unknown = Path(SESSION.name) / "unknown-kind.FlatPrj"
        unknown.write_text('{"options":{},"objs":[{"kind":"unknown","options":{"name":"bad"}}]}')
        before = self.snapshot()
        for path in (Path(SESSION.name) / "missing.FlatPrj", invalid, schema, unknown):
            with self.subTest(path=path.name):
                self.answer(QtWidgets.QMessageBox.Ok)
                self.assertFalse(project_io.open(str(path)))
                self.assertEqual(self.snapshot(), before)
        EVIDENCE["checks"].append("Missing file, invalid JSON/LZMA, wrong schema, and unknown object kind fail before session replacement")

    def test_05_late_original_object_failure_recovers_unsaved_project(self):
        data = json.loads(self.plain.read_text())
        data["objs"][0]["tools"] = {"not-an-integer": {}}
        malformed = Path(SESSION.name) / "late-failure.FlatPrj"
        malformed.write_text(json.dumps(data))
        before = self.snapshot()
        # Discard authorizes replacement; recovery must still preserve that
        # unsaved geometry if the original object's from_dict then fails.
        def discard_then_close_warning():
            dialog = self.qapp.activeModalWidget()
            dialog.button(QtWidgets.QMessageBox.Discard).click()
            self.answer(QtWidgets.QMessageBox.Ok)

        QtCore.QTimer.singleShot(0, discard_then_close_warning)
        self.assertFalse(project_io.open(str(malformed)))
        self.idle()
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(any("flatcam-recovery-" in item["filename"] for item in self.app.recent_projects))
        EVIDENCE["checks"].append("Late original from_dict failure is detected despite loader success signal; original-format backup restores unsaved geometry and metadata without temporary recent-file entries")

    def test_06_original_save_as_cancel_preserves_session(self):
        before = self.snapshot()

        def cancel_file():
            dialog = self.qapp.activeModalWidget()
            if not isinstance(dialog, NativeFileDialog):
                self.qt_errors.append("Expected original Save As QFileDialog, got "
                                      + type(dialog).__name__ + ": "
                                      + (dialog.text() if isinstance(dialog, QtWidgets.QMessageBox) else ""))
            if dialog is not None:
                dialog.reject()

        QtCore.QTimer.singleShot(0, cancel_file)
        self.assertFalse(self.host.save_project(save_as=True))
        self.assertEqual(self.snapshot(), before)
        EVIDENCE["checks"].append("Original Save As dialog cancellation preserves filename, title and unsaved changes")

    def test_07_failed_save_prevents_replacement(self):
        self.app.project_filename = str(Path(SESSION.name) / "missing-directory" / "save.FlatPrj")
        before = self.snapshot()
        self.answer(QtWidgets.QMessageBox.Save)
        self.assertFalse(project_io.open(str(self.plain)))
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.app.save_in_progress)
        EVIDENCE["checks"].append("Actual failed original save to a missing directory preserves unsaved project and prevents replacement")

    def test_08_host_save_action_uses_original_serializer(self):
        self.host.activate()
        self.host.file_actions.sync()
        self.host.file_actions._pairs["Std_Save"]["proxy"].trigger()
        self.qapp.processEvents()
        self.assertFalse(self.app.should_we_save)
        self.assertFalse(self.app.save_in_progress)
        saved = project_io._read_project(self.app.project_filename)
        self.assertEqual([obj["options"]["name"] for obj in saved["objs"]], ["previous_unsaved"])
        self.assertEqual(tuple(saved["objs"][0]["solid_geometry"][0].bounds), (0., 0., 7., 3.))
        EVIDENCE["checks"].append("Actual host Save QAction writes the original .FlatPrj format and geometry through the full WorkspaceHost")

    def test_09_host_save_as_action_uses_original_dialog_and_extension(self):
        self.host.activate()
        self.host.file_actions.sync()
        destination = Path(SESSION.name) / "chosen original project"
        selected = []

        def choose_file():
            dialog = self.qapp.activeModalWidget()
            if not isinstance(dialog, NativeFileDialog):
                self.qt_errors.append("Host Save As did not open the original file dialog: "
                                      + (dialog.text() if isinstance(dialog, QtWidgets.QMessageBox) else str(dialog)))
                if dialog is not None:
                    dialog.reject()
                return
            selected.append(dialog.selectedNameFilter())
            dialog.findChild(QtWidgets.QLineEdit, "fileNameEdit").setText(str(destination))
            dialog.accept()

        QtCore.QTimer.singleShot(50, choose_file)
        self.host.file_actions._pairs["Std_SaveAs"]["proxy"].trigger()
        self.qapp.processEvents()
        self.assertEqual(len(selected), 1)
        filename = str(destination) + ".FlatPrj"
        self.assertEqual(self.app.project_filename, filename)
        self.assertFalse(self.app.should_we_save)
        self.assertFalse(self.app.save_in_progress)
        saved = project_io._read_project(filename)
        self.assertEqual(saved["objs"][0]["options"]["name"], "previous_unsaved")
        self.assertIn(filename, self.app.ui.windowTitle())
        EVIDENCE["checks"].append("Actual host Save As QAction opens original dialog, preserves selected project filter, appends original .FlatPrj extension, saves and updates title/dirty state")


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2, failfast=True).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(NativeProjectIOTests))
    EVIDENCE["status"] = "passed" if result.wasSuccessful() else "failed"
    EVIDENCE["tests_run"] = result.testsRun
    EVIDENCE["failures"] = [message for _, message in result.failures + result.errors]
    (ROOT / "tests" / "project_io_validation.json").write_text(json.dumps(EVIDENCE, indent=2) + "\n")
    sys.exit(0 if result.wasSuccessful() else 1)
