"""Load unchanged user preprocessors without exporting FlatCAM module aliases."""
import builtins
import hashlib
from importlib import import_module, util
from pathlib import Path
import sys


_upstream = Path(__file__).resolve().parents[1] / "flatcam_upstream"
_roots = {path.stem for path in _upstream.glob("*.py")} | {
    path.name for path in _upstream.iterdir()
    if path.is_dir() and any(path.rglob("*.py"))
}


def _original_import(name, globals=None, locals=None, fromlist=(), level=0):
    root = name.split(".", 1)[0]
    if level == 0 and (root in _roots or root == "PyQt5"):
        prefix = "flatcam_host.qt" if root == "PyQt5" else "flatcam_upstream." + root
        qualified = prefix + name[len(root):]
        if fromlist:
            return builtins.__import__(qualified, globals, locals, fromlist, 0)
        import_module(qualified)
        return import_module(prefix)
    return builtins.__import__(name, globals, locals, fromlist, level)


def load(path):
    """Execute one original preprocessor; its metaclass keeps registration intact.

    The import mapping belongs only to this module's builtins, including imports
    made later by its methods. This is compatibility scoping, not a sandbox.
    """
    path = Path(path).resolve()
    name = "flatcam_host._preprocessor_" + hashlib.sha256(str(path).encode()).hexdigest()[:16]
    spec = util.spec_from_file_location(name, path)
    module = util.module_from_spec(spec)
    module.__dict__["__builtins__"] = dict(vars(builtins), __import__=_original_import)
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous
        raise
    return module
