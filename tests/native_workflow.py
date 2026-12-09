"""Exercise original buttons, objects, output and persistence in native FreeCAD.

Run with FreeCAD's matching Python and native library path. Put dependencies on
PYTHONPATH or in ../deps. --output retains the JSON results, screenshots and
sample outputs. Uses an isolated test configuration, never a user's project.
"""
import argparse
import builtins
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
sys.argv = [sys.argv[0]]
output = args.output.resolve()
output.mkdir(parents=True, exist_ok=True)
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
configuration = tempfile.TemporaryDirectory(prefix='flatcam-workflow-test-')
os.environ['XDG_CONFIG_HOME'] = str(Path(configuration.name) / 'config')
os.environ['XDG_DATA_HOME'] = str(Path(configuration.name) / 'data')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import FreeCAD
# FreeCAD's native notification popup hangs in the offscreen Qt plugin. This
# preference is changed only in this temporary test profile, not in the addon.
FreeCAD.ParamGet('User parameter:BaseApp/Preferences/NotificationArea').SetBool(
    'NonIntrusiveNotificationsEnabled', False)
FreeCAD.ParamGet('User parameter:BaseApp/Preferences/NotificationArea').SetBool(
    'NotificationAreaEnabled', False)
import FreeCADGui
if hasattr(FreeCADGui, 'showMainWindow'):
    FreeCADGui.showMainWindow()
sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
from flatcam_host import runtime
from flatcam_host.qt import QtCore, QtWidgets, BINDING

qapp = QtWidgets.QApplication.instance()
QtCore.QSettings.setPath(QtCore.QSettings.NativeFormat,
                        QtCore.QSettings.UserScope, configuration.name)
FreeCADGui.getMainWindow().resize(1440, 1000)
cwd = os.getcwd()
missing = object()
translation = getattr(builtins, '_', missing)
errors, checks = [], []
messages = []
report = {'status': 'running', 'checks': checks, 'errors': errors,
          'status_messages': messages,
          'environment': {'freecad': '.'.join(FreeCAD.Version()[:3]),
                          'python': sys.version.split()[0], 'binding': BINDING,
                          'qt': QtCore.qVersion(), 'platform': sys.platform},
          'test_configuration': 'Isolated settings; native offscreen notification popup disabled'}


def exception_hook(kind, value, tb):
    errors.append(''.join(traceback.format_exception(kind, value, tb)))
    traceback.print_exception(kind, value, tb)


sys.excepthook = exception_hook


def check(value, label):
    if not value:
        raise AssertionError(label)
    checks.append(label)
    print('PASS:', label, flush=True)


def wait(predicate, label, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if errors:
            raise AssertionError(errors[-1])
        if predicate():
            check(True, label)
            return
        time.sleep(.02)
    raise AssertionError('Timeout: ' + label)


def idle():
    wait(lambda: not any(app.workers.load.values()), 'Original worker queue completed')


def select(obj):
    app.collection.set_all_inactive()
    app.collection.set_active(obj.options['name'])
    qapp.processEvents()
    check(app.collection.get_active() is obj, 'Original selection: ' + obj.kind)


def set_number(widget, value):
    widget.set_value(value)
    widget.returnPressed.emit()  # Same original storage callbacks as Enter.


def screenshot(name):
    # Close the test log panel through native widget visibility for a clear view.
    for dock in FreeCADGui.getMainWindow().findChildren(QtWidgets.QDockWidget):
        if dock.objectName() in ('Report view', 'Python console'):
            dock.hide()
    app.ui.splitter.setSizes([430, 1000])
    qapp.processEvents()
    check(FreeCADGui.getMainWindow().grab().save(str(output / name)),
          'Native screenshot: ' + name)


try:
    import InitGui
    FreeCADGui.activateWorkbench('FlatCAMOriginalWorkbench')
    sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
    app = runtime.session()
    qapp.processEvents()
    check(app is not None and app.ui.isVisible(), 'Registered workbench activated original App')
    check(app.qapp is qapp and os.getcwd() == cwd
          and getattr(builtins, '_', missing) is translation
          and 'PyQt5' not in sys.modules, 'Host application, CWD, translation and Qt binding preserved')
    report['flatcam_version'] = str(app.version)
    for logger_name in ('base', 'base2'):
        logging.getLogger(logger_name).setLevel(logging.WARNING)
    app.workers.thread_exception.connect(lambda error: errors.append(repr(error)))
    app.inform[str].connect(lambda message: (messages.append(message), print('STATUS:', message, flush=True)))
    fixtures = root / 'flatcam_upstream/tests'
    app.f_handlers.open_gerber(str(fixtures / 'gerber_files/simple1.gbr'), outname='copper_top')
    wait(lambda: app.collection.get_by_name('copper_top') is not None, 'Original Gerber import')
    idle()
    gerber = app.collection.get_by_name('copper_top')
    select(gerber)
    check(type(gerber.ui).__name__ == 'GerberObjectUI', 'Original Gerber properties panel')
    gerber.ui.iso_button.click()
    qapp.processEvents()
    isolation = app.isolation_tool
    check(app.ui.tool_scroll_area.widget() is isolation, 'Original Isolation Tool opened by original button')
    isolation.ui.generate_iso_button.click()
    wait(lambda: any(o.kind == 'geometry' for o in app.collection.get_list()), 'Original Generate Isolation button')
    idle()
    geometry = next(o for o in app.collection.get_list() if o.kind == 'geometry')
    geometry_name = geometry.options['name']
    select(geometry)
    check(type(geometry.ui).__name__ == 'GeometryObjectUI' and geometry.tools,
          'Original Geometry properties and tool table')
    geometry.ui.geo_tools_table.selectAll()
    geometry.ui.geo_tools_table.cellWidget(0, 4).setCurrentText('C1')
    check(geometry.ui.cutz_entry.isEnabled(), 'Original tool type enables Cut Z')
    set_number(geometry.ui.cutz_entry, -0.1)
    set_number(geometry.ui.cncfeedrate_entry, 135)
    app.ui.notebook.setCurrentWidget(app.ui.properties_tab)
    screenshot('FlatCAM_Original_Geometry_In_FreeCAD.png')
    geometry.ui.generate_cnc_button.click()
    wait(lambda: any(o.kind == 'cncjob' for o in app.collection.get_list()), 'Original Generate CNC button')
    idle()
    cnc = next(o for o in app.collection.get_list() if o.kind == 'cncjob')
    cnc_name = cnc.options['name']
    select(cnc)
    milling_file = output / 'isolation_example.nc'
    cnc.export_gcode(filename=str(milling_file))
    milling = milling_file.read_text()
    check('G21' in milling and 'Z-0.1000' in milling and 'F135.00' in milling,
          'Original preprocessor exported requested units, depth and feed rate')
    check(bool(cnc.cnc_tools) and any(t['gcode_parsed'] for t in cnc.cnc_tools.values()),
          'Original CNC preview has parsed toolpaths')
    screenshot('FlatCAM_Original_CNC_In_FreeCAD.png')

    app.f_handlers.open_excellon(str(fixtures / 'excellon_files/case1.drl'), outname='board_drills')
    wait(lambda: app.collection.get_by_name('board_drills') is not None, 'Original Excellon import')
    idle()
    excellon = app.collection.get_by_name('board_drills')
    select(excellon)
    excellon.ui.drill_button.click()
    qapp.processEvents()
    drilling = app.drilling_tool
    drilling.t_ui.tools_table.clearSelection()
    drilling.t_ui.tools_table.selectRow(0)
    drilling.t_ui.toolchange_cb.set_value(False)
    set_number(drilling.t_ui.cutz_entry, -1.6)
    drilling.t_ui.tools_table.selectRow(0)
    print('DRILL INPUT:', drilling.t_ui.object_combo.currentText(),
          [(item.row(), item.column(), item.text()) for item in drilling.t_ui.tools_table.selectedItems()],flush=True)
    jobs_before = {o.options['name'] for o in app.collection.get_list() if o.kind == 'cncjob'}
    drilling.t_ui.generate_cnc_button.click()
    wait(lambda: any(o.kind == 'cncjob' and o.options['name'] not in jobs_before
                     for o in app.collection.get_list()), 'Original drilling Generate CNC button')
    idle()
    drill_job = next(o for o in app.collection.get_list()
                     if o.kind == 'cncjob' and o.options['name'] not in jobs_before)
    drill_file = output / 'drill_example.nc'
    drill_job.export_gcode(filename=str(drill_file))
    check('Z-1.6000' in drill_file.read_text(), 'Original drilling preprocessor exported requested depth')

    project = output / 'Original_Workflow_Example.FlatPrj'
    app.f_handlers.save_project(str(project))
    wait(lambda: project.exists() and project.stat().st_size > 0, 'Original project serializer saved .FlatPrj')
    expected = [(o.kind, o.options['name']) for o in app.collection.get_list()]
    original_tool_gcode = {key: data['gcode'] for key, data in cnc.cnc_tools.items()}
    app.collection.delete_all()
    app.should_we_save = False
    app.f_handlers.open_project(str(project))
    wait(lambda: len(app.collection.get_list()) == len(expected), 'Original project reopened')
    idle()
    check([(o.kind, o.options['name']) for o in app.collection.get_list()] == expected,
          'All original object types and names survived project round trip')
    reopened_cnc = app.collection.get_by_name(cnc_name)
    check({int(key): data['gcode'] for key, data in reopened_cnc.cnc_tools.items()} == original_tool_gcode,
          'Per-tool G-code survived project round trip byte for byte')

    class WorkflowHostWitness(FreeCADGui.Workbench):
        MenuText = 'Native test workbench'
        def Initialize(self):
            pass
        def GetClassName(self):
            return 'Gui::PythonWorkbench'

    FreeCADGui.addWorkbench(WorkflowHostWitness())
    FreeCADGui.activateWorkbench('WorkflowHostWitness')
    qapp.processEvents()
    check(not runtime._host.window.isVisible(), 'Switching FreeCAD workbenches hides original workspace')
    FreeCADGui.activateWorkbench('FlatCAMOriginalWorkbench')
    qapp.processEvents()
    check(runtime.session() is app and len(app.collection.get_list()) == len(expected),
          'Returning restores the same original session and objects')
    select(app.collection.get_by_name(geometry_name))
    app.ui.notebook.setCurrentWidget(app.ui.properties_tab)
    report['objects'] = expected
    report['milling_gcode_lines'] = len(milling.splitlines())
    report['drilling_gcode_lines'] = len(drill_file.read_text().splitlines())
    report['status'] = 'passed'
except BaseException as error:
    report['status'] = 'failed'
    report['failure'] = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
    traceback.print_exc()
finally:
    runtime.shutdown()
    (output / 'native_workflow_validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print('WORKFLOW RESULT:', report['status'], flush=True)
    configuration.cleanup()

raise SystemExit(0 if report['status'] == 'passed' and not errors else 1)
