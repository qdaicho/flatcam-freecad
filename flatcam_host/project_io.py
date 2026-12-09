"""FreeCAD file dispatch; project serialization remains the original FlatCAM's.

FreeCAD's File > Open and startup file arguments call ``open(filename)``.
A FlatCAM project replaces its single workspace; it is not a FreeCAD document.
"""
import builtins
from collections import Counter
from copy import deepcopy
import os
import tempfile


def _read_project(filename):
    # Use the exact decoder, including Shapely and aperture macros, used by the
    # original loader. This preflight does not construct or alter CAM objects.
    from flatcam_upstream.app_Main import json, lzma, dict2obj
    try:
        with builtins.open(filename, "r") as source:
            data = json.load(source, object_hook=dict2obj)
    except Exception:
        with lzma.open(filename) as source:
            data = json.loads(source.read().decode("utf-8"), object_hook=dict2obj)
    if (not isinstance(data, dict) or not isinstance(data.get("options"), dict)
            or not isinstance(data.get("objs"), list)):
        raise ValueError("The file is not a FlatCAM project: options and objects are missing.")
    kinds = {"gerber", "excellon", "geometry", "cncjob", "script", "document"}
    for obj in data["objs"]:
        if (not isinstance(obj, dict) or obj.get("kind") not in kinds
                or not isinstance(obj.get("options"), dict)
                or not isinstance(obj["options"].get("name"), str)):
            raise ValueError("The project contains an invalid object kind or name.")
    return data


def _objects(objects):
    return Counter((obj["kind"], obj["options"]["name"]) for obj in objects)


def _load(app, filename, expected):
    """Check the original loader, whose success and failure both return None."""
    completed, errors = [], []

    def opened(kind, path):
        if kind == "project" and os.path.abspath(path) == filename:
            completed.append(True)

    def informed(message):
        if message.startswith("[ERROR"):
            errors.append(message)

    app.file_opened.connect(opened)
    app.inform[str].connect(informed)
    # A failed restore must not add either the candidate or its temporary
    # recovery copy to the original Recent Projects menu.
    app.file_opened.disconnect(app.register_recent)
    try:
        app.f_handlers.open_project(filename, plot=False)
        actual = Counter((obj.kind, obj.options["name"]) for obj in app.collection.get_list())
        if not completed or errors or actual != expected:
            raise RuntimeError("The original FlatCAM loader could not restore every project object."
                               + ("\n" + errors[0] if errors else ""))
    finally:
        app.file_opened.connect(app.register_recent)
        app.file_opened.disconnect(opened)
        app.inform[str].disconnect(informed)


def _backup(app):
    descriptor, filename = tempfile.mkstemp(prefix="flatcam-recovery-", suffix=".FlatPrj")
    os.close(descriptor)
    previous_timer = getattr(app, "save_timer", None)
    try:
        app.f_handlers.save_project(filename, silent=True)
        if getattr(app, "save_timer", None) is previous_timer:
            raise RuntimeError("The current FlatCAM project could not be backed up.")
        app.check_project_file_size(filename)
        if app.save_in_progress:
            raise RuntimeError("The current FlatCAM project backup did not complete.")
        return filename
    except Exception:
        os.unlink(filename)
        raise


def open(filename):
    """Open one original project, with consent and recovery of the old session.

    Returns True on verified loading and False on cancel/failure. FreeCAD's
    importer dispatcher ignores this result; callers can use it directly.
    No FreeCAD document is created or changed.
    """
    import FreeCAD
    if not FreeCAD.GuiUp:
        raise RuntimeError("FlatCAM projects require the FreeCAD graphical application.")
    import FreeCADGui
    from .qt import QtCore, QtWidgets
    from .runtime import prepare

    qapp = QtWidgets.QApplication.instance()
    if qapp is None or QtCore.QThread.currentThread() != qapp.thread():
        raise RuntimeError("Open FlatCAM projects from FreeCAD's main GUI thread.")
    filename = os.path.abspath(os.fsdecode(filename))
    host = prepare()
    backup = None
    try:
        if not os.path.isfile(filename):
            raise OSError("FlatCAM project file does not exist: " + filename)
        FreeCADGui.activateWorkbench("FlatCAMOriginalWorkbench")
        app = host.app
        if app is None:
            raise RuntimeError("The FlatCAM Original workbench could not be activated.")
        expected = _objects(_read_project(filename)["objs"])
        if not host._can_close("opening another FlatCAM project"):
            return False

        metadata = (app.project_filename, app.ui.windowTitle(), app.should_we_save,
                    app.block_autosave, app.defaults["global_last_folder"])
        previous_options = deepcopy(dict(app.options))
        previous_objects = Counter((obj.kind, obj.options["name"])
                                   for obj in app.collection.get_list())
        loading_started = False
        try:
            app.block_autosave = True
            if previous_objects:
                backup = _backup(app)
            loading_started = True
            _load(app, filename, expected)
        except Exception as error:
            if loading_started:
                try:
                    if backup:
                        _load(app, backup, previous_objects)
                    else:
                        app.f_handlers.on_file_new()
                        app.options.update(previous_options)
                    app.plot_all()
                except Exception as recovery_error:
                    app.project_filename = None
                    app.should_we_save = True
                    app.ui.set_ui_title(name="FlatCAM recovery required")
                    retained, backup = backup, None
                    raise RuntimeError("Opening failed and automatic recovery also failed. "
                                       "The previous project backup is retained at:\n%s\n%s"
                                       % (retained or "No objects were in the previous project.",
                                          recovery_error)) from error
            app.project_filename, title, app.should_we_save, _, last_folder = metadata
            app.defaults["global_last_folder"] = last_folder
            app.ui.setWindowTitle(title)
            raise
        finally:
            app.block_autosave = metadata[3]
            app.save_in_progress = False
        app.register_recent("project", filename)
        app.plot_all()
        return True
    except Exception as error:
        QtWidgets.QMessageBox.warning(host.main_window, "FlatCAM project could not be opened", str(error))
        return False
    finally:
        if backup is not None:
            os.unlink(backup)


def insert(filename, docname):
    """FlatCAM projects are whole sessions; they cannot merge into CAD documents."""
    raise RuntimeError("Use File > Open to open a FlatCAM project in its original workspace.")
