"""Own the original FlatCAM application inside FreeCAD's existing Qt session.

All objects, editors, tools, callbacks and project serialization belong to the
bundled FlatCAM.  This module only owns its window and process lifetime.
"""
import os
from multiprocessing.pool import ThreadPool

from .qt import QtCore, QtWidgets

_host = None


class WorkspaceHost(QtCore.QObject):
    graphic_engine = "2D"  # The original Matplotlib canvas, available in FreeCAD.

    def __init__(self):
        import FreeCAD
        import FreeCADGui

        self.gui = FreeCADGui
        self.main_window = FreeCADGui.getMainWindow()
        super().__init__(self.main_window)
        self.mdi = self.main_window.findChild(QtWidgets.QMdiArea)
        if self.mdi is None:
            raise RuntimeError("FreeCAD's document area is unavailable.")
        self.data_path = os.path.join(FreeCAD.getUserAppDataDir(), "FlatCAMOriginal")
        os.makedirs(self.data_path, exist_ok=True)
        self.app = None
        self.window = None
        self.file_actions = None
        self._pools = []
        self._dock_visibility = {}
        self._active = False
        self._previous_window = None
        self._previous_workbench = None
        self._closing = False
        current = FreeCADGui.activeWorkbench()
        if current is not None:
            self._remember_workbench(current.name())
        self.main_window.workbenchActivated.connect(self._remember_workbench)
        self.main_window.installEventFilter(self)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.shutdown)

    def _remember_workbench(self, name):
        if "flatcam" not in str(name).lower():
            self._previous_workbench = str(name)

    def make_pool(self):
        # Qt belongs to FreeCAD. Forking it or spawning the FreeCAD executable as
        # a Python worker is unsafe. FlatCAM's apply_async/map_async API and the
        # functions submitted to it stay unchanged; GEOS contexts are per thread.
        pool = ThreadPool(processes=2)
        self._pools.append(pool)
        return pool

    def _create_app(self):
        from .dependencies import configure
        configure()
        from flatcam_upstream.app_Main import App

        class HostedApp(App):
            def __init__(app, host):
                # Retain partial construction for cleanup if an optional library
                # fails while the original application is creating its tools.
                host.app = app
                super().__init__(QtWidgets.QApplication.instance(), host=host)

            def on_plotcanvas_setup(app, container=None):
                if super().on_plotcanvas_setup(container) == "fail":
                    app.log.warning("FlatCAM could not initialize OpenGL. Switching to the Legacy 2D canvas.")
                    app.is_legacy = True
                    return super().on_plotcanvas_setup(container)

            def final_save(app):
                app.host.leave()

            def quit_application(app):
                app.host.leave()

            def kill_app(app):
                app.host.leave()

            def on_app_restart(app):
                app.host.request_restart()

            def on_register_files(app, obj_type=None):
                # A workbench must not register the standalone FlatCAM program.
                if obj_type is not None:
                    app.inform.emit("[WARNING_NOTCL] File associations are managed by FreeCAD. "
                                    "Open manufacturing files from FlatCAM's File menu.")

            def on_portable_checked(app, state):
                app.inform.emit("[WARNING_NOTCL] This workbench uses FreeCAD's user data folder.")

        try:
            app = HostedApp(self)
            app.ui.general_defaults_form.general_app_group.portability_cb.setEnabled(False)
            app.ui.setWindowFlags(QtCore.Qt.Widget)
            app.ui.menuBar().setNativeMenuBar(False)
            app.ui.installEventFilter(self)
            self.window = self.mdi.addSubWindow(app.ui)
            self.window.setAttribute(QtCore.Qt.WA_DeleteOnClose, False)
            self.window.setObjectName("FlatCAMOriginalWorkspace")
            self.window.setWindowTitle(app.ui.windowTitle())
            app.ui.windowTitleChanged.connect(self.window.setWindowTitle)
            self.window.installEventFilter(self)
            from .file_actions import FileActions
            self.file_actions = FileActions(self)
        except BaseException:
            self.shutdown(save_preferences=False)
            ui = getattr(self.app, "ui", None)
            # MainGUI may itself fail before App can assign its returned value to
            # app.ui. Its app reference still identifies that partial window.
            owned_windows = [
                widget for widget in QtWidgets.QApplication.topLevelWidgets()
                if getattr(widget, "app", None) is self.app
            ]
            if ui is not None and ui not in owned_windows:
                owned_windows.append(ui)
            if self.window is not None:
                self.mdi.removeSubWindow(ui)
                self.window.deleteLater()
            for widget in owned_windows:
                widget.hide()
                widget.deleteLater()
            if self.app is not None:
                self.app.deleteLater()
            self.app = self.window = None
            self._closing = False
            raise

    def activate(self):
        if self._closing:
            raise RuntimeError("The FlatCAM workspace is shutting down.")
        if not self._active:
            self._previous_window = self.mdi.activeSubWindow()
        if self.app is None:
            self._create_app()
        self._active = True
        self._hide_native_panels()
        self.app.ui.show()
        self.window.showMaximized()
        self.mdi.setActiveSubWindow(self.window)
        self.app.ui.setFocus()
        self.file_actions.sync()
        # FreeCAD can restore its native layout after Activated() returns.
        QtCore.QTimer.singleShot(0, self._hide_native_panels)
        return self.app

    def _hide_native_panels(self):
        if not self._active or self._closing:
            return
        # FlatCAM retains its own Project/Properties notebook. Names cover both
        # older Combo View layouts and FreeCAD 1.0's separate Model/Tasks docks.
        names = {"Combo View", "Tree view", "Property view", "Task panel", "Model", "Tasks"}
        for dock in self.main_window.findChildren(QtWidgets.QDockWidget):
            if dock.objectName() in names and not self.app.ui.isAncestorOf(dock):
                self._dock_visibility.setdefault(dock, dock.isVisible())
                dock.hide()

    def deactivate(self):
        if not self._active:
            return
        self._active = False
        self.file_actions.sync()
        self._save_preferences()
        self.window.hide()
        for dock, visible in self._dock_visibility.items():
            dock.setVisible(visible)
        self._dock_visibility = {}
        if self._previous_window in self.mdi.subWindowList():
            self.mdi.setActiveSubWindow(self._previous_window)

    def leave(self):
        """Close the workspace view; retain all unsaved FlatCAM objects/editors."""
        self.deactivate()
        if self._previous_workbench in self.gui.listWorkbenches():
            self.gui.activateWorkbench(self._previous_workbench)

    def request_restart(self):
        self._save_preferences()
        QtWidgets.QMessageBox.information(
            self.main_window, "FlatCAM preferences",
            "Preferences were saved. Restart FreeCAD to apply settings that "
            "require a restart. Save your FlatCAM project before restarting.")

    def toggle_fullscreen(self, disable=False):
        # A child workbench must not turn into another application window.
        if disable or self.window.isMaximized():
            self.window.showNormal()
        else:
            self.window.showMaximized()

    def _save_preferences(self):
        if self.app is None or not hasattr(self.app, "preferencesUiManager"):
            return
        app = self.app
        # save_toolbar_view uses isVisible(): hidden workbenches must not overwrite
        # the user's toolbar choices with an all-hidden state at process shutdown.
        app.preferencesUiManager.save_defaults(
            silent=True, first_time=not app.ui.isVisible())
        settings = QtCore.QSettings("FreeCAD", "FlatCAMOriginal")
        settings.setValue("saved_gui_state", app.ui.saveState())
        settings.setValue("toolbar_lock", app.ui.lock_action.isChecked())
        general = app.ui.general_defaults_form
        settings.setValue("language", general.general_app_group.language_cb.get_value())
        for key in ("notebook_font_size", "axis_font_size", "textbox_font_size", "hud_font_size"):
            settings.setValue(key, getattr(general.general_app_set_group, key + "_spinner").get_value())
        settings.setValue("machinist", int(general.general_app_set_group.machinist_cb.get_value()))
        settings.sync()

    def _ready_for_project_action(self, action):
        app = self.app
        if app is None:
            return True
        workers = getattr(app, "workers", None)
        if getattr(app, "save_in_progress", False) or (workers and any(workers.load.values())):
            QtWidgets.QMessageBox.information(
                self.main_window, "FlatCAM is working",
                "Wait for the current FlatCAM operation to finish before " + action + ".")
            return False
        if getattr(app, "call_source", "app") in ("geo_editor", "exc_editor", "grb_editor"):
            self.activate()
            QtWidgets.QMessageBox.information(
                self.main_window, "FlatCAM editor",
                "Finish or cancel the current FlatCAM edit before " + action + ".")
            return False
        return True

    def _can_close(self, action="closing FreeCAD"):
        """Confirm a destructive project change using the original serializer."""
        if not self._ready_for_project_action(action):
            return False
        app = self.app
        if app is None:
            return True
        if not getattr(app, "should_we_save", False) or not app.collection.get_list():
            return True
        choice = QtWidgets.QMessageBox.question(
            self.main_window, "Save FlatCAM project?",
            "The FlatCAM project has unsaved changes. Save it before " + action + "?",
            QtWidgets.QMessageBox.Save | QtWidgets.QMessageBox.Discard | QtWidgets.QMessageBox.Cancel,
            QtWidgets.QMessageBox.Cancel)
        if choice == QtWidgets.QMessageBox.Discard:
            return True
        if choice != QtWidgets.QMessageBox.Save:
            return False
        return self.save_project()

    def save_project(self, save_as=False):
        """Save from FreeCAD's UI; preserve the original dialog and file format."""
        app = self.app
        if app is None or not self._ready_for_project_action("saving the FlatCAM project"):
            return False
        # A new save_timer marks completion of the original serializer. Save As
        # can otherwise clear the dirty flag/change the filename after a failed
        # write, so preserve session metadata until completion is verified.
        old_timer = getattr(app, "save_timer", None)
        old_filename = app.project_filename
        old_title = app.ui.windowTitle()
        old_dirty = app.should_we_save
        success = False
        try:
            if save_as or not old_filename:
                app.f_handlers.on_file_saveprojectas(use_thread=False)
            else:
                app.f_handlers.save_project(old_filename)
            if getattr(app, "save_timer", None) is old_timer:
                return False
            app.check_project_file_size(app.project_filename)
            if app.save_in_progress:
                return False
            if not save_as and old_filename:
                app.file_saved.emit("project", app.project_filename)
                app.ui.set_ui_title(name=app.project_filename)
            app.should_we_save = False
            success = True
            return True
        except Exception as error:
            QtWidgets.QMessageBox.warning(self.main_window, "FlatCAM save failed", str(error))
            return False
        finally:
            if not success:
                timer = getattr(app, "save_timer", None)
                if timer is not None and timer is not old_timer:
                    timer.stop()
                app.project_filename = old_filename
                app.should_we_save = old_dirty
                app.save_in_progress = False
                app.ui.setWindowTitle(old_title)

    def eventFilter(self, watched, event):
        if (self.app is not None and watched is getattr(self.app, "ui", None)
                and event.type() == QtCore.QEvent.ShortcutOverride):
            # Let the unchanged FlatCAM keyPressEvent receive its original keys
            # (Ctrl+S, G, etc.) instead of FreeCAD's application-wide shortcuts.
            event.accept()
            return True
        if event.type() == QtCore.QEvent.Close and not self._closing:
            if watched is self.window:
                event.ignore()
                self.leave()
                return True
            if watched is self.main_window and not self._can_close():
                event.ignore()
                return True
        return False

    def shutdown(self, save_preferences=True):
        """Release workers only when FreeCAD exits, never on a workbench switch."""
        if self._closing:
            return
        self._closing = True
        self._active = False
        if self.file_actions is not None:
            self.file_actions.close()
            self.file_actions = None
        app = self.app
        if app is not None:
            if save_preferences:
                try:
                    self._save_preferences()
                except Exception as error:
                    app.log.warning("Could not save FlatCAM's hosted UI state: %s", error)
            app.abort_flag = True
            for name in ("autosave_timer", "save_timer"):
                timer = getattr(app, name, None)
                if timer is not None:
                    timer.stop()
            workers = getattr(app, "workers", None)
            if workers:
                for thread in workers.threads:
                    thread.requestInterruption()
                    thread.quit()
                for thread in workers.threads:
                    thread.wait()
        for pool in self._pools:
            pool.close()
            pool.join()
        self._pools = []


def prepare():
    """Capture FreeCAD's current workbench without importing the CAM application."""
    global _host
    if _host is None:
        _host = WorkspaceHost()
    return _host


def activate():
    return prepare().activate()


def deactivate():
    if _host is not None:
        _host.deactivate()


def session():
    """Return the original FlatCAM application if it has been opened this session."""
    return _host.app if _host is not None else None


def shutdown():
    if _host is not None:
        _host.shutdown()
