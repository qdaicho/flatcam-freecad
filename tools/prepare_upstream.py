#!/usr/bin/env python3
"""Reproducible compatibility-only port of the complete, pinned FlatCAM Beta tree.

No feature whitelist, replacement panels, or replacement machining engine.
Every adjustment is emitted in UPSTREAM_CHANGES.patch and provenance.json.
"""
import argparse
import ast
import difflib
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

REF = 'ebf5cb9e3094362c4b0774a54cf119559c02211d'
ROOT = Path(__file__).resolve().parents[1]


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Expected one patch anchor: ' + repr(before[:95]))
    return text.replace(before, after, 1)


def rewrite_imports(text, local_roots):
    """Edit import spans only; preserve upstream formatting and function bodies."""
    tree = ast.parse(text)
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    edits = []
    needs_resources = False
    for node in ast.walk(tree):
        replacement = None
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            module = node.module
            if module == 'PyQt5' or module.startswith('PyQt5.'):
                module = 'flatcam_host.qt' + module[len('PyQt5'):]
            elif module.split('.')[0] in local_roots:
                module = 'flatcam_upstream.' + module
            elif module == 'matplotlib.backends.backend_qt5agg':
                module = 'matplotlib.backends.backend_qtagg'
            if module != node.module:
                original = ast.get_source_segment(text, node)
                replacement = original.replace('from ' + node.module, 'from ' + module, 1)
        elif isinstance(node, ast.Import):
            imported = []
            changed = False
            for alias in node.names:
                name = alias.name
                if name.split('.')[0] in local_roots:
                    changed = True
                    imported.append('import flatcam_upstream.' + name + (' as ' + alias.asname if alias.asname else ''))
                    if not alias.asname:
                        imported.append('from flatcam_upstream import ' + name.split('.')[0])
                else:
                    imported.append('import ' + name + (' as ' + alias.asname if alias.asname else ''))
            if changed:
                replacement = ('\n' + ' ' * node.col_offset).join(imported)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith(('assets/', './assets/')):
            needs_resources = True
            replacement = '_fc_resource(' + repr(node.value.lstrip('./')) + ')'
        if replacement is not None:
            # All import/resource spans in the reference use ASCII columns.
            a = offsets[node.lineno - 1] + node.col_offset
            b = offsets[node.end_lineno - 1] + node.end_col_offset
            edits.append((a, b, replacement))
    for a, b, replacement in sorted(edits, reverse=True):
        text = text[:a] + replacement + text[b:]
    if needs_resources:
        # Reference has no future imports in files with resource literals.
        text = 'from flatcam_host.paths import resource as _fc_resource\n' + text
    return text


def adapt_qt_disconnects(text):
    """PySide reports an unconnected signal as RuntimeError, PyQt as TypeError.

    Extend only existing guards around disconnect calls, leaving every other
    exception handler and the original source formatting intact.
    """
    tree = ast.parse(text)
    offsets = [0]
    for line in text.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    edits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        if not any(isinstance(call, ast.Call) and
                   isinstance(call.func, ast.Attribute) and
                   call.func.attr == 'disconnect'
                   for statement in node.body for call in ast.walk(statement)):
            continue
        for handler in node.handlers:
            types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
            names = {item.id for item in types if isinstance(item, ast.Name)}
            if 'TypeError' not in names or 'RuntimeError' in names:
                continue
            item = next(item for item in types
                        if isinstance(item, ast.Name) and item.id == 'TypeError')
            replacement = 'TypeError, RuntimeError'
            if not isinstance(handler.type, ast.Tuple):
                replacement = '(' + replacement + ')'
            start = offsets[item.lineno - 1] + item.col_offset
            end = offsets[item.end_lineno - 1] + item.end_col_offset
            edits.append((start, end, replacement))
    for start, end, replacement in sorted(edits, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text


def adapt_qt6_apis(text, relative):
    """Equivalent Qt 5.15/6 API spellings, without shared Qt monkeypatches."""
    if relative == 'appObjects/FlatCAMDocument.py':
        text = text.replace('Qt.mightBeRichText(', 'QtGui.Qt.mightBeRichText(')
    if relative in ('appEditors/AppGeoEditor.py', 'appObjects/FlatCAMDocument.py'):
        text = text.replace('.setTabStopWidth(', '.setTabStopDistance(')
    if relative in ('appObjects/FlatCAMExcellon.py', 'appEditors/AppExcEditor.py'):
        text = text.replace('font.setWeight(75)', 'font.setWeight(QtGui.QFont.Bold)')
    if relative == 'app_Main.py':
        text = replace_once(text, '\n    from win32comext.shell import shell, shellcon\n', '\n')
        text = text.replace('QtGui.QPalette.Background', 'QtGui.QPalette.Window')
    if relative == 'appEditors/AppTextEditor.py':
        text = text.replace('dialog.paintRequested.connect(self.code_editor.print)',
                            'dialog.paintRequested.connect(self.code_editor.print_)')
    if relative == 'appGUI/GUIElements.py':
        text = text.replace('int(self.model().flags(index))', 'self.model().flags(index)')
        text = text.replace('if self.cb.checkState():',
                            'if self.cb.checkState() != QtCore.Qt.Unchecked:')
    return text


def adapt(relative, text, local_roots):
    text = rewrite_imports(text, local_roots)
    # Exact equivalent numeric constants removed by NumPy 2.
    text = re.sub(r'\b(np|numpy)\.Inf\b', r'\1.inf', text)
    text = re.sub(r'\b(np|numpy)\.NaN\b', r'\1.nan', text)
    text = text.replace('from numpy import Inf', 'from numpy import inf as Inf')
    if relative == 'appTools/ToolDblSided.py':
        # Alignment drills use the selected Box reference's model category.
        text = replace_once(text,
                            'selection_index = self.ui.box_combo.currentIndex()\n'
                            '            model_index = self.app.collection.index(selection_index, 0, self.ui.object_combo.rootModelIndex())',
                            'selection_index = self.ui.box_combo.currentIndex()\n'
                            '            model_index = self.app.collection.index(selection_index, 0, self.ui.box_combo.rootModelIndex())')
    if relative == 'camlib.py':
        # OR-Tools' routing callback requires int64 costs; retain the original
        # unscaled integer conversion shown in the prior callback above it.
        text = replace_once(text, '            return self.matrix[from_node][to_node]',
                            '            return int(self.matrix[from_node][to_node])')
    text = text.replace('QSettings("Open Source", "FlatCAM")', 'QSettings("FreeCAD", "FlatCAMOriginal")')
    text = text.replace("QSettings('Open Source', 'FlatCAM')", "QSettings('FreeCAD', 'FlatCAMOriginal')")
    # Do not install a translation function into FreeCAD's Python builtins.
    text = text.replace("if '_' not in builtins.__dict__:\n    _ = gettext.gettext", 'from flatcam_upstream.appTranslation import translate as _')
    if relative == 'appTranslation.py':
        text = text.replace('current_lang.install()', 'globals()["translate"] = globals()["_"] = current_lang.gettext')
        text = text.replace('translations = {}', '_ = translate = gettext.gettext\ntranslations = {}', 1)
        text = replace_once(text, 'def restart_program(app, ask=None):', 'def restart_program(app, ask=None):\n    if getattr(app, "host", None) is not None:\n        return app.host.request_restart()')
    if relative == 'app_Main.py':
        text = replace_once(text, 'getopt.getopt(sys.argv[1:],', 'getopt.getopt([],')
        text = replace_once(text, 'def __init__(self, qapp, user_defaults=True):', 'def __init__(self, qapp, user_defaults=True, host=None):')
        text = replace_once(text, '        self.qapp = qapp\n', '        self.qapp = qapp\n        self.host = host\n')
        text = replace_once(text, "        if sys.platform == 'win32' or sys.platform == 'linux':", "        if host is None and (sys.platform == 'win32' or sys.platform == 'linux'):")
        # Host owns its data directory; avoid Windows standalone portability bootstrap.
        text = replace_once(text, "        if sys.platform == 'win32':\n            if platform.architecture()", "        if host is not None:\n            self.data_path = host.data_path\n            self.os = 'windows' if sys.platform == 'win32' else 'unix'\n        elif sys.platform == 'win32':\n            if platform.architecture()")
        text = replace_once(text, "        elif sys.platform == 'win32':\n            if platform.architecture()",
                            "        elif sys.platform == 'win32':\n            from win32comext.shell import shell, shellcon\n            if platform.architecture()")
        text = replace_once(text, '        os.chdir(self.app_home)', '        if host is None:\n            os.chdir(self.app_home)')
        text = text.replace('self.pool = Pool()', 'self.pool = self.host.make_pool() if self.host is not None else Pool()')
        text = replace_once(text, '        self.defaults = FlatCAMDefaults(beta=self.beta, version=self.version)', '        self.defaults = FlatCAMDefaults(beta=self.beta, version=self.version)\n        if host is not None:\n            self.defaults["global_graphic_engine"] = host.graphic_engine')
        text = replace_once(text, "        self.current_units = self.defaults['units']", "        if host is not None:\n            self.defaults['global_systray_icon'] = False\n            self.defaults['global_version_check'] = False\n            self.defaults['global_send_stats'] = False\n\n        self.current_units = self.defaults['units']")
        text = replace_once(text, '        if show_splash and self.cmd_line_headless != 1:', '        if host is None and show_splash and self.cmd_line_headless != 1:')
        text = replace_once(text, '        # if the app is not started as headless, show it\n        if self.cmd_line_headless != 1:', '        # FreeCAD owns the embedded window; standalone retains its launch behavior.\n        if host is None and self.cmd_line_headless != 1:')
        text = replace_once(text, '        else:\n            log.warning("*******************  RUNNING HEADLESS  *******************")', '        elif host is None:\n            log.warning("*******************  RUNNING HEADLESS  *******************")')
        text = replace_once(text, '        if App.args:', '        if host is None and App.args:')
        text = replace_once(text, '                self.log.debug("App.on_startup_args() --> Quit event.")\n                sys.exit()', '                self.log.debug("App.on_startup_args() --> Quit event.")\n                if self.host is not None:\n                    self.quit_application()\n                    return\n                sys.exit()')
        text = replace_once(text, '                self.app.debug("App.on_filerunscript() -> %s" % str(e))\n                sys.exit(2)', '                self.app.log.debug("App.on_filerunscript() -> %s" % str(e))\n                if self.app.host is not None:\n                    self.inform.emit("[ERROR] " + str(e))\n                    return\n                sys.exit(2)')
        text = replace_once(text, '        # setup the PlotCanvas\n        self.on_plotcanvas_setup()', '        # Preserve the original launcher\'s VisPy setup when that canvas is selected.\n        if host is not None and not self.is_legacy:\n            from flatcam_upstream.appGUI.VisPyPatches import apply_patches\n            apply_patches()\n\n        # setup the PlotCanvas\n        self.on_plotcanvas_setup()')
        # Preprocessor screen paths and Qt binding remain host-scoped.
    if relative == 'appGUI/MainGUI.py':
        text, count = re.subn(r'(    def on_fullscreen\([^\n]+\):)', r'\1\n        if getattr(self.app, "host", None) is not None:\n            return self.app.host.toggle_fullscreen(disable=disable)', text, count=1)
        if count != 1:
            raise ValueError('Missing fullscreen host hook')
    if relative == 'appGUI/PlotCanvasLegacy.py':
        text = text.replace('from matplotlib import use as mpl_use\nmpl_use("Qt5Agg")', '# The host-selected Qt binding is used by backend_qtagg; do not change a global backend.')
        text = replace_once(text, '    def connect(self, event_name, callback):', '    def connect(self, event_name, callback, *qt_args):\n        if qt_args:\n            return QtCore.QObject.connect(event_name, callback, *qt_args)')
        text = text.replace("self.fcapp.ui.wplace_label", "self.app.ui.wplace_label")
        # Matplotlib 3.7+ exposes read-only ArtistLists; remove the same artists.
        text = text.replace('self.axes.lines.remove(self.h_line)', 'self.h_line.remove()')
        text = text.replace('self.axes.lines.remove(self.v_line)', 'self.v_line.remove()')
        text = text.replace('self.p.axes.artists.remove(self.hud_holder)', 'self.hud_holder.remove()')
        text = text.replace('self.axes.lines.remove(self.workspace_line)', 'self.workspace_line.remove()')
        text = replace_once(text, '\n        self.axes.patches.clear()', '\n        for patch in tuple(self.axes.patches):\n            patch.remove()')
    if relative == 'appGUI/VisPyPatches.py':
        text = replace_once(text, "    markers._marker_dict['++'] = cross_lines\n    markers.marker_types = tuple(sorted(list(markers._marker_dict.copy().keys())))", "    # Current VisPy includes this exact shader as its built-in '++' marker.\n    if hasattr(markers, '_marker_dict'):\n        markers._marker_dict['++'] = cross_lines\n        markers.marker_types = tuple(sorted(list(markers._marker_dict.copy().keys())))")
    if relative in ('appTools/ToolNCC.py', 'appTools/ToolPaint.py'):
        # Do not shadow QObject.connect, used internally by PySide signal wiring.
        text = text.replace('self.connect = None', 'self.connect_paths = None')
    text = adapt_qt_disconnects(text)
    if relative == 'appGUI/GUIElements.py':
        text = text.replace('self.fontMetrics().width(', 'self.fontMetrics().horizontalAdvance(')
    if relative == 'appEditors/AppGerberEditor.py':
        text = text.replace('.currentIndexChanged[str]', '.currentTextChanged')
        text = replace_once(text, 'class SelectEditorGrb(QtCore.QObject, DrawTool):',
                            'class SelectEditorGrb(DrawTool, QtCore.QObject):')
        text = replace_once(text, '        super().__init__(draw_app=draw_app)',
                            '        QtCore.QObject.__init__(self)\n        DrawTool.__init__(self, draw_app)')
    if relative == 'appEditors/AppGeoEditor.py':
        text = replace_once(text,
            '        iterator = QtWidgets.QTreeWidgetItemIterator(self.geo_parent)\n'
            '        to_delete = []\n'
            '        while iterator.value():\n'
            '            item = iterator.value()\n'
            '            to_delete.append(item)\n'
            '            iterator += 1\n'
            '        for it in to_delete:\n'
            '            self.geo_parent.removeChild(it)',
            '        # Keep the invisible root owned by Qt when refreshing its children.\n'
            '        self.geo_parent.takeChildren()')
    if relative == 'appGUI/preferences/general/GeneralGUIPrefGroupUI.py':
        text = text.replace('.activated[str]', '.textActivated')
    if relative == 'tclCommands/__init__.py':
        text = replace_once(text, 'import pkgutil\n', 'import pkgutil\nimport importlib\n')
        text = replace_once(text, '    module = loader.find_module(name).load_module(name)', '    module = importlib.import_module(__name__ + "." + name)')
        text = text.replace("k.startswith('tclCommands.TclCommand')", "k.startswith(__name__ + '.TclCommand')")
        text = text.replace("key != 'tclCommands.TclCommand'", "key != __name__ + '.TclCommand'")
        text = text.replace("class_name = key.split('.')[1]", "class_name = key.rsplit('.', 1)[1]")
    if relative in ('tclCommands/TclCommandOpenDXF.py', 'tclCommands/TclCommandOpenSVG.py',
                    'tclCommands/TclCommandPanelize.py', 'tclCommands/TclCommandImportSvg.py'):
        text = 'from flatcam_upstream.appTranslation import translate as _\n' + text
    if relative == 'appPreProcessor.py':
        text = replace_once(text, 'from importlib.machinery import SourceFileLoader', 'from flatcam_host.preprocessors import load as _load_preprocessor')
        text = replace_once(text, "SourceFileLoader('FlatCAMPostProcessor', file).load_module()", '_load_preprocessor(file)')
        text = text.replace("os.path.join('preprocessors', '*.py')", "os.path.join(app.app_home, 'preprocessors', '*.py')")
        text = text.replace('os.path.join("preprocessors", "*.py")', 'os.path.join(app.app_home, "preprocessors", "*.py")')
    return adapt_qt6_apis(text, relative)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repository', type=Path, help='Supplied original git checkout containing the pinned Beta commit')
    args = parser.parse_args()
    data = subprocess.check_output(['git', '-C', str(args.repository.resolve()), 'archive', REF])
    with tempfile.TemporaryDirectory(prefix='flatcam-original-') as directory:
        source = Path(directory)
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(source, filter='data')
        local_roots = {p.stem for p in source.glob('*.py')} | {p.name for p in source.iterdir() if p.is_dir() and any(p.rglob('*.py'))}
        changes = []
        manifest = []
        for p in sorted(source.rglob('*')):
            if not p.is_file():
                continue
            relative = p.relative_to(source).as_posix()
            original = p.read_bytes()
            adapted = original
            if relative.endswith('.py'):
                text = original.decode('utf-8-sig')
                updated = adapt(relative, text, local_roots)
                adapted = updated.encode('utf-8')
                if updated != text:
                    changes.extend(difflib.unified_diff(text.splitlines(True), updated.splitlines(True), fromfile='original/'+relative, tofile='flatcam_upstream/'+relative))
            target = ROOT/'flatcam_upstream'/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(adapted)
            manifest.append({'path': relative, 'upstream_sha256': hashlib.sha256(original).hexdigest(), 'adapted_sha256': hashlib.sha256(adapted).hexdigest(), 'changed': original != adapted})
        (ROOT/'flatcam_upstream/__init__.py').write_text('"""Complete FlatCAM Beta source, namespaced for FreeCAD. See provenance.json."""\n')
        (ROOT/'UPSTREAM_CHANGES.patch').write_text(''.join(changes))
        (ROOT/'provenance.json').write_text(json.dumps({'upstream_commit': REF, 'repository': 'https://bitbucket.org/jpcgt/flatcam', 'files': manifest}, indent=2)+'\n')
        (ROOT/'LICENSE').write_bytes((source/'LICENSE').read_bytes())
        print('Original files:', len(manifest), 'Changed for compatibility:', sum(i['changed'] for i in manifest))

if __name__ == '__main__':
    main()
