"""Launch the real Linux FreeCAD executable with a .FlatPrj command-line file.

Uses a temporary user profile and discovers the workbench from its Mod folder,
as a desktop file association would. Never changes real desktop associations.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freecad", required=True, type=Path)
    parser.add_argument("--dependencies", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=True)
    result = {"status": "failed", "scope": "Real FreeCAD startup with a project argument"}
    with tempfile.TemporaryDirectory(prefix="flatcam-file-startup-") as directory:
        profile = Path(directory)
        data, config = profile / "data", profile / "config"
        mod = data / "FreeCAD/Mod"
        mod.mkdir(parents=True)
        installed = mod / "FlatCAMOriginal"
        shutil.copytree(root, installed,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "deps"))
        if args.dependencies:
            (installed / "deps").symlink_to(args.dependencies.resolve(), target_is_directory=True)
        user = config / "FreeCAD/user.cfg"
        user.parent.mkdir(parents=True)
        user.write_text('''<?xml version="1.0" encoding="UTF-8"?>
<FCParameters><FCParamGroup Name="Root"><FCParamGroup Name="BaseApp">
<FCParamGroup Name="Preferences">
<FCParamGroup Name="NotificationArea">
<FCBool Name="NonIntrusiveNotificationsEnabled" Value="0"/>
<FCBool Name="NotificationAreaEnabled" Value="0"/>
</FCParamGroup>
<FCParamGroup Name="General"><FCText Name="AutoloadModule">PartWorkbench</FCText></FCParamGroup>
<FCParamGroup Name="Mod"><FCParamGroup Name="Start"><FCBool Name="ShowOnStartup" Value="0"/></FCParamGroup></FCParamGroup>
</FCParamGroup></FCParamGroup></FCParamGroup></FCParameters>
''')
        project = profile / "project with spaces.FlatPrj"
        shutil.copyfile(root / "examples/Original_Workflow_Example.FlatPrj", project)
        evidence = profile / "result.json"
        macro = profile / "verify_file_open.FCMacro"
        macro.write_text('''import json, time, traceback
from pathlib import Path
import FreeCAD, FreeCADGui
from flatcam_host import runtime
from flatcam_host.qt import QtCore, QtWidgets
deadline = time.monotonic() + 30
def verify():
    try:
        app = runtime.session()
        if app is None or any(app.workers.load.values()):
            if time.monotonic() < deadline:
                QtCore.QTimer.singleShot(100, verify)
                return
            raise AssertionError("Project did not finish opening")
        host = runtime.prepare()
        names = sorted(obj.options["name"] for obj in app.collection.get_list())
        assert len(names) == 5, names
        assert Path(app.project_filename) == Path(PROJECT), app.project_filename
        assert FreeCADGui.activeWorkbench().name() == "FlatCAMOriginalWorkbench"
        assert host.mdi.activeSubWindow() is host.window
        assert not FreeCAD.listDocuments(), list(FreeCAD.listDocuments())
        result = {"status": "passed", "freecad": ".".join(FreeCAD.Version()[:3]),
                  "project_filename": Path(app.project_filename).name, "objects": names,
                  "workbench": FreeCADGui.activeWorkbench().name(),
                  "cad_documents_created": 0,
                  "checks": ["Automatic Mod discovery and Init.py registration",
                             "Command-line project path containing spaces",
                             "Automatic FlatCAM workbench activation",
                             "All five original project objects restored",
                             "No dummy FreeCAD document"]}
    except BaseException:
        result = {"status": "failed", "error": traceback.format_exc()}
    Path(EVIDENCE).write_text(json.dumps(result, indent=2))
    runtime.shutdown()
    QtWidgets.QApplication.instance().quit()
QtCore.QTimer.singleShot(100, verify)
'''.replace("PROJECT", repr(str(project))).replace("EVIDENCE", repr(str(evidence))))
        env = os.environ.copy()
        env.update(XDG_DATA_HOME=str(data), XDG_CONFIG_HOME=str(config), QT_QPA_PLATFORM="offscreen")
        with (args.output / "native_file_startup.log").open("w") as log:
            try:
                run = subprocess.run([str(args.freecad.resolve()), str(project), str(macro)],
                                     env=env, stdout=log, stderr=subprocess.STDOUT, timeout=55)
                if evidence.exists():
                    result.update(json.loads(evidence.read_text()))
                result["exit_code"] = run.returncode
                if run.returncode:
                    result["status"] = "failed"
            except subprocess.TimeoutExpired:
                result["error"] = "FreeCAD startup test timed out"
    (args.output / "native_file_startup_validation.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
