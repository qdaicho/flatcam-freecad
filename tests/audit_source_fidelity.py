#!/usr/bin/env python3
"""Compare the bundled source with the pinned git tree using a narrow AST audit.

This checks source preservation, not runtime feature parity. It never imports
FlatCAM or calls the preparation script's transformation functions.
"""
import argparse
import ast
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
REF = "ebf5cb9e3094362c4b0774a54cf119559c02211d"
EXPECTED_CHANGES = {
    "camlib.py": {"CNCjob.CreateDistanceCallback.Distance": "Convert the stored distance to int at OR-Tools' integer-cost callback boundary; distance-matrix calculations are unchanged. This is an explicit source exception, not normalized mathematical identity."},
    "appEditors/AppGeoEditor.py": {"AppGeoEditor.build_ui": "Clear tree children with takeChildren instead of passing the invisible root to removeChild, preserving PySide ownership."},
    "appEditors/AppGerberEditor.py": {"SelectEditorGrb.__init__": "Explicitly initialize QObject and DrawTool with the compatible base order; selection behavior is unchanged."},
    "appGUI/MainGUI.py": {"MainGUI.on_fullscreen": "Delegate fullscreen to the embedded workspace."},
    "appGUI/PlotCanvasLegacy.py": {
        "PlotCanvasLegacy.on_toggle_axis": "Use the current Matplotlib artist-removal API.",
        "PlotCanvasLegacy.Thud.remove_artist": "Use the current Matplotlib artist-removal API.",
        "PlotCanvasLegacy.draw_workspace": "Use the Legacy canvas app reference for the workspace label.",
        "PlotCanvasLegacy.delete_workspace": "Remove the artist and clear the label through the Legacy canvas app reference.",
        "PlotCanvasLegacy.connect": "Dispatch PySide QObject signal connections without replacing the canvas API.",
        "ShapeCollectionLegacy.redraw": "Remove the original patches through the current Matplotlib API."},
    "appGUI/VisPyPatches.py": {"apply_patches": "Skip the obsolete private dictionary when VisPy provides the same marker."},
    "appPreProcessor.py": {"load_preprocessors": "Resolve bundled paths and load user preprocessors with module-local legacy imports."},
    "appTranslation.py": {"apply_language": "Keep translation binding local instead of changing Python builtins.",
                           "restart_program": "Delegate restart-required preference handling to the host."},
    "app_Main.py": {"App.__init__": "Share the host event loop, paths, window lifetime and worker pool; preserve canvas setup.",
                    "App.on_startup_args": "Prevent a FlatCAM Quit argument from terminating FreeCAD.",
                    "App.clear_pool": "Recreate the host-owned worker pool.",
                    "MenuFileHandlers.on_filerunscript": "Report script errors without terminating FreeCAD."},
    "tclCommands/__init__.py": {"register_all_commands": "Discover the complete namespaced Tcl command package."},
}
EXPECTED_CLASS_CHANGES = {
    "appEditors/AppGerberEditor.py": {"SelectEditorGrb": "Bases change from (QtCore.QObject, DrawTool) to (DrawTool, QtCore.QObject) for explicit initialization under both PySide2 and PySide6."}
}
GROUPS = {"cam_library": ("camlib.py",), "parsers": ("appParsers/",),
          "tools": ("appTools/",), "objects": ("appObjects/",),
          "editors": ("appEditors/",), "preprocessors": ("preprocessors/",),
          "tcl_commands": ("tclCommands/",), "bundled_polygon_rendering": ("descartes/",)}


def dump(node):
    return ast.dump(node, include_attributes=False)


def expression(text):
    return ast.parse(text, mode="eval").body


TRANSLATION_BINDING = dump(ast.parse(
    "if '_' not in builtins.__dict__:\n    _ = gettext.gettext").body[0])


class CompatibilityOnly(ast.NodeTransformer):
    """Canonicalize enumerated binding/integration spellings, never CAM math."""
    def __init__(self, relative):
        self.relative = relative

    @staticmethod
    def module(name):
        if name.startswith("flatcam_upstream."):
            return name[len("flatcam_upstream."):]
        if name.startswith("flatcam_host.qt"):
            return "PyQt5" + name[len("flatcam_host.qt"):]
        if name == "matplotlib.backends.backend_qtagg":
            return "matplotlib.backends.backend_qt5agg"
        return name

    def visit_Import(self, node):
        return [ast.Import(names=[ast.alias(name=self.module(a.name), asname=a.asname)])
                for a in node.names]

    def visit_ImportFrom(self, node):
        aliases = [(alias.name, alias.asname) for alias in node.names]
        if node.module == "flatcam_host.paths" and aliases == [("resource", "_fc_resource")]:
            return None
        if node.module == "flatcam_upstream" and all(alias.asname is None for alias in node.names):
            return None  # Root binding added for a namespaced import.
        node.module = self.module(node.module or "")
        if node.module == "appTranslation" and [(a.name, a.asname) for a in node.names] == [("translate", "_")]:
            return None
        if node.module == "numpy":
            for alias in node.names:
                if (alias.name, alias.asname) == ("inf", "Inf"):
                    alias.name, alias.asname = "Inf", None
        return node

    def visit_If(self, node):
        if dump(node) == TRANSLATION_BINDING:
            return None
        node = self.generic_visit(node)
        if self.relative == "appGUI/GUIElements.py" and dump(node.test) == dump(expression("self.cb.checkState()")):
            node.test = expression("self.cb.checkState() != QtCore.Qt.Unchecked")
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, str) and node.value.startswith(("assets/", "./assets/")):
            node.value = node.value.lstrip("./")
        return node

    def visit_Attribute(self, node):
        node = self.generic_visit(node)
        if isinstance(node.value, ast.Name) and node.value.id in ("np", "numpy") and node.attr in ("Inf", "NaN"):
            node.attr = {"Inf": "inf", "NaN": "nan"}[node.attr]
        if self.relative in ("appEditors/AppGeoEditor.py", "appObjects/FlatCAMDocument.py") and node.attr == "setTabStopWidth":
            node.attr = "setTabStopDistance"
        if self.relative == "appObjects/FlatCAMDocument.py" and dump(node) == dump(expression("Qt.mightBeRichText")):
            return expression("QtGui.Qt.mightBeRichText")
        if self.relative == "app_Main.py" and dump(node) == dump(expression("QtGui.QPalette.Background")):
            return expression("QtGui.QPalette.Window")
        if self.relative == "appEditors/AppTextEditor.py" and dump(node) == dump(expression("self.code_editor.print")):
            return expression("self.code_editor.print_")
        if self.relative == "appGUI/GUIElements.py" and dump(node) == dump(expression("self.fontMetrics().width")):
            return expression("self.fontMetrics().horizontalAdvance")
        return node

    def visit_Subscript(self, node):
        node = self.generic_visit(node)
        replacements = {"appEditors/AppGerberEditor.py": ("currentIndexChanged", "currentTextChanged"),
                        "appGUI/preferences/general/GeneralGUIPrefGroupUI.py": ("activated", "textActivated")}
        old, new = replacements.get(self.relative, (None, None))
        if isinstance(node.value, ast.Attribute) and node.value.attr == old and isinstance(node.slice, ast.Name) and node.slice.id == "str":
            node.value.attr = new
            return node.value
        return node

    def visit_Call(self, node):
        node = self.generic_visit(node)
        if (isinstance(node.func, ast.Name) and node.func.id == "_fc_resource" and len(node.args) == 1
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
                and node.args[0].value.startswith("assets/")):
            return node.args[0]
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
        if name == "QSettings" and len(node.args) == 2:
            values = [getattr(arg, "value", None) for arg in node.args]
            if values in (["Open Source", "FlatCAM"], ["FreeCAD", "FlatCAMOriginal"]):
                node.args = [ast.Constant("Open Source"), ast.Constant("FlatCAM")]
        if self.relative in ("appObjects/FlatCAMExcellon.py", "appEditors/AppExcEditor.py") and dump(node) == dump(expression("font.setWeight(75)")):
            return expression("font.setWeight(QtGui.QFont.Bold)")
        if self.relative == "appGUI/GUIElements.py" and dump(node) == dump(expression("int(self.model().flags(index))")):
            return node.args[0]
        return node

    def visit_Assign(self, node):
        node = self.generic_visit(node)
        if self.relative in ("appTools/ToolNCC.py", "appTools/ToolPaint.py") and dump(node) == dump(ast.parse("self.connect_paths = None").body[0]):
            node.targets[0].attr = "connect"  # Unused field; avoid shadowing QObject.connect.
        return node

    def visit_Try(self, node):
        node = self.generic_visit(node)
        if any(isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "disconnect"
               for statement in node.body for call in ast.walk(statement)):
            for handler in node.handlers:
                if isinstance(handler.type, ast.Tuple) and any(isinstance(t, ast.Name) and t.id == "TypeError" for t in handler.type.elts):
                    handler.type.elts = [t for t in handler.type.elts if not (isinstance(t, ast.Name) and t.id == "RuntimeError")]
                    if len(handler.type.elts) == 1:
                        handler.type = handler.type.elts[0]
        return node


def definitions(tree, classes=False, bases_only=False):
    result = defaultdict(list)
    def walk(node, prefix=()):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix += (node.name,)
            if isinstance(node, ast.ClassDef) == classes:
                value = dump(ast.Tuple(elts=node.bases, ctx=ast.Load())) if bases_only else dump(node)
                result[".".join(prefix)].append(value)
        for child in ast.iter_child_nodes(node):
            walk(child, prefix)
    walk(tree)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "tests/source_fidelity.json")
    args = parser.parse_args()
    data = subprocess.check_output(["git", "-C", str(args.repository), "archive", REF])
    records, missing, non_python_changes, definitions_lost, definitions_added = [], [], [], [], []
    classes_lost, classes_added = [], []
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        files = [item for item in archive.getmembers() if item.isfile()]
        for member in files:
            original = archive.extractfile(member).read()
            path = ROOT / "flatcam_upstream" / member.name
            if not path.is_file():
                missing.append(member.name)
                continue
            adapted = path.read_bytes()
            if not member.name.endswith(".py"):
                if original != adapted:
                    non_python_changes.append(member.name)
                continue
            pristine = ast.parse(original.decode("utf-8-sig"))
            bundled = ast.parse(adapted.decode("utf-8-sig"))
            old_raw, new_raw = definitions(pristine), definitions(bundled)
            old_classes, new_classes = definitions(pristine, classes=True), definitions(bundled, classes=True)
            old = CompatibilityOnly(member.name).visit(pristine)
            new = CompatibilityOnly(member.name).visit(bundled)
            old_defs, new_defs = definitions(old), definitions(new)
            old_bases, new_bases = definitions(old, classes=True, bases_only=True), definitions(new, classes=True, bases_only=True)
            for before, after, lost, added in ((old_raw, new_raw, definitions_lost, definitions_added),
                                               (old_classes, new_classes, classes_lost, classes_added)):
                for name in before.keys() | after.keys():
                    difference = len(before.get(name, [])) - len(after.get(name, []))
                    lost.extend([member.name + ":" + name] * max(difference, 0))
                    added.extend([member.name + ":" + name] * max(-difference, 0))
            records.append({"path": member.name,
                            "classes": sum(isinstance(n, ast.ClassDef) for n in ast.walk(pristine)),
                            "functions_original": sum(map(len, old_raw.values())),
                            "functions_bundled": sum(map(len, new_raw.values())),
                            "functions_raw_ast_identical": sum(len(values) for name, values in old_raw.items() if new_raw.get(name) == values),
                            "functions_identical_after_compatibility_normalization": sum(len(values) for name, values in old_defs.items() if new_defs.get(name) == values),
                            "normalized_module_identical": dump(old) == dump(new),
                            "remaining_changed_functions": [name for name in old_defs if old_defs[name] != new_defs.get(name)],
                            "changed_class_bases": [name for name in old_bases if old_bases[name] != new_bases.get(name)],
                            "bundled_sha256": hashlib.sha256(adapted).hexdigest()})
    groups = {}
    for name, prefixes in GROUPS.items():
        selected = [item for item in records if item["path"].startswith(prefixes)]
        groups[name] = {"modules": len(selected),
                        "classes": sum(item["classes"] for item in selected),
                        "functions_original": sum(item["functions_original"] for item in selected),
                        "functions_bundled": sum(item["functions_bundled"] for item in selected),
                        "functions_raw_ast_identical": sum(item["functions_raw_ast_identical"] for item in selected),
                        "functions_identical_after_compatibility_normalization": sum(item["functions_identical_after_compatibility_normalization"] for item in selected),
                        "all_modules_identical_after_normalization": all(item["normalized_module_identical"] for item in selected)}
    unexpected = []
    for item in records:
        if not item["normalized_module_identical"] and item["path"] not in EXPECTED_CHANGES:
            unexpected.append(item["path"] + ": module differs after normalization")
        unexpected.extend(item["path"] + ":" + name for name in item["remaining_changed_functions"]
                          if name not in EXPECTED_CHANGES.get(item["path"], {}))
        unexpected.extend(item["path"] + ": class bases " + name for name in item["changed_class_bases"]
                          if name not in EXPECTED_CLASS_CHANGES.get(item["path"], {}))
    original_names = {member.name for member in files}
    extra_source = sorted(path.relative_to(ROOT / "flatcam_upstream").as_posix()
                          for path in (ROOT / "flatcam_upstream").rglob("*.py")
                          if path.relative_to(ROOT / "flatcam_upstream").as_posix() not in original_names)
    unexpected.extend("Additional source: " + name for name in extra_source if name != "__init__.py")
    failed = any((missing, non_python_changes, definitions_lost, definitions_added, classes_lost, classes_added, unexpected))
    report = {"status": "failed" if failed else "passed",
              "upstream_commit": REF, "original_files": len(files), "python_files": len(records),
              "unchanged_non_python_files": len(files) - len(records) - len(missing) - len(non_python_changes),
              "functions_original": sum(item["functions_original"] for item in records),
              "functions_bundled": sum(item["functions_bundled"] for item in records),
              "functions_raw_ast_identical": sum(item["functions_raw_ast_identical"] for item in records),
              "functions_identical_after_compatibility_normalization": sum(item["functions_identical_after_compatibility_normalization"] for item in records),
              "missing_files": missing, "changed_non_python_files": non_python_changes,
              "removed_function_names": definitions_lost, "added_function_names": definitions_added,
              "removed_class_names": classes_lost, "added_class_names": classes_added,
              "additional_source_files": extra_source, "unexpected_changes": unexpected,
              "normalization": ["Import namespaces and resource locators", "Local translation binding", "Isolated QSettings namespace", "NumPy Inf/NaN aliases", "PySide signal disconnection exception type", "Enumerated equivalent Qt API calls", "Two unused fields renamed to avoid QObject.connect shadowing"],
              "scope": "AST/source preservation only. This does not assert runtime feature parity or toolpath equivalence across different dependency versions.",
              "groups": groups, "explicit_function_changes": EXPECTED_CHANGES,
              "explicit_class_base_changes": EXPECTED_CLASS_CHANGES,
              "modules": records}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print("Original files:", len(files), "Python modules:", len(records), "Missing:", len(missing))
    print("Definitions removed/added:", len(definitions_lost), len(definitions_added))
    for item in records:
        if not item["normalized_module_identical"]:
            print("Remaining changes:", item["path"], ", ".join(item["remaining_changed_functions"]))
    print("Audit result:", report["status"])
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
